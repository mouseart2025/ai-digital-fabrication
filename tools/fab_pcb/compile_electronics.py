#!/usr/bin/env python3
"""Single-Source Electronics Manifest Compiler (`fab-electronics/v1`) & Netlist Parity Gate.

Eliminates schematic-vs-PCB pin/net drift by compiling one unified
`electronics-manifest.json` into synchronized:
  - `schematic-manifest.json` (for `tools/fab_sch/build_schematic.py`)
  - `pcb-manifest.json`       (for `tools/fab_pcb/build_pcb.py`)

Also provides the standalone `SCH-PCB-01` bidirectional netlist parity check
for both single-source and legacy dual-manifest projects.

Usage:
    python3 tools/fab_pcb/compile_electronics.py electronics-manifest.json -o out_dir/
    python3 tools/fab_pcb/compile_electronics.py electronics-manifest.json -o out_dir/ --build --skip-kicad
    python3 tools/fab_pcb/compile_electronics.py --check-parity schematic-manifest.json pcb-manifest.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

SCHEMA_VERSION = "fab-electronics/v1"

_POWER_NET_TOKENS = {
    "GND", "AGND", "DGND", "PGND", "VSS",
    "3V3", "3.3V", "5V", "5V0", "VBUS", "VCC", "VDD", "VIN", "VBAT", "VSYS", "12V", "24V",
}

_BOARD_KEY_ALIASES = {
    "width_mm": "width",
    "height_mm": "height",
    "diameter_mm": "diameter",
    "radius_mm": "radius",
    "thickness_mm": "thickness",
    "corner_radius_mm": "corner_radius",
}

_RULE_KEY_ALIASES = {
    "trace_width_mm": "signal_width",
    "signal_width_mm": "signal_width",
    "power_width_mm": "power_width",
    "clearance_mm": "clearance",
    "edge_clearance_mm": "edge_clearance",
    "via_size_mm": "via_size",
    "via_drill_mm": "via_drill",
}


def _norm_net(raw: Any) -> str:
    s = str(raw or "").strip()
    if s.upper() == "NC":
        return ""
    return s


def _is_mechanical_only(comp: dict[str, Any]) -> bool:
    fp_type = str(comp.get("type", "")).upper()
    if fp_type.startswith("MOUNT_") or fp_type.startswith("FIDUCIAL"):
        return True
    if comp.get("in_schematic") is False:
        return True
    sch_cfg = comp.get("sch") or {}
    if isinstance(sch_cfg, dict) and sch_cfg.get("exclude") is True:
        return True
    return False


def _normalize_pins(raw_pins: Any) -> list[dict[str, str]]:
    """Normalize component `pins` (list or dict) into a canonical list of {num, name, net, side}."""
    out: list[dict[str, str]] = []
    if isinstance(raw_pins, list):
        for p in raw_pins:
            if not isinstance(p, dict):
                continue
            num = str(p.get("num", "")).strip()
            if not num:
                continue
            out.append({
                "num": num,
                "name": str(p.get("name", num)).strip() or num,
                "net": _norm_net(p.get("net", "")),
                "side": str(p.get("side", "")).strip().lower(),
            })
    elif isinstance(raw_pins, dict):
        for k, v in raw_pins.items():
            num = str(k).strip()
            if not num:
                continue
            if isinstance(v, dict):
                out.append({
                    "num": num,
                    "name": str(v.get("name", num)).strip() or num,
                    "net": _norm_net(v.get("net", "")),
                    "side": str(v.get("side", "")).strip().lower(),
                })
            else:
                out.append({
                    "num": num,
                    "name": num,
                    "net": _norm_net(v),
                    "side": "",
                })
    return out


def _partition_sch_pins(pins: list[dict[str, str]]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Split normalized pins into (left_pins, right_pins) deterministically."""
    left: list[dict[str, str]] = []
    right: list[dict[str, str]] = []

    if all(p["side"] in ("left", "right") for p in pins) and pins:
        for p in pins:
            entry = {"num": p["num"], "name": p["name"], "net": p["net"] or "NC"}
            (left if p["side"] == "left" else right).append(entry)
        return left, right

    if len(pins) == 2 and all(not p["side"] for p in pins):
        return (
            [{"num": pins[0]["num"], "name": pins[0]["name"], "net": pins[0]["net"] or "NC"}],
            [{"num": pins[1]["num"], "name": pins[1]["name"], "net": pins[1]["net"] or "NC"}],
        )

    unassigned: list[dict[str, str]] = []
    for p in pins:
        entry = {"num": p["num"], "name": p["name"], "net": p["net"] or "NC"}
        if p["side"] == "left":
            left.append(entry)
        elif p["side"] == "right":
            right.append(entry)
        elif p["net"].upper() in _POWER_NET_TOKENS or p["name"].upper() in _POWER_NET_TOKENS:
            right.append(entry)
        else:
            unassigned.append(entry)

    # Balance remaining unassigned pins across left and right
    if unassigned:
        if not left and not right and len(unassigned) > 4:
            mid = (len(unassigned) + 1) // 2
            left.extend(unassigned[:mid])
            right.extend(unassigned[mid:])
        else:
            left.extend(unassigned)

    return left, right


