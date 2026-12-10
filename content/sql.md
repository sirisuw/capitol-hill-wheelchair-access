# Crossing evidence in SQLite

The unit of analysis is an OSM crossing way. Each way has a first and last node. A separate matching view uses one row per crossing end.

## From way nodes to ranked candidates

- `v_crossing_ends` uses two `ROW_NUMBER()` windows to select the first and last nodes in way order.
- `v_ramp_candidates` joins SDOT assets to endpoints using squared distance in metres. `v_ramp_match` keeps the nearest asset within the configured radius, with an object ID tie-breaker.
- `v_crossing_evidence` aggregates both ends. It flags source conflicts before counting distinct candidates and identifies endpoints that share an asset.
- `v_ledger` counts crossing ways by evidence state. `scripts/export_results.py` publishes those results to the map.

## Find the shared asset assignments

This query identifies the 11 crossings where independent nearest-neighbor searches selected one asset twice at 8 m. Use the way IDs to inspect the source geometry.

```sql
SELECT way_id, MIN(objectid) AS shared_asset
FROM v_ramp_match
GROUP BY way_id
HAVING COUNT(*) = 2
   AND COUNT(DISTINCT objectid) = 1
ORDER BY way_id;
```

## Checks at the default 8 m radius

| Result | Crossing ways |
|---|---:|
| Two distinct SDOT ramp candidates with no raised-kerb conflict | 19 |
| Same SDOT candidate at both ends | 11 |
| Source conflict | 2 |
| OSM lowered or flush kerbs at both ends | 5 |
| OSM raised kerb | 3 |
| Total | 40 |

The park crossing is among the shared candidates. A proximity match is a lead for checking the crossing, and it does not establish which curb the asset serves.

## Sensitivity to the search radius

| Match radius | Distinct ramp pairs without raised-kerb conflict |
|---|---:|
| 4 m | 10 |
| 6 m | 18 |
| 8 m | 19 |
| 10 m | 20 |
| 12 m | 21 |

The 8 m value is an analysis parameter. Candidates still need review by crossing direction and curb location. The QA script checks the ledger total, both endpoints per way, the match radius, and the distinct-asset and raised-kerb rules. This batch uses the December 2026 source snapshot.
