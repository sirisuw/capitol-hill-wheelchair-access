"""Build the analytical SQLite database from the project's source files.

Sources
  data/osm.xml        OpenStreetMap extract (nodes, ways, way node order)
  data/ramps.json     SDOT curb ramp inventory (points, EPSG:26910)
  data/crosswalks.json SDOT marked crosswalk inventory
  network.js          built pedestrian graph (edges + projection origin)

Run:  python scripts/build_db.py
Out:  build/capitol_hill.sqlite
"""
from __future__ import annotations

import csv
from datetime import datetime
import json
import math
import os
import pathlib
import sqlite3
import tempfile
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

import numpy as np
from build_data import load_layer

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DB = ROOT / "build" / "capitol_hill.sqlite"
SCHEMA = ROOT / "sql" / "schema.sql"

TAG_KEYS = ("highway", "footway", "area", "wheelchair", "foot", "access")


def load_network() -> dict:
    text = (ROOT / "docs" / "assets" / "js" / "network.js").read_text(encoding="utf-8")
    return json.loads(text.split("=", 1)[1].strip().rstrip(";"))


def tags_of(element) -> dict:
    return {t.get("k"): t.get("v") for t in element.findall("tag")}


def parse_osm():
    root = ET.parse(DATA / "osm.xml").getroot()
    nodes = {}
    for n in root.findall("node"):
        nodes[n.get("id")] = {
            "lat": float(n.get("lat")),
            "lon": float(n.get("lon")),
            "kerb": tags_of(n).get("kerb"),
        }
    ways = []
    for w in root.findall("way"):
        ways.append({
            "id": w.get("id"),
            "tags": tags_of(w),
            "nodes": [nd.get("ref") for nd in w.findall("nd")],
        })
    return nodes, ways


def fit_local_plane(nodes: dict, network: dict):
    """Least-squares lon/lat -> local metres, calibrated on the built graph.

    The graph coordinates come from a projected CRS, so a plain degrees-to-metres
    conversion is off by a couple of metres across the study area. Fitting the
    six coefficients on nodes that appear in both sources removes that error.
    """
    known = [nid for nid in network["nodes"] if nid in nodes]
    lon = np.array([nodes[nid]["lon"] for nid in known])
    lat = np.array([nodes[nid]["lat"] for nid in known])
    x = np.array([network["nodes"][nid][0] for nid in known])
    y = np.array([network["nodes"][nid][1] for nid in known])

    design = np.column_stack([np.ones_like(lon), lon, lat])
    coef_x, *_ = np.linalg.lstsq(design, x, rcond=None)
    coef_y, *_ = np.linalg.lstsq(design, y, rcond=None)

    pred_x = design @ coef_x
    pred_y = design @ coef_y
    residual = np.hypot(pred_x - x, pred_y - y)
    return coef_x, coef_y, float(residual.max()), len(known)


def to_local(coef_x, coef_y, lon, lat):
    return (
        coef_x[0] + coef_x[1] * lon + coef_x[2] * lat,
        coef_y[0] + coef_y[1] * lon + coef_y[2] * lat,
    )


def epoch_to_date(value):
    try:
        from datetime import datetime, timezone
        return datetime.fromtimestamp(int(value) / 1000, tz=timezone.utc).date().isoformat()
    except Exception:
        return None


FIELD_COLUMNS = (
    "visit_id", "way_id", "end_role", "observed_at", "curb_type", "serves_crossing",
    "running_slope_pct", "cross_slope_pct", "clear_width_cm", "lip_mm",
    "detectable_warning", "surface", "obstruction", "photo_id", "notes",
)
IMAGERY_COLUMNS = (
    "review_id", "way_id", "reviewed_on", "imagery_date", "source", "source_url",
    "finding", "limitations",
)


def read_observations(filename, columns):
    with (DATA / filename).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != list(columns):
            raise ValueError(f"{filename}: unexpected columns")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{filename}:{reader.line_num}: malformed row")
            yield reader.line_num, {key: value.strip() or None for key, value in row.items()}


