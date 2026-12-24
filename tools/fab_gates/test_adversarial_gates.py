#!/usr/bin/env python3
"""Adversarial Negative-Case & False-Positive Regression Suite (PRD v0.4 · Gate B).

Read-only verification contract enforcing:
  - 0% leak rate on known assembly-breaking geometries (NEG-PORT-01/02, NEG-WALL-01, NEG-TWIN-01)
  - 0% false-positive rate on valid sharp-corner + chamfered shells (POS-WALL-01)
  - Open-weights commercial license compliance guard (LIC-IMG3D-01)
"""

from __future__ import annotations

import json
import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.validate_catalog import check_yaml_glb_twin_parity  # noqa: E402
from tools.adapters.image_to_3d.bridge import check_backend_license_warnings  # noqa: E402
from tools.fab_gates.cots_clearance_gate import _check_port_corridor, _rot_matrix_deg, run_gate  # noqa: E402
from tools.fab_gates.dfm_gate import run_dfm_gate  # noqa: E402

try:
    import numpy as np  # type: ignore

    HAS_NUMPY = True
except Exception:
    np = None  # type: ignore
    HAS_NUMPY = False


def _box_tris(
    x0: float, x1: float, y0: float, y1: float, z0: float, z1: float
) -> list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]]:
    v = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    faces = [
        (0, 2, 1), (0, 3, 2),
        (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4),
        (2, 3, 7), (2, 7, 6),
        (0, 4, 7), (0, 7, 3),
        (1, 2, 6), (1, 6, 5),
    ]
    return [(v[a], v[b], v[c]) for a, b, c in faces]


def _write_binary_stl(
    path: Path,
    tris: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]],
) -> Path:
    buf = bytearray(80)
    buf.extend(struct.pack("<I", len(tris)))
    for a, b, c in tris:
        buf.extend(struct.pack("<12fH", 0.0, 0.0, 0.0, *a, *b, *c, 0))
    path.write_bytes(bytes(buf))
    return path


def _make_sloped_slab_tris(
    *,
    width_y: float = 40.0,
    slope_len: float = 40.0,
    tilt_deg: float = 55.0,
    normal_thickness_mm: float = 0.65,
) -> list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]]:
    """Build a watertight tilted plate with exact true normal thickness `normal_thickness_mm`.

    Even if a parametric generator offsets horizontally by `t_horiz = normal_thickness / cos(tilt)`
    (e.g. ~2.4 mm horizontal offset at steep angles), the true perpendicular wall thickness is
    `normal_thickness_mm`.
    """
    rad = math.radians(tilt_deg)
    # Tangent along slope in XZ plane, outward normal perpendicular to slope
    tx, tz = math.cos(rad), math.sin(rad)
    nx, nz = -math.sin(rad), math.cos(rad)
    hy = width_y * 0.5
    t = normal_thickness_mm

    # 4 outer (top-slope) corners and 4 inner (bottom-slope) corners shifted by -t * n
    o0 = (0.0, -hy, 0.0)
    o1 = (slope_len * tx, -hy, slope_len * tz)
    o2 = (slope_len * tx, hy, slope_len * tz)
    o3 = (0.0, hy, 0.0)

    i0 = (o0[0] - t * nx, o0[1], o0[2] - t * nz)
    i1 = (o1[0] - t * nx, o1[1], o1[2] - t * nz)
    i2 = (o2[0] - t * nx, o2[1], o2[2] - t * nz)
    i3 = (o3[0] - t * nx, o3[1], o3[2] - t * nz)

    def _quad(a, b, c, d):
        return [(a, b, c), (a, c, d)]

    # Outward-oriented closed prism
    tris = []
    tris += _quad(o0, o1, o2, o3)  # outer sloped face (+n)
    tris += _quad(i0, i3, i2, i1)  # inner sloped face (-n)
    tris += _quad(o0, o3, i3, i0)  # low end cap
    tris += _quad(o1, i1, i2, o2)  # high end cap
    tris += _quad(o0, i0, i1, o1)  # -Y side cap
    tris += _quad(o3, o2, i2, i3)  # +Y side cap
    return tris