def _normalize_dict_aliases(raw: dict[str, Any], aliases: dict[str, str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in raw.items():
        target = aliases.get(k, k)
        if target not in out:
            out[target] = v
    return out


def compile_electronics_manifest(manifest: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compile a `fab-electronics/v1` manifest into `(schematic_manifest, pcb_manifest)`."""
    schema = str(manifest.get("schema", SCHEMA_VERSION)).strip()
    if schema != SCHEMA_VERSION:
        raise ValueError(f"Unsupported schema '{schema}' (expected '{SCHEMA_VERSION}').")

    components = manifest.get("components")
    if not isinstance(components, list) or not components:
        raise ValueError("electronics-manifest.json requires a non-empty 'components' list.")

    seen_refs: set[str] = set()
    sch_components: list[dict[str, Any]] = []
    pcb_components: list[dict[str, Any]] = []

    for comp in components:
        ref = str(comp.get("ref", "")).strip()
        if not ref:
            raise ValueError("Every component must have a non-empty 'ref'.")
        if ref in seen_refs:
            raise ValueError(f"Duplicate component ref '{ref}' in electronics-manifest.json.")
        seen_refs.add(ref)

        fp_type = str(comp.get("type", "")).strip()
        if not fp_type:
            raise ValueError(f"Component '{ref}' is missing required 'type' (PCB footprint type).")
        val = str(comp.get("value", fp_type)).strip()
        norm_pins = _normalize_pins(comp.get("pins", []))

        # PCB entry
        pcb_cfg = comp.get("pcb") if isinstance(comp.get("pcb"), dict) else {}
        px = pcb_cfg.get("x", comp.get("x"))
        py = pcb_cfg.get("y", comp.get("y"))
        if px is None or py is None:
            raise ValueError(f"Component '{ref}' is missing PCB coordinates ('pcb.x'/'pcb.y' or 'x'/'y').")

        pcb_pins = {p["num"]: p["net"] for p in norm_pins if p["net"]}
        pcb_entry: dict[str, Any] = {
            "ref": ref,
            "type": fp_type,
            "value": val,
            "x": float(px),
            "y": float(py),
            "rot": float(pcb_cfg.get("rot", comp.get("rot", 0.0))),
            "pins": pcb_pins,
        }
        for opt_k in ("lcsc", "layer", "smt", "dnp", "jlcpcb_rot_offset", "custom_footprint"):
            if opt_k in pcb_cfg and pcb_cfg[opt_k] is not None:
                pcb_entry[opt_k] = pcb_cfg[opt_k]
            elif opt_k in comp and comp[opt_k] is not None:
                pcb_entry[opt_k] = comp[opt_k]
        pcb_components.append(pcb_entry)

        # Schematic entry (skip purely mechanical mounting holes / fiducials)
        if not _is_mechanical_only(comp):
            sch_cfg = comp.get("sch") if isinstance(comp.get("sch"), dict) else {}
            if "left_pins" in sch_cfg or "right_pins" in sch_cfg:
                left_pins = list(sch_cfg.get("left_pins") or [])
                right_pins = list(sch_cfg.get("right_pins") or [])
            else:
                left_pins, right_pins = _partition_sch_pins(norm_pins)

            sch_entry: dict[str, Any] = {
                "ref": ref,
                "value": val,
                "footprint": str(comp.get("footprint") or fp_type),
                "left_pins": left_pins,
                "right_pins": right_pins,
            }
            for opt_k in ("x", "y", "col", "width"):
                if opt_k in sch_cfg and sch_cfg[opt_k] is not None:
                    sch_entry[opt_k] = sch_cfg[opt_k]
            sch_components.append(sch_entry)

    sch_manifest: dict[str, Any] = {
        "title": str(manifest.get("title", manifest.get("name", "Hardware Schematic"))),
        "rev": str(manifest.get("rev", "v1.0")),
        "date": str(manifest.get("date", "2026-12-22")),
        "company": str(manifest.get("company", "Chaihuo Makerspace x Seeed Studio")),
        "paper": str(manifest.get("paper", "A4")),
        "components": sch_components,
    }
    if manifest.get("subtitle"):
        sch_manifest["subtitle"] = str(manifest["subtitle"])
    if manifest.get("notes"):
        sch_manifest["notes"] = list(manifest["notes"])

    raw_board = manifest.get("board")
    if not isinstance(raw_board, dict):
        raise ValueError("electronics-manifest.json requires a 'board' specification dict.")
    pcb_manifest: dict[str, Any] = {
        "name": str(manifest.get("name", "board")),
        "title": str(manifest.get("title", manifest.get("name", "BOARD"))),
        "board": _normalize_dict_aliases(raw_board, _BOARD_KEY_ALIASES),
        "rules": _normalize_dict_aliases(dict(manifest.get("rules") or {}), _RULE_KEY_ALIASES),
        "components": pcb_components,
    }
    for opt_top in ("silkscreen", "manual_routes", "manual_vias"):
        if manifest.get(opt_top):
            pcb_manifest[opt_top] = manifest[opt_top]

    return sch_manifest, pcb_manifest


def _extract_sch_netmap(sch_manifest: dict[str, Any]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for comp in sch_manifest.get("components", []):
        ref = str(comp.get("ref", "")).strip()
        if not ref:
            continue
        pin_map: dict[str, str] = {}
        for bucket in ("left_pins", "right_pins", "pins"):
            raw = comp.get(bucket) or []
            if isinstance(raw, list):
                for p in raw:
                    if not isinstance(p, dict):
                        continue
                    num = str(p.get("num", "")).strip()
                    net = _norm_net(p.get("net", ""))
                    if num and net:
                        pin_map[num] = net
        out[ref] = pin_map
    return out


def _extract_pcb_netmap(pcb_manifest: dict[str, Any]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for comp in pcb_manifest.get("components", []):
        ref = str(comp.get("ref", "")).strip()
        if not ref:
            continue
        pins_raw = comp.get("pins") or {}
        pin_map: dict[str, str] = {}
        if isinstance(pins_raw, dict):
            for k, v in pins_raw.items():
                num = str(k).strip()
                net = _norm_net(v)
                if num and net:
                    pin_map[num] = net
        # Skip purely mechanical PCB parts (e.g. MOUNT_M3) with zero electrical pins
        if not pin_map and _is_mechanical_only(comp):
            continue
        out[ref] = pin_map
    return out


def check_netlist_parity(
    sch_manifest: dict[str, Any],
    pcb_manifest: dict[str, Any],
) -> dict[str, Any]:
    """SCH-PCB-01: Verify schematic and PCB manifests have identical component refs & pin nets."""
    sch_map = _extract_sch_netmap(sch_manifest)
    pcb_map = _extract_pcb_netmap(pcb_manifest)

    mismatches: list[str] = []
    missing_in_pcb = sorted(set(sch_map) - set(pcb_map))
    missing_in_sch = sorted(set(pcb_map) - set(sch_map))

    for ref in missing_in_pcb:
        mismatches.append(f"SCH-PCB-01: component '{ref}' exists in schematic but is missing from PCB manifest.")
    for ref in missing_in_sch:
        mismatches.append(f"SCH-PCB-01: component '{ref}' exists in PCB manifest but is missing from schematic.")

    shared_refs = sorted(set(sch_map) & set(pcb_map))
    checked_pins = 0
    for ref in shared_refs:
        s_pins = sch_map[ref]
        p_pins = pcb_map[ref]
        all_pin_nums = sorted(set(s_pins) | set(p_pins), key=lambda x: (not x.isdigit(), int(x) if x.isdigit() else x))
        for pnum in all_pin_nums:
            checked_pins += 1
            s_net = s_pins.get(pnum, "")
            p_net = p_pins.get(pnum, "")
            if s_net != p_net:
                mismatches.append(
                    f"SCH-PCB-01 [{ref}.pin {pnum}]: schematic net '{s_net or 'NC'}' != PCB net '{p_net or 'NC'}'."
                )

    return {
        "rule": "SCH-PCB-01",
        "status": "PASS" if not mismatches else "FAIL",
        "checked_components": len(shared_refs),
        "checked_pins": checked_pins,
        "missing_in_pcb": missing_in_pcb,
        "missing_in_sch": missing_in_sch,
        "mismatches": mismatches,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compile single-source fab-electronics/v1 manifest or check SCH-PCB-01 netlist parity"
    )
    parser.add_argument("manifest", nargs="?", help="Path to electronics-manifest.json")
    parser.add_argument("-o", "--output", default=None, help="Output directory for derived manifests (and optional build)")
    parser.add_argument("--build", action="store_true", help="Also invoke build_schematic.py and build_pcb.py")
    parser.add_argument("--skip-kicad", action="store_true", help="Pass --skip-kicad when using --build")
    parser.add_argument(
        "--check-parity",
        nargs=2,
        metavar=("SCH_JSON", "PCB_JSON"),
        default=None,
        help="Run SCH-PCB-01 netlist parity check between existing schematic & PCB manifests",
    )
    args = parser.parse_args(argv)

    if args.check_parity:
        sch_data = json.loads(Path(args.check_parity[0]).read_text(encoding="utf-8"))
        pcb_data = json.loads(Path(args.check_parity[1]).read_text(encoding="utf-8"))
        res = check_netlist_parity(sch_data, pcb_data)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["status"] == "PASS" else 1

    if not args.manifest or not args.output:
        parser.error("Provide <electronics-manifest.json> -o <output_dir>, or use --check-parity.")

    src_path = Path(args.manifest).resolve()
    out_dir = Path(args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    raw = json.loads(src_path.read_text(encoding="utf-8"))
    sch_manifest, pcb_manifest = compile_electronics_manifest(raw)
    parity = check_netlist_parity(sch_manifest, pcb_manifest)

    sch_json = out_dir / "schematic-manifest.json"
    pcb_json = out_dir / "pcb-manifest.json"
    sch_json.write_text(json.dumps(sch_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    pcb_json.write_text(json.dumps(pcb_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    summary: dict[str, Any] = {
        "status": "PASS" if parity["status"] == "PASS" else "FAIL",
        "schema": SCHEMA_VERSION,
        "schematic_manifest": str(sch_json),
        "pcb_manifest": str(pcb_json),
        "parity": parity,
    }

    if args.build and parity["status"] == "PASS":
        from tools.fab_sch.build_schematic import generate_kicad_sch
        from tools.fab_pcb.build_pcb import build_kicad_pcb

        board_name = pcb_manifest["name"]
        sch_out = out_dir / f"{board_name}.kicad_sch"
        sch_out.write_text(generate_kicad_sch(sch_manifest), encoding="utf-8")
        summary["schematic_file"] = str(sch_out)
        summary["pcb_build"] = build_kicad_pcb(pcb_manifest, out_dir, skip_kicad=args.skip_kicad)

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
