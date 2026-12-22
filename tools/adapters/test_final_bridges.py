#!/usr/bin/env python3
"""Unit tests for image_to_3d and laser_slicer bridges + 8/8 full adapter bridge parity."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.adapters.image_to_3d.bridge import ImageTo3DBridge, ImageTo3DProbe, inspect_stl_mesh
from tools.adapters.laser_slicer.bridge import LaserSlicerBridge, LaserSlicerProbe
from tools.adapters.registry import discover_adapters

UNIT_CUBE_ASCII_STL = """solid unit_cube
  facet normal 0 0 1
    outer loop
      vertex -0.5 -0.5 0.0
      vertex 0.5 -0.5 0.0
      vertex 0.5 0.5 1.0
    endloop
  endfacet
endsolid unit_cube
"""


class TestFinalAdapterBridges(unittest.TestCase):
    def test_all_8_adapters_have_skill_and_executable_bridge(self) -> None:
        adapters = discover_adapters()
        self.assertGreaterEqual(len(adapters), 8)
        for a in adapters:
            folder = Path(a["_path"]).parent
            self.assertTrue((folder / "SKILL.md").is_file(), f"Missing SKILL.md in {folder.name}")
            self.assertTrue((folder / "bridge.py").is_file(), f"Missing bridge.py in {folder.name}")

    def test_image_to_3d_stl_hygiene_and_bridge_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            img = td_path / "concept.png"
            out_stl = td_path / "raw.stl"
            audit = td_path / "audit.jsonl"
            img.write_bytes(b"\x89PNG\r\n\x1a\n")

            # Read-only guard blocks write
            br_ro = ImageTo3DBridge(binary="/fake/tripo-cli", read_only_default=True)
            r_blk = br_ro.generate_mesh(img, out_stl, allow_write=False)
            self.assertFalse(r_blk.ok)
            self.assertIn("read_only_default", r_blk.error or "")

            # Mocked CLI run emits unit-cube STL -> bridge detects unit cube & recommends scale
            def fake_run(cmd, **_kwargs):
                out_p = Path(cmd[cmd.index("--output") + 1])
                out_p.write_text(UNIT_CUBE_ASCII_STL, encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

            br = ImageTo3DBridge(binary="/fake/tripo-cli", audit_log_path=audit, runner=fake_run)
            res = br.generate_mesh(img, out_stl, target_height_mm=120.0, allow_write=True)
            self.assertTrue(res.ok)
            self.assertIsNotNone(res.mesh_hygiene)
            assert res.mesh_hygiene is not None
            self.assertEqual(res.mesh_hygiene.triangles, 1)
            self.assertTrue(res.mesh_hygiene.looks_unit_cube)
            self.assertAlmostEqual(res.mesh_hygiene.recommended_scale_to_target or 0.0, 120.0, places=2)
            self.assertTrue(audit.is_file())

            # Graceful fallback when CLI missing
            import tools.adapters.image_to_3d.bridge as mod
            orig = mod.probe_image_to_3d_cli
            try:
                mod.probe_image_to_3d_cli = lambda: ImageTo3DProbe(available=False)
                r_fb = ImageTo3DBridge(binary=None).generate_mesh(img, out_stl, allow_write=True, allow_fallback=True)
                self.assertTrue(r_fb.ok)
                self.assertTrue(r_fb.fallback_used)
                self.assertEqual(r_fb.source, "fallback_organic_shell_sdf")
            finally:
                mod.probe_image_to_3d_cli = orig

    def test_laser_slicer_validation_mock_run_and_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            stl = td_path / "body.stl"
            out_dir = td_path / "slices"
            audit = td_path / "audit.jsonl"
            stl.write_text(UNIT_CUBE_ASCII_STL, encoding="utf-8")

            br_ro = LaserSlicerBridge(binary="/fake/lamina", read_only_default=True)
            # Invalid mode rejected
            r_bad = br_ro.slice_mesh(stl, out_dir, mode="invalid_mode", allow_write=True)
            self.assertFalse(r_bad.ok)
            self.assertIn("Unsupported slicing mode", r_bad.error or "")

            # Read-only guard blocks write
            r_blk = br_ro.slice_mesh(stl, out_dir, mode="waffle", allow_write=False)
            self.assertFalse(r_blk.ok)
            self.assertIn("read_only_default", r_blk.error or "")

            # Mocked lamina subprocess writes SVG
            def fake_run(cmd, **_kwargs):
                od = Path(cmd[cmd.index("--output") + 1])
                (od / "sheet_01.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"></svg>', encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, stdout="sliced", stderr="")

            br = LaserSlicerBridge(binary="/fake/lamina", audit_log_path=audit, runner=fake_run)
            res = br.slice_mesh(stl, out_dir, mode="waffle", thickness_mm=3.0, kerf_mm=0.15, allow_write=True)
            self.assertTrue(res.ok)
            self.assertEqual(len(res.output_files), 1)
            self.assertTrue(audit.is_file())

            # Graceful fallback when lamina absent
            import tools.adapters.laser_slicer.bridge as lmod
            orig = lmod.probe_laser_slicer_cli
            try:
                lmod.probe_laser_slicer_cli = lambda: LaserSlicerProbe(available=False)
                r_fb = LaserSlicerBridge(binary=None).slice_mesh(stl, out_dir, mode="stacked", allow_write=True, allow_fallback=True)
                self.assertTrue(r_fb.ok)
                self.assertTrue(r_fb.fallback_used)
                self.assertEqual(r_fb.source, "fallback_laser_primitives")
            finally:
                lmod.probe_laser_slicer_cli = orig


if __name__ == "__main__":
    unittest.main()
