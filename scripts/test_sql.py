"""Exercise crossing evidence and database constraints with in-memory fixtures."""

import sqlite3
import unittest
from pathlib import Path


SCHEMA = Path(__file__).resolve().parents[1] / "sql" / "schema.sql"


class CrossingEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA.read_text(encoding="utf-8"))

    def crossing(self, kerb_a=None, kerb_b=None, length=30):
        self.db.execute("INSERT INTO osm_ways(id, footway) VALUES ('w', 'crossing')")
        self.db.executemany(
            "INSERT INTO osm_nodes(id, lat, lon, x, y, kerb) VALUES (?, 0, 0, ?, 0, ?)",
            [("a", 0, kerb_a), ("b", length, kerb_b)],
        )
        self.db.executemany(
            "INSERT INTO osm_way_nodes(way_id, seq, node_id) VALUES ('w', ?, ?)",
            [(0, "a"), (1, "b")],
        )

    def asset(self, x, category="SINGLE", status="INSVC"):
        self.db.execute(
            "INSERT INTO sdot_ramps(x, y, category, status) VALUES (?, 0, ?, ?)",
            (x, category, status),
        )

    def evidence(self):
        return self.db.execute("SELECT * FROM v_crossing_evidence WHERE way_id='w'").fetchone()

    def test_radius_must_be_within_candidate_search_domain(self):
        for radius in (-8, 0, 21):
            with self.subTest(radius=radius), self.assertRaises(sqlite3.IntegrityError):
                self.db.execute("UPDATE settings SET value=? WHERE key='match_radius_m'", (radius,))

    def test_distinct_in_service_candidates_at_the_radius(self):
        self.crossing()
        self.asset(-8)
        self.asset(38, "SHARED")
        self.assertEqual(self.evidence()["state"], "assessed_present")
        self.db.execute("UPDATE settings SET value=7.9 WHERE key='match_radius_m'")
        self.assertEqual(self.evidence()["state"], "no_record")

    def test_unknown_categories_do_not_confirm_ramps(self):
        self.crossing()
        self.asset(0, None)
        self.asset(30, "UNCLASSIFIED")
        row = self.evidence()
        self.assertEqual(row["ramped_ends"], 0)
        self.assertIn(row["state"], ("partial_evidence", "no_record"))

    def test_unknown_and_inactive_status_do_not_match(self):
        self.crossing()
        self.asset(0, status=None)
        self.asset(30, status="PLNRECON")
        row = self.evidence()
        self.assertEqual(row["matched_ends"], 0)
        self.assertEqual(row["state"], "no_record")

    def test_single_matching_end_can_conflict(self):
        self.crossing(kerb_a="raised")
        self.asset(0)
        row = self.evidence()
        self.assertEqual(row["matched_ends"], 1)
        self.assertEqual(row["state"], "source_conflict")

    def test_noramp_conflicts_only_with_kerb_on_same_end(self):
        self.crossing(kerb_b="lowered")
        self.asset(0, "NORAMP")
        self.assertEqual(self.evidence()["state"], "assessed_absent")
        self.db.execute("UPDATE osm_nodes SET kerb='lowered' WHERE id='a'")
        self.assertEqual(self.evidence()["state"], "source_conflict")

    def test_candidate_reused_at_both_ends_is_ambiguous(self):
        self.crossing("lowered", "lowered", length=12)
        self.asset(6, "SHARED")
        row = self.evidence()
        self.assertEqual((row["matched_ends"], row["distinct_assets"]), (2, 1))
        self.assertEqual(row["state"], "shared_candidate")

    def test_imagery_never_counts_as_field_evidence(self):
        self.crossing()
        self.db.execute("""
            INSERT INTO crossing_imagery_reviews VALUES
            ('img', 'w', '2026-12-10', NULL, 'NAIP', 'https://example.org',
             'Street visible', 'Curb unclear')
        """)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM v_crossing_imagery_status").fetchone()[0], 1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM v_crossing_field_status").fetchone()[0], 0)

    def test_latest_visit_preserves_distinct_end_outcomes(self):
        self.crossing()
        insert = """
            INSERT INTO field_crossing_ends
            (visit_id, way_id, end_role, observed_at, curb_type, serves_crossing)
            VALUES (?, 'w', ?, ?, ?, ?)
        """
        self.db.executemany(insert, [
            ('first', 'A', '2026-12-01', 'ramp', 'yes'),
            ('first', 'B', '2026-12-01', 'flush', 'yes'),
        ])
        self.assertEqual(self.db.execute("SELECT observed_ends, outcome FROM v_crossing_field_status").fetchone()[:],
                         (2, "both_transitions_observed"))
        self.db.execute(insert, ('second', 'B', '2026-12-02', 'raised', 'no'))
        self.assertEqual(self.db.execute("SELECT observed_ends, outcome FROM v_crossing_field_status").fetchone()[:],
                         (1, "barrier_reported"))

    def test_route_cannot_reference_nonexistent_edge(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO route_edges(edge_id) VALUES ('absent')")


if __name__ == "__main__":
    unittest.main()
