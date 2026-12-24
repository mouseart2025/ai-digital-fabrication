#!/usr/bin/env python3
"""Unit tests for tools/fab_gates/e3_acceptance.py (PRD v0.4 · Gate D)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.fab_gates.e3_acceptance import (  # noqa: E402
    E3AcceptanceInput,
    compute_fpasr,
    evaluate_e3_acceptance,
    write_e3_record_and_sheet,
)


def _valid_input(project_id: str = "desk-break-semaphore") -> E3AcceptanceInput:
    return E3AcceptanceInput(
        project_id=project_id,
        ssot_revision=3,
        geometry_sha256="abcdef1234567890",
        printer="Bambu Lab A1",
        material="PLA Matte",
        printer_profile_bound=True,
        overhang_droop_mm=0.18,
        bridge_sag_pct=1.1,
        fastener_zero_reaming=True,
        connector_cycles_tested=20,
        connector_binding_or_cracking=False,
        functional_islands_passed=True,
        serviceability_passed=True,
        measurements=[{"feature": "usbc_slot_w", "nominal_mm": 14.2, "measured_mm": 14.12}],
        first_print_success=True,
    )


class TestE3Acceptance(unittest.TestCase):
    def test_all_7_checks_pass_grants_tier4_and_writes_files(self) -> None:
        rec = evaluate_e3_acceptance(_valid_input(), expected_geometry_sha256="abcdef1234567890")
        self.assertTrue(rec["verified"])
        self.assertFalse(rec["stale"])
        self.assertEqual(rec["evidence_tier"], 4)
        self.assertEqual(rec["passed_count"], 7)

        with tempfile.TemporaryDirectory() as tmp:
            jp = Path(tmp) / "design" / "e3-caliper-record.json"
            mp = Path(tmp) / "E3-ACCEPTANCE-SHEET.md"
            write_e3_record_and_sheet(rec, json_path=jp, sheet_path=mp)
            self.assertTrue(jp.exists())
            self.assertTrue(mp.exists())
            self.assertEqual(json.loads(jp.read_text(encoding="utf-8"))["evidence_tier"], 4)
            self.assertIn("Tier 4 · 实物实证", mp.read_text(encoding="utf-8"))

    def test_stale_geometry_hash_or_under_20_cycles_blocks_tier4(self) -> None:
        rec_stale = evaluate_e3_acceptance(_valid_input(), expected_geometry_sha256="999999999999")
        self.assertFalse(rec_stale["verified"])
        self.assertTrue(rec_stale["stale"])
        self.assertNotEqual(rec_stale["evidence_tier"], 4)

        bad_conn = _valid_input()
        bad_conn.connector_cycles_tested = 12
        rec_conn = evaluate_e3_acceptance(bad_conn, expected_geometry_sha256="abcdef1234567890")
        self.assertFalse(rec_conn["verified"])
        self.assertEqual(rec_conn["passed_count"], 6)

    def test_fpasr_north_star_calculation(self) -> None:
        r_ok = evaluate_e3_acceptance(_valid_input("p1"), expected_geometry_sha256="abcdef1234567890")
        bad = _valid_input("p2")
        bad.fastener_zero_reaming = False
        r_fail = evaluate_e3_acceptance(bad, expected_geometry_sha256="abcdef1234567890")

        stats_100 = compute_fpasr([r_ok])
        self.assertEqual(stats_100["fpasr_pct"], 100.0)
        self.assertTrue(stats_100["meets_target"])

        stats_50 = compute_fpasr([r_ok, r_fail])
        self.assertEqual(stats_50["fpasr_pct"], 50.0)
        self.assertFalse(stats_50["meets_target"])


if __name__ == "__main__":
    unittest.main()
