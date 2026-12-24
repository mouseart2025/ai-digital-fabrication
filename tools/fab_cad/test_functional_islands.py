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

    def test_organic_pebble_clamshell_with_wave1_islands(self) -> None:
        """Organic L3 ellipsoid shell + clip_halfspace clamshell split + Wave-1 OLED & USB-C cutouts."""
        from tools.fab_cad.organic_shell import sd_ellipsoid

        rx, ry, rz = 46.0, 34.0, 24.0
        wall = 3.0
        seam_z = 22.0

        def hollow_pebble(X: np.ndarray, Y: np.ndarray, Z: np.ndarray) -> np.ndarray:
            d_outer = sd_ellipsoid(X, Y, Z, 0.0, 0.0, rz, rx, ry, rz)
            d_inner = sd_ellipsoid(X, Y, Z, 0.0, 0.0, rz, rx - wall, ry - wall, rz - wall)
            d_shell = np.maximum(d_outer, -d_inner)
            # Flat bottom base at z >= 0
            return np.maximum(d_shell, -Z)

        # Top OLED island centered at top crown (0, 0, 2*rz), outward +Z
        T_oled = compose_transform_4x4((0.0, 0.0, 2.0 * rz), (0.0, 0.0, 0.0))
        oled = build_functional_island("oled_top", "oled_096", "top_shell.crown", T_oled, panel_thickness_mm=6.0)

        # Rear USB-C island placed on actual ellipsoid rear wall at z=16.0 (near equator, below seam_z=22.0)
        usbc_z = 16.0
        usbc_y_wall = ry * float(np.sqrt(max(0.0, 1.0 - ((usbc_z - rz) / rz) ** 2)))
        T_usbc = compose_transform_4x4((0.0, usbc_y_wall, usbc_z), (-90.0, 0.0, 0.0))
        usbc = build_functional_island("usbc_rear", "usbc_port", "lower_shell.rear", T_usbc, panel_thickness_mm=8.0)

        bmin = (-rx - 2.0, -ry - 2.0, -1.0)
        bmax = (rx + 2.0, ry + 2.0, 2.0 * rz + 2.0)

        with tempfile.TemporaryDirectory() as tmp:
            upper_stl = Path(tmp) / "pebble_upper.stl"
            lower_stl = Path(tmp) / "pebble_lower.stl"

            res_u = (
                SingleSessionBooleanCompiler()
                .union_sdf(hollow_pebble, bmin, bmax)
                .clip_halfspace((0.0, 0.0, -1.0), -seam_z)
                .apply_island(oled, include_mount=False)
                .compile_to_stl(upper_stl, voxel_mm=1.1, max_grid_dim=96)
            )
            self.assertEqual(res_u["engine"], "single_session_sdf_kuhn")
            probe_oled = verify_island_aperture_clear(oled, read_binary_stl_triangles(upper_stl))
            self.assertEqual(probe_oled["status"], "PASS", probe_oled)
            dfm_u = analyze_stl_dfm(upper_stl, check_wall_thickness=False)
            self.assertEqual(dfm_u["open_edges"], 0)
            self.assertEqual(dfm_u["non_manifold_edges"], 0)
            self.assertEqual(dfm_u["connected_components"], 1)

            res_l = (
                SingleSessionBooleanCompiler()
                .union_sdf(hollow_pebble, bmin, bmax)
                .clip_halfspace((0.0, 0.0, 1.0), seam_z)
                .apply_island(usbc, include_mount=False)
                .compile_to_stl(lower_stl, voxel_mm=1.1, max_grid_dim=96)
            )
            self.assertEqual(res_l["engine"], "single_session_sdf_kuhn")
            probe_usbc = verify_island_aperture_clear(usbc, read_binary_stl_triangles(lower_stl))
            self.assertEqual(probe_usbc["status"], "PASS", probe_usbc)
            dfm_l = analyze_stl_dfm(lower_stl, check_wall_thickness=False)
            self.assertEqual(dfm_l["open_edges"], 0)
            self.assertEqual(dfm_l["non_manifold_edges"], 0)
            self.assertEqual(dfm_l["connected_components"], 1)
            self.assertIn("effective_voxel_mm", res_l)
            self.assertEqual(res_l["spacing_warnings"], [])

    def test_island_spacing_guard_and_z_extension_without_xy_bloat(self) -> None:
        # 6x6 mm WS2812B cutouts placed at 6.4 mm pitch -> 0.4 mm ligament < 1.2 mm triggers warning
        led0 = build_functional_island(
            "led_0", "ws2812b_lightpipe", "front.row", compose_transform_4x4((0.0, 0.0, 0.0)), panel_thickness_mm=4.0
        )
        led1 = build_functional_island(
            "led_1", "ws2812b_lightpipe", "front.row", compose_transform_4x4((6.4, 0.0, 0.0)), panel_thickness_mm=4.0
        )
        # Cutout XY must stay exact (6.0, 6.0) while Z extends cleanly outward (+4 mm) and inward (-8 mm)
        self.assertEqual(led0.cutout_solid.size_xyz_mm[:2], (6.0, 6.0))
        self.assertGreaterEqual(led0.cutout_solid.size_xyz_mm[2], 12.0)

        comp = SingleSessionBooleanCompiler().apply_island(led0, include_mount=False).apply_island(led1, include_mount=False)
        warns = comp.check_island_spacing(min_ligament_mm=1.2)
        self.assertEqual(len(warns), 1)
        self.assertIn("thin wall ligament 0.40 mm", warns[0])

        # Overlapping cutouts -> 0.00 mm overlap warning
        led_ov = build_functional_island(
            "led_ov", "ws2812b_lightpipe", "front.row", compose_transform_4x4((3.0, 0.0, 0.0)), panel_thickness_mm=4.0
        )
        comp_ov = SingleSessionBooleanCompiler().apply_island(led0, include_mount=False).apply_island(led_ov, include_mount=False)
        warns_ov = comp_ov.check_island_spacing(min_ligament_mm=1.2)
        self.assertEqual(len(warns_ov), 1)
        self.assertIn("overlap", warns_ov[0])


if __name__ == "__main__":
    unittest.main()
