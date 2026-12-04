#!/usr/bin/env python3
"""Zero-dependency validator for Mechanical Mimosa Platform & Variant JSON files.

Validates:
1. Required fields, types, and pin-conflict rules for the read-only platform.
2. Cross-field constraints between genome and platform:
   - Overall morphology fits within platform.limits.max_envelope_mm
   - pushrod_stroke_mm <= platform.mechanics.max_pushrod_stroke_mm
   - hinge_clearance_mm >= platform.mechanics.min_hinge_clearance_mm
   - Laser-cut petal_thickness_mm matches sheet_thickness_mm; 3D-printed >= print_min_wall_mm
   - Every state's servo_target_deg within [min_servo_angle_deg, max_servo_angle_deg]
   - Every state's servo_speed_deg_per_s <= max_servo_speed_deg_per_s
   - Every state's led_brightness_pct <= max_led_brightness_pct
   - Behavior has >= 4 states, hysteresis_s >= 0.5, all states reachable from initial_state
   - Transitions reference real platform input_channels and >= 2 distinct input channels participate
   - Acceptance continuous_run_minutes >= platform.limits.min_continuous_run_minutes

Usage:
    python3 projects/01-fab-genome/generators/validate_genome.py
"""

from __future__ import annotations

import json
import sys
from collections import deque
from pathlib import Path

GENOMES_DIR = Path(__file__).resolve().parent.parent / "genomes"


def validate_platform(platform: dict) -> list[str]:
    errs: list[str] = []
    for key in ("schema_version", "platform_id", "status", "hardware_map", "mechanics", "electronics", "fabrication", "limits"):
        if key not in platform:
            errs.append(f"platform missing required key: {key}")
    if errs:
        return errs

    hw = platform["hardware_map"]
    if len(hw.get("inputs", [])) < 2:
        errs.append("platform must define at least 2 input channels")
    if len(hw.get("outputs", [])) < 2:
        errs.append("platform must define at least 2 output channels")

    reserved = {r["pin"] for r in hw.get("reserved_pins", [])}
    usable = set(hw.get("mcu", {}).get("usable_gpios", []))
    used_non_shared: dict[str, str] = {}

    for ch in hw.get("inputs", []) + hw.get("outputs", []):
        for pin in ch.get("pins", []):
            if pin not in usable:
                errs.append(f"channel {ch['channel_id']} uses unknown pin {pin}")
            if pin in reserved:
                errs.append(f"channel {ch['channel_id']} uses reserved pin {pin}")
            if ch.get("interface") != "i2c":
                if pin in used_non_shared:
                    errs.append(f"pin conflict on {pin}: {used_non_shared[pin]} vs {ch['channel_id']}")
                used_non_shared[pin] = ch["channel_id"]

    return errs


