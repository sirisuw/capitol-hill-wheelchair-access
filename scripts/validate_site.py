"""Check site links, graph integrity, exported SQL counts, and snapshot date."""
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
db.close()
print("Site links, graph edges, export counts, and source date passed.")
