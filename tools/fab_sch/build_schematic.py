#!/usr/bin/env python3
"""Zero-Dependency Declarative KiCad 9 Schematic Compiler & ERC Runner (ARCH v0.5).

Compiles a declarative JSON schematic manifest into a genuine KiCad 9 `.kicad_sch`
file with valid `lib_symbols`, orthogonal wire stubs, net labels, and explicit
`no_connect` markers, then runs:
  1. `kicad-cli sch erc --format json --severity-all`
  2. `kicad-cli sch export svg`

Usage:
    python3 tools/fab_sch/build_schematic.py <schematic-manifest.json> <out.kicad_sch> [--export-svg <out.svg>]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import uuid
from pathlib import Path
from typing import Any


def _u() -> str:
    return str(uuid.uuid4())


def _esc(s: str) -> str:
    return str(s).replace("\\", "\\\\").replace('"', '\\"')


def _find_kicad_cli() -> str | None:
    found = shutil.which("kicad-cli")
    if found:
        return found
    for c in (
        "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli",
        os.path.expanduser("~/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"),
        "/opt/homebrew/bin/kicad-cli",
        "/usr/local/bin/kicad-cli",
    ):
        if os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def _build_lib_symbol(sym_name: str, left_pins: list[dict[str, Any]], right_pins: list[dict[str, Any]], body_w: float) -> tuple[str, dict[str, tuple[float, float, str]]]:
    """Build a KiCad 9 `(symbol "FabSch:<name>" ...)` definition and return local pin endpoints."""
    pitch = 2.54
    stub = 2.54
    rows = max(len(left_pins), len(right_pins), 1)
    half_h = ((rows - 1) * pitch) / 2.0 + 2.54
    half_w = body_w / 2.0

    # Snap body half-height/width to 1.27mm grid
    half_h = round(half_h / 1.27) * 1.27
    half_w = round(half_w / 1.27) * 1.27

    pin_defs: list[str] = []
    pin_endpoints: dict[str, tuple[float, float, str]] = {}

    for i, p in enumerate(left_pins):
        num = str(p["num"])
        pname = str(p.get("name", num))
        py = round(((rows - 1) / 2.0 - i) * pitch, 2)
        px = round(-(half_w + stub), 2)
        pin_endpoints[num] = (px, py, "left")
        pin_defs.append(
            f'        (pin passive line (at {px} {py} 0) (length {stub})\n'
            f'          (name "{_esc(pname)}" (effects (font (size 1.15 1.15))))\n'
            f'          (number "{_esc(num)}" (effects (font (size 1.15 1.15))))\n'
            f'        )'
        )

    for i, p in enumerate(right_pins):
        num = str(p["num"])
        pname = str(p.get("name", num))
        py = round(((rows - 1) / 2.0 - i) * pitch, 2)
        px = round(half_w + stub, 2)
        pin_endpoints[num] = (px, py, "right")
        pin_defs.append(
            f'        (pin passive line (at {px} {py} 180) (length {stub})\n'
            f'          (name "{_esc(pname)}" (effects (font (size 1.15 1.15))))\n'
            f'          (number "{_esc(num)}" (effects (font (size 1.15 1.15))))\n'
            f'        )'
        )

    lib_sexp = (
        f'    (symbol "FabSch:{_esc(sym_name)}" (exclude_from_sim no) (in_bom yes) (on_board yes)\n'
        f'      (property "Reference" "U" (at 0 {round(half_h + 2.54, 2)} 0) (effects (font (size 1.27 1.27))))\n'
        f'      (property "Value" "{_esc(sym_name)}" (at 0 {round(-(half_h + 2.54), 2)} 0) (effects (font (size 1.27 1.27))))\n'
        f'      (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n'
        f'      (property "Datasheet" "~" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n'
        f'      (symbol "{_esc(sym_name)}_0_1"\n'
        f'        (rectangle (start {-half_w} {half_h}) (end {half_w} {-half_h})\n'
        f'          (stroke (width 0.254) (type default))\n'
        f'          (fill (type background))\n'
        f'        )\n'
        f'      )\n'
        f'      (symbol "{_esc(sym_name)}_1_1"\n'
        + "\n".join(pin_defs)
        + "\n      )\n"
        f'    )'
    )
    return lib_sexp, pin_endpoints


def generate_kicad_sch(manifest: dict[str, Any]) -> str:
    """Generate a valid KiCad 9 `.kicad_sch` string from a declarative JSON manifest."""
    title = manifest.get("title", "Hardware Schematic")
    rev = manifest.get("rev", "v1.0")
    date = manifest.get("date", "2026-12-09")
    company = manifest.get("company", "Chaihuo Makerspace x Seeed Studio")
    paper = manifest.get("paper", "A4")
    components = manifest.get("components", [])

    lib_blocks: list[str] = []
    inst_blocks: list[str] = []
    wire_blocks: list[str] = []
    label_blocks: list[str] = []
    nc_blocks: list[str] = []
    note_blocks: list[str] = []

    # Auto-grid placement on A4 (297 x 210 mm) if component lacks explicit x/y
    col_x = [55.88, 144.78, 228.60]
    col_y = [45.72, 45.72, 45.72]

    for idx, comp in enumerate(components):
        ref = str(comp["ref"])
        val = str(comp.get("value", ref))
        fp = str(comp.get("footprint", ""))
        left_pins = comp.get("left_pins", [])
        right_pins = comp.get("right_pins", [])
        if not left_pins and not right_pins and comp.get("pins"):
            right_pins = comp["pins"]
        max_l = max((len(str(p.get("name", p["num"]))) for p in left_pins), default=0)
        max_r = max((len(str(p.get("name", p["num"]))) for p in right_pins), default=0)
        min_w = (max_l + max_r) * 1.35 + (6.35 if (left_pins and right_pins) else 5.08)
        body_w = max(float(comp.get("width", 20.32 if (left_pins and right_pins) else 15.24)), min_w)

        sym_name = f"SYM_{ref}"
        lib_sexp, pin_eps = _build_lib_symbol(sym_name, left_pins, right_pins, body_w)
        lib_blocks.append(lib_sexp)

        rows = max(len(left_pins), len(right_pins), 1)
        half_h = round((((rows - 1) * 2.54) / 2.0 + 2.54) / 1.27) * 1.27

        if "x" in comp and "y" in comp:
            cx = round(float(comp["x"]) / 1.27) * 1.27
            cy = round(float(comp["y"]) / 1.27) * 1.27
        else:
            col = int(comp.get("col", idx % 3))
            col = max(0, min(2, col))
            cx = col_x[col]
            cy = round((col_y[col] + half_h) / 2.54) * 2.54
            col_y[col] = cy + half_h + 15.24

        all_pins = left_pins + right_pins
        pin_uuid_lines = "\n".join(f'    (pin "{_esc(str(p["num"]))}" (uuid "{_u()}"))' for p in all_pins)

        inst_blocks.append(
            f'  (symbol (lib_id "FabSch:{_esc(sym_name)}") (at {cx:.2f} {cy:.2f} 0) (unit 1)\n'
            f'    (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)\n'
            f'    (uuid "{_u()}")\n'
            f'    (property "Reference" "{_esc(ref)}" (at {cx:.2f} {cy - half_h - 2.54:.2f} 0) (effects (font (size 1.27 1.27) bold)))\n'
            f'    (property "Value" "{_esc(val)}" (at {cx:.2f} {cy + half_h + 2.54:.2f} 0) (effects (font (size 1.27 1.27))))\n'
            f'    (property "Footprint" "{_esc(fp)}" (at {cx:.2f} {cy:.2f} 0) (effects (font (size 1.27 1.27)) hide))\n'
            f'    (property "Datasheet" "~" (at {cx:.2f} {cy:.2f} 0) (effects (font (size 1.27 1.27)) hide))\n'
            f'{pin_uuid_lines}\n'
            f'  )'
        )

        # Connect each pin with a crisp stub wire + net label (or explicit no_connect)
        # Note: KiCad schematic Y increases downward, while symbol-local Y increases upward!
        stub_len = 7.62
        for p in all_pins:
            num = str(p["num"])
            net = str(p.get("net", "")).strip()
            lx, ly, side = pin_eps[num]
            wx = round(cx + lx, 2)
            wy = round(cy - ly, 2)
            if not net or net.upper() == "NC":
                nc_blocks.append(f'  (no_connect (at {wx:.2f} {wy:.2f}) (uuid "{_u()}"))')
            else:
                ex = round(wx - stub_len, 2) if side == "left" else round(wx + stub_len, 2)
                rot = 180 if side == "left" else 0
                just = "right" if side == "left" else "left"
                wire_blocks.append(
                    f'  (wire (pts (xy {wx:.2f} {wy:.2f}) (xy {ex:.2f} {wy:.2f}))\n'
                    f'    (stroke (width 0) (type default)) (uuid "{_u()}"))'
                )
                label_blocks.append(
                    f'  (label "{_esc(net)}" (at {ex:.2f} {wy:.2f} {rot})\n'
                    f'    (effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid "{_u()}"))'
                )

    # Wrap notes cleanly inside A4 left-of-title-block safe box (x=17.78..160mm)
    wrapped_notes: list[str] = []
    for note in manifest.get("notes", []):
        lines = textwrap.wrap(str(note), width=76, subsequent_indent="   ")
        wrapped_notes.extend(lines or [""])
    start_y = max(154.94, 193.04 - len(wrapped_notes) * 3.81)
    for i, line in enumerate(wrapped_notes):
        ny = start_y + i * 3.81
        note_blocks.append(
            f'  (text "{_esc(line)}" (exclude_from_sim no) (at 17.78 {ny:.2f} 0)\n'
            f'    (effects (font (size 1.25 1.25)) (justify left)) (uuid "{_u()}"))'
        )

    # Keep KiCad A4 title block title strictly within <= 38 chars so it never overflows border
    tb_title = title.strip()
    tb_comment1 = manifest.get("subtitle", "").strip()
    if len(tb_title) > 38:
        parts_t = textwrap.wrap(tb_title, width=38)
        tb_title = parts_t[0]
        if not tb_comment1 and len(parts_t) > 1:
            tb_comment1 = " ".join(parts_t[1:])[:56]
    comment_line = f'    (comment 1 "{_esc(tb_comment1[:56])}")\n' if tb_comment1 else ""

    sch_uuid = _u()
    return (
        f'(kicad_sch (version 20250114) (generator "fab_sch") (generator_version "1.0")\n'
        f'  (uuid "{sch_uuid}")\n'
        f'  (paper "{_esc(paper)}")\n'
        f'  (title_block\n'
        f'    (title "{_esc(tb_title)}")\n'
        f'    (date "{_esc(date)}")\n'
        f'    (rev "{_esc(rev)}")\n'
        f'    (company "{_esc(company)}")\n'
        f'{comment_line}'
        f'  )\n'
        f'  (lib_symbols\n'
        + "\n".join(lib_blocks)
        + "\n  )\n"
        + "\n".join(inst_blocks) + "\n"
        + "\n".join(wire_blocks) + "\n"
        + "\n".join(label_blocks) + "\n"
        + "\n".join(nc_blocks) + "\n"
        + "\n".join(note_blocks) + "\n"
        + f'  (sheet_instances (path "/" (page "1")))\n'
        + ")\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Build KiCad 9 schematic (.kicad_sch), run ERC, and export SVG")
    parser.add_argument("manifest", help="Path to schematic-manifest.json")
    parser.add_argument("out_sch", help="Output .kicad_sch path")
    parser.add_argument("--export-svg", default=None, help="Optional output SVG path via kicad-cli")
    args = parser.parse_args()

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    out_sch = Path(args.out_sch).resolve()
    out_sch.parent.mkdir(parents=True, exist_ok=True)
    out_sch.write_text(generate_kicad_sch(manifest), encoding="utf-8")
    print(f"[FAB-SCH] Generated KiCad 9 schematic: {out_sch} ({out_sch.stat().st_size:,d} bytes)")

    kicad_cli = _find_kicad_cli()
    if not kicad_cli:
        print("[FAB-SCH] KiCad CLI not found; skipped ERC & SVG export.")
        return 0

    with tempfile.TemporaryDirectory(prefix="fab_sch_erc_") as td:
        erc_json = Path(td) / "erc.json"
        res = subprocess.run(
            [kicad_cli, "sch", "erc", "--format", "json", "--severity-all", "--output", str(erc_json), str(out_sch)],
            capture_output=True, text=True,
        )
        if erc_json.exists():
            rep = json.loads(erc_json.read_text(encoding="utf-8"))
            viols = [v for s in rep.get("sheets", []) for v in s.get("violations", [])]
            errs = [v for v in viols if v.get("severity") == "error"]
            warns = [v for v in viols if v.get("severity") == "warning"]
            print(f"[FAB-SCH] KiCad ERC: errors={len(errs)}, warnings={len(warns)}")
            if errs:
                print(json.dumps(errs[:5], ensure_ascii=False, indent=2), file=sys.stderr)
                return 1

        if args.export_svg:
            svg_out = Path(args.export_svg).resolve()
            svg_out.parent.mkdir(parents=True, exist_ok=True)
            svg_dir = Path(td) / "svg_out"
            svg_dir.mkdir(parents=True, exist_ok=True)
            s_res = subprocess.run(
                [kicad_cli, "sch", "export", "svg", "--output", str(svg_dir), str(out_sch)],
                capture_output=True, text=True,
            )
            exported = sorted(svg_dir.glob("*.svg"))
            if s_res.returncode == 0 and exported:
                shutil.copyfile(exported[0], svg_out)
                print(f"[FAB-SCH] Exported native KiCad schematic SVG: {svg_out} ({svg_out.stat().st_size:,d} bytes)")
            else:
                print(f"[FAB-SCH] SVG export failed: {s_res.stderr[:240]}", file=sys.stderr)
                return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