def _make_chamfered_hollow_tray_tris(
    *,
    outer_xy: float = 40.0,
    outer_z: float = 20.0,
    wall_mm: float = 2.6,
    chamfer_mm: float = 1.5,
) -> list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]]:
    """Build a watertight 2-manifold open-top hollow box with 2.6 mm walls, 90-deg inner corners,
    and 1.5 mm 45-deg vertical outer chamfers (POS-WALL-01).
    """
    h = outer_xy * 0.5
    c = chamfer_mm
    ih = h - wall_mm

    # 8-vertex CCW outer octagon ring (45-deg chamfered corners)
    outer_ring = [
        (h - c, -h), (h, -h + c),
        (h, h - c), (h - c, h),
        (-h + c, h), (-h, h - c),
        (-h, -h + c), (-h + c, -h),
    ]
    # 8-vertex CCW inner square ring (duplicated corner mid-segments so top rim is 1-to-1 quad strip)
    # Wait: even simpler & cleaner — use 8-point inner ring aligned radially with outer_ring
    # where inner corners are exact 90-deg sharp corners!
    inner_ring = [
        (ih, -ih), (ih, -ih),  # wait: duplicate vertex creates degenerate edge; instead use 8 distinct points along the 4 inner walls
    ]
    # Use 8 distinct CCW points on the 4 inner walls (preserving exact 90-deg inner corners at (±ih, ±ih)!)
    # Actually: a clean 4-corner inner square connects to an 8-corner outer octagon on the top rim via
    # 4 corner triangles + 8 rim triangles, with ZERO degenerate triangles and exact 90-deg inner corners!
    in_sq = [
        (ih, -ih),   # 0: SE
        (ih, ih),    # 1: NE
        (-ih, ih),   # 2: NW
        (-ih, -ih),  # 3: SW
    ]

    tris: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = []
    n_out = len(outer_ring)

    # 1. Outer vertical walls (z=0 -> z=outer_z), outward normals
    for i in range(n_out):
        j = (i + 1) % n_out
        x0, y0 = outer_ring[i]
        x1, y1 = outer_ring[j]
        a, b, c_pt, d = (x0, y0, 0.0), (x1, y1, 0.0), (x1, y1, outer_z), (x0, y0, outer_z)
        tris.append((a, b, c_pt))
        tris.append((a, c_pt, d))

    # 2. Outer bottom face (z=0, normal -Z): fan from center (0, 0, 0)
    bot_c = (0.0, 0.0, 0.0)
    for i in range(n_out):
        j = (i + 1) % n_out
        tris.append((bot_c, (outer_ring[j][0], outer_ring[j][1], 0.0), (outer_ring[i][0], outer_ring[i][1], 0.0)))

    # 3. Inner vertical cavity walls (z=wall_mm -> z=outer_z), inward normals pointing into cavity
    for i in range(4):
        j = (i + 1) % 4
        x0, y0 = in_sq[i]
        x1, y1 = in_sq[j]
        a, b, c_pt, d = (x0, y0, wall_mm), (x1, y1, wall_mm), (x1, y1, outer_z), (x0, y0, outer_z)
        # Reversed winding so normal points inward (into the hollow cavity)
        tris.append((a, c_pt, b))
        tris.append((a, d, c_pt))

    # 4. Inner cavity floor (z=wall_mm, normal +Z)
    f0 = (in_sq[0][0], in_sq[0][1], wall_mm)
    f1 = (in_sq[1][0], in_sq[1][1], wall_mm)
    f2 = (in_sq[2][0], in_sq[2][1], wall_mm)
    f3 = (in_sq[3][0], in_sq[3][1], wall_mm)
    tris.append((f0, f1, f2))
    tris.append((f0, f2, f3))

    # 5. Top rim (z=outer_z, normal +Z) stitching outer_ring (8 pts) to in_sq (4 pts)
    # Outer edge (0->1) is SE chamfer -> connects to in_sq[0]
    # Outer edge (1->2) is +X wall    -> quad between (outer[1], outer[2]) and (in_sq[0], in_sq[1])
    for k in range(4):
        o_cham0 = outer_ring[(2 * k) % 8]
        o_cham1 = outer_ring[(2 * k + 1) % 8]
        o_next0 = outer_ring[(2 * k + 2) % 8]
        ic0 = in_sq[k]
        ic1 = in_sq[(k + 1) % 4]
        # Corner chamfer triangle
        tris.append(
            ((o_cham0[0], o_cham0[1], outer_z), (o_cham1[0], o_cham1[1], outer_z), (ic0[0], ic0[1], outer_z))
        )
        # Straight wall rim quad split into 2 CCW triangles
        p0 = (o_cham1[0], o_cham1[1], outer_z)
        p1 = (o_next0[0], o_next0[1], outer_z)
        q1 = (ic1[0], ic1[1], outer_z)
        q0 = (ic0[0], ic0[1], outer_z)
        tris.append((p0, p1, q1))
        tris.append((p0, q1, q0))

    return tris


