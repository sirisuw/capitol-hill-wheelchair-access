# Unverified Ground

A wheelchair-access mapping study by Siri Suwannatee, using spatial SQL and cartography to examine curb transitions, sidewalk-grade evidence, and connections from Capitol Hill Station to nearby destinations.

[Open the local map](docs/index.html) · [Read the case study](content/case-study.md) · [Explore the SQL](content/sql.md)

![Desktop map](docs/assets/images/desktop.png)

| Route | Model length | Evidence |
|---|---:|---|
| West exit to Seattle Central College | 246 m | Zero modeled crossings |
| South exit to Cal Anderson Park | 169 m | One modeled crossing on Nagle Place |
| North exit to Capitol Hill Library | About 474 m | Illustrative alignment with slope and crossings unverified |

At an 8 m search radius, 19 of 40 modeled crossings have two distinct SDOT ramp candidates and no raised-kerb conflict. Eleven reuse one candidate at both ends and two have a source conflict. The remaining eight rely on OSM kerb tags. Candidate matches require review by crossing direction and curb location.

## Project structure

```text
docs/                   Deployable website
  assets/js/            Map, router, generated graph and SQL results
  assets/css/           Site and article styles
  assets/images/        Current desktop, mobile, and social previews
content/                Markdown sources for the case study and SQL article
data/                   Archived source data and attribution
scripts/                Build, export, and validation scripts
sql/                    Schema, views, and analysis queries
.github/workflows/      Validation and manual Pages deployment
build/                  Local generated database, excluded from Git
```

## Build and check

Use Python 3.12 or newer and Node.js 22 or newer.

```sh
python -m pip install -r requirements.txt
python scripts/build.py
node --check docs/assets/js/map.js
node --check docs/assets/js/router.js
node scripts/test_router.cjs
python -m http.server 8000 --directory docs
```

Open http://localhost:8000 after starting the server. The site also opens directly from `docs/index.html`. Basemap tiles load from USGS when a connection is available.

The build runs graph generation, SQLite import, export, SQL QA, article rendering, and site validation. QA checks crossing counts, distinct asset matches, source conflicts, distances, links, and agreement between the database and published results. It rolls back the radius experiment. The SQLite database is replaced after a successful import.

On Windows with Microsoft Edge installed, run `node scripts/check_browser.cjs` for desktop and mobile layout checks, keyboard switching, missing-data handling, and refreshed preview images.

Generated graph and result scripts are committed so readers can open the site immediately. Source dates come from snapshot metadata. CI rebuilds these files and checks for unexpected changes.

## GitHub Pages

In the repository, choose Settings → Pages → Source → GitHub Actions. Run the **Deploy GitHub Pages** workflow from the Actions tab. It builds and validates the project, then uploads only `docs/`. The workflow is triggered manually.

Private-repository Pages availability depends on the GitHub plan. Confirm the intended website visibility when enabling Pages. See [GitHub Pages workflow documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages).

## Scope and sources

There are no project field checks. The mode switch applies a field-check requirement to crossings on the displayed paths. It recalculates paths under the crossing rule. The library extension is illustrative and retains unverified crossing topology and slope attributes. The college endpoint is an entrance approach. Elevator availability requires a separate check.

Source snapshot dated December 6, 2026. [Data provenance and reuse](data/README.md) covers OSM, SDOT and USGS. OSM data and the derived pedestrian graph are attributed to [OpenStreetMap contributors under ODbL](https://www.openstreetmap.org/copyright). Site code has no license grant selected yet.

The optional `scripts/build_social.py` uses Pillow and Windows fonts to refresh the social card from the desktop capture. It is separate from the portable data build.

