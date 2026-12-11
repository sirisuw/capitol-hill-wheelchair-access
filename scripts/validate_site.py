"""Check site links, graph integrity, exported SQL counts, and snapshot date."""
import ast
from collections import Counter
import json
import math
from pathlib import Path
import sqlite3
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "docs"

class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in {"href", "src"} and value:
                self.refs.append(value)

for page in SITE.glob("*.html"):
    parser = References()
    parser.feed(page.read_text(encoding="utf-8"))
    for ref in parser.refs:
        url = urlsplit(ref)
        if url.scheme or url.netloc or not url.path:
            continue
        target = (page.parent / unquote(url.path)).resolve()
        assert target.is_relative_to(SITE), (page.name, ref)
        assert target.is_file(), (page.name, ref)

def payload(name):
    text = (SITE / "assets" / "js" / name).read_text(encoding="utf-8")
    return json.loads(text.split("=", 1)[1].strip().rstrip(";"))

network = payload("network.js")
results = payload("results.js")
identifiers = set()
for edge in network["edges"]:
    assert edge["id"] not in identifiers, edge["id"]
    identifiers.add(edge["id"])
    assert edge["a"] in network["nodes"] and edge["b"] in network["nodes"]
    assert math.isfinite(edge["metres"]) and edge["metres"] > 0
    assert abs(math.dist(network["nodes"][edge["a"]], network["nodes"][edge["b"]]) - edge["metres"]) < .03

db = sqlite3.connect((ROOT / "build" / "capitol_hill.sqlite").as_uri() + "?mode=ro", uri=True)
counts = dict(db.execute("SELECT state, crossings FROM v_ledger"))
assert counts == {row["state"]: row["crossings"] for row in results["ledger"]}
assert sum(counts.values()) == results["counts"]["crossings"]
assert counts.get("assessed_present", 0) == results["counts"]["two_candidates"]
assert counts.get("shared_candidate", 0) + counts.get("source_conflict", 0) == results["counts"]["ambiguous"]
assert results["generated"] == db.execute("SELECT value FROM meta WHERE key='source_snapshot'").fetchone()[0]
for crossing in results["crossings"]:
    assert sorted(end["role"] for end in crossing["ends"]) == ["A", "B"]
field_count = db.execute("SELECT COUNT(*) FROM v_crossing_field_status WHERE observed_ends = 2").fetchone()[0]
assert results["counts"]["field_checked"] == field_count
imagery = {row[0]: row[1] for row in db.execute("SELECT way_id, review_id FROM v_crossing_imagery_status")}
assert imagery == {row["way_id"]: row["imagery_review"]["review_id"]
                   for row in results["crossings"] if row["imagery_review"]}
clusters = results["crossing_clusters"]
members = [way for group in clusters["groups"] for way in group["ways"]] + clusters["ungrouped"]
assert len(members) == len(set(members)) == clusters["total_flagged"]
assert set(members) == set(clusters["sites"]) == {
    row["way_id"] for row in results["crossings"] if row["state"] != "assessed_present"
}
assert all(len(group["ways"]) >= clusters["min_crossings"] for group in clusters["groups"])

by_id = {edge["id"]: edge for edge in network["edges"]}
for route in results["routes"]:
    path = route["path"]
    if path is None:
        continue
    assert path["nodes"][0] == route["origin"]
    assert path["nodes"][-1] == route["destination"]
    assert len(path["nodes"]) == len(path["edges"]) + 1
    total = 0
    for a, b, identifier in zip(path["nodes"], path["nodes"][1:], path["edges"]):
        edge = by_id[identifier]
        assert {a, b} == {edge["a"], edge["b"]}
        total += edge["metres"]
    assert abs(total - path["metres"]) < .001
    assert abs(total - route["metrics"]["total_metres"]) <= .051
assert results["map_transform"]["max_error_m"] < .1
# Verify the downloadable notebook against its source and the live SQLite schema.
notebook_path = ROOT / "arcgis" / "capitol_hill_access.ipynb"
download = SITE / "assets" / "downloads" / notebook_path.name
assert download.read_bytes() == notebook_path.read_bytes()
queries = {}
for cell in json.loads(notebook_path.read_text(encoding="utf-8"))["cells"]:
    if cell["cell_type"] != "code":
        continue
    for statement in ast.parse("".join(cell["source"])).body:
        if isinstance(statement, ast.Assign) and isinstance(statement.targets[0], ast.Name):
            name = statement.targets[0].id
            if name.endswith("_sql"):
                queries[name] = ast.literal_eval(statement.value)

db.row_factory = sqlite3.Row
vertices = db.execute(queries["crossing_sql"]).fetchall()
state_by_way = {row["way_id"]: row["state"] for row in vertices}
assert dict(Counter(state_by_way.values())) == counts
assert min(Counter(row["way_id"] for row in vertices).values()) >= 2
grade_rows = db.execute(queries["grade_sql"]).fetchall()
assert len(grade_rows) == db.execute("SELECT COUNT(*) FROM network_edges WHERE crossing = 0").fetchone()[0]
assert all((row["grade_pct"] is None) == (row["grade_class"] == "Unknown") for row in grade_rows)
ramp_rows = db.execute(queries["ramp_sql"]).fetchall()
assert len(ramp_rows) == db.execute("SELECT COUNT(DISTINCT objectid) FROM v_ramp_match").fetchone()[0]
assert sum(row["end_matches"] for row in ramp_rows) == db.execute("SELECT COUNT(*) FROM v_ramp_match").fetchone()[0]
db.close()
print("Site links, graph edges, export counts, source date, and ArcGIS notebook queries passed.")
