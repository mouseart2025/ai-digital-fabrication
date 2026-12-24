#!/usr/bin/env python3
"""Unit tests for tools/fab_cad/fdm_calibration.py (PRD v0.4 · Gate D)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.fab_cad.fdm_calibration import (  # noqa: E402
    CaliperMeasurements,
    compute_printer_profile,
    generate_iso52902_coupon,
)
from tools.fab_gates.dfm_gate import analyze_stl_dfm  # noqa: E402


class TestFDMCalibration(unittest.TestCase):
    def test_generate_iso52902_coupon_is_watertight_manifold_and_lightweight(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            stl_p = Path(tmp) / "iso52902_coupon.stl"
            spec_p = Path(tmp) / "coupon_spec.json"
            res = generate_iso52902_coupon(stl_p, voxel_mm=0.9, spec_out=spec_p)

            self.assertTrue(stl_p.exists())
            self.assertTrue(spec_p.exists())
            self.assertGreater(res["triangles"], 100)
            self.assertGreaterEqual(res["estimated_mass_g_pla"], 2.5)
            self.assertLessEqual(res["estimated_mass_g_pla"], 6.0)

            dfm = analyze_stl_dfm(stl_p, check_wall_thickness=False)
            self.assertEqual(dfm["open_edges"], 0)
            self.assertEqual(dfm["non_manifold_edges"], 0)
            self.assertEqual(dfm["connected_components"], 1)

    def test_compute_printer_profile_pass_and_warn(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_p = Path(tmp) / "printer_profile.json"
            prof_ok = compute_printer_profile(
                CaliperMeasurements(
                    printer="Bambu Lab A1",
                    material="PLA Matte",
                    measured_x_mm=41.92,
                    measured_y_mm=27.95,
                    measured_m3_bore_mm=3.02,
                    measured_usbc_w_mm=14.04,
                    measured_usbc_h_mm=8.26,
                    min_intact_wall_mm=0.8,
                    bridge_sag_mm=0.14,
                    overhang_droop_mm=0.22,
                ),
                out_path=out_p,
            )
            self.assertEqual(prof_ok["status"], "PASS")
            self.assertEqual(prof_ok["warnings"], [])
            self.assertAlmostEqual(prof_ok["hole_compensation_mm"], 0.18, places=3)
            self.assertTrue(out_p.exists())
            loaded = json.loads(out_p.read_text(encoding="utf-8"))
            self.assertEqual(loaded["schema"], "fab-printer-profile/v1")

            # Excessive bridge sag (>2%) and overhang droop (>0.5mm) must emit WARN
            prof_bad = compute_printer_profile(
                CaliperMeasurements(
                    printer="Bambu Lab A1",
                    material="PETG",
                    bridge_sag_mm=0.35,
                    overhang_droop_mm=0.72,
                )
            )
            self.assertEqual(prof_bad["status"], "WARN")
            self.assertTrue(any("CAL-BRIDGE-01" in w for w in prof_bad["warnings"]))
            self.assertTrue(any("CAL-OVERHANG-01" in w for w in prof_bad["warnings"]))


if __name__ == "__main__":
    unittest.main()
