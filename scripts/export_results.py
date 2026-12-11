"""Run the analytical queries and publish results.js for the web map.

The page cannot fetch JSON from file://, so the SQL output is written as a
script that assigns a global — same trick as network.js.

Run:  python scripts/export_results.py
Out:  results.js   (ledger, per-crossing evidence, conflicts, route aggregates)
"""
from __future__ import annotations

from collections import deque
import heapq
import math
import json
import pathlib
import sqlite3
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = ROOT / "build" / "capitol_hill.sqlite"
OUT = ROOT / "docs" / "assets" / "js" / "results.js"

RUNNING_LIMIT = 5.0  # the example rider's limit, percent


def dijkstra(edges, origin, target, allowed):
    adjacency: dict[str, list] = {}
    for edge in edges:
        if not allowed(edge):
            continue
        adjacency.setdefault(edge["a"], []).append((edge["b"], edge["metres"], edge["id"]))
        adjacency.setdefault(edge["b"], []).append((edge["a"], edge["metres"], edge["id"]))
    best = {origin: 0.0}
    previous: dict[str, tuple] = {}
    queue = [(0.0, origin)]
    while queue:
        cost, node = heapq.heappop(queue)
        if node == target:
            break
        if cost > best.get(node, float("inf")):
            continue
        for nxt, weight, edge_id in adjacency.get(node, []):
            cand = cost + weight
            if cand < best.get(nxt, float("inf")):
                best[nxt] = cand
                previous[nxt] = (node, edge_id)
                heapq.heappush(queue, (cand, nxt))
    if target not in best:
        return None
    path, ids = [target], []
    while path[-1] != origin:
        node, edge_id = previous[path[-1]]
        ids.append(edge_id)
        path.append(node)
    return {"metres": best[target], "edges": ids[::-1], "nodes": path[::-1]}


def density_groups(points, radius, minimum):
    """DBSCAN for the crossing inventory, with deterministic ID order."""
    neighbors = {
        way: [other for other, position in points.items() if math.dist(xy, position) <= radius]
        for way, xy in points.items()
    }
    visited, assigned, groups = set(), set(), []
    for way, near in neighbors.items():
        if way in visited:
            continue
        visited.add(way)
        if len(near) < minimum:
            continue
        queue, queued = deque(near), set(near)
        group = []
        while queue:
            candidate = queue.popleft()
            if candidate not in visited:
                visited.add(candidate)
                if len(neighbors[candidate]) >= minimum:
                    for other in neighbors[candidate]:
                        if other not in queued:
                            queue.append(other)
                            queued.add(other)
            if candidate not in assigned:
                group.append(candidate)
                assigned.add(candidate)
        groups.append(sorted(group))
    return groups


def crossing_clusters(con):
    points = {
        row["way_id"]: (row["x"], row["y"])
        for row in con.execute("""
            SELECT e.way_id, AVG(n.x) AS x, AVG(n.y) AS y
            FROM v_crossing_evidence AS e
            JOIN v_crossing_end_nodes AS ends USING (way_id)
            JOIN osm_nodes AS n ON n.id = ends.node_id
            WHERE e.state <> 'assessed_present'
            GROUP BY e.way_id
            ORDER BY e.way_id
        """)
    }
    radius, minimum = 40, 3  # metres; includes the point itself
    groups = density_groups(points, radius, minimum)
    grouped = {way for group in groups for way in group}
    return {
        "radius_m": radius,
        "min_crossings": minimum,
        "total_flagged": len(points),
        "groups": [
            {"id": index, "ways": group,
             "center": [round(sum(points[way][axis] for way in group) / len(group), 2)
                        for axis in range(2)]}
            for index, group in enumerate(groups, 1)
        ],
        "ungrouped": sorted(points.keys() - grouped),
        "sites": {way: [round(x, 2), round(y, 2)] for way, (x, y) in points.items()},
        "sensitivity": [
            {"radius_m": distance, "groups": len(trial), "clustered": sum(map(len, trial))}
            for distance in (25, radius, 60)
            for trial in [groups if distance == radius else density_groups(points, distance, minimum)]
        ],
    }


