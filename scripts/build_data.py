"""Build the local walking graph from the archived OSM XML and SDOT GIS extracts.

Run with Python 3. Map coordinates use metres east and
north of the study area's reference point in Washington's UTM zone 10N.
"""
from collections import Counter, defaultdict, deque
import json
from math import cos, dist, radians, sin, sqrt, tan
from pathlib import Path
import xml.etree.ElementTree as ET



ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SOURCE = "3969477752"       # Station exit mapped at E Denny Way and Nagle Place
DEST = "6206860708"         # Shared plaza/building vertex near the Buzz Cafe
PLAZA = "663057579"
# UTM zone 10N, self-contained so the build does not depend on pyproj.
A_AXIS, F_AXIS = 6378137.0, 1 / 298.257223563
E2 = F_AXIS * (2 - F_AXIS)
EP2 = E2 / (1 - E2)
K0, LON0, FE = 0.9996, -123.0, 500000.0


def utm(lon, lat):
    phi, lam = radians(lat), radians(lon)
    n = A_AXIS / sqrt(1 - E2 * sin(phi) ** 2)
    t = tan(phi) ** 2
    c = EP2 * cos(phi) ** 2
    a = (lam - radians(LON0)) * cos(phi)
    m = A_AXIS * ((1 - E2 / 4 - 3 * E2 ** 2 / 64 - 5 * E2 ** 3 / 256) * phi
                  - (3 * E2 / 8 + 3 * E2 ** 2 / 32 + 45 * E2 ** 3 / 1024) * sin(2 * phi)
                  + (15 * E2 ** 2 / 256 + 45 * E2 ** 3 / 1024) * sin(4 * phi)
                  - (35 * E2 ** 3 / 3072) * sin(6 * phi))
    east = FE + K0 * n * (a + (1 - t + c) * a ** 3 / 6 + (5 - 18 * t + t ** 2 + 72 * c - 58 * EP2) * a ** 5 / 120)
    north = K0 * (m + n * tan(phi) * (a ** 2 / 2 + (5 - t + 9 * c + 4 * c ** 2) * a ** 4 / 24
                                      + (61 - 58 * t + t ** 2 + 600 * c - 330 * EP2) * a ** 6 / 720))
    return east, north


east0, north0 = utm(-122.321, 47.6175)


def local(east, north):
    return [round(east - east0, 2), round(north - north0, 2)]


def load_layer(name):
    layer = json.loads((DATA / (name + ".json")).read_text(encoding="utf-8"))["result"]
    assert layer["spatialReference"]["wkid"] == 26910
    if layer.get("exceededTransferLimit"):
        raise ValueError("Incomplete SDOT layer: " + name)
    return layer["features"]


def tags(element):
    return {x.get("k"): x.get("v") for x in element.findall("tag")}


def segments(feature):
    for path in feature["geometry"]["paths"]:
        points = [local(*p[:2]) for p in path]
        yield from zip(points, points[1:])


def blocked(t):
    return (t.get("foot", t.get("access")) in {"no", "private", "customers", "permit"}
            or t.get("indoor") == "yes"
            or t.get("wheelchair") == "no"
            or t.get("barrier") in {"wall", "fence", "turnstile", "stile"}
            or t.get("highway") in {"steps", "construction"})


def project_to(point, start, end):
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = dist(start, end)
    if not length:
        return float("inf"), 0
    position = ((point[0]-start[0])*dx + (point[1]-start[1])*dy) / length**2
    t = max(0, min(1, position))
    return dist(point, (start[0] + t*dx, start[1] + t*dy)), position


def sidewalk_block(a, b, candidates):
    """Match only a parallel in-service SDOT sidewalk on the same block face."""
    midpoint = ((a[0]+b[0])/2, (a[1]+b[1])/2)
    length = dist(a, b)
    matches = []
    for c, d, key in candidates:
        dlen = dist(c, d)
        if not dlen:
            continue
        cosine = abs((b[0]-a[0])*(d[0]-c[0]) + (b[1]-a[1])*(d[1]-c[1])) / (length*dlen)
        if cosine < cos(radians(18)):
            continue
        offset, position = project_to(midpoint, c, d)
        if offset <= 7 and 0 < position < 1:
            matches.append((offset, key))
    if not matches:
        return None
    matches.sort()
    best_distance, best_key = matches[0]
    if any(key != best_key and offset < best_distance + 1 for offset, key in matches):
        return None
    return best_key


