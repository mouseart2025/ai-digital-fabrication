#!/usr/bin/env python3
"""Unit tests for multi-track scripts/init_project.py (fdm|laser|hybrid|uav)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts.init_project import ALLOWED_TRACKS, init_project
from tools.fab_pcb.compile_electronics import check_netlist_parity, compile_electronics_manifest


class TestInitProjectMultiTrack(unittest.TestCase):
    def test_all_four_tracks_create_valid_starter_skeletons(self) -> None:
        expected_specs = {
            "fdm": "design/mech-spec.json",
            "laser": "design/laser/laser-spec.json",
            "hybrid": "design/organic/hybrid-shell-spec.json",
            "uav": "design/uav/uav-spec.json",
        }
        with tempfile.TemporaryDirectory() as td:
            for track in ALLOWED_TRACKS:
                target = Path(td) / f"proj-{track}"
                res = init_project(
                    slug=f"demo-{track}",
                    title=f"Demo {track.upper()}",
                    track=track,
                    output_dir=target,
                )
                self.assertEqual(res["status"], "CREATED")
                self.assertTrue((target / "prd.md").is_file())
                self.assertTrue((target / "bom.csv").is_file())
                self.assertTrue((target / expected_specs[track]).is_file())
                self.assertTrue((target / "guide" / "cockpit-manifest.json").is_file())

                # Starter electronics-manifest.json compiles and passes SCH-PCB-01 parity
                em_path = target / "electronics" / "electronics-manifest.json"
                self.assertTrue(em_path.is_file())
                sch, pcb = compile_electronics_manifest(json.loads(em_path.read_text(encoding="utf-8")))
                parity = check_netlist_parity(sch, pcb)
                self.assertEqual(parity["status"], "PASS", f"Track {track} starter parity failed: {parity}")

                # Laser track sets process_mode == "laser" in cockpit-manifest.json
                cm = json.loads((target / "guide" / "cockpit-manifest.json").read_text(encoding="utf-8"))
                self.assertEqual(cm["track"], track)
                if track == "laser":
                    self.assertEqual(cm.get("process_mode"), "laser")

    def test_dry_run_does_not_write_files(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "dry-proj"
            res = init_project(slug="dry-proj", track="laser", output_dir=target, dry_run=True)
            self.assertEqual(res["status"], "DRY_RUN")
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
