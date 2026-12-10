-- Capitol Hill wheelchair-access prototype
-- Schema for the analytical layer. Loaded by scripts/build_db.py.
--
-- Layers
--   osm_nodes / osm_ways / osm_way_nodes : OpenStreetMap extract
--   sdot_ramps / sdot_crosswalks         : SDOT asset inventory
--   network_edges                        : built pedestrian graph (one row per link)
--   route_edges                          : the current route, populated per query
--   settings                             : analysis parameters (match radius)
--
-- Coordinates: local metres from the projection origin in meta, so distances
-- are plain Euclidean and no spatial extension is required.

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

DROP VIEW IF EXISTS v_route_summary;
DROP VIEW IF EXISTS v_crossing_evidence;
DROP VIEW IF EXISTS v_ramp_match;
DROP VIEW IF EXISTS v_ramp_candidates;
DROP VIEW IF EXISTS v_crossing_end_nodes;
DROP VIEW IF EXISTS v_crossing_ends;
DROP VIEW IF EXISTS v_ledger;
DROP TABLE IF EXISTS route_edges;
DROP TABLE IF EXISTS network_edges;
DROP TABLE IF EXISTS sdot_crosswalks;
DROP TABLE IF EXISTS sdot_ramps;
DROP TABLE IF EXISTS osm_way_nodes;
DROP TABLE IF EXISTS osm_ways;
DROP TABLE IF EXISTS osm_nodes;
DROP TABLE IF EXISTS settings;
DROP TABLE IF EXISTS meta;

CREATE TABLE meta (
  key   TEXT PRIMARY KEY,
  value TEXT
);

-- Analysis parameters live in the database so every view reads the same value.
CREATE TABLE settings (
  key   TEXT PRIMARY KEY,
  value REAL NOT NULL,
  CHECK (key <> 'match_radius_m' OR (value > 0 AND value <= 20))
);
INSERT INTO settings VALUES ('match_radius_m', 8.0);

-- ---------------------------------------------------------------- OSM ------
CREATE TABLE osm_nodes (
  id   TEXT PRIMARY KEY,
  lat  REAL NOT NULL,
  lon  REAL NOT NULL,
  x    REAL NOT NULL,          -- metres east of the projection origin
  y    REAL NOT NULL,          -- metres north
  kerb TEXT                    -- kerb=lowered|flush|raised|no, when tagged
);
CREATE INDEX idx_osm_nodes_kerb ON osm_nodes(kerb);

CREATE TABLE osm_ways (
  id         TEXT PRIMARY KEY,
  highway    TEXT,
  footway    TEXT,
  area       TEXT,
  wheelchair TEXT,
  foot       TEXT,
  access     TEXT
);
CREATE INDEX idx_osm_ways_footway ON osm_ways(footway);

CREATE TABLE osm_way_nodes (
  way_id  TEXT    NOT NULL REFERENCES osm_ways(id),
  seq     INTEGER NOT NULL,
  node_id TEXT    NOT NULL REFERENCES osm_nodes(id),
  PRIMARY KEY (way_id, seq)
);
CREATE INDEX idx_way_nodes_node ON osm_way_nodes(node_id);

-- --------------------------------------------------------------- SDOT ------
CREATE TABLE sdot_ramps (
  objectid     INTEGER PRIMARY KEY,
  unitid       TEXT,
  compkey      INTEGER,
  segkey       INTEGER,
  x            REAL NOT NULL,   -- metres east of the projection origin
  y            REAL NOT NULL,
  condition    TEXT,            -- GOOD / FAIR / POOR
  category     TEXT,            -- SINGLE / SHARED / NORAMP
  ada_compliant TEXT,           -- BUILTCMPL / NODOC / PROJMEF / SURVEY
  orientation  TEXT,
  ramp_width   REAL,
  detwarn      TEXT,            -- Y / N
  status       TEXT,            -- INSVC / PLNRECON
  assessed_on  TEXT
);
CREATE INDEX idx_ramps_xy ON sdot_ramps(x, y);

