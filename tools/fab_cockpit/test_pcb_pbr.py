#!/usr/bin/env python3
"""Unit tests for generic Gerber -> 4-channel PBR & WebGL 1.0 Exploded Stack engine."""

from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np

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


if __name__ == "__main__":
    unittest.main()
