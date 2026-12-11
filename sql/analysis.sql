-- Analytical queries for the Capitol Hill wheelchair-access prototype.
--
-- Run any block with:  sqlite3 build/capitol_hill.sqlite < sql/analysis.sql
-- scripts/export_results.py uses the same views to build results.js for the web map.
--
-- What each query demonstrates:
--   Q1  UNION ALL inventory, one row per layer
--   Q2  window functions (ROW_NUMBER forward and reverse) to take way ends
--   Q3  set-based nearest-neighbour join, squared distance, 8 m tolerance
--   Q4  CTE + CASE classification into evidence states with shared candidates and source conflicts
--   Q5  GROUP BY roll-up with an ordered CASE
--   Q6  disagreement query: agency inventory vs crowd tags
--   Q7  conditional aggregation over matched ramps
--   Q8  aggregate over the current route (route_edges populated per request)
--   Q9  crossing vertices in OSM way order for ArcGIS Pro
--   Q10 distinct matched SDOT inventory records
--   Q11 availability of estimated grade on non-crossing links

-- Q1. Source inventory ------------------------------------------------------
SELECT 'osm_nodes'       AS layer, COUNT(*) AS rows FROM osm_nodes
UNION ALL SELECT 'osm_ways',        COUNT(*) FROM osm_ways
UNION ALL SELECT 'osm_way_nodes',   COUNT(*) FROM osm_way_nodes
UNION ALL SELECT 'sdot_ramps',      COUNT(*) FROM sdot_ramps
UNION ALL SELECT 'sdot_crosswalks', COUNT(*) FROM sdot_crosswalks
UNION ALL SELECT 'network_edges',   COUNT(*) FROM network_edges;

-- Q2. Crossing ends ---------------------------------------------------------
SELECT way_id, end_a, end_b FROM v_crossing_ends ORDER BY way_id;

-- Q3. Nearest SDOT ramp to each crossing end --------------------------------
SELECT way_id,
       end_role,
       node_id,
       unitid,
       category,
       condition,
       detwarn,
       ROUND(SQRT(dist2), 2) AS metres
FROM v_ramp_match
ORDER BY way_id, end_role;

-- Q4. Evidence state per crossing -------------------------------------------
SELECT way_id,
       matched_ends,
       ramped_ends,
       noramp_ends,
       kerb_lowered,
       kerb_raised,
       worst_condition,
       state
FROM v_crossing_evidence
ORDER BY CASE state
  WHEN 'assessed_absent'  THEN 1
  WHEN 'assessed_present' THEN 2
  WHEN 'osm_listed'       THEN 3
  WHEN 'osm_raised'       THEN 4
  ELSE 5 END, way_id;

-- Q5. Ledger ----------------------------------------------------------------
SELECT state, crossings FROM v_ledger;

-- Q6. Where the agency inventory and OSM tags disagree -----------------------
SELECT way_id,
       ramped_ends,
       noramp_ends,
       kerb_lowered,
       kerb_raised,
       contradictory_ends
FROM v_crossing_evidence
WHERE contradictory_ends > 0;

-- Q7. Condition of the matched ramps, and how many carry an ADA code ---------
SELECT COALESCE(condition, 'no rating')                     AS condition,
       COUNT(*)                                             AS ends,
       SUM(CASE WHEN ada_compliant IS NOT NULL THEN 1 ELSE 0 END) AS with_ada_code,
       SUM(CASE WHEN detwarn = 'Y' THEN 1 ELSE 0 END)        AS with_detectable_warning
FROM v_ramp_match
GROUP BY COALESCE(condition, 'no rating')
ORDER BY ends DESC;

-- Q8. Route aggregates (populate route_edges first) -------------------------
-- scripts/export_results.py does: DELETE FROM route_edges; INSERT ...; SELECT below.
SELECT edges, links, crossing_edges, total_metres,
       estimated_links, unmeasured_links, steepest_grade
FROM v_route_summary;

-- Q9. Vertices for the ArcGIS Pro crossing evidence layer -------------------
-- Multiple vertices per way. Group by way_id before constructing polylines.
SELECT e.way_id, e.state, e.matched_ends, e.distinct_assets,
       n.x, n.y
FROM v_crossing_evidence AS e
JOIN osm_way_nodes AS wn ON wn.way_id = e.way_id
JOIN osm_nodes AS n ON n.id = wn.node_id
ORDER BY e.way_id, wn.seq;

-- Q10. Distinct SDOT inventory records selected by the endpoint match --------
-- Includes any matched NORAMP records. Count asset rows and end matches separately.
SELECT r.objectid, r.unitid, r.category, r.condition,
       r.x, r.y, COUNT(*) AS end_matches
FROM v_ramp_match AS m
JOIN sdot_ramps AS r ON r.objectid = m.objectid
GROUP BY r.objectid, r.unitid, r.category, r.condition, r.x, r.y
ORDER BY r.objectid;

-- Q11. Estimated street grade coverage on non-crossing links -----------------
SELECT CASE WHEN grade IS NULL THEN 'unknown' ELSE 'estimated' END AS coverage,
       COUNT(*) AS links
FROM network_edges
WHERE crossing = 0
GROUP BY coverage
ORDER BY coverage;

-- Q12. Compare desktop imagery and field evidence at Nagle Place ------------
SELECT e.way_id, e.state AS inventory_state, f.observed_ends, f.outcome,
       i.reviewed_on, i.imagery_date, i.source, i.finding, i.limitations
FROM v_crossing_evidence AS e
LEFT JOIN v_crossing_field_status AS f USING (way_id)
LEFT JOIN v_crossing_imagery_status AS i USING (way_id)
WHERE e.way_id = '859084706';