class TestAdversarialGatesGateB(unittest.TestCase):
    def test_neg_port_01_usbc_overmold_corner_clip_must_fail(self) -> None:
        """NEG-PORT-01: USB-C center 5 rays clear, but 14.0x8.2 mm corridor corners at 0.2 mm inset hit shell -> FAIL."""
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            # XIAO ESP32-S3 at z=1.5 -> USB_C center at [11.24, 0.01, 4.36], axis +X.
            # Build a cutout of width 13.2 mm (y in [-6.6, +6.6]) and height 7.4 mm (z in [0.66, 8.06]):
            # - Legacy 11.0x6.5 mm (0.9x shrunk = 9.9x5.85 mm) would PASS completely!
            # - Real 14.0x8.2 mm molded overmold (half-width 7.0, half-height 4.1, 0.2 mm inset -> 6.8, 3.9) MUST FAIL!
            tris: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]] = []
            tris.extend(_box_tris(-15.0, 15.0, -13.0, 13.0, -2.0, 0.0))  # floor
            tris.extend(_box_tris(-15.0, -13.0, -13.0, 13.0, 0.0, 10.0))  # -X wall
            tris.extend(_box_tris(-15.0, 15.0, -13.0, -10.5, 0.0, 10.0))  # -Y wall
            tris.extend(_box_tris(-15.0, 15.0, 10.5, 13.0, 0.0, 10.0))   # +Y wall
            # +X wall with tight 13.2 mm cutout (y in [-6.6, 6.6]): center & legacy 11mm pass, 14mm corners hit!
            tris.extend(_box_tris(13.0, 15.0, -13.0, -6.6, 0.0, 10.0))
            tris.extend(_box_tris(13.0, 15.0, 6.6, 13.0, 0.0, 10.0))
            _write_binary_stl(tdir / "tight_usbc_case.stl", tris)

            manifest = {
                "title": "NEG-PORT-01 Fixture",
                "parts": [{"id": "case", "name": "Tight USB-C Case", "stl": "tight_usbc_case.stl", "step": 1}],
                "context_volumes": [
                    {
                        "name": "XIAO ESP32-S3",
                        "shape": "cots_model",
                        "model": "xiao-esp32s3",
                        "position": [0.0, 0.0, 1.5],
                        "rotation_deg": [0.0, 0.0, 0.0],
                        "step": 2,
                    }
                ],
            }
            mpath = tdir / "cockpit-manifest.json"
            mpath.write_text(json.dumps(manifest), encoding="utf-8")

            report = run_gate(mpath, min_clearance=0.3)
            self.assertEqual(report["overall"], "FAIL", json.dumps(report, indent=2))
            port_chk = [c for c in report["checks"] if c["id"] == "COTS-PORT-01"][0]
            self.assertEqual(port_chk["status"], "FAIL")
            self.assertEqual(port_chk["corridor_size_mm"], [14.0, 8.2, 18.0])
            self.assertIsNotNone(port_chk["hit_xyz_mm"])

    def test_neg_port_02_grove_vertical_corridor_blocked_at_11p8mm_must_fail(self) -> None:
        """NEG-PORT-02: Grove Shield +Z port hits top plate at 11.8 mm (< 16.0 mm required) -> FAIL."""
        top_plate = _box_tris(-25.0, 25.0, -25.0, 25.0, 11.8, 14.0)
        tris_np = np.asarray(top_plate, dtype=np.float64) if HAS_NUMPY else top_plate
        printed_parts = [{"id": "top", "name": "Top Plate", "tris": top_plate, "tris_np": tris_np}]

        grove_port = {
            "id": "GROVE_I2C_1",
            "kind": "grove_4pin",
            "pos_mm": [0.0, 0.0, 0.0],
            "axis": "+z",
            "pin_axis": "x",
        }
        res = _check_port_corridor(
            grove_port,
            pos=(0.0, 0.0, 0.0),
            rot_m=_rot_matrix_deg((0.0, 0.0, 0.0)),
            scale=1.0,
            printed_parts=printed_parts,
        )
        self.assertEqual(res["status"], "FAIL", json.dumps(res, indent=2))
        self.assertEqual(res["required_mm"], 16.0)
        self.assertAlmostEqual(res["measured_mm"], 11.8, places=1)
        self.assertEqual(res["blocking_part"], "Top Plate")

    def test_neg_wall_01_sloped_thin_shell_fail_and_warn(self) -> None:
        """NEG-WALL-01: Sloped shell with true normal thickness < 0.8 mm -> FAIL; 1.05 mm -> WARN."""
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            p_fail = _write_binary_stl(
                tdir / "sloped_thin_fail.stl",
                _make_sloped_slab_tris(tilt_deg=55.0, normal_thickness_mm=0.65),
            )
            res_fail = run_dfm_gate([p_fail], allow_supports=True)
            self.assertEqual(res_fail["open_edges"], 0)
            self.assertEqual(res_fail["status"], "FAIL", json.dumps(res_fail["files"][0]["wall_thickness"], indent=2))
            wt_fail = res_fail["files"][0]["wall_thickness"]
            self.assertEqual(wt_fail["status"], "FAIL")
            self.assertLess(wt_fail["min_wall_mm"], 0.8)
            self.assertTrue(len(wt_fail["hotspots"]) > 0)
            self.assertEqual(wt_fail["hotspots"][0]["severity"], "FAIL")
            self.assertTrue(any("MIN_WALL_THICKNESS [FAIL]" in h for h in res_fail["mechanical_checklist_hints"]))

            p_warn = _write_binary_stl(
                tdir / "sloped_thin_warn.stl",
                _make_sloped_slab_tris(tilt_deg=55.0, normal_thickness_mm=1.05),
            )
            res_warn = run_dfm_gate([p_warn], allow_supports=True)
            self.assertEqual(res_warn["open_edges"], 0)
            wt_warn = res_warn["files"][0]["wall_thickness"]
            self.assertEqual(wt_warn["status"], "WARN")
            self.assertGreaterEqual(wt_warn["min_wall_mm"], 0.8)
            self.assertLess(wt_warn["min_wall_mm"], 1.2)
            self.assertTrue(any("MIN_WALL_THICKNESS [WARN]" in h for h in res_warn["mechanical_checklist_hints"]))

    def test_pos_wall_01_valid_2p6mm_box_with_sharp_corners_and_1p5mm_chamfers_passes(self) -> None:
        """POS-WALL-01: Valid 2.6 mm hollow box with 90-deg inner corners & 1.5 mm outer chamfers -> PASS (0 FP)."""
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            p_ok = _write_binary_stl(
                tdir / "valid_chamfered_box.stl",
                _make_chamfered_hollow_tray_tris(outer_xy=40.0, outer_z=20.0, wall_mm=2.6, chamfer_mm=1.5),
            )
            res = run_dfm_gate([p_ok])
            self.assertEqual(res["open_edges"], 0)
            self.assertEqual(res["non_manifold_edges"], 0)
            self.assertEqual(res["status"], "PASS", json.dumps(res, indent=2))
            wt = res["files"][0]["wall_thickness"]
            self.assertEqual(wt["status"], "PASS", json.dumps(wt, indent=2))
            self.assertEqual(wt["thin_wall_faces"], 0)
            self.assertGreaterEqual(wt["min_wall_mm"], 2.0)

    def test_neg_twin_01_wrong_digital_twin_sku_and_bbox_must_fail(self) -> None:
        """NEG-TWIN-01: YAML 40x20x11.5 mm (SKU 104020208) bound to generic 27.3x27.8x4.0 mm GLB -> FAIL."""
        errs, _warns = check_yaml_glb_twin_parity(
            "catalog/seeed-cots/grove-oled-096.yaml",
            yaml_sku="104020208",
            env_dims={"length": 40.0, "width": 20.0, "max_height_with_components": 11.5},
            glb_bbox_zup_mm=[27.3, 27.8, 4.0],
            glb_vendor="generic",
            glb_sku="",
        )
        self.assertTrue(len(errs) >= 1, "Expected TWIN-SKU-01 FAIL on wrong generic GLB")
        self.assertIn("TWIN-SKU-01", errs[0])

        # Also verify non-SKU severe footprint mismatch triggers TWIN-BBOX-01
        errs2, _warns2 = check_yaml_glb_twin_parity(
            "catalog/seeed-cots/mock-board.yaml",
            yaml_sku="MOCK-BOARD",
            env_dims={"length": 55.0, "width": 30.0, "max_height_with_components": 7.0},
            glb_bbox_zup_mm=[43.84, 80.0, 9.02],
            glb_vendor="seeed",
            glb_sku="",
        )
        self.assertTrue(len(errs2) >= 1)
        self.assertIn("TWIN-BBOX-01", errs2[0])

        # Valid calibrated digital twin must pass cleanly
        errs_ok, warns_ok = check_yaml_glb_twin_parity(
            "catalog/seeed-cots/xiao-esp32c3.yaml",
            yaml_sku="113991054",
            env_dims={"length": 21.0, "width": 17.8, "max_height_with_components": 5.0},
            glb_bbox_zup_mm=[22.46, 17.78, 4.21],
            glb_vendor="seeed",
            glb_sku="113991054",
        )
        self.assertEqual(errs_ok, [])
        self.assertEqual(warns_ok, [])

    def test_lic_img3d_01_open_weights_license_compliance_guard(self) -> None:
        """LIC-IMG3D-01: MIT TRELLIS.2 stays clean; restricted backends emit explicit LICENSE_NOTICE."""
        self.assertEqual(check_backend_license_warnings("trellis2-cli"), [])
        self.assertEqual(check_backend_license_warnings("tripo-cli"), [])
        hy_w = check_backend_license_warnings("hunyuan3d-cli")
        self.assertTrue(any("LICENSE_NOTICE" in w and "EU/UK" in w for w in hy_w), hy_w)
        pf_w = check_backend_license_warnings("partfield-segmenter")
        self.assertTrue(any("Non-Commercial" in w for w in pf_w), pf_w)
        rm_w = check_backend_license_warnings("rmbg-1.4")
        self.assertTrue(any("CC-BY-NC" in w for w in rm_w), rm_w)


if __name__ == "__main__":
    unittest.main()
