#!/usr/bin/env python3
"""Unit tests for Stage 1 -> Stage 3 massing_shell_engine & silhouette_gate."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.fab_cad import massing_shell_engine as mse  # noqa: E402
from tools.fab_cad.organic_shell import (  # noqa: E402
    marching_tetrahedra,
    sd_ellipsoid,
    write_binary_stl,
)
from tools.fab_gates.dfm_gate import analyze_stl_dfm  # noqa: E402
from tools.fab_gates.silhouette_gate import run_silhouette_gate  # noqa: E402


OPTION_C_SPEC = {
    "schema": "fab-massing-spec/v1",
    "name": "option-c-pebble",
    "wall_mm": 3.0,
    "lower": {
        "shape": "elliptical_cylinder",
        "width_mm": 102.0,
        "depth_mm": 76.0,
        "z_min_mm": 0.0,
        "z_max_mm": 30.0,
        "bottom_chamfer_mm": 1.2,
    },
    "upper": {
        "shape": "elliptical_cylinder",
        "width_mm": 98.0,
        "depth_mm": 72.0,
        "z_min_mm": 30.0,
        "z_max_mm": 46.0,
        "top_fillet_mm": 2.5,
    },
    "posts": [
        {"x_mm": -18.0, "y_mm": -10.0, "outer_radius_mm": 3.2, "z_top_mm": 11.6, "bore_radius_mm": 1.6, "bore_depth_mm": 3.4},
        {"x_mm": 18.0, "y_mm": -10.0, "outer_radius_mm": 3.2, "z_top_mm": 11.6, "bore_radius_mm": 1.6, "bore_depth_mm": 3.4},
    ],
    "cutouts": [
        {"id": "oled-front", "part": "lower", "face": "-y", "type": "u_slot", "x_mm": 0.0, "width_mm": 26.5, "z_min_mm": 18.0, "z_max_mm": 31.0},
        {"id": "usbc-rear", "part": "lower", "face": "+y", "type": "peaked_rect", "x_mm": 2.0, "width_mm": 10.0, "z_min_mm": 13.8, "side_height_mm": 2.7},
        {"id": "buzzer-rear", "part": "lower", "face": "+y", "type": "teardrop", "x_mm": -18.0, "radius_mm": 4.5, "z_center_mm": 14.75},
        {"id": "tact-top", "part": "upper", "type": "top_bore", "x_mm": 0.0, "y_mm": -8.0, "radius_mm": 6.0},
    ],
}


class TestMassingShellEngine(unittest.TestCase):
    def test_validate_massing_spec(self) -> None:
        self.assertEqual(mse.validate_massing_spec(OPTION_C_SPEC), [])
        bad = {"lower": {"shape": "cone", "width_mm": 50, "depth_mm": 50, "z_min_mm": 10, "z_max_mm": 5}, "wall_mm": 1.0}
        errs = mse.validate_massing_spec(bad)
        self.assertGreaterEqual(len(errs), 3)

    def test_auto_fallback_chain_resolution(self) -> None:
        with mock.patch.object(mse, "detect_available_backends", return_value={"build123d": True, "manifold3d": True, "sdf": True}):
            chosen, chain = mse.resolve_backend("auto")
            self.assertEqual(chosen, "build123d")
            self.assertEqual(chain, [])

        with mock.patch.object(mse, "detect_available_backends", return_value={"build123d": False, "manifold3d": True, "sdf": True}):
            chosen, chain = mse.resolve_backend("auto")
            self.assertEqual(chosen, "manifold3d")
            self.assertEqual(chain, ["build123d:unavailable"])

        with mock.patch.object(mse, "detect_available_backends", return_value={"build123d": False, "manifold3d": False, "sdf": True}):
            chosen, chain = mse.resolve_backend("auto")
            self.assertEqual(chosen, "sdf")
            self.assertEqual(chain, ["build123d:unavailable", "manifold3d:unavailable"])

    def test_sdf_fallback_compile_passes_dfm_and_silhouette_gate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            rep = mse.compile_massing_shell(OPTION_C_SPEC, out_dir, backend="sdf", voxel_mm=1.6)
            self.assertEqual(rep["engine"], "sdf")
            stl_l = Path(rep["stl_paths"]["lower"])
            stl_u = Path(rep["stl_paths"]["upper"])
            self.assertTrue(stl_l.is_file())
            self.assertTrue(stl_u.is_file())

            dfm_l = analyze_stl_dfm(stl_l, check_wall_thickness=False)
            dfm_u = analyze_stl_dfm(stl_u, print_rotation_deg=(180.0, 0.0, 0.0), check_wall_thickness=False)
            self.assertEqual(dfm_l["open_edges"], 0)
            self.assertEqual(dfm_u["open_edges"], 0)
            self.assertEqual(dfm_l["unsupported_flat_overhangs"], [])
            self.assertEqual(dfm_u["unsupported_flat_overhangs"], [])

            sil = run_silhouette_gate(OPTION_C_SPEC, [stl_l, stl_u], res=128)
            self.assertEqual(sil["status"], "PASS", sil)
            self.assertGreaterEqual(sil["ious"]["Mean"], 0.95)
            self.assertGreaterEqual(sil["ious"]["Front_XZ"], 0.94)

    def test_silhouette_gate_catches_truncated_fishbowl_ellipsoid_drift(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            fishbowl_stl = Path(td) / "fishbowl.stl"

            def fishbowl_sdf(X, Y, Z):
                outer = sd_ellipsoid(X, Y, Z, 0.0, 0.0, 27.0, 51.0, 38.5, 27.0)
                return np.maximum(np.maximum(outer, 6.0 - Z), Z - 40.0)

            v, f = marching_tetrahedra(fishbowl_sdf, (-54, -41, 4), (54, 41, 42), (48, 38, 24))
            write_binary_stl(fishbowl_stl, v, f, "truncated fishbowl regression fixture")

            sil = run_silhouette_gate(OPTION_C_SPEC, [fishbowl_stl], res=128)
            self.assertEqual(sil["status"], "FAIL", sil)
            self.assertLess(sil["ious"]["Front_XZ"], 0.80)
            self.assertTrue(any("SILHOUETTE-DRIFT" in e for e in sil["errors"]))

    def test_chamfered_box_passes_dfm_and_silhouette_gate(self) -> None:
        spec = {
            "schema": "fab-massing-spec/v1",
            "name": "chamfered-dial-plinth",
            "wall_mm": 2.8,
            "lower": {
                "shape": "chamfered_box",
                "width_mm": 120.0,
                "depth_mm": 72.0,
                "chamfer_mm": 14.0,
                "z_min_mm": 0.0,
                "z_max_mm": 26.0,
                "bottom_chamfer_mm": 1.0,
            },
            "upper": {
                "shape": "chamfered_box",
                "width_mm": 116.0,
                "depth_mm": 68.0,
                "chamfer_mm": 13.0,
                "z_min_mm": 26.0,
                "z_max_mm": 44.0,
                "top_fillet_mm": 2.0,
            },
            "cutouts": [
                {"id": "usbc", "part": "lower", "face": "+y", "type": "peaked_rect", "x_mm": 0.0, "width_mm": 10.0, "z_min_mm": 6.0, "side_height_mm": 2.5},
                {"id": "dial-bore", "part": "upper", "type": "top_bore", "x_mm": 0.0, "y_mm": 0.0, "radius_mm": 18.0},
            ],
        }
        self.assertEqual(mse.validate_massing_spec(spec), [])
        avail = mse.detect_available_backends()
        for backend in ("sdf", "manifold3d", "build123d"):
            if not avail.get(backend):
                continue
            with tempfile.TemporaryDirectory() as td:
                rep = mse.compile_massing_shell(spec, Path(td), backend=backend, voxel_mm=1.6)
                stl_l = Path(rep["stl_paths"]["lower"])
                stl_u = Path(rep["stl_paths"]["upper"])
                dfm_l = analyze_stl_dfm(stl_l, check_wall_thickness=False)
                dfm_u = analyze_stl_dfm(stl_u, print_rotation_deg=(180.0, 0.0, 0.0), check_wall_thickness=False)
                self.assertEqual(dfm_l["open_edges"], 0, backend)
                self.assertEqual(dfm_u["open_edges"], 0, backend)
                sil = run_silhouette_gate(spec, [stl_l, stl_u], res=128)
                self.assertEqual(sil["status"], "PASS", (backend, sil))
                self.assertGreaterEqual(sil["ious"]["Mean"], 0.94, (backend, sil))
                if backend == "build123d":
                    self.assertTrue(rep["step_exported"])

    def test_tapered_cylinder_passes_dfm_and_silhouette_gate(self) -> None:
        spec = {
            "schema": "fab-massing-spec/v1",
            "name": "tapered-lighthouse-tower",
            "wall_mm": 2.8,
            "lower": {
                "shape": "tapered_cylinder",
                "width_mm": 96.0,
                "depth_mm": 96.0,
                "top_width_mm": 84.0,
                "top_depth_mm": 84.0,
                "z_min_mm": 0.0,
                "z_max_mm": 32.0,
                "bottom_chamfer_mm": 1.0,
            },
            "upper": {
                "shape": "tapered_cylinder",
                "width_mm": 84.0,
                "depth_mm": 84.0,
                "top_width_mm": 72.0,
                "top_depth_mm": 72.0,
                "z_min_mm": 32.0,
                "z_max_mm": 56.0,
                "top_fillet_mm": 2.0,
            },
            "cutouts": [
                {"id": "top-lens", "part": "upper", "type": "top_bore", "x_mm": 0.0, "y_mm": 0.0, "radius_mm": 14.0},
            ],
        }
        self.assertEqual(mse.validate_massing_spec(spec), [])
        avail = mse.detect_available_backends()
        for backend in ("sdf", "manifold3d", "build123d"):
            if not avail.get(backend):
                continue
            with tempfile.TemporaryDirectory() as td:
                rep = mse.compile_massing_shell(spec, Path(td), backend=backend, voxel_mm=1.6)
                stl_l = Path(rep["stl_paths"]["lower"])
                stl_u = Path(rep["stl_paths"]["upper"])
                dfm_l = analyze_stl_dfm(stl_l, check_wall_thickness=False)
                dfm_u = analyze_stl_dfm(stl_u, print_rotation_deg=(180.0, 0.0, 0.0), check_wall_thickness=False)
                self.assertEqual(dfm_l["open_edges"], 0, backend)
                self.assertEqual(dfm_u["open_edges"], 0, backend)
                sil = run_silhouette_gate(spec, [stl_l, stl_u], res=128)
                self.assertEqual(sil["status"], "PASS", (backend, sil))
                self.assertGreaterEqual(sil["ious"]["Mean"], 0.94, (backend, sil))
                if backend == "build123d":
                    self.assertTrue(rep["step_exported"])


if __name__ == "__main__":
    unittest.main()
