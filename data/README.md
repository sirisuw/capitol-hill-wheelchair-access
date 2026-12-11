# Source snapshots

The local December 6, 2026 snapshot is preserved for reproducibility.

- `osm.xml` contains OSM nodes and ways for the original corridor.
- `sidewalks.json`, `ramps.json`, `crosswalks.json`, `streets.json`, and `stairs.json` contain archived SDOT responses in EPSG:26910.
- `library-spur.json` contains the illustrative extension used by the earlier prototype. Its independent source provenance and crossing topology require review before using it for routing claims.

OSM data and the derived graph are attributed to [OpenStreetMap contributors under ODbL](https://www.openstreetmap.org/copyright). SDOT snapshots retain original attributes and response metadata. Attribute them to [City of Seattle, Seattle Department of Transportation](https://seattle.gov/transportation/projects-and-programs/programs/ada-program/accessible-route-planner).

The site loads background tiles from [USGS The National Map](https://www.usgs.gov/programs/national-geospatial-program/national-map). Those tiles are requested at runtime.

These snapshots contain infrastructure records. Current elevator and entrance conditions require a separate check.


## Nagle Place observations

- `field_crossing_ends.csv` is an empty field form. For Nagle Place use OSM way `859084706`. End A is the east curb at `47.6186696, -122.3200555`. End B is the west curb at `47.6186695, -122.3201473`. Use the same unique `visit_id` for the two ends. Use ISO date or UTC timestamp in `observed_at`.
- For `curb_type` use `ramp`, `flush`, `raised`, `no_ramp`, or `unknown`. For `serves_crossing` and `detectable_warning` use `yes`, `no`, or `unknown`. Enter slope in percent, clear width in centimetres, and lip height in millimetres. Leave unmeasured dimensions blank.
- `crossing_imagery_reviews.csv` logs the USGS NAIP desktop review. Its acquisition date is left blank because the returned image did not identify a date. The imagery is linked from the map and does not create field observations or route eligibility.
