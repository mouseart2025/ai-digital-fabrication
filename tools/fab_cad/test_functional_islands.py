#!/usr/bin/env python3
"""Unit tests for tools/fab_cad/functional_islands.py (PRD v0.4 · Gate C)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.fab_cad.functional_islands import (  # noqa: E402
    WAVE1_ISLAND_SPECS,
    OrientedBox,
    SingleSessionBooleanCompiler,
    build_functional_island,
    compose_transform_4x4,
    verify_island_aperture_clear,
)
from tools.fab_cad.organic_shell import read_binary_stl_triangles  # noqa: E402
from tools.fab_gates.dfm_gate import analyze_stl_dfm  # noqa: E402


class TestFunctionalIslands(unittest.TestCase):
    def test_wave1_registry_has_exact_8_locked_parts_and_flags_unknown(self) -> None:
        self.assertEqual(
            set(WAVE1_ISLAND_SPECS.keys()),
            {
                "oled_096",
                "tact_switch_6x6",
                "ec11_encoder",
                "dht20_vent",
                "buzzer_12mm",
                "ws2812b_lightpipe",
                "usbc_port",
                "grove_4pin",
            },
        )
        T = compose_transform_4x4((0.0, 0.0, 20.0), (0.0, 0.0, 0.0))
        unk = build_functional_island("custom_1", "e_ink_7p5", "front_panel.center", T)
        self.assertEqual(unk.status, "unverified_island")
        self.assertIsNone(unk.cutout_solid)

    def test_single_transform_ssot_and_aperture_probe(self) -> None:
        # Sloped front panel tilted 30 deg around X, centered at (0, 0, 20)
        T_panel = compose_transform_4x4((0.0, 0.0, 20.0), (30.0, 0.0, 0.0))
        island = build_functional_island("oled_1", "oled_096", "front_bezel.center", T_panel, panel_thickness_mm=4.0)
        self.assertEqual(island.status, "verified_wave1")
        self.assertEqual(island.cutout_solid.transform_4x4, island.mount_solid.transform_4x4)
        self.assertEqual(island.cutout_solid.transform_4x4, island.keepout_solid.transform_4x4)

        panel_box = OrientedBox(
            role="shell",
            local_center_mm=(0.0, 0.0, -2.0),
            size_xyz_mm=(56.0, 40.0, 4.0),
            transform_4x4=island.transform_4x4,
        )
        with tempfile.TemporaryDirectory() as tmp:
            # 1. Solid panel WITHOUT boolean cutout -> aperture probe MUST FAIL (NEG-ISLAND-01)
            solid_stl = Path(tmp) / "solid_panel.stl"
            SingleSessionBooleanCompiler().union_box(panel_box).compile_to_stl(solid_stl, voxel_mm=1.2)
            probe_solid = verify_island_aperture_clear(island, read_binary_stl_triangles(solid_stl))
            self.assertEqual(probe_solid["status"], "FAIL")
            self.assertGreater(probe_solid["occluded_rays"], 0)

            # 2. Panel WITH real boolean cutout in single session -> aperture probe PASS & watertight
            cut_stl = Path(tmp) / "cut_panel.stl"
            SingleSessionBooleanCompiler().union_box(panel_box).apply_island(island, include_mount=False).compile_to_stl(
                cut_stl, voxel_mm=1.2
            )
            probe_cut = verify_island_aperture_clear(island, read_binary_stl_triangles(cut_stl))
            self.assertEqual(probe_cut["status"], "PASS", probe_cut)
            dfm = analyze_stl_dfm(cut_stl, check_wall_thickness=False)
            self.assertEqual(dfm["open_edges"], 0)
            self.assertEqual(dfm["non_manifold_edges"], 0)
            self.assertEqual(dfm["connected_components"], 1)


if __name__ == "__main__":
    unittest.main()
