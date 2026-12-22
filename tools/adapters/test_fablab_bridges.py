#!/usr/bin/env python3
"""Unit tests for FabLab-Full optional adapter bridges (ngspice_cli, vpype_cli, sculta_cli)."""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.adapters.ngspice_cli.bridge import NgspiceBridge, parse_ngspice_log
from tools.adapters.registry import discover_adapters
from tools.adapters.sculta_cli.bridge import ScultaAdapterBridge
from tools.adapters.vpype_cli.bridge import VpypeBridge, analyze_svg_paths


class TestFablabBridges(unittest.TestCase):
    def test_all_adapters_have_skill_md_and_valid_manifests(self) -> None:
        adapters = discover_adapters()
        self.assertGreaterEqual(len(adapters), 7)
        for a in adapters:
            self.assertEqual(a["_validation_errors"], [], f"Invalid manifest: {a['id']}")
            self.assertTrue(a["_has_skill_md"], f"Missing SKILL.md for adapter: {a['id']}")

    def test_ngspice_log_parser(self) -> None:
        sample = """
        v(vcc) 5.00000e+00
        v(vout) 3.30120e+00
        v_ripple = 1.25000e-02
        i_peak = 0.452
        Warning: singular matrix check passed
        """
        m = parse_ngspice_log(sample)
        self.assertAlmostEqual(m.operating_point_v["vcc"], 5.0, places=3)
        self.assertAlmostEqual(m.operating_point_v["vout"], 3.3012, places=4)
        self.assertAlmostEqual(m.measurements["v_ripple"], 0.0125, places=5)
        self.assertAlmostEqual(m.measurements["i_peak"], 0.452, places=3)
        self.assertEqual(m.error_lines, [])
        self.assertEqual(len(m.warning_lines), 1)

    def test_ngspice_read_only_and_mocked_run_and_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            net = Path(td) / "divider.cir"
            net.write_text("* test divider\nV1 in 0 5\nR1 in out 1k\nR2 out 0 2k\n.op\n.end\n", encoding="utf-8")
            out_log = Path(td) / "out.log"

            # Read-only default blocks workspace output log without allow_write=True
            bridge_ro = NgspiceBridge(binary="/fake/ngspice", read_only_default=True)
            blocked = bridge_ro.run_batch(net, output_log_path=out_log, allow_write=False)
            self.assertFalse(blocked.ok)
            self.assertIn("read_only_default", blocked.error or "")

            # Mocked subprocess success
            def fake_runner(cmd, capture_output=True, text=True, timeout=60):
                return subprocess.CompletedProcess(cmd, 0, stdout="v(out) 3.3333\nv_div = 3.3333\n", stderr="")

            audit = Path(td) / "audit.jsonl"
            bridge_ok = NgspiceBridge(binary="/fake/ngspice", audit_log_path=audit, runner=fake_runner)
            res = bridge_ok.run_batch(net)
            self.assertTrue(res.ok)
            self.assertEqual(res.source, "ngspice_cli")
            self.assertAlmostEqual(res.metrics.measurements["v_div"], 3.3333, places=4)
            self.assertTrue(audit.is_file())

            # Graceful fallback when binary is absent
            with mock.patch("tools.adapters.ngspice_cli.bridge.probe_ngspice_cli") as m_probe:
                m_probe.return_value = mock.Mock(available=False, binary=None)
                fb = NgspiceBridge().run_batch(net, allow_fallback=True)
                self.assertTrue(fb.ok)
                self.assertTrue(fb.fallback_used)
                self.assertEqual(fb.source, "fallback_static_erc")

    def test_vpype_read_only_and_mocked_optimize_and_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            svg_in = Path(td) / "panel.svg"
            svg_in.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="50mm">'
                '<line x1="0" y1="0" x2="10" y2="0"/>'
                '<line x1="10" y1="0" x2="20" y2="0"/>'
                '<rect x="5" y="5" width="10" height="10"/>'
                "</svg>",
                encoding="utf-8",
            )
            stats = analyze_svg_paths(svg_in)
            self.assertEqual(stats.element_count, 3)

            svg_out = Path(td) / "panel-opt.svg"
            blocked = VpypeBridge(binary="/fake/vpype", read_only_default=True).optimize_svg(
                svg_in, output_svg=svg_out, allow_write=False
            )
            self.assertFalse(blocked.ok)
            self.assertIn("read_only_default", blocked.error or "")

            def fake_vpype(cmd, capture_output=True, text=True, timeout=60):
                target = Path(cmd[-1])
                target.write_text(
                    '<svg xmlns="http://www.w3.org/2000/svg" width="100mm" height="50mm">'
                    '<path d="M 0 0 L 20 0"/><rect x="5" y="5" width="10" height="10"/></svg>',
                    encoding="utf-8",
                )
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

            res = VpypeBridge(binary="/fake/vpype", runner=fake_vpype).optimize_svg(
                svg_in, output_svg=svg_out, allow_write=True
            )
            self.assertTrue(res.ok)
            self.assertEqual(res.source, "vpype_cli")
            self.assertEqual(res.before.element_count, 3)
            self.assertEqual(res.after.element_count, 2)
            self.assertTrue(svg_out.is_file())

            with mock.patch("tools.adapters.vpype_cli.bridge.probe_vpype_cli") as m_probe:
                m_probe.return_value = mock.Mock(available=False, binary=None)
                fb = VpypeBridge().optimize_svg(svg_in, allow_fallback=True)
                self.assertTrue(fb.ok)
                self.assertTrue(fb.fallback_used)
                self.assertEqual(fb.source, "fallback_svg_audit")

    def test_sculta_adapter_read_only_and_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sc = Path(td) / "box.sculta"
            sc.write_text('units("mm")\nbox = cube(10, 10, 10)\n', encoding="utf-8")
            out_step = Path(td) / "box.step"

            blocked = ScultaAdapterBridge(binary="/fake/sculta", read_only_default=True).eval_file(
                sc, outputs=[out_step], allow_write=False
            )
            self.assertFalse(blocked.ok)
            self.assertIn("read_only_default", blocked.error or "")

            with mock.patch("tools.adapters.sculta_cli.bridge.probe_sculta_cli") as m_probe:
                m_probe.return_value = mock.Mock(available=False, binary=None)
                fb = ScultaAdapterBridge().eval_file(sc, allow_fallback=True)
                self.assertTrue(fb.ok)
                self.assertTrue(fb.fallback_used)
                self.assertEqual(fb.source, "fallback_manifold_csg")


if __name__ == "__main__":
    unittest.main()
