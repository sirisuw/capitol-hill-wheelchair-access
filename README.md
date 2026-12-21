# Unverified Ground

Siri Suwannatee · Capitol Hill Station, Seattle

An interactive wheelchair-access map comparing two routes from Seattle’s Capitol Hill Station. A SQLite and Python workflow matches curb-ramp records to crossing endpoints and flags where evidence is missing.

[Open the live map](https://sirisuw.github.io/capitol-hill-wheelchair-access/) · [Read the case study](https://sirisuw.github.io/capitol-hill-wheelchair-access/case-study.html) · [See the SQL and QA](https://sirisuw.github.io/capitol-hill-wheelchair-access/sql.html) · [ArcGIS Pro workflow](arcgis/README.md)

[![Capitol Hill map comparing routes to Seattle Central College and Cal Anderson Park](docs/assets/images/desktop.png)](https://sirisuw.github.io/capitol-hill-wheelchair-access/)

## Why I chose Capitol Hill Station

I chose Capitol Hill Station because two nearby destinations give wheelchair users different crossing conditions to consider. The modeled trip from the West exit to Seattle Central College has no street crossings. The trip from the South exit to Cal Anderson Park depends on one crossing at Nagle Place. Starting from a specific exit lets the map show where those differences begin.

## Research question

**What can wheelchair users learn about curb ramps and street grades before leaving Capitol Hill Station, and where do the records leave gaps?** The map shows which ramps have candidate records, where grade estimates are available, and what still needs a field check.

- Identify the crossing evidence needed for each trip and flag shared ramp records, conflicts, and missing field observations.
- Report the highest available estimated grade and the share of non-crossing links with estimates for each trip.
- Identify one location for a field check and explain how it would resolve a specific uncertainty.

The library alignment is shown for context and is outside the primary comparison. The broader 40-crossing inventory supports the analysis of matching uncertainty.

## Findings

The shorter of the two primary modeled routes is **169 m to Cal Anderson Park**. The route crosses Nagle Place where the two modeled crossing ends match the same SDOT inventory record. The web map's field-check filter excludes that crossing because it has no field observation. The college trip has estimates on 8 of 14 non-crossing links and reaches 2.0% among those links. The park trip has estimates on 5 of 24 non-crossing links and reaches 3.0% among those links.

| Trip from Capitol Hill Station | Distance | Evidence |
|---|---:|---|
| West exit to Seattle Central College | 246 m | Zero modeled crossings |
| South exit to Cal Anderson Park | 169 m | One crossing with a shared ramp candidate |
| North exit to Capitol Hill Library | About 474 m | Illustrative alignment |

The 8 m match finds 19 crossings with two distinct ramp candidates, 11 with a shared candidate, and 2 source conflicts. The other 8 have OSM kerb evidence. The scope is 40 crossing ways and zero in-person field checks. The Nagle Place aerial review is recorded separately.

## Explore the evidence

The two normalized route profiles show where estimated and unknown grade fall along each trip. The [Nagle Place review](content/case-study.md#nagle-place-aerial-review) uses public USGS aerial imagery. The [field-check CSV](data/field_crossing_ends.csv) contains the form headers and is ready for future observations.

## Reproduce the analysis

Use Python 3.12 or newer. Node.js 22 or newer runs the web routing checks.

```sh
python -m pip install -r requirements.txt
python scripts/build.py
node scripts/test_router.cjs
python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Open [the local map](http://127.0.0.1:8000/) after starting the server, or open `docs/index.html` directly. The build creates the SQLite database, runs SQL QA, and regenerates the browser data and HTML articles. The web map loads USGS tiles when a connection is available.

For a desktop map, follow the [ArcGIS Pro workflow](arcgis/README.md). The notebook turns the same snapshot into crossing lines, estimated-grade links, matched curb inventory points, and station routes.

## Repository structure

| Path | Contents |
|---|---|
| `data/` | Archived source snapshots and [provenance](data/README.md) |
| `sql/` | SQLite schema, evidence views, and analysis queries |
| `scripts/` | Python build, data exports, and QA, plus browser checks |
| `arcgis/` | ArcGIS Pro notebook and setup instructions |
| `content/` | Case study and SQL article sources |
| `docs/` | Deployable web map, rendered articles, and portfolio assets |
| `build/` | Local generated SQLite database, excluded from Git |

## Data and scope

The study uses a **December 6, 2026** snapshot of OpenStreetMap and SDOT data. [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) provide the pedestrian graph data under ODbL. [Data provenance and reuse](data/README.md) lists the inputs and attribution. Grades are SDOT street-block estimates. Crossing direction, surface, clear width, cross slope, and elevator availability require field or operational checks.

GitHub Actions validates pushes. The repository also has a manual GitHub Pages workflow that deploys `docs/` under the repository's Pages configuration.
