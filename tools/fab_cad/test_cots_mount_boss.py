"""Unit tests for tools/fab_cad/cots_mount_boss.py (COTS M2 Standoff Boss Pipeline)."""
from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tools.fab_cad.cots_mount_boss import (
    apply_mount_bosses_to_compiler,
    build_cots_mount_bosses,
    build_m2_calibration_coupon,
    load_cots_mounting_holes,
    make_boss_bore_sdf,
    make_boss_solid_sdf,
    verify_boss_floor_thickness,
    verify_boss_island_clearance,
    verify_boss_pcb_contact,
    verify_connector_keepout,
)
from tools.fab_cad.functional_islands import (
    OrientedBox,
    SingleSessionBooleanCompiler,
    build_functional_island,
    compose_transform_4x4,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_COTS_DIR = _REPO_ROOT / "catalog" / "seeed-cots"


def _read_stl_tri_count(path: Path) -> int:
    raw = path.read_bytes()
    assert len(raw) >= 84
    return struct.unpack("<I", raw[80:84])[0]


class TestCotsMountBoss(unittest.TestCase):
    def test_load_grove_shield_and_oled_yaml_cards(self) -> None:
        shield = load_cots_mounting_holes(_COTS_DIR / "grove-shield-xiao.yaml")
        self.assertEqual(shield["cots_id"], "grove-shield-xiao")
        self.assertEqual(len(shield["coords_mm"]), 4)
        self.assertGreaterEqual(shield["solder_clearance_mm"], 3.5)

        oled = load_cots_mounting_holes(_COTS_DIR / "grove-oled-0p96-ssd1315.yaml")
        self.assertEqual(oled["cots_id"], "grove-oled-0p96-ssd1315")
        self.assertEqual(len(oled["coords_mm"]), 4)

    def test_three_boss_modes_sdf_polarity(self) -> None:
        # 1. m2_self_tap: solid wall at r=2.0mm, open bore at r=0.0mm near top
        asm_tap = build_cots_mount_bosses(
            "shield",
            coords_mm=[(0.0, 0.0)],
            mode="m2_self_tap",
            standoff_height_mm=4.0,
            bore_depth_mm=4.5,
        )
        b = asm_tap.bosses[0]
        solid_fn = make_boss_solid_sdf(b)
        bore_fn = make_boss_bore_sdf(b)
        assert bore_fn is not None

        # Point in boss wall (r=2.0mm, z=2.0mm): inside solid (<0) and outside bore (>0)
        d_wall = solid_fn(np.array([2.0]), np.array([0.0]), np.array([2.0]))[0]
        d_wall_bore = bore_fn(np.array([2.0]), np.array([0.0]), np.array([2.0]))[0]
        self.assertLess(d_wall, 0.0)
        self.assertGreater(d_wall_bore, 0.0)

        # Point at center bore (r=0.0mm, z=3.5mm): inside bore (<0)
        d_center_bore = bore_fn(np.array([0.0]), np.array([0.0]), np.array([3.5]))[0]
        self.assertLess(d_center_bore, 0.0)

        # 2. m2_locating_pin: no bore, solid pin extending above standoff_height_mm
        asm_pin = build_cots_mount_bosses(
            "oled",
            coords_mm=[(0.0, 0.0)],
            mode="m2_locating_pin",
            standoff_height_mm=3.5,
        )
        b_pin = asm_pin.bosses[0]
        self.assertIsNone(make_boss_bore_sdf(b_pin))
        pin_fn = make_boss_solid_sdf(b_pin)
        d_pin_mid = pin_fn(np.array([0.0]), np.array([0.0]), np.array([4.5]))[0]
        self.assertLess(d_pin_mid, 0.0)

        # 3. m2_heat_insert: wider OD 5.8mm, wider bore 3.2mm
        asm_ins = build_cots_mount_bosses(
            "heavy",
            coords_mm=[(0.0, 0.0)],
            mode="m2_heat_insert",
            standoff_height_mm=4.5,
        )
        self.assertAlmostEqual(asm_ins.bosses[0].outer_diameter_mm, 5.8)
        self.assertAlmostEqual(asm_ins.bosses[0].bore_diameter_mm, 3.2)

    def test_floor_thickness_gate_catches_piercing_bore(self) -> None:
        asm_ok = build_cots_mount_bosses(
            "ok_board",
            coords_mm=[(-10.0, 0.0), (10.0, 0.0)],
            mode="m2_self_tap",
            standoff_height_mm=4.0,
            bore_depth_mm=4.5,  # penetrates 0.5mm into floor
        )
        chk_ok = verify_boss_floor_thickness(asm_ok, floor_thickness_mm=2.4, min_remaining_wall_mm=1.0)
        self.assertEqual(chk_ok["status"], "PASS")
        self.assertAlmostEqual(chk_ok["min_remaining_wall_mm"], 1.9, places=2)

        asm_bad = build_cots_mount_bosses(
            "bad_board",
            coords_mm=[(0.0, 0.0)],
            mode="m2_self_tap",
            standoff_height_mm=3.5,
            bore_depth_mm=5.5,  # penetrates 2.0mm into 2.4mm floor -> only 0.4mm left!
        )
        chk_bad = verify_boss_floor_thickness(asm_bad, floor_thickness_mm=2.4, min_remaining_wall_mm=1.0)
        self.assertEqual(chk_bad["status"], "FAIL")
        self.assertEqual(len(chk_bad["violations"]), 1)

    def test_island_clearance_gate(self) -> None:
        T_isl = compose_transform_4x4(translation_mm=(0.0, 0.0, 0.0))
        island = build_functional_island("usb1", "usbc_port", "rear", T_isl, panel_thickness_mm=3.0)

        asm_far = build_cots_mount_bosses(
            "far_board",
            coords_mm=[(20.0, 0.0)],
            mode="m2_self_tap",
            standoff_height_mm=4.0,
        )
        self.assertEqual(verify_boss_island_clearance(asm_far, [island])["status"], "PASS")

        asm_collide = build_cots_mount_bosses(
            "close_board",
            coords_mm=[(5.0, 0.0)],
            mode="m2_self_tap",
            standoff_height_mm=4.0,
        )
        self.assertEqual(verify_boss_island_clearance(asm_collide, [island])["status"], "FAIL")

    def test_single_session_compiler_integration_and_coupon_stl(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_stl = Path(td) / "shield_tray.stl"
            asm = build_cots_mount_bosses(
                "xiao_shield",
                cots_yaml=_COTS_DIR / "grove-shield-xiao.yaml",
                T_world_board=compose_transform_4x4(translation_mm=(0.0, 0.0, 2.4)),
                mode="m2_self_tap",
            )
            compiler = SingleSessionBooleanCompiler(prefer_manifold3d=False)
            tray = OrientedBox(
                role="mount",
                local_center_mm=(0.0, 0.0, 1.2),
                size_xyz_mm=(62.0, 29.0, 2.4),
                transform_4x4=tuple(tuple(float(v) for v in r) for r in np.eye(4)),
            )
            compiler.union_box(tray)
            apply_mount_bosses_to_compiler(compiler, asm)
            res = compiler.compile_to_stl(out_stl, voxel_mm=1.0, max_grid_dim=96)
            self.assertEqual(res["engine"], "single_session_sdf_kuhn")
            self.assertGreater(_read_stl_tri_count(out_stl), 500)

            coupon_stl = Path(td) / "m2_coupon.stl"
            c_res = build_m2_calibration_coupon(coupon_stl, voxel_mm=0.8)
            self.assertGreater(_read_stl_tri_count(coupon_stl), 200)
            self.assertEqual(len(c_res["bore_diameters_mm"]), 4)

    def test_grove_20x20_yaml_and_pcb_contact_gate(self) -> None:
        # Official Grove 20x20 (1x1) modules must have top/bottom ears at (0, ±10.0)
        for fname, min_standoff in (("grove-light-sensor.yaml", 6.2), ("grove-buzzer.yaml", 8.2)):
            info = load_cots_mounting_holes(_COTS_DIR / fname)
            self.assertEqual(sorted(info["coords_mm"]), [(0.0, -10.0), (0.0, 10.0)])
            self.assertAlmostEqual(info["min_front_standoff_mm"], min_standoff, places=2)

        # Front wall at Y=-33.6, module center at (24.0, -33.6, 23.0), PCB mating face at Y=-33.6+8.2=-25.4
        T_wall = compose_transform_4x4(translation_mm=(24.0, -33.6, 23.0), rotation_deg=(-90.0, 0.0, 0.0))
        pcb_holes = [(24.0, -33.6 + 8.2, 13.0), (24.0, -33.6 + 8.2, 33.0)]

        # 1. Exact flush + coaxial Grove 20x20 bosses -> PASS (0.0 mm error)
        asm_ok = build_cots_mount_bosses(
            "buzzer_ok",
            cots_yaml=_COTS_DIR / "grove-buzzer.yaml",
            T_world_board=T_wall,
            standoff_height_mm=8.2,
        )
        res_ok = verify_boss_pcb_contact(asm_ok, pcb_holes)
        self.assertEqual(res_ok["status"], "PASS")
        self.assertAlmostEqual(res_ok["max_normal_gap_mm"], 0.0, places=3)
        self.assertAlmostEqual(res_ok["max_radial_offset_mm"], 0.0, places=3)

        # 2. Floating 4.0mm boss vs 8.2mm PCB face -> FAIL (4.2 mm air gap caught!)
        asm_float = build_cots_mount_bosses(
            "buzzer_float",
            cots_yaml=_COTS_DIR / "grove-buzzer.yaml",
            T_world_board=T_wall,
            standoff_height_mm=4.0,
        )
        res_float = verify_boss_pcb_contact(asm_float, pcb_holes)
        self.assertEqual(res_float["status"], "FAIL")
        self.assertAlmostEqual(res_float["max_normal_gap_mm"], 4.2, places=2)

        # 3. 90-deg rotated (±10, 0) bosses vs (0, ±10) ears -> FAIL (14.14 mm radial offset caught!)
        asm_rot = build_cots_mount_bosses(
            "buzzer_rot",
            coords_mm=[(-10.0, 0.0), (10.0, 0.0)],
            T_world_board=T_wall,
            standoff_height_mm=8.2,
        )
        res_rot = verify_boss_pcb_contact(asm_rot, pcb_holes)
        self.assertEqual(res_rot["status"], "FAIL")
        self.assertGreater(res_rot["max_radial_offset_mm"], 10.0)


    def test_connector_keepout_and_mini_pir_xiao_c6_cards(self) -> None:
        pir = load_cots_mounting_holes(_COTS_DIR / "grove-mini-pir.yaml")
        self.assertEqual(pir["sku"], "101020741")
        self.assertEqual(sorted(pir["coords_mm"]), [(0.0, -10.0), (0.0, 10.0)])
        self.assertEqual(pir["connector_keepout"]["face"], "front")
        self.assertGreaterEqual(pir["connector_keepout"]["plug_and_bend_clearance_mm"], 18.0)

        c6 = load_cots_mounting_holes(_COTS_DIR / "xiao-esp32c6.yaml")
        self.assertEqual(c6["sku"], "113991254")

        chk_blocked = verify_connector_keepout(
            "light_sensor",
            socket_face="front",
            available_clearance_mm=8.2,
            required_clearance_mm=18.0,
            has_passthrough_aperture=False,
        )
        self.assertEqual(chk_blocked["status"], "FAIL")

        chk_window = verify_connector_keepout(
            "light_sensor",
            socket_face="front",
            available_clearance_mm=8.2,
            required_clearance_mm=18.0,
            has_passthrough_aperture=True,
            aperture_size_mm=(11.0, 15.0),
        )
        self.assertEqual(chk_window["status"], "PASS")

        chk_rear = verify_connector_keepout(
            "oled_066",
            socket_face="rear",
            available_clearance_mm=24.0,
            required_clearance_mm=18.0,
        )
        self.assertEqual(chk_rear["status"], "PASS")

    def test_load_round_display_smd_blind_nut_metadata(self) -> None:
        info = load_cots_mounting_holes(_COTS_DIR / "xiao-round-display.yaml")
        self.assertEqual(info["mounting_type"], "smd_blind_nut")
        self.assertAlmostEqual(info["max_screw_depth_mm"], 1.2, places=2)
        self.assertEqual(len(info["coords_mm"]), 3)


if __name__ == "__main__":
    unittest.main()