def main() -> None:
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")

    origin = con.execute("SELECT value FROM meta WHERE key='origin'").fetchone()[0]
    destination = con.execute("SELECT value FROM meta WHERE key='destination'").fetchone()[0]

    edges = [dict(r) for r in con.execute(
        "SELECT id, a, b, metres, crossing, ramp, grade FROM network_edges"
    )]

    def allowed(edge):
        if edge["crossing"]:
            return edge["ramp"] != "raised"      # optimistic: listed/unchecked pass
        return edge["grade"] is None or abs(edge["grade"]) <= RUNNING_LIMIT

    route = dijkstra(edges, origin, destination, allowed)

    con.execute("DELETE FROM route_edges")
    if route:
        con.executemany("INSERT INTO route_edges VALUES (?)", [(e,) for e in route["edges"]])
    con.commit()

    ledger = [dict(r) for r in con.execute("SELECT state, crossings FROM v_ledger")]
    total = sum(row["crossings"] for row in ledger)
    assessed = sum(row["crossings"] for row in ledger
                   if row["state"] in ("assessed_present", "assessed_absent"))
    field_reviews = {
        row["way_id"]: dict(row) for row in con.execute("SELECT * FROM v_crossing_field_status")
    }
    imagery_reviews = {
        row["way_id"]: dict(row) for row in con.execute("SELECT * FROM v_crossing_imagery_status")
    }
    field_checked = sum(review["observed_ends"] == 2 for review in field_reviews.values())

    crossings = [dict(r) for r in con.execute("""
        SELECT e.way_id,
               e.state,
               e.worst_condition,
               e.matched_ends,
               e.distinct_assets,
               e.kerb_lowered,
               e.kerb_raised,
               json_group_array(json_object(
                   'role', ce.end_role,
                   'unit', m.unitid,
                   'condition', m.condition,
                   'category', m.category,
                   'detwarn', m.detwarn,
                   'metres', ROUND(SQRT(m.dist2), 1)
               )) AS ends
        FROM v_crossing_evidence e
        JOIN v_crossing_end_nodes ce ON ce.way_id = e.way_id
        LEFT JOIN v_ramp_match m ON m.way_id = ce.way_id AND m.end_role = ce.end_role
        GROUP BY e.way_id
        ORDER BY e.way_id
    """)]
    for row in crossings:
        row["ends"] = json.loads(row["ends"]) if row["ends"] else []
        row["field_review"] = field_reviews.get(row["way_id"])
        row["imagery_review"] = imagery_reviews.get(row["way_id"])

    conflicts = [dict(r) for r in con.execute("""
        SELECT way_id, ramped_ends, noramp_ends, kerb_lowered, kerb_raised,
               contradictory_ends
        FROM v_crossing_evidence
        WHERE contradictory_ends > 0
    """)]

    conditions = [dict(r) for r in con.execute("""
        SELECT COALESCE(condition, 'no rating') AS condition,
               COUNT(*) AS ends,
               SUM(CASE WHEN ada_compliant IS NOT NULL THEN 1 ELSE 0 END) AS with_ada_code,
               SUM(CASE WHEN detwarn = 'Y' THEN 1 ELSE 0 END) AS with_detectable_warning
        FROM v_ramp_match
        GROUP BY COALESCE(condition, 'no rating')
        ORDER BY ends DESC
    """)]

    summary = dict(con.execute("""
        SELECT edges, links, crossing_edges, total_metres,
               estimated_links, unmeasured_links, steepest_grade
        FROM v_route_summary
    """).fetchone())

    # Publish every displayed route from the same graph and SQL aggregation.
    routes = []
    specifications = json.loads((ROOT / "data" / "routes.json").read_text(encoding="utf-8"))
    for specification in specifications:
        displayed = dijkstra(edges, specification["origin"], specification["destination"], lambda edge: True)
        con.execute("DELETE FROM route_edges")
        if displayed:
            con.executemany("INSERT INTO route_edges VALUES (?)", [(edge,) for edge in displayed["edges"]])
        metrics = dict(con.execute("SELECT * FROM v_route_summary").fetchone())
        metrics["crossings"] = con.execute(
            "SELECT COUNT(DISTINCT e.way) FROM route_edges r "
            "JOIN network_edges e ON e.id=r.edge_id WHERE e.crossing=1").fetchone()[0]
        routes.append({**specification, "path": displayed, "metrics": metrics})
    # Retain the original reference-route table for standalone analysis.sql callers.
    con.execute("DELETE FROM route_edges")
    if route:
        con.executemany("INSERT INTO route_edges VALUES (?)", [(edge,) for edge in route["edges"]])
    con.commit()

    # Fit the map conversion to source coordinates instead of using metres per degree.
    graph = json.loads((ROOT / "docs/assets/js/network.js").read_text().split("=", 1)[1].strip().rstrip(";"))
    source_nodes = {row["id"]: row for row in con.execute("SELECT id, lon, lat FROM osm_nodes")}
    known = [key for key in graph["nodes"] if key in source_nodes]
    design = np.array([[1, *graph["nodes"][key]] for key in known])
    lonlat = np.array([[source_nodes[key]["lon"], source_nodes[key]["lat"]] for key in known])
    coefficients = np.linalg.lstsq(design, lonlat, rcond=None)[0]
    residual = (design @ coefficients - lonlat) * np.array([75000, 111000])
    maximum_error = float(np.linalg.norm(residual, axis=1).max())
    if maximum_error > .1:
        raise ValueError("Map coordinate fit exceeds 0.1 m")

    payload = {
        "generated": con.execute("SELECT value FROM meta WHERE key='source_snapshot'").fetchone()[0],
        "source": "build/capitol_hill.sqlite",
        "query": "sql/analysis.sql",
        "ledger": ledger,
        "counts": {
            "crossings": total,
            "assessed": assessed,
            "field_checked": field_checked,
            "two_candidates": sum(row["crossings"] for row in ledger if row["state"] == "assessed_present"),
            "ambiguous": sum(row["crossings"] for row in ledger
                             if row["state"] in ("shared_candidate", "source_conflict")),
            "route_edges": len(route["edges"]) if route else 0,
        },
        "crossings": crossings,
        "crossing_clusters": crossing_clusters(con),
        "conflicts": conflicts,
        "conditions": conditions,
        "route": summary,
        "reference_route": {"origin": origin, "destination": destination, "running_limit": RUNNING_LIMIT},
        "routes": routes,
        "map_transform": {
            "coefficients": np.round(coefficients, 14).tolist(),
            "max_error_m": round(maximum_error, 6),
        },
    }

    temporary = OUT.with_suffix(".tmp")
    temporary.write_text(
        "globalThis.capitolHillResults=" + json.dumps(payload, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )
    temporary.replace(OUT)
    con.close()
    print(f"wrote {OUT.name}: {total} crossings, {assessed} assessed, {field_checked} field-checked")
    print("ledger:", ledger)
    print("route:", summary)
    print("conflicts:", len(conflicts))


if __name__ == "__main__":
    main()
