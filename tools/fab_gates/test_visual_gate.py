#!/usr/bin/env python3
"""Unit tests for `tools/fab_gates/visual_gate.py` (pure stdlib, no browser required)."""

from __future__ import annotations

import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import visual_gate as vg


def _make_png(width: int, height: int, varied: bool) -> bytes:
    def _chunk(ctype: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    rows = bytearray()
    for y in range(height):
        rows.append(0)  # filter type 0
        for x in range(width):
            if varied:
                c = 240 if ((x // 10 + y // 10) % 2 == 0) else 20
            else:
                c = 255
            rows.extend((c, c, c))
    idat = zlib.compress(bytes(rows))
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


class TestVisualGate(unittest.TestCase):
    def test_analyze_png_nonblank_and_blank(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p_blank = Path(td) / "blank.png"
            p_blank.write_bytes(_make_png(120, 120, varied=False))
            r_blank = vg._analyze_png_nonblank(p_blank)
            self.assertTrue(r_blank["valid_png"])
            self.assertFalse(r_blank["non_blank"])

            p_ok = Path(td) / "ok.png"
            p_ok.write_bytes(_make_png(120, 120, varied=True))
            r_ok = vg._analyze_png_nonblank(p_ok)
            self.assertTrue(r_ok["valid_png"])
            self.assertTrue(r_ok["non_blank"])
            self.assertGreater(r_ok["std_dev"], 3.0)

            p_bad = Path(td) / "bad.png"
            p_bad.write_bytes(b"not a png")
            r_bad = vg._analyze_png_nonblank(p_bad)
            self.assertFalse(r_bad["valid_png"])

    def test_analyze_png_rejects_blank_center_viewport_with_edge_chrome(self) -> None:
        def _chunk(ctype: bytes, data: bytes) -> bytes:
            crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)

        w, h = 160, 120
        ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
        rows = bytearray()
        for y in range(h):
            rows.append(0)
            for x in range(w):
                # Subtle dark top header bar (top 10px) + uniform cream blank 3D canvas
                if y < 10:
                    rows.extend((180, 180, 180))
                else:
                    rows.extend((247, 246, 242))
        png = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(rows))) + _chunk(b"IEND", b"")
        with tempfile.TemporaryDirectory() as td:
            p_chrome = Path(td) / "blank_canvas.png"
            p_chrome.write_bytes(png)
            res = vg._analyze_png_nonblank(p_chrome)
            self.assertTrue(res["valid_png"])
            self.assertGreater(res["std_dev"], 3.0)
            self.assertLessEqual(res["center_std_dev"], 2.5)
            self.assertFalse(res["non_blank"])

    def test_visual_gate_missing_pcb_svg_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            (ws / "guide").mkdir()
            (ws / "guide" / "index.html").write_text("<html><body><canvas></canvas></body></html>", encoding="utf-8")
            with mock.patch.object(vg, "_find_chrome", return_value=None), mock.patch.object(
                vg, "_screenshot_cockpit_playwright", return_value=False
            ):
                rep = vg.run_visual_gate(ws)
            self.assertEqual(rep["status"], "FAIL")
            self.assertEqual(rep["shots"]["pcb_fcu"]["status"], "MISSING_SOURCE")

    def test_visual_gate_nan_svg_bug_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            (ws / "electronics" / "pcb").mkdir(parents=True)
            (ws / "guide").mkdir(parents=True)
            svg = '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200"><rect x="10" y="10" width="180" height="180" fill="#111"/></svg>'
            (ws / "electronics" / "pcb" / "board-fcu.svg").write_text(svg, encoding="utf-8")
            (ws / "guide" / "index.html").write_text(
                '<!-- fab-cockpit-builder:v1.5 --><html><body><canvas></canvas><svg><rect x="NaN" y="0" width="10" height="10"/></svg></body></html>',
                encoding="utf-8",
            )
            with mock.patch.object(vg, "_find_chrome", return_value=None), mock.patch.object(
                vg, "_screenshot_cockpit_playwright", return_value=False
            ), mock.patch.object(
                vg, "_render_svg_to_png", return_value="unavailable"
            ):
                rep = vg.run_visual_gate(ws)
            self.assertEqual(rep["status"], "FAIL")
            self.assertTrue(rep["cockpit_audit"]["has_nan_svg_bug"])

    def test_visual_gate_clean_workspace_writes_report(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            (ws / "electronics" / "pcb").mkdir(parents=True)
            (ws / "guide").mkdir(parents=True)
            svg = '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200"><rect x="10" y="10" width="180" height="180" fill="#0F766E"/></svg>'
            (ws / "electronics" / "pcb" / "board-fcu.svg").write_text(svg, encoding="utf-8")
            (ws / "guide" / "index.html").write_text(
                '<!-- fab-cockpit-builder:v1.5 --><html><body><canvas></canvas><svg><rect x="0" y="0" width="20" height="20"/></svg>F.Cu</body></html>',
                encoding="utf-8",
            )

            def _fake_render(_src: Path, out_png: Path, size: int = 1400) -> str:
                out_png.write_bytes(_make_png(120, 120, varied=True))
                return "mock"

            with mock.patch.object(vg, "_find_chrome", return_value=None), mock.patch.object(
                vg, "_screenshot_cockpit_playwright", return_value=False
            ), mock.patch.object(
                vg, "_render_svg_to_png", side_effect=_fake_render
            ):
                rep = vg.run_visual_gate(ws)
            self.assertEqual(rep["status"], "PASS", rep)
            self.assertTrue(rep["cockpit_audit"]["uses_standard_cockpit_builder"])
            self.assertTrue((ws / "guide" / "_qa_shots" / "visual_qa_report.json").is_file())

    def test_cockpit_screenshot_uri_anchors_to_3d_viewport(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "with_sec3d.html"
            p1.write_text('<section id="sec-3d"><div id="viewportGrid"><canvas id="cad3d"></canvas></div></section>', encoding="utf-8")
            self.assertTrue(vg._cockpit_screenshot_uri(p1).endswith("#sec-3d"))

            p2 = Path(td) / "legacy_vp.html"
            p2.write_text('<div id="viewportGrid"><canvas id="cad3d"></canvas></div>', encoding="utf-8")
            self.assertTrue(vg._cockpit_screenshot_uri(p2).endswith("#viewportGrid"))

            p3 = Path(td) / "plain.html"
            p3.write_text("<html><body>hello</body></html>", encoding="utf-8")
            self.assertEqual(vg._cockpit_screenshot_uri(p3), p3.as_uri())

    def test_cockpit_screenshot_prefers_playwright_over_chrome_cli(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            (ws / "guide").mkdir()
            (ws / "guide" / "index.html").write_text(
                '<html><body><section id="sec-3d"><canvas id="cad3d"></canvas></section></body></html>',
                encoding="utf-8",
            )
            calls: list[str] = []

            def _fake_pw(uri: str, out_png: Path) -> bool:
                calls.append(uri)
                out_png.write_bytes(_make_png(120, 120, varied=True))
                return True

            with mock.patch.object(vg, "_find_chrome", return_value="/usr/bin/fake-chrome"), mock.patch.object(
                vg, "_screenshot_cockpit_playwright", side_effect=_fake_pw
            ), mock.patch.object(vg.subprocess, "run", side_effect=AssertionError("chrome CLI should not run")):
                rep = vg.run_visual_gate(ws)
            self.assertEqual(rep["shots"]["cockpit_3d"]["status"], "PASS")
            self.assertEqual(rep["shots"]["cockpit_3d"]["backend"], "playwright-chromium-headless")
            self.assertTrue(calls and calls[0].endswith("#sec-3d"))
            self.assertTrue(rep["shots"]["cockpit_3d"]["non_blank"])

    def test_cockpit_screenshot_falls_back_to_chrome_cli(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            (ws / "guide").mkdir()
            (ws / "guide" / "index.html").write_text(
                '<html><body><section id="sec-3d"><canvas id="cad3d"></canvas></section></body></html>',
                encoding="utf-8",
            )

            def _fake_chrome_run(cmd, **_kw):
                out = next(a for a in cmd if a.startswith("--screenshot=")).split("=", 1)[1]
                Path(out).write_bytes(_make_png(120, 120, varied=True))
                return mock.Mock(returncode=0)

            with mock.patch.object(vg, "_find_chrome", return_value="/usr/bin/fake-chrome"), mock.patch.object(
                vg, "_screenshot_cockpit_playwright", return_value=False
            ), mock.patch.object(vg.subprocess, "run", side_effect=_fake_chrome_run) as run_mock:
                rep = vg.run_visual_gate(ws)
            run_mock.assert_called_once()
            self.assertEqual(rep["shots"]["cockpit_3d"]["status"], "PASS")
            self.assertEqual(rep["shots"]["cockpit_3d"]["backend"], "chrome-headless")

    def test_cockpit_screenshot_uses_playwright_even_without_system_chrome(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            (ws / "guide").mkdir()
            (ws / "guide" / "index.html").write_text(
                '<html><body><section id="sec-3d"><canvas id="cad3d"></canvas></section></body></html>',
                encoding="utf-8",
            )

            def _fake_pw(uri: str, out_png: Path) -> bool:
                out_png.write_bytes(_make_png(120, 120, varied=True))
                return True

            with mock.patch.object(vg, "_find_chrome", return_value=None), mock.patch.object(
                vg, "_screenshot_cockpit_playwright", side_effect=_fake_pw
            ):
                rep = vg.run_visual_gate(ws)
            self.assertEqual(rep["shots"]["cockpit_3d"]["status"], "PASS")
            self.assertEqual(rep["shots"]["cockpit_3d"]["backend"], "playwright-chromium-headless")

    def test_nested_pcb_discovery_direct_png_concept_and_chrome_svg_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            (ws / "electronics" / "pcb" / "main").mkdir(parents=True)
            (ws / "design").mkdir(parents=True)
            (ws / "guide").mkdir(parents=True)
            svg = '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200"><rect x="10" y="10" width="180" height="180" fill="#0F766E"/></svg>'
            (ws / "electronics" / "pcb" / "main" / "blueprint-top.svg").write_text(svg, encoding="utf-8")
            (ws / "design" / "demo-concept.png").write_bytes(_make_png(120, 120, varied=True))
            (ws / "guide" / "index.html").write_text(
                '<!-- fab-cockpit-builder:v1.5 --><html><body><canvas></canvas><svg><rect x="0" y="0" width="10" height="10"/></svg>F.Cu</body></html>',
                encoding="utf-8",
            )

            def _fake_chrome_svg(cmd, **_kw):
                out = next(a for a in cmd if a.startswith("--screenshot=")).split("=", 1)[1]
                Path(out).write_bytes(_make_png(120, 120, varied=True))
                return mock.Mock(returncode=0)

            with mock.patch.object(vg.shutil, "which", return_value=None), mock.patch.object(
                vg, "_find_chrome", return_value="/usr/bin/fake-chrome"
            ), mock.patch.object(
                vg, "_screenshot_cockpit_playwright", return_value=False
            ), mock.patch.object(vg.subprocess, "run", side_effect=_fake_chrome_svg):
                rep = vg.run_visual_gate(ws)

            self.assertEqual(rep["status"], "PASS", rep)
            self.assertEqual(rep["shots"]["pcb_fcu"]["backend"], "chrome-headless-svg")
            self.assertEqual(rep["shots"]["pcb_fcu"]["source"], "electronics/pcb/main/blueprint-top.svg")
            self.assertEqual(rep["shots"]["concept"]["status"], "PASS")
            self.assertEqual(rep["shots"]["concept"]["backend"], "direct-png")


if __name__ == "__main__":
    unittest.main()
