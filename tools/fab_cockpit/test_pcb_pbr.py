#!/usr/bin/env python3
"""Unit tests for generic Gerber -> 4-channel PBR & WebGL 1.0 Exploded Stack engine."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

from tools.fab_cockpit import glb_mesh_loader as glb_loader
from tools.fab_cockpit import pcb_pbr_compiler as pbr
from tools.fab_cockpit import pcb_pbr_stage as stage

SAMPLE_EDGE = """%FSLAX46Y46*%
%MOMM*%
%ADD10C,0.100000*%
D10*
G01*
X0Y0D02*
X40000000Y0D01*
X40000000Y20000000D01*
X0Y20000000D01*
X0Y0D01*
M02*
"""

SAMPLE_CU = """%FSLAX46Y46*%
%MOMM*%
%LPD*%
%ADD10C,1.500000*%
%ADD11R,4.000000X2.000000*%
D10*
X10000000Y10000000D03*
X10000000Y10000000D02*
X30000000Y10000000D01*
D11*
X30000000Y10000000D03*
M02*
"""

SAMPLE_MASK = """%FSLAX46Y46*%
%MOMM*%
%LPD*%
%ADD11R,4.400000X2.400000*%
D11*
X30000000Y10000000D03*
M02*
"""

SAMPLE_SILK = """%FSLAX46Y46*%
%MOMM*%
%LPD*%
%ADD10C,0.300000*%
D10*
X5000000Y15000000D02*
X15000000Y15000000D01*
M02*
"""

SAMPLE_DRL = """M48
METRIC
T1C1.000
%
T1
X10.0Y10.0
M30
"""


class TestPcbPbrEngine(unittest.TestCase):
    def test_outline_and_triangulation(self) -> None:
        loops = pbr.parse_gerber_outline_with_arcs(SAMPLE_EDGE)
        self.assertEqual(len(loops), 1)
        self.assertAlmostEqual(abs(pbr.signed_area(loops[0])), 800.0, places=2)
        pts, tris = pbr.ear_clip_triangulate(loops[0])
        self.assertEqual(len(pts), 4)
        self.assertEqual(len(tris), 2)

    def test_direct_gerber_zip_to_pbr_and_stage(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            zpath = tdir / "sample_gerber.zip"
            with zipfile.ZipFile(zpath, "w") as zf:
                zf.writestr("board-Edge_Cuts.gbr", SAMPLE_EDGE)
                zf.writestr("board-B_Cu.gbr", SAMPLE_CU)
                zf.writestr("board-F_Cu.gbr", SAMPLE_CU)
                zf.writestr("board-B_Mask.gbr", SAMPLE_MASK)
                zf.writestr("board-F_Mask.gbr", SAMPLE_MASK)
                zf.writestr("board-B_Silkscreen.gbr", SAMPLE_SILK)
                zf.writestr("board-F_Silkscreen.gbr", SAMPLE_SILK)
                zf.writestr("board-PTH.drl", SAMPLE_DRL)

            assets = tdir / "assets"
            mesh = pbr.compile_gerber_zip_to_pbr(zpath, assets, target_w=320)
            self.assertAlmostEqual(mesh["width_mm"], 40.0, places=2)
            self.assertAlmostEqual(mesh["height_mm"], 20.0, places=2)
            self.assertEqual(len(mesh["holes"]), 1)

            # Verify ENIG gold metalness > 200 exists in MRHA & drill alpha cutout == 0 exists
            from PIL import Image

            mrha_arr = np.array(Image.open(assets / "F_mrha.png"))
            self.assertGreater(int(mrha_arr[:, :, 0].max()), 200, "ENIG gold metalness channel missing")
            self.assertEqual(int(mrha_arr[:, :, 3].min()), 0, "PTH drill alpha cutout missing")

            textures_b64 = {
                "B_albedo": stage.png_to_data_uri(assets / "B_albedo.png"),
                "B_mrha": stage.png_to_data_uri(assets / "B_mrha.png"),
                "F_albedo": stage.png_to_data_uri(assets / "F_albedo.png"),
                "F_mrha": stage.png_to_data_uri(assets / "F_mrha.png"),
                "B_cu": stage.png_to_data_uri(assets / "stack/B_cu.png"),
                "B_mask": stage.png_to_data_uri(assets / "stack/B_mask.png"),
                "B_silk": stage.png_to_data_uri(assets / "stack/B_silk.png"),
                "F_cu": stage.png_to_data_uri(assets / "stack/F_cu.png"),
                "F_mask": stage.png_to_data_uri(assets / "stack/F_mask.png"),
                "F_silk": stage.png_to_data_uri(assets / "stack/F_silk.png"),
            }
            html = stage.build_pbr_cockpit_html(
                title="Test PCB",
                subtitle="40x20mm",
                project_id="test-pcb-v1",
                mesh=mesh,
                components=[],
                textures_b64=textures_b64,
                embed_mode=True,
                full_url="https://example.com/cockpit",
            )
            self.assertIn("数字渲染预览 · 非实物签样", html)
            self.assertIn("fusion:cockpit:ready", html)
            self.assertIn("fusion:cockpit:command", html)
            self.assertIn("fusion:cockpit:openFull", html)
            self.assertIn('class="embed"', html)

    def test_glb_model_loader_and_stage_embedding(self) -> None:
        repo_root = Path(__file__).resolve().parents[2]
        xiao_glb = repo_root / "catalog/models/seeed/xiao-nrf52840/xiao-nrf52840.glb"
        if not xiao_glb.exists():
            self.skipTest("catalog xiao-nrf52840.glb not present")

        model = glb_loader.load_glb_for_stage(xiao_glb)
        self.assertGreater(model["tris"], 1000)
        self.assertGreaterEqual(len(model["submeshes"]), 4)
        self.assertAlmostEqual(model["bbox_zup_mm"][0], 22.48, delta=1.5)
        self.assertAlmostEqual(model["bbox_zup_mm"][1], 17.78, delta=1.5)

        html = stage.build_pbr_cockpit_html(
            title="Test GLB Stage",
            subtitle="XIAO nRF52840",
            project_id="test-glb-v1",
            mesh={
                "width_mm": 40.0,
                "height_mm": 20.0,
                "thickness_mm": 1.6,
                "center_mm": [0.0, 0.0],
                "pts": [[-20, -10], [20, -10], [20, 10], [-20, 10]],
                "tris": [[0, 1, 2], [0, 2, 3]],
                "holes": [],
            },
            components=[
                {
                    "ref": "U1",
                    "side": "F",
                    "x": 0.0,
                    "y": 0.0,
                    "rot": 0.0,
                    "w": 21.0,
                    "d": 17.5,
                    "h": 4.6,
                    "kind": "xiao",
                    "color": "#1e293b",
                    "step": 2,
                    "model_id": "xiao-nrf52840",
                    "model_rot": -90,
                }
            ],
            textures_b64={
                k: ""
                for k in (
                    "B_albedo", "B_mrha", "F_albedo", "F_mrha",
                    "B_cu", "B_mask", "B_silk", "F_cu", "F_mask", "F_silk",
                )
            },
            model_library={"xiao-nrf52840": model},
            embed_mode=True,
        )
        self.assertGreaterEqual(model["pos_scale"], 1000.0)
        self.assertIn("xiao-nrf52840", html)
        self.assertIn("drawIndexedSol", html)
        self.assertIn("gl.enable(gl.CULL_FACE)", html)


if __name__ == "__main__":
    unittest.main()