CREATE TABLE sdot_crosswalks (
  objectid INTEGER PRIMARY KEY,
  unitid   TEXT,
  onstreet TEXT,
  control  TEXT,                -- SIGNAL / STOPSIGN / FLSH-BCN
  condition TEXT,
  marking  TEXT,
  x        REAL,
  y        REAL
);

-- ------------------------------------------------------------ network ------
CREATE TABLE network_edges (
  id       TEXT PRIMARY KEY,
  way      TEXT,
  a        TEXT NOT NULL,
  b        TEXT NOT NULL,
  metres   REAL NOT NULL CHECK (metres > 0),
  crossing INTEGER NOT NULL CHECK (crossing IN (0, 1)),
  ramp     TEXT,                -- documented / raised / unknown (OSM tags)
  grade    REAL,                -- SDOT block-average street slope, percent
  street   TEXT
);
CREATE INDEX idx_edges_crossing ON network_edges(crossing);

CREATE TABLE route_edges (
  edge_id TEXT PRIMARY KEY REFERENCES network_edges(id)
);

-- --------------------------------------------------------------- views -----
-- First and last node of every OSM way tagged footway=crossing.
CREATE VIEW v_crossing_ends AS
WITH ranked AS (
  SELECT wn.way_id,
         wn.node_id,
         ROW_NUMBER() OVER (PARTITION BY wn.way_id ORDER BY wn.seq)       AS rn,
         ROW_NUMBER() OVER (PARTITION BY wn.way_id ORDER BY wn.seq DESC)  AS rrn
  FROM osm_way_nodes wn
  JOIN osm_ways w ON w.id = wn.way_id
  WHERE w.footway = 'crossing'
)
SELECT a.way_id,
       a.node_id AS end_a,
       b.node_id AS end_b
FROM ranked a
JOIN ranked b ON b.way_id = a.way_id AND b.rrn = 1
WHERE a.rn = 1;

-- One row per crossing end, so the ramp match runs over ends rather than ways.
CREATE VIEW v_crossing_end_nodes AS
SELECT way_id, 'A' AS end_role, end_a AS node_id FROM v_crossing_ends
UNION ALL
SELECT way_id, 'B' AS end_role, end_b FROM v_crossing_ends;

-- Candidate ramps within 20 m of a crossing end, with squared distance so the
-- comparison needs no sqrt(). The radius filter lives in v_ramp_match.
CREATE VIEW v_ramp_candidates AS
SELECT c.way_id,
       c.end_role,
       c.node_id,
       r.objectid,
       r.unitid,
       r.condition,
       r.category,
       r.ada_compliant,
       r.ramp_width,
       r.detwarn,
       (r.x - n.x) * (r.x - n.x) + (r.y - n.y) * (r.y - n.y) AS dist2
FROM v_crossing_end_nodes c
JOIN osm_nodes n ON n.id = c.node_id
JOIN sdot_ramps r
  ON (r.x - n.x) * (r.x - n.x) + (r.y - n.y) * (r.y - n.y) <= 400
WHERE r.status = 'INSVC';

-- Nearest candidate per end, inside the configured match radius.
CREATE VIEW v_ramp_match AS
SELECT way_id, end_role, node_id, objectid, unitid, condition,
       category, ada_compliant, ramp_width, detwarn, dist2
FROM (
  SELECT v.*,
         ROW_NUMBER() OVER (PARTITION BY way_id, end_role ORDER BY dist2, objectid) AS rn
  FROM v_ramp_candidates v
  WHERE dist2 <= (SELECT value * value FROM settings WHERE key = 'match_radius_m')
)
WHERE rn = 1;