def main():
    root = ET.parse(DATA / "osm.xml").getroot()
    bbox = root.find("bounds").attrib
    coords, node_tags, inside = {}, {}, set()
    for n in root.findall("node"):
        lat, lon = float(n.get("lat")), float(n.get("lon"))
        i = n.get("id")
        coords[i] = local(*utm(lon, lat))
        node_tags[i] = tags(n)
        if float(bbox["minlon"]) <= lon <= float(bbox["maxlon"]) and float(bbox["minlat"]) <= lat <= float(bbox["maxlat"]):
            inside.add(i)

    by_block = {}
    road_segments = defaultdict(list)
    for f in load_layer("streets"):
        at = f["attributes"]
        if at["STATUS"] == "INSVC":
            by_block[at["COMPKEY"]] = (at["ONSTREET"], at["SLOPE_PCT"])
            road_segments[at["ONSTREET"]].extend(segments(f))
    sidewalks = []
    for f in load_layer("sidewalks"):
        at = f["attributes"]
        if at["CURRENT_STATUS"] == "INSVC" and at["SEGKEY"] in by_block:
            sidewalks.extend((c, d, at["SEGKEY"]) for c, d in segments(f))

    edges = []
    for w in root.findall("way"):
        t = tags(w)
        way = w.get("id")
        if t.get("highway") not in {"footway", "path", "pedestrian"} or blocked(t):
            continue
        # Only the destination plaza perimeter is included. No fictitious
        # straight lines across arbitrary plazas, buildings or intersections.
        if t.get("area") == "yes" and way != PLAZA:
            continue
        ids = [ref.get("ref") for ref in w.findall("nd")]
        crossing = t.get("footway") == "crossing"
        ends = [node_tags[i].get("kerb") for i in (ids[0], ids[-1])]
        ramp = "unknown"
        if crossing and "raised" in ends:
            ramp = "raised"
        elif crossing and all(k in {"lowered", "flush", "no"} for k in ends):
            ramp = "documented"
        for idx, (a, b) in enumerate(zip(ids, ids[1:])):
            # keep every edge whose nodes exist in the extract, not only those
            # inside the download bbox, so the station entrances stay connected
            if blocked(node_tags[a]) or blocked(node_tags[b]):
                continue
            length = round(dist(coords[a], coords[b]), 2)
            if length <= 0:
                continue
            key = None
            if t.get("footway") == "sidewalk" and not crossing:
                key = sidewalk_block(coords[a], coords[b], sidewalks)
            street, grade = by_block.get(key, ("", None))
            edges.append(dict(id=f"{way}:{idx}", way=way, a=a, b=b, metres=length,
                              crossing=crossing, ramp=ramp, grade=grade, street=street,
                              block=key, plaza=way == PLAZA))

    neighbors = defaultdict(list)
    for edge in edges:
        a, b = edge["a"], edge["b"]
        neighbors[a].append(b)
        neighbors[b].append(a)
    seen, queue = {SOURCE}, deque([SOURCE])
    while queue:
        for b in neighbors[queue.popleft()]:
            if b not in seen:
                seen.add(b)
                queue.append(b)
    if DEST not in seen:
        raise ValueError("Station and college frontage have no connected walking path")

    # Station entrances. West (Denny & Broadway) and south (Denny & Nagle) sit on
    # the network already; the north entrance (Broadway & John) is only a vertex of
    # the station outline in OSM, with no footway in the extract. Connect it to the
    # nearest reachable node with an explicit connector, flagged so the map can show
    # that it is a modelling assumption rather than a mapped path.
    ENTRANCES = {
        "3969477751": "East Denny Way & Broadway",
        "3969477752": "East Denny Way & Nagle Place",
        "3969477753": "Broadway East & East John Street",
    }
    for entrance, label in ENTRANCES.items():
        if entrance in seen:
            continue
        nearest = min(seen, key=lambda n: dist(coords[n], coords[entrance]))
        gap = dist(coords[nearest], coords[entrance])
        if gap > 30:
            print(f"skip {label}: nearest node {gap:.1f} m away")
            continue
        seen.add(entrance)
        edges.append(dict(id=f"connector:{entrance}", way="connector", a=entrance, b=nearest,
                          metres=round(gap, 2), crossing=False, ramp=None, grade=None,
                          street="", block=None, plaza=False, connector=True))
        print(f"connector {label}: {gap:.1f} m to {nearest}")

    # Library spur. The Capitol Hill branch sits ~390 m north of the extract edge,
    # so the graph cannot reach it. This is the OSM walking geometry from the north
    # entrance, added as a chain of links with no SDOT grade: a route, but every
    # link is unmeasured. It is flagged so the page can say so.
    SPUR = DATA / "library-spur.json"
    library_node = None
    if SPUR.exists():
        points = json.loads(SPUR.read_text(encoding="utf-8"))
        previous = "3969477753"  # north entrance
        for index, (lon, lat) in enumerate(points[1:], start=1):
            node_id = f"spur:{index}"
            coords[node_id] = local(*utm(lon, lat))
            node_tags[node_id] = {}
            metres = round(dist(coords[previous], coords[node_id]), 2)
            if metres > 0:
                edges.append(dict(id=f"spur:{index}", way="spur", a=previous, b=node_id,
                                  metres=metres, crossing=False, ramp=None, grade=None,
                                  street="", block=None, plaza=False, spur=True))
                seen.add(previous)
                seen.add(node_id)
            previous = node_id
        library_node = previous
        print(f"library spur: {len(points) - 1} links, {sum(e['metres'] for e in edges if e.get('spur')):.0f} m")

    edges = [e for e in edges if e["a"] in seen]
    graph = dict(origin=SOURCE, destination=DEST, nodes={i:coords[i] for i in sorted(seen)},
                 edges=edges, roads=[dict(name=name, segments=s) for name,s in sorted(road_segments.items())],
                 projection=dict(epsg=26910, origin=[east0,north0], y="north"))
    (ROOT / "docs" / "assets" / "js" / "network.js").write_text("globalThis.capitolHillNetwork=" +
                                     json.dumps(graph,separators=(",",":")) + ";\n",encoding="utf-8")
    print(len(seen), "nodes,", len(edges), "walk links,", sum(e["grade"] is not None for e in edges),
          "with estimated grade,", Counter(e["ramp"] for e in edges if e["crossing"]))


if __name__ == "__main__":
    main()
