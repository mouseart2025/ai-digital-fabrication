"""Unit tests for tools/fab_models/build_proxy_glb.py (`seeed-proxy-spec/v1`)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.fab_models.build_proxy_glb import build_proxy_glb


class TestBuildProxyGlb(unittest.TestCase):
    def test_grove_1x1_front_socket_and_dome(self) -> None:
        spec = {
            "schema": "seeed-proxy-spec/v1",
            "sku": "101020741",
            "slug": "grove-mini-pir-test",
            "name": "Grove - Mini PIR Motion Sensor (GD)",
            "board_base": "grove_1x1",
            "pcb_color": "seeed_blue",
            "weight_net_g": 8.0,
            "active_face": {"axis": "+Z", "kind": "ir_fresnel_dome", "keep_unobstructed": True},
            "connectors": [
                {"id": "GROVE_4P", "type": "HY2.0-4P-vertical", "face": "front", "local_xy_mm": [-6.0, 0.0], "axis": "+Z"}
            ],
            "components": [
                {"kind": "fresnel_dome", "face": "front", "local_xy_mm": [2.6, 0.0], "diameter_mm": 10.5, "height_mm": 10.4}
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            res = build_proxy_glb(spec, Path(td))
            glb_p = Path(res["glb_path"])
            meta_p = Path(res["meta_path"])
            self.assertTrue(glb_p.is_file())
            self.assertTrue(meta_p.is_file())
            self.assertEqual(glb_p.read_bytes()[:4], b"glTF")
            self.assertAlmostEqual(res["bbox_zup_mm"][0], 20.0, delta=0.5)
            self.assertAlmostEqual(res["bbox_zup_mm"][1], 24.0, delta=0.5)
            self.assertAlmostEqual(res["bbox_zup_mm"][2], 12.0, delta=0.5)

            meta = json.loads(meta_p.read_text(encoding="utf-8"))
            self.assertEqual(meta["evidence_level"], "E1_photo_proxy")
            self.assertEqual(meta["weight_net_g"], 8.0)
            self.assertEqual(len(meta["ports"]), 1)
            self.assertEqual(meta["ports"][0]["id"], "GROVE_4P")
            self.assertEqual(meta["ports"][0]["axis"], "+Z")

    def test_grove_1x2_rear_socket_screen_and_button(self) -> None:
        spec = {
            "schema": "seeed-proxy-spec/v1",
            "sku": "104020111",
            "slug": "grove-screen-test",
            "name": "Grove Screen Test",
            "board_base": "grove_1x2",
            "pcb_color": "seeed_blue",
            "weight_net_g": 11.2,
            "connectors": [
                {"id": "GROVE_I2C", "type": "HY2.0-4P-vertical", "face": "rear", "local_xy_mm": [-14.0, 0.0], "axis": "-Z"}
            ],
            "components": [
                {"kind": "screen", "face": "front", "local_xy_mm": [0.0, 0.0], "size_xy_mm": [32.0, 16.0], "height_mm": 2.4},
                {"kind": "button", "face": "front", "local_xy_mm": [15.0, 0.0], "diameter_mm": 6.0, "height_mm": 4.0, "cap_color": "blue"},
            ],
        }
        with tempfile.TemporaryDirectory() as td:
            res = build_proxy_glb(spec, Path(td))
            self.assertGreater(res["glb_tris"], 100)
            self.assertEqual(res["ports"][0]["axis"], "-Z")
            self.assertLess(res["ports"][0]["pos_mm"][2], 0.0)


if __name__ == "__main__":
    unittest.main()
