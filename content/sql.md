# SQLite methods and QA

The crossing evidence table uses **one row per OSM crossing way**. Matching runs at **one row per crossing end**. Keeping those two grains explicit prevents two nearby records from being counted as two crossings.

## From way nodes to ranked candidates

- `v_crossing_ends` uses two `ROW_NUMBER()` windows to select the first and last nodes in way order.
- `v_ramp_candidates` compares squared planar distances in metres. `v_ramp_match` keeps the nearest record inside the configured radius and uses the SDOT object ID to break ties.
- `v_crossing_evidence` assigns source conflicts before shared candidates. `v_ledger` rolls the resulting states up to crossing counts.

## Find crossings that share one inventory record

```sql
SELECT way_id, MIN(objectid) AS shared_asset
FROM v_ramp_match
GROUP BY way_id
HAVING COUNT(*) = 2
   AND COUNT(DISTINCT objectid) = 1
ORDER BY way_id;
```

This query returns 11 ways at the default 8 m radius. Nagle Place on the route to Cal Anderson Park is one of them.

## Checks at the default 8 m radius

| Evidence state | Crossing ways |
|---|---:|
| Two distinct SDOT ramp candidates without a recorded raised-kerb conflict | 19 |
| Shared candidate | 11 |
| Source conflict | 2 |
| OSM lowered or flush kerbs at both ends | 5 |
| OSM raised kerb | 3 |
| **Total** | **40** |

## Sensitivity to match radius

| Radius | Distinct ramp pairs without a recorded raised-kerb conflict |
|---|---:|
| 4 m | 10 |
| 6 m | 18 |
| 8 m | 19 |
| 10 m | 20 |
| 12 m | 21 |

The QA script checks that every way has two ends, the ledger reconciles to 40 ways, and all selected matches fall within the active radius. The sensitivity run restores the default radius afterward. The analysis uses the December 6, 2026 source snapshot.

## Export crossing lines for ArcGIS Pro

Joining back to the ordered vertices gives Python the coordinates needed to draw the full crossing geometry. Group by `way_id` in Python so the output has 40 features even though the SQL query returns multiple rows for each way.

```sql
SELECT e.way_id, e.state, e.matched_ends, e.distinct_assets,
       n.x, n.y
FROM v_crossing_evidence AS e
JOIN osm_way_nodes AS wn ON wn.way_id = e.way_id
JOIN osm_nodes AS n ON n.id = wn.node_id
ORDER BY e.way_id, wn.seq;
```

The stored coordinates are offsets in metres. The notebook adds the origin from the network export before assigning NAD83 / UTM zone 10N (EPSG:26910). It groups 65 end matches into 43 distinct SDOT records for the point layer, and retains unknown grades for the non-crossing links.

## Field observations and aerial imagery

The build imports the field and imagery CSVs into separate SQLite tables. `v_crossing_field_status` uses the latest visit and counts its observed ends. `v_crossing_imagery_status` provides the most recent desk review. Imagery contributes no field observations. Query 12 in `sql/analysis.sql` compares the source records for Nagle Place.

## Distance-normalized route profiles

The web map accumulates ordered edge lengths from 0% at the station exit to 100% at the destination. The grade-coverage denominator is non-crossing distance, with unknown segments retained. The crossing filter can remove a profile when no modeled route meets the selected crossing rule.

## Crossing-cluster sensitivity

SQLite supplies the midpoint of the two end nodes for each flagged way, using local UTM metres. Python groups the points with DBSCAN. The inventory screen includes shared candidates, conflicts, OSM-only evidence, and any other crossing state lacking two distinct SDOT ramp candidates free of a recorded conflict. The minimum of three includes the point itself. [Esri DBSCAN explanation](https://pro.arcgis.com/en/pro-app/latest/tool-reference/spatial-statistics/how-density-based-clustering-works.html)

| Search distance | Groups | Flagged crossings in groups |
|---|---:|---:|
| 25 m | 1 | 3 |
| 40 m | 2 | 7 |
| 60 m | 2 | 8 |

The web map uses the 40 m screen. Fourteen flagged crossings remain ungrouped. Group boundaries and membership depend on the radius.

[Desktop workflow](case-study.md#arcgis-pro) · [Download the ArcGIS Pro notebook](../arcgis/capitol_hill_access.ipynb)