def load_observations(con):
    end_keys = set(con.execute("SELECT way_id, end_role FROM v_crossing_end_nodes"))
    ways = {way for way, _ in end_keys}
    for line, row in read_observations("field_crossing_ends.csv", FIELD_COLUMNS):
        try:
            if (row["way_id"], row["end_role"]) not in end_keys or not row["visit_id"]:
                raise ValueError("expected a valid crossing end and visit ID")
            datetime.fromisoformat(row["observed_at"])
            for key in ("running_slope_pct", "cross_slope_pct", "clear_width_cm", "lip_mm"):
                if row[key] is not None:
                    row[key] = float(row[key])
                    if not math.isfinite(row[key]):
                        raise ValueError(f"{key} must be finite")
            con.execute("INSERT INTO field_crossing_ends VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        [row[column] for column in FIELD_COLUMNS])
        except (ValueError, TypeError, sqlite3.IntegrityError) as error:
            raise ValueError(f"field_crossing_ends.csv:{line}: {error}") from error
    for line, row in read_observations("crossing_imagery_reviews.csv", IMAGERY_COLUMNS):
        try:
            if row["way_id"] not in ways or not row["review_id"]:
                raise ValueError("expected a valid crossing and imagery review ID")
            datetime.fromisoformat(row["reviewed_on"])
            source_url = urlsplit(row["source_url"] or "")
            if source_url.scheme not in ("http", "https") or not source_url.hostname:
                raise ValueError("expected an http or https source URL")
            if row["imagery_date"]:
                datetime.fromisoformat(row["imagery_date"])
            con.execute("INSERT INTO crossing_imagery_reviews VALUES (?,?,?,?,?,?,?,?)",
                        [row[column] for column in IMAGERY_COLUMNS])
        except (ValueError, TypeError, sqlite3.IntegrityError) as error:
            raise ValueError(f"crossing_imagery_reviews.csv:{line}: {error}") from error


def main() -> None:
    network = load_network()
    east0, north0 = network["projection"]["origin"]
    nodes, ways = parse_osm()
    coef_x, coef_y, max_residual, fitted = fit_local_plane(nodes, network)
    print(f"fitted lon/lat -> local plane on {fitted} nodes, max residual {max_residual:.2f} m")

    DB.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(suffix=".sqlite", dir=DB.parent)
    os.close(descriptor)
    temporary_db = pathlib.Path(temporary_name)
    con = sqlite3.connect(temporary_db)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA.read_text(encoding="utf-8"))

    node_rows = []
    for nid, node in nodes.items():
        x, y = to_local(coef_x, coef_y, node["lon"], node["lat"])
        node_rows.append((nid, node["lat"], node["lon"], x, y, node["kerb"]))
    con.executemany("INSERT INTO osm_nodes VALUES (?,?,?,?,?,?)", node_rows)

    way_rows, wn_rows = [], []
    for way in ways:
        t = way["tags"]
        way_rows.append((way["id"], t.get("highway"), t.get("footway"),
                         t.get("area"), t.get("wheelchair"), t.get("foot"), t.get("access")))
        for seq, nid in enumerate(way["nodes"]):
            if nid in nodes:
                wn_rows.append((way["id"], seq, nid))
    con.executemany("INSERT INTO osm_ways VALUES (?,?,?,?,?,?,?)", way_rows)
    con.executemany("INSERT INTO osm_way_nodes VALUES (?,?,?)", wn_rows)

    ramp_rows, xwalk_rows = [], []
    for f in load_layer("ramps"):
        a = f["attributes"]
        g = f["geometry"]
        if "x" not in g:
            continue
        ramp_rows.append((
            a["OBJECTID"], a.get("UNITID"), a.get("COMPKEY"), a.get("SEGKEY"),
            g["x"] - east0, g["y"] - north0,
            (a.get("CONDITION") or "").strip() or None,
            (a.get("CATEGORY") or "").strip() or None,
            (a.get("ADA_COMPLIANT") or "").strip() or None,
            (a.get("ORIENTATION") or "").strip() or None,
            a.get("RAMP_WIDTH") or None,
            (a.get("DETWARN_EXISTS") or "").strip() or None,
            (a.get("CURRENT_STATUS") or "").strip() or None,
            epoch_to_date(a.get("ASSESSMENT_DATE")),
        ))
    con.executemany("INSERT INTO sdot_ramps VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", ramp_rows)

    for f in load_layer("crosswalks"):
        a = f["attributes"]
        g = f["geometry"]
        xwalk_rows.append((
            a["OBJECTID"], a.get("UNITID"), a.get("ONSTREET"),
            (a.get("CROSSWALK_CONTROL") or "").strip() or None,
            (a.get("CONDITION") or "").strip() or None,
            (a.get("MARKING_TYPE") or "").strip() or None,
            (g.get("x") - east0) if "x" in g else None,
            (g.get("y") - north0) if "y" in g else None,
        ))
    con.executemany("INSERT INTO sdot_crosswalks VALUES (?,?,?,?,?,?,?,?)", xwalk_rows)

    edge_rows = [
        (e["id"], e.get("way"), e.get("a"), e.get("b"), e.get("metres"),
         1 if e.get("crossing") else 0, e.get("ramp"), e.get("grade"), e.get("street"))
        for e in network["edges"]
    ]
    con.executemany("INSERT INTO network_edges VALUES (?,?,?,?,?,?,?,?,?)", edge_rows)

    con.executemany("INSERT INTO meta VALUES (?,?)", [
        ("source_snapshot", "2026-12-06"),
        ("projection", "EPSG:26910, local metres from origin"),
        ("origin_utm", f"{east0:.2f},{north0:.2f}"),
        ("plane_max_residual_m", f"{max_residual:.2f}"),
        ("origin", network["origin"]),
        ("destination", network["destination"]),
    ])
    load_observations(con)
    con.commit()

    summary = {
        "osm_nodes": con.execute("SELECT COUNT(*) FROM osm_nodes").fetchone()[0],
        "osm_ways": con.execute("SELECT COUNT(*) FROM osm_ways").fetchone()[0],
        "sdot_ramps": con.execute("SELECT COUNT(*) FROM sdot_ramps").fetchone()[0],
        "sdot_crosswalks": con.execute("SELECT COUNT(*) FROM sdot_crosswalks").fetchone()[0],
        "network_edges": con.execute("SELECT COUNT(*) FROM network_edges").fetchone()[0],
        "crossing_ends": con.execute("SELECT COUNT(*) FROM v_crossing_ends").fetchone()[0],
        "ramp_matched_ends": con.execute("SELECT COUNT(*) FROM v_ramp_match").fetchone()[0],
    }
    for k, v in summary.items():
        print(f"  {k:18} {v}")
    print("ledger:", con.execute("SELECT state, crossings FROM v_ledger").fetchall())
    con.close()
    temporary_db.replace(DB)


if __name__ == "__main__":
    main()
