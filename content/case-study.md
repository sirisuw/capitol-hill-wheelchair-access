# What crossing records can tell us

Siri Suwannatee · Capitol Hill Station, Seattle · December 2026

The **169 m trip to Cal Anderson Park** is the shorter of the two routes in the primary comparison. Its unmarked crossing on Nagle Place is also a good example of a data gap. The two modeled ends both match the same SDOT inventory record, and the study has no field observation for the crossing. When the web map requires field-checked crossings, the model excludes that connection.

## Question and scope

**Where do crossing records and estimated street grades leave gaps on two modeled trips from Capitol Hill Station?** The primary comparison covers the West exit to Seattle Central College and the South exit to Cal Anderson Park. It compares crossing evidence and grade coverage, then identifies a location for a field check. The illustrative library route provides context.

## Routes and grade coverage

| Modeled trip | Crossings | Grade evidence |
|---|---|---|
| West exit to Seattle Central College (246 m) | Zero modeled crossings | 8 of 14 links have estimates. Highest available estimate is 2.0%. |
| South exit to Cal Anderson Park (169 m) | One crossing with a shared SDOT candidate | 5 of 24 links have estimates. Highest available estimate is 3.0%. |

Grade coverage counts non-crossing links. The college endpoint is an entrance approach. The approximately 474 m library alignment is illustrative and sits outside the comparison.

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

## Nagle Place aerial review

The modeled crossing is [OSM way 859084706](https://www.openstreetmap.org/way/859084706). The two modeled ends both match SDOT record CBR-14858. The USGS view shows the station approach and park-side paths. At the crossing itself, the aerial image is too coarse to distinguish the two curb transitions or establish which one the record serves. The image acquisition date is unavailable from the returned view. Ramp presence, running slope, cross slope, and clear width remain unknown. [View the USGS aerial image](https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer/exportImage?bbox=-122.32027,47.61858,-122.31992,47.61877&bboxSR=4326&imageSR=3857&size=850,700&format=jpg&f=image)

The imagery review is stored separately from the field-check CSV. It leaves the in-person count at zero and the crossing unavailable under the field-checked routing rule.

## Where the gaps are

The two route profiles use cumulative distance from each station exit and show crossing position, grade bands, and unknown grade. By non-crossing distance, the college trip has estimates for 197.52 of 246.42 m (80.2%). The park trip has estimates for 16.25 of 161.80 m (10.0%).

The crossing cluster view screens the 21 crossing ways without two distinct SDOT ramp candidates free of a recorded conflict. At 40 m with a minimum of three crossings, seven flagged crossings form two groups and 14 remain ungrouped. These groups show how screening flags are distributed around the station. [SQL and cluster sensitivity](sql.md)

## What fieldwork would resolve

Check the Nagle Place crossing first. Record which curb each asset serves, the direction it faces, its current condition, and the observation date. Sidewalk grades in the model are SDOT street-block averages used as a proxy. On-site measurements are still needed for running slope, cross slope, clear width, and surface conditions. Elevator availability requires a separate check.
