#!/usr/bin/env python3
"""Unit tests for tools/fab_pcb/compile_electronics.py (fab-electronics/v1 & SCH-PCB-01)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.fab_pcb.compile_electronics import (
    SCHEMA_VERSION,
    check_netlist_parity,
    compile_electronics_manifest,
    main,
)


def _sample_manifest() -> dict:
    return {
        "schema": SCHEMA_VERSION,
        "name": "demo_carrier",
        "title": "Demo Carrier Board",
        "rev": "1.0",
        "board": {"shape": "rect", "width_mm": 50, "height_mm": 40, "cx": 100, "cy": 100},
        "rules": {"trace_width_mm": 0.30, "clearance_mm": 0.25, "power_width_mm": 0.50},
        "components": [
            {
                "ref": "J1",
                "type": "HDR_1x3",
                "value": "SENSOR_HDR",
                "pins": [
                    {"num": "1", "name": "3V3", "net": "3V3"},
                    {"num": "2", "name": "SIG", "net": "SIG_A"},
                    {"num": "3", "name": "GND", "net": "GND"},
                ],
                "pcb": {"x": 85.0, "y": 100.0, "rot": 0},
                "sch": {"col": 0},
            },
            {
                "ref": "R1",
                "type": "R_0805",
                "value": "10k",
                "lcsc": "C17414",
                "pins": [
                    {"num": "1", "name": "A", "net": "SIG_A"},
                    {"num": "2", "name": "B", "net": "3V3"},
                ],
                "pcb": {"x": 105.0, "y": 100.0, "rot": 0},
            },
            {
                "ref": "H1",
                "type": "MOUNT_M3",
                "value": "M3",
                "pins": [],
                "pcb": {"x": 79.0, "y": 84.0},
            },
        ],
    }


class TestCompileElectronics(unittest.TestCase):
    def test_compile_and_parity_pass(self) -> None:
        sch, pcb = compile_electronics_manifest(_sample_manifest())
        # Mechanical MOUNT_M3 excluded from schematic but retained in PCB
        self.assertEqual([c["ref"] for c in sch["components"]], ["J1", "R1"])
        self.assertEqual([c["ref"] for c in pcb["components"]], ["J1", "R1", "H1"])
        # Normalized aliases
        self.assertEqual(pcb["board"]["width"], 50)
        self.assertEqual(pcb["rules"]["signal_width"], 0.30)
        self.assertEqual(pcb["components"][1]["lcsc"], "C17414")
        # Power pins on J1 auto-routed to right, signal to left
        j1_sch = sch["components"][0]
        self.assertEqual([p["name"] for p in j1_sch["left_pins"]], ["SIG"])
        self.assertEqual([p["name"] for p in j1_sch["right_pins"]], ["3V3", "GND"])
        # Parity check must PASS
        res = check_netlist_parity(sch, pcb)
        self.assertEqual(res["status"], "PASS")
        self.assertEqual(res["checked_components"], 2)
        self.assertEqual(res["checked_pins"], 5)

    def test_parity_detects_net_mismatch_and_missing_ref(self) -> None:
        sch, pcb = compile_electronics_manifest(_sample_manifest())
        # Introduce a pin net drift on R1 pin 1
        pcb["components"][1]["pins"]["1"] = "WRONG_NET"
        # Add an orphan electrical component in PCB
        pcb["components"].append({"ref": "C1", "type": "C_0805", "x": 110, "y": 100, "pins": {"1": "3V3", "2": "GND"}})

        res = check_netlist_parity(sch, pcb)
        self.assertEqual(res["status"], "FAIL")
        self.assertEqual(res["missing_in_sch"], ["C1"])
        self.assertTrue(any("R1.pin 1" in m for m in res["mismatches"]))

    def test_duplicate_ref_rejected(self) -> None:
        m = _sample_manifest()
        m["components"].append(dict(m["components"][1]))
        with self.assertRaises(ValueError):
            compile_electronics_manifest(m)

    def test_cli_end_to_end_with_build_skip_kicad(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            src = td_path / "electronics-manifest.json"
            src.write_text(json.dumps(_sample_manifest()), encoding="utf-8")
            out_dir = td_path / "out"
            rc = main([str(src), "-o", str(out_dir), "--build", "--skip-kicad"])
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "schematic-manifest.json").is_file())
            self.assertTrue((out_dir / "pcb-manifest.json").is_file())
            self.assertTrue((out_dir / "demo_carrier.kicad_sch").is_file())
            self.assertTrue((out_dir / "demo_carrier.kicad_pcb").is_file())

            # Standalone --check-parity CLI
            rc2 = main(["--check-parity", str(out_dir / "schematic-manifest.json"), str(out_dir / "pcb-manifest.json")])
            self.assertEqual(rc2, 0)


if __name__ == "__main__":
    unittest.main()
