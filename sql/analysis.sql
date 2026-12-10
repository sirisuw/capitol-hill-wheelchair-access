-- Analytical queries for the Capitol Hill wheelchair-access prototype.
--
-- Run any block with:  sqlite3 build/capitol_hill.sqlite < sql/analysis.sql
-- scripts/export_results.py runs Q4-Q8 to produce results.js for the web map.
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
