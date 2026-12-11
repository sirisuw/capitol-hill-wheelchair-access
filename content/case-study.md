# What crossing records can tell us

Siri Suwannatee · Capitol Hill Station, Seattle · December 2026

The shortest modeled trip from Capitol Hill Station is the **169 m connection to Cal Anderson Park**. Its unmarked crossing on Nagle Place is also a good example of a data gap. The two modeled ends both match the same SDOT inventory record, and the study has no field observation for the crossing. When the web map requires field-checked crossings, the model excludes that connection.

## Three trips from the station

| Modeled trip | Distance | Evidence in the graph |
|---|---:|---|
| West exit to Seattle Central College | 246 m | Zero modeled crossings. Some links have estimated grade. The endpoint is an entrance approach. |
| South exit to Cal Anderson Park | 169 m | One modeled crossing. Both ends match the same nearby SDOT record. |
| North exit to Capitol Hill Library | About 474 m | Illustrative alignment. Crossing topology and slope need review. |

The field-check view recalculates routes under the crossing rule. Use **Focus on map** to follow one route from its station exit. Switch on **Estimated street grade (%)** and select a link to inspect its estimate. Route cards show the maximum available estimate and how many links have coverage. In this snapshot, the study has **zero field-checked crossings**. The college route can still appear because its modeled path has no crossing. Its sidewalk and elevator conditions remain unverified.

## Reconcile the two inventories

SQLite orders each OSM crossing's vertices, identifies the two ends, and matches each end to its nearest SDOT inventory record within 8 m. The evidence view checks whether the same record was used twice and whether SDOT and OpenStreetMap disagree. Across 40 crossing ways, 19 have two distinct ramp candidates without a recorded raised-kerb conflict, 11 share one candidate, 2 have a source conflict, and 8 fall into OSM kerb-tag classes. A nearby record still needs to be checked against the intended curb and crossing direction. [SQL methods and QA](sql.md)

## ArcGIS Pro

The desktop map uses the same December 6 source snapshot as the web map. Python reads the SQLite results, restores the local UTM origin, and writes four feature classes to an ArcGIS file geodatabase. Run the crossing cell first to see the results of the SQL query as lines on the map.

![Two ArcGIS Pro panels with labeled station exits and destinations on the left and estimated street grade with percentage bands on the right](../docs/assets/images/arcgis-map.png)

[Open the full-size ArcGIS Pro layout](../docs/assets/images/arcgis-map.png)

| Desktop layer | What it shows |
|---|---|
| Crossing evidence | 40 OSM crossing ways colored by evidence state. |
| Estimated street grade | 780 non-crossing network links, including links with unknown grades. The units are percent. |
| Curb-ramp inventory matches | 43 distinct SDOT records selected for one or more crossing ends, including any records categorized as no ramp. |
| Station routes | Two modeled routes and a dashed illustrative library alignment. |

The notebook creates the four analysis layers. The layout shows routes and grades in two panels at the same scale. The left panel labels the start and destination of each route. The right panel shows percent grade in three bands and uses dashed gray lines for unknown estimates. Basemap sources appear on the map. Crossing and route data use [OpenStreetMap](https://www.openstreetmap.org/copyright) and [SDOT](https://www.seattle.gov/transportation/projects-and-programs/programs/pedestrian-program/sidewalk-accessibility-guide).

[Download the ArcGIS Pro notebook](../arcgis/capitol_hill_access.ipynb)

## What fieldwork would resolve

Check the Nagle Place crossing first. Record which curb each asset serves, the direction it faces, its current condition, and the observation date. Sidewalk grades in the model are SDOT street-block averages used as a proxy. On-site measurements are still needed for running slope, cross slope, clear width, and surface conditions. Elevator availability requires a separate check.