-- One row per crossing, combining the SDOT inventory with the OSM kerb tags.
-- Kerb tags are read from the end nodes themselves, not through the ramp match:
-- a crossing with no SDOT ramp still has an OSM tag, and that must survive.
CREATE VIEW v_crossing_evidence AS
WITH per_crossing AS (
  SELECT ce.way_id,
         COUNT(m.objectid)                                                   AS matched_ends,
         COUNT(DISTINCT m.objectid)                                          AS distinct_assets,
         SUM(CASE WHEN m.category = 'NORAMP' THEN 1 ELSE 0 END)              AS noramp_ends,
         SUM(CASE WHEN m.category IN ('SINGLE', 'SHARED')
                  THEN 1 ELSE 0 END)                                         AS ramped_ends,
         SUM(CASE WHEN (m.category IN ('SINGLE', 'SHARED') AND n.kerb = 'raised')
                    OR (m.category = 'NORAMP' AND n.kerb IN ('lowered', 'flush', 'no'))
                  THEN 1 ELSE 0 END)                                         AS contradictory_ends,
         MIN(CASE m.condition WHEN 'POOR' THEN 1 WHEN 'FAIR' THEN 2
                              WHEN 'GOOD' THEN 3 END)                        AS condition_rank,
         MIN(m.dist2)                                                        AS best_dist2,
         SUM(CASE WHEN n.kerb IN ('lowered','flush','no') THEN 1 ELSE 0 END)  AS kerb_lowered,
         SUM(CASE WHEN n.kerb = 'raised' THEN 1 ELSE 0 END)                   AS kerb_raised
  FROM v_crossing_end_nodes ce
  JOIN osm_nodes n ON n.id = ce.node_id
  LEFT JOIN v_ramp_match m ON m.way_id = ce.way_id AND m.end_role = ce.end_role
  GROUP BY ce.way_id
)
SELECT way_id,
       matched_ends,
       distinct_assets,
       contradictory_ends,
       noramp_ends,
       ramped_ends,
       kerb_lowered,
       kerb_raised,
       CASE condition_rank WHEN 1 THEN 'POOR' WHEN 2 THEN 'FAIR'
                           WHEN 3 THEN 'GOOD' END AS worst_condition,
       CASE
         WHEN contradictory_ends > 0 THEN 'source_conflict'
         WHEN matched_ends = 2 AND distinct_assets = 1 THEN 'shared_candidate'
         WHEN noramp_ends > 0                THEN 'assessed_absent'
         WHEN ramped_ends = 2                THEN 'assessed_present'
         WHEN kerb_raised > 0                THEN 'osm_raised'
         WHEN kerb_lowered = 2               THEN 'osm_listed'
         WHEN matched_ends > 0 OR kerb_lowered > 0 THEN 'partial_evidence'
         ELSE                                     'no_record'
       END AS state
FROM per_crossing;

CREATE VIEW v_ledger AS
SELECT state, COUNT(*) AS crossings
FROM v_crossing_evidence
GROUP BY state
ORDER BY CASE state
  WHEN 'assessed_present' THEN 1
  WHEN 'assessed_absent'  THEN 2
  WHEN 'osm_listed'       THEN 3
  WHEN 'osm_raised'       THEN 4
  WHEN 'shared_candidate' THEN 5
  WHEN 'source_conflict'  THEN 6
  WHEN 'partial_evidence' THEN 7
  ELSE 8 END, state;

-- Route aggregates: populate route_edges, then select from here.
CREATE VIEW v_route_summary AS
SELECT COUNT(*)                                                        AS edges,
       SUM(CASE WHEN e.crossing = 0 THEN 1 ELSE 0 END)                 AS links,
       SUM(CASE WHEN e.crossing = 1 THEN 1 ELSE 0 END)                 AS crossing_edges,
       ROUND(SUM(e.metres), 1)                                         AS total_metres,
       SUM(CASE WHEN e.crossing = 0 AND e.grade IS NOT NULL THEN 1 ELSE 0 END) AS estimated_links,
       SUM(CASE WHEN e.crossing = 0 AND e.grade IS NULL THEN 1 ELSE 0 END)     AS unmeasured_links,
       MAX(CASE WHEN e.crossing = 0 THEN ABS(e.grade) END)             AS steepest_grade
FROM route_edges r
JOIN network_edges e ON e.id = r.edge_id;
