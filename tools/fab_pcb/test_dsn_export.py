#!/usr/bin/env python3
"""Unit tests for Specctra DSN/SES exchange and FreeRouting GPL-3.0 isolated bridge."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.adapters.freerouting_cli.bridge import FreeRoutingBridge
from tools.fab_pcb.build_pcb import build_kicad_pcb
from tools.fab_pcb.dsn_export import parse_specctra_ses


def _mini_pcb_manifest() -> dict:
    return {
        "name": "mini_dsn_board",
        "title": "MINI DSN",
        "board": {"shape": "rect", "width": 40, "height": 30, "cx": 100, "cy": 100},
        "rules": {"clearance": 0.25, "signal_width": 0.30, "power_width": 0.50, "gnd_pour": True},
        "components": [
            {"ref": "R1", "type": "R_0805", "value": "10k", "x": 92.0, "y": 100.0, "rot": 0, "pins": {"1": "SIG", "2": "GND"}},
            {"ref": "R2", "type": "R_0805", "value": "10k", "x": 108.0, "y": 100.0, "rot": 0, "pins": {"1": "SIG", "2": "GND"}},
        ],
    }


SAMPLE_SES = """(session "mini_dsn_board.ses"
  (base_design "mini_dsn_board.dsn")
  (routes
    (resolution um 10)
    (network_out
      (net SIG
        (wire
          (path F.Cu 3000 910000 -1000000 1000000 -1000000 1000000 -980000)
        )
        (via "Via[0-1]_600:300_um" 1000000 -980000)
        (wire
          (path B.Cu 3000 1000000 -980000 1070000 -980000)
        )
      )
      (net UNKNOWN_NET
        (wire (path F.Cu 3000 0 0 10000 0))
      )
    )
  )
)
"""


class TestDsnSesAndFreeRouting(unittest.TestCase):
    def test_parse_specctra_ses_coords_and_y_flip(self) -> None:
        segs, vias, warns = parse_specctra_ses(SAMPLE_SES, {"GND": 1, "SIG": 2})
        self.assertEqual(len(segs), 3)
        self.assertEqual(len(vias), 1)
        self.assertEqual(len(warns), 1)
        # 910000 / 10 um = 91.0 mm; -1000000 / 10 um -> Y flipped = +100.0 mm
        self.assertAlmostEqual(segs[0].x1, 91.0, places=3)
        self.assertAlmostEqual(segs[0].y1, 100.0, places=3)
        self.assertAlmostEqual(segs[0].width, 0.3, places=3)
        self.assertEqual(segs[0].layer, "F.Cu")
        self.assertEqual(segs[2].layer, "B.Cu")
        self.assertAlmostEqual(vias[0].x, 100.0, places=3)
        self.assertAlmostEqual(vias[0].y, 98.0, places=3)
        self.assertAlmostEqual(vias[0].size, 0.6, places=3)
        self.assertAlmostEqual(vias[0].drill, 0.3, places=3)

    def test_build_pcb_export_dsn_and_import_ses(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            res = build_kicad_pcb(_mini_pcb_manifest(), out, skip_kicad=True, export_dsn=True)
            self.assertEqual(res["status"], "COMPILED")
            dsn_file = Path(res["dsn"])
            self.assertTrue(dsn_file.is_file())
            dsn_txt = dsn_file.read_text(encoding="utf-8")
            self.assertIn("(pcb mini_dsn_board.dsn", dsn_txt)
            self.assertIn("(net SIG", dsn_txt)
            self.assertIn("(place R1", dsn_txt)

            # Now round-trip via --import-ses
            ses_file = out / "mini_dsn_board.ses"
            ses_file.write_text(SAMPLE_SES, encoding="utf-8")
            out2 = out / "from_ses"
            res2 = build_kicad_pcb(_mini_pcb_manifest(), out2, skip_kicad=True, import_ses=ses_file)
            self.assertEqual(res2["status"], "COMPILED")
            self.assertGreaterEqual(res2["segments_f_cu"], 2)
            self.assertGreaterEqual(res2["segments_b_cu"], 1)
            self.assertGreaterEqual(res2["vias"], 1)

    def test_freerouting_bridge_read_only_guard_and_mock_run(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            dsn = td_path / "b.dsn"
            ses = td_path / "b.ses"
            dsn.write_text("(pcb b.dsn)\n", encoding="utf-8")

            # 1. Blocked when allow_write=False
            bridge_ro = FreeRoutingBridge(command_prefix=["freerouting"], read_only_default=True)
            r_blk = bridge_ro.route_dsn(dsn, ses, allow_write=False)
            self.assertFalse(r_blk.ok)
            self.assertIn("read_only_default", r_blk.error or "")

            # 2. Mocked subprocess invocation writes .ses & logs audit JSONL
            audit_log = td_path / "audit.jsonl"

            def fake_runner(cmd, **_kwargs):
                out_idx = cmd.index("-do") + 1
                Path(cmd[out_idx]).write_text(SAMPLE_SES, encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, stdout="done", stderr="")

            bridge_ok = FreeRoutingBridge(
                command_prefix=["java", "-jar", "/fake/freerouting.jar"],
                audit_log_path=audit_log,
                runner=fake_runner,
            )
            r_ok = bridge_ok.route_dsn(
                dsn,
                ses,
                ignore_net_classes=["GND_POUR"],
                max_passes=20,
                allow_write=True,
            )
            self.assertTrue(r_ok.ok)
            self.assertEqual(r_ok.source, "freerouting_cli")
            self.assertTrue(ses.is_file())
            self.assertTrue(audit_log.is_file())

            # 3. Graceful fallback when no binary/jar is available
            bridge_fb = FreeRoutingBridge(command_prefix=None)
            # Patch probe to unavailable via monkeypatching module function
            import tools.adapters.freerouting_cli.bridge as br_mod
            orig_probe = br_mod.probe_freerouting_cli
            try:
                br_mod.probe_freerouting_cli = lambda: br_mod.FreeRoutingProbe(available=False, mode="unavailable")
                r_fb = bridge_fb.route_dsn(dsn, ses, allow_write=True, allow_fallback=True)
                self.assertTrue(r_fb.ok)
                self.assertTrue(r_fb.fallback_used)
                self.assertEqual(r_fb.source, "fallback_builtin_router")
            finally:
                br_mod.probe_freerouting_cli = orig_probe


if __name__ == "__main__":
    unittest.main()