def validate_genome(genome: dict, platform: dict) -> list[str]:
    errs: list[str] = []
    for key in ("schema_version", "platform_ref", "identity", "personality", "morphology", "behavior", "acceptance"):
        if key not in genome:
            errs.append(f"missing required key: {key}")
    if errs:
        return errs

    if genome["platform_ref"] != platform["platform_id"]:
        errs.append(f"platform_ref '{genome['platform_ref']}' != '{platform['platform_id']}'")

    limits = platform["limits"]
    fab = platform["fabrication"]
    mech = platform["mechanics"]
    morph = genome["morphology"]

    overall = morph.get("overall_mm", [])
    max_env = limits["max_envelope_mm"]
    if len(overall) != 3:
        errs.append("morphology.overall_mm must be [x, y, z]")
    else:
        for axis, val, lim in zip(("X", "Y", "Z"), overall, max_env):
            if val > lim:
                errs.append(f"morphology {axis}={val}mm exceeds platform max_envelope {lim}mm")

    if morph.get("pushrod_stroke_mm", 0) > mech["max_pushrod_stroke_mm"]:
        errs.append(
            f"morphology.pushrod_stroke_mm={morph.get('pushrod_stroke_mm')}mm exceeds platform max_pushrod_stroke_mm={mech['max_pushrod_stroke_mm']}mm"
        )
    if morph.get("hinge_clearance_mm", 0) < mech["min_hinge_clearance_mm"]:
        errs.append(
            f"morphology.hinge_clearance_mm={morph.get('hinge_clearance_mm')}mm < platform min_hinge_clearance_mm={mech['min_hinge_clearance_mm']}mm"
        )

    proc = morph.get("fabrication_process")
    thick = morph.get("petal_thickness_mm", 0)
    if proc == "laser_cutting":
        if abs(thick - fab["sheet_thickness_mm"]) > 0.5:
            errs.append(
                f"laser_cutting petal_thickness_mm={thick}mm deviates >0.5mm from sheet_thickness_mm={fab['sheet_thickness_mm']}mm"
            )
    elif proc == "3d_printing_translucent":
        if thick < fab["print_min_wall_mm"]:
            errs.append(
                f"3d_printing_translucent petal_thickness_mm={thick}mm < print_min_wall_mm={fab['print_min_wall_mm']}mm"
            )

    beh = genome["behavior"]
    if beh.get("hysteresis_s", 0) < 0.5:
        errs.append(f"behavior.hysteresis_s={beh.get('hysteresis_s')}s < minimum 0.5s")

    states = beh.get("states", [])
    if len(states) < 4:
        errs.append(f"behavior.states count={len(states)} < required minimum 4")

    state_ids = {s["id"] for s in states}
    if beh.get("initial_state") not in state_ids:
        errs.append(f"initial_state '{beh.get('initial_state')}' not in defined states")

    for st in states:
        ang = st["servo_target_deg"]
        if not (limits["min_servo_angle_deg"] <= ang <= limits["max_servo_angle_deg"]):
            errs.append(
                f"state '{st['id']}' servo_target_deg={ang} outside [{limits['min_servo_angle_deg']}, {limits['max_servo_angle_deg']}]"
            )
        spd = st["servo_speed_deg_per_s"]
        if spd > limits["max_servo_speed_deg_per_s"]:
            errs.append(
                f"state '{st['id']}' servo_speed_deg_per_s={spd} exceeds limit {limits['max_servo_speed_deg_per_s']}"
            )
        br = st["led_brightness_pct"]
        if br > limits["max_led_brightness_pct"]:
            errs.append(
                f"state '{st['id']}' led_brightness_pct={br}% exceeds limit {limits['max_led_brightness_pct']}%"
            )

    valid_inputs = {ch["channel_id"] for ch in platform["hardware_map"]["inputs"]}
    used_inputs: set[str] = set()
    adj: dict[str, list[str]] = {sid: [] for sid in state_ids}

    for tr in beh.get("transitions", []):
        if tr["from"] not in state_ids or tr["to"] not in state_ids:
            errs.append(f"transition {tr['from']}->{tr['to']} references undefined state")
        else:
            adj[tr["from"]].append(tr["to"])
        if tr["input_channel"] not in valid_inputs:
            errs.append(f"transition {tr['from']}->{tr['to']} uses unknown input_channel '{tr['input_channel']}'")
        else:
            used_inputs.add(tr["input_channel"])

    if len(used_inputs) < 2:
        errs.append(f"behavior transitions only use {len(used_inputs)} valid input channel(s); REQ-03 requires >= 2")

    if beh.get("initial_state") in state_ids:
        visited = {beh["initial_state"]}
        q = deque([beh["initial_state"]])
        while q:
            cur = q.popleft()
            for nxt in adj.get(cur, []):
                if nxt not in visited:
                    visited.add(nxt)
                    q.append(nxt)
        unreachable = sorted(state_ids - visited)
        if unreachable:
            errs.append(f"unreachable states from '{beh['initial_state']}': {', '.join(unreachable)}")

    acc = genome["acceptance"]
    if acc.get("continuous_run_minutes", 0) < limits["min_continuous_run_minutes"]:
        errs.append(
            f"acceptance.continuous_run_minutes={acc.get('continuous_run_minutes')} < platform minimum {limits['min_continuous_run_minutes']}"
        )
    if len(acc.get("required_observable_tests", [])) < 3:
        errs.append("acceptance.required_observable_tests must list at least 3 observable tests")

    return errs


def main() -> int:
    platform_path = GENOMES_DIR / "platform-v0.1.json"
    platform = json.loads(platform_path.read_text(encoding="utf-8"))
    p_errs = validate_platform(platform)
    print(f"[PLATFORM] {platform_path.name}: {'PASS' if not p_errs else 'FAIL'}")
    for e in p_errs:
        print(f"  - {e}")

    overall_ok = not p_errs
    for g_path in sorted(GENOMES_DIR.glob("genome-*.json")):
        genome = json.loads(g_path.read_text(encoding="utf-8"))
        g_errs = validate_genome(genome, platform)
        expect_invalid = "invalid" in g_path.name
        if expect_invalid:
            status = "PASS (expected rejection)" if g_errs else "FAIL (should have been rejected!)"
            if not g_errs:
                overall_ok = False
        else:
            status = "PASS" if not g_errs else "FAIL"
            if g_errs:
                overall_ok = False
        print(f"[GENOME]   {g_path.name}: {status} ({len(g_errs)} violation(s))")
        for e in g_errs:
            print(f"  - {e}")

    return 0 if overall_ok else 1


if __name__ == "__main__":
    sys.exit(main())
