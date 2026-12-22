#!/usr/bin/env python3
"""Unit tests for KiCad 9/10/11 3-tier headless backend in tools/fab_gates/kicad_gate.py."""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.fab_gates import kicad_gate


class TestKicadGateHeadlessTiers(unittest.TestCase):
    def test_detect_kicad_version_parses_semver(self) -> None:
        fake = subprocess.CompletedProcess(["kicad-cli", "--version"], 0, stdout="10.0.7\n", stderr="")
        with mock.patch.object(kicad_gate.subprocess, "run", return_value=fake):
            raw, tup = kicad_gate.detect_kicad_version("/usr/bin/kicad-cli")
        self.assertEqual(raw, "10.0.7")
        self.assertEqual(tup, (10, 0, 7))

    def test_refill_zones_tier_kicad11_without_kipy_falls_back_gracefully(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pcb = Path(td) / "b.kicad_pcb"
            pcb.write_text("(kicad_pcb)\n", encoding="utf-8")
            with mock.patch.object(
                kicad_gate,
                "probe_kipy_headless",
                return_value={"installed": False, "version": None, "supports_headless_ipc": False},
            ):
                backend, info = kicad_gate.refill_zones_headless(pcb, "/usr/bin/kicad-cli", kicad_major=11)
        self.assertEqual(backend, "cli_refill_only")
        self.assertEqual(info, "kicad11_no_kipy_0.9+")

    def test_refill_zones_tier_kicad10_without_swig_falls_back_gracefully(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pcb = Path(td) / "b.kicad_pcb"
            pcb.write_text("(kicad_pcb)\n", encoding="utf-8")
            with mock.patch.object(kicad_gate, "find_kicad_python", return_value=None):
                backend, info = kicad_gate.refill_zones_headless(pcb, "/usr/bin/kicad-cli", kicad_major=10)
        self.assertEqual(backend, "cli_refill_only")
        self.assertEqual(info, "no_swig_python")

    def test_run_kicad_gate_passes_refill_zones_flag_to_drc(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            pcb = Path(td) / "b.kicad_pcb"
            pcb.write_text('(kicad_pcb (segment (start 0 0) (end 10 0) (layer "F.Cu")))\n', encoding="utf-8")
            captured_cmds: list[list[str]] = []

            def fake_run(cmd, **_kwargs):
                captured_cmds.append(list(cmd))
                if "--output" in cmd:
                    out_p = Path(cmd[cmd.index("--output") + 1])
                    out_p.write_text('{"violations": [], "unconnected_items": []}', encoding="utf-8")
                return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

            with mock.patch.object(kicad_gate, "find_kicad_cli", return_value="/fake/kicad-cli"), \
                 mock.patch.object(kicad_gate, "detect_kicad_version", return_value=("10.0.7", (10, 0, 7))), \
                 mock.patch.object(kicad_gate, "refill_zones_headless", return_value=("cli_refill_only", "no_swig_python")), \
                 mock.patch.object(kicad_gate.subprocess, "run", side_effect=fake_run):
                res = kicad_gate.run_kicad_gate(pcb, refill_zones=True)

        self.assertEqual(res["status"], "PASS")
        self.assertEqual(res["kicad_version"], "10.0.7")
        self.assertEqual(res["zone_fill_backend"], "cli_refill_only")
        self.assertTrue(any("--refill-zones" in c for c in captured_cmds))


if __name__ == "__main__":
    unittest.main()
