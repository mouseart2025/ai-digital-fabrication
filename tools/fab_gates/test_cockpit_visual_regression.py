#!/usr/bin/env python3
"""Unit tests for tools/fab_gates/cockpit_visual_regression.py (V1-V6 invariants)."""

from __future__ import annotations

import builtins
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.fab_gates.cockpit_visual_regression import (
    detect_rect_overlaps,
    evaluate_contrast_samples,
    evaluate_dom_snapshot,
    filter_webgl_console_errors,
    run_cockpit_visual_regression,
    wcag_contrast_ratio,
)


class TestCockpitVisualRegression(unittest.TestCase):
    def test_webgl_console_error_filtering(self) -> None:
        errs = [
            "WARNING: WEBGL_debug_renderer_info is deprecated",
            "SwiftShader fallback active",
            "TypeError: Cannot read properties of undefined (reading 'geometry')",
        ]
        kept = filter_webgl_console_errors(errs)
        self.assertEqual(len(kept), 1)
        self.assertIn("TypeError", kept[0])

    def test_wcag_contrast_ratio_and_samples(self) -> None:
        self.assertAlmostEqual(wcag_contrast_ratio((0, 0, 0), (255, 255, 255)), 21.0, places=1)
        ok_res = evaluate_contrast_samples([
            {"label": "Heading", "fg": "rgb(240, 244, 248)", "bg": "rgb(15, 23, 42)", "large_or_ui": True},
        ])
        self.assertEqual(ok_res["status"], "PASS")

        bad_res = evaluate_contrast_samples([
            {"label": "LowContrast", "fg": "rgb(120, 120, 120)", "bg": "rgb(140, 140, 140)", "large_or_ui": False},
        ])
        self.assertEqual(bad_res["status"], "FAIL")
        self.assertEqual(len(bad_res["failures"]), 1)

    def test_hud_rect_overlap_detection(self) -> None:
        # Non-overlapping stacked cards pass
        clean = [
            {"id": "card_a", "x": 16, "y": 60, "w": 240, "h": 120},
            {"id": "card_b", "x": 16, "y": 192, "w": 240, "h": 120},
        ]
        self.assertEqual(detect_rect_overlaps(clean), [])

        # Colliding cards fail
        colliding = [
            {"id": "card_a", "x": 16, "y": 60, "w": 240, "h": 120},
            {"id": "card_b", "x": 100, "y": 120, "w": 240, "h": 120},
        ]
        overlaps = detect_rect_overlaps(colliding)
        self.assertEqual(len(overlaps), 1)
        self.assertGreater(overlaps[0]["overlap_px2"], 16.0)

    def test_evaluate_dom_snapshot_pass_and_fail(self) -> None:
        good_snap = {
            "console_errors": ["WEBGL_debug_renderer_info notice"],
            "scroll_width": 1440,
            "inner_width": 1440,
            "canvas": {"present": True, "width": 1000, "height": 700},
            "clipped_buttons": [],
            "hud_rects": [{"id": "hud1", "x": 10, "y": 10, "w": 200, "h": 80}],
            "contrast_samples": [{"label": "btn", "fg": "rgb(255,255,255)", "bg": "rgb(15,23,42)", "large_or_ui": True}],
            "kinematics": {"sliders_tested": 2, "errors_after_drag": []},
        }
        res_ok = evaluate_dom_snapshot(good_snap, png_info={"non_blank": True, "std_dev": 24.5})
        self.assertEqual(res_ok["status"], "PASS")

        bad_snap = dict(good_snap, clipped_buttons=["Export STL"])
        res_bad = evaluate_dom_snapshot(bad_snap, png_info={"non_blank": False, "std_dev": 0.0})
        self.assertEqual(res_bad["status"], "FAIL")
        self.assertEqual(res_bad["invariants"]["V2_WEBGL_NONBLANK"]["status"], "FAIL")
        self.assertEqual(res_bad["invariants"]["V3_NO_OVERFLOW_CLIPPING"]["status"], "FAIL")

    def test_graceful_skip_when_playwright_not_installed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            html = Path(td) / "index.html"
            html.write_text("<html><body><canvas></canvas></body></html>", encoding="utf-8")
            real_import = builtins.__import__

            def fake_import(name, *args, **kwargs):
                if name.startswith("playwright"):
                    raise ImportError("No module named 'playwright'")
                return real_import(name, *args, **kwargs)

            with mock.patch.object(builtins, "__import__", side_effect=fake_import):
                res = run_cockpit_visual_regression(html)
            self.assertEqual(res["status"], "SKIPPED_NO_PLAYWRIGHT")


if __name__ == "__main__":
    unittest.main()
