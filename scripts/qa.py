"""Quality checks and sensitivity analysis for the Capitol Hill prototype.

Run:  python scripts/qa.py            checks + sensitivity table
      python scripts/qa.py --quiet    exit code only (for CI)

Fails (exit 1) if an invariant breaks: the ledger does not sum to the crossing
count, a crossing has no state, or a matched ramp sits outside the radius.
"""
from __future__ import annotations

import argparse
import pathlib
import sqlite3
import sys

DB = pathlib.Path(__file__).resolve().parent.parent / "build" / "capitol_hill.sqlite"
RADII = (4, 6, 8, 10, 12)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        if not ok:
            failures.append(name)
        if not args.quiet:
            print(f"  [{'ok' if ok else 'FAIL'}] {name}{(' — ' + detail) if detail else ''}")

    if not args.quiet:
        print("inventory")
    counts = {
        name: con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for name, table in {
            "osm nodes": "osm_nodes",
            "osm ways": "osm_ways",
            "way nodes": "osm_way_nodes",
            "sdot ramps": "sdot_ramps",
            "sdot crosswalks": "sdot_crosswalks",
            "network edges": "network_edges",
        }.items()
    }
    if not args.quiet:
        for name, value in counts.items():
            print(f"  {name:16} {value:>7,}")

    crossings = con.execute("SELECT COUNT(*) FROM v_crossing_ends").fetchone()[0]
    ledger = [dict(r) for r in con.execute("SELECT state, crossings FROM v_ledger")]
    total = sum(row["crossings"] for row in ledger)
    radius = con.execute("SELECT value FROM settings WHERE key='match_radius_m'").fetchone()[0]

    if not args.quiet:
        print(f"\nledger at {radius:g} m")
        for row in ledger:
            print(f"  {row['state']:16} {row['crossings']:>7}")
        print(f"  {'total':16} {total:>7}")

    check("ledger sums to the crossing count", total == crossings, f"{total} vs {crossings}")
    check("every crossing has a state", con.execute(
        "SELECT COUNT(*) FROM v_crossing_evidence WHERE state IS NULL").fetchone()[0] == 0)
    check("every crossing has two ends", con.execute(
        "SELECT COUNT(*) FROM (SELECT way_id FROM v_crossing_end_nodes GROUP BY way_id HAVING COUNT(*) <> 2)").fetchone()[0] == 0)
    check("no matched ramp outside the radius", con.execute(
        "SELECT COUNT(*) FROM v_ramp_match WHERE dist2 > (SELECT value*value FROM settings WHERE key='match_radius_m')").fetchone()[0] == 0)
    check("paired candidates are distinct and have no raised-kerb conflict", con.execute(
        "SELECT COUNT(*) FROM v_crossing_evidence WHERE state='assessed_present' "
        "AND (distinct_assets <> 2 OR kerb_raised > 0)").fetchone()[0] == 0)

    matched = [r[0] for r in con.execute("SELECT SQRT(dist2) FROM v_ramp_match ORDER BY dist2")]
    if matched:
        if not args.quiet:
            print(f"\nmatch distance  n={len(matched)}  "
                  f"min {matched[0]:.1f} m  median {matched[len(matched)//2]:.1f} m  max {matched[-1]:.1f} m")
        check("no match beyond 20 m", matched[-1] <= 20, f"{matched[-1]:.1f} m")

    if not args.quiet:
        print("\nsensitivity: distinct ramp candidates at both ends")
        print(f"  {'radius':>7}  {'assessed':>9}  {'tagged only':>12}  {'no record':>10}")
    for value in RADII:
        con.execute("UPDATE settings SET value=? WHERE key='match_radius_m'", (value,))
        rows = {r["state"]: r["crossings"] for r in con.execute("SELECT state, crossings FROM v_ledger")}
        assessed = rows.get("assessed_present", 0)
        tagged = rows.get("osm_listed", 0) + rows.get("osm_raised", 0)
        empty = rows.get("no_record", 0)
        if not args.quiet:
            print(f"  {value:>5} m  {assessed:>9}  {tagged:>12}  {empty:>10}")
    con.rollback()
    con.close()

    if failures:
        print(f"\n{len(failures)} check(s) failed: " + ", ".join(failures))
        return 1
    if not args.quiet:
        print("\nall checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
