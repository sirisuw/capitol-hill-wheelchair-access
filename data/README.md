# Source snapshots

The local December 6, 2026 snapshot is preserved for reproducibility.

- `osm.xml` contains OSM nodes and ways for the original corridor.
- `sidewalks.json`, `ramps.json`, `crosswalks.json`, `streets.json`, and `stairs.json` contain archived SDOT responses in EPSG:26910.
- `library-spur.json` contains the illustrative extension used by the earlier prototype. Its independent source provenance and crossing topology require review before using it for routing claims.

OSM data and the derived graph are attributed to [OpenStreetMap contributors under ODbL](https://www.openstreetmap.org/copyright). SDOT snapshots retain original attributes and response metadata. Attribute them to [City of Seattle, Seattle Department of Transportation](https://seattle.gov/transportation/projects-and-programs/programs/ada-program/accessible-route-planner).

The site loads background tiles from [USGS The National Map](https://www.usgs.gov/programs/national-geospatial-program/national-map). Those tiles are requested at runtime.

These snapshots contain infrastructure records. Current elevator and entrance conditions require a separate check.
