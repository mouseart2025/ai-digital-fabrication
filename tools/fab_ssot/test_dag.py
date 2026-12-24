#!/usr/bin/env python3
"""Unit tests for tools/fab_ssot/dag.py (PRD v0.4 · Gate C)."""

from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.fab_ssot.dag import SSOTDagEngine, SSOTState, validate_semantic_datums  # noqa: E402


def _base_spec() -> dict:
    return {
        "title": "Desk Break Semaphore",
        "skeleton": {"variant_id": "A_angled_terminal", "w_mm": 96.0, "d_mm": 72.0, "h_mm": 100.0},
        "appearance": {"color": "#E07A22", "cmf": "matte_pla", "corner_radius_mm": 4.0},
        "interfaces": {"usbc_orientation": "+x", "grove_count": 2},
        "instances": [{"id": "btn_1", "kind": "tact_switch_6x6"}],
        "datums": {"front_bezel.center": [0, 36, 55], "rear_wall.usbc": [0, -36, 12]},
        "electronics": {"mcu": "xiao-esp32c6", "bus_assignments": {"i2c": ["oled_1"]}},
        "pcb": {"layers": 2},
        "firmware": {"framework": "arduino"},
        "manufacturing": {"printer_profile": "bambu_a1_pla_04"},
    }


class TestSSOTDagEngine(unittest.TestCase):
    def test_color_change_reuses_cad_pcb_firmware_and_keeps_e3_valid(self) -> None:
        engine = SSOTDagEngine()
        spec = _base_spec()
        state, plan1, _ = engine.execute_build(spec)
        self.assertEqual(len(plan1.cache_hit_nodes), 0)
        state = engine.record_e3_verified(state)
        self.assertEqual(state.e3_status, "valid")

        # Edit appearance color only
        spec2 = copy.deepcopy(spec)
        spec2["appearance"]["color"] = "#2A9D8F"
        state2, plan2, _ = engine.execute_build(spec2, prev_state=state)
        self.assertEqual(set(plan2.recompute_nodes), {"concept_render", "cockpit"})
        self.assertIn("pcb", plan2.cache_hit_nodes)
        self.assertIn("firmware", plan2.cache_hit_nodes)
        self.assertEqual(state2.recompute_counts["pcb"], 1)
        self.assertEqual(state2.recompute_counts["firmware"], 1)
        self.assertEqual(state2.e3_status, "valid")

    def test_corner_radius_change_marks_e3_stale_without_rebuilding_firmware(self) -> None:
        engine = SSOTDagEngine()
        spec = _base_spec()
        state, _, _ = engine.execute_build(spec)
        state = engine.record_e3_verified(state)

        spec2 = copy.deepcopy(spec)
        spec2["appearance"]["corner_radius_mm"] = 8.0
        state2, plan2, _ = engine.execute_build(spec2, prev_state=state)
        self.assertIn("l3_shell", plan2.recompute_nodes)
        self.assertIn("dfm_gate", plan2.recompute_nodes)
        self.assertIn("firmware", plan2.cache_hit_nodes)
        self.assertIn("pcb", plan2.cache_hit_nodes)
        self.assertEqual(state2.e3_status, "stale")

    def test_instance_count_change_cascades_full_stack(self) -> None:
        engine = SSOTDagEngine()
        spec = _base_spec()
        state, _, _ = engine.execute_build(spec)
        spec2 = copy.deepcopy(spec)
        spec2["instances"].append({"id": "btn_2", "kind": "tact_switch_6x6"})
        _, plan2, _ = engine.execute_build(spec2, prev_state=state)
        for node in ("l2_islands", "pinmap", "wiring", "pcb", "firmware", "cockpit"):
            self.assertIn(node, plan2.recompute_nodes)

    def test_state_roundtrip_json_dict(self) -> None:
        engine = SSOTDagEngine()
        state, _, _ = engine.execute_build(_base_spec())
        restored = SSOTState.from_dict(state.to_dict())
        self.assertEqual(restored.revision, state.revision)
        self.assertEqual(restored.node_hashes, state.node_hashes)

    def test_semantic_datum_validator_rejects_raw_brep_face_indices(self) -> None:
        datums = {"front_bezel.center": [0, 0, 50], "rear_wall.usbc": [0, -30, 10]}
        self.assertEqual(
            validate_semantic_datums(datums, [{"id": "oled_1", "datum": "front_bezel.center"}]),
            [],
        )
        errs = validate_semantic_datums(datums, [{"id": "oled_1", "datum": "face_42"}])
        self.assertEqual(len(errs), 1)
        self.assertIn("DATUM-02", errs[0])


if __name__ == "__main__":
    unittest.main()
