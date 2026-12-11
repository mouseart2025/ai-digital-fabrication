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


_PAPER_SPECS: dict[str, dict[str, Any]] = {
    "A4": {
        "w": 297.0,
        "h": 210.0,
        "margin": 10.0,
        "tb_x": 175.0,
        "tb_y": 158.0,
        "cols": [55.88, 144.78, 228.60],
        "start_y": 25.40,
        "notes_bottom_y": 193.04,
    },
    "A3": {
        "w": 420.0,
        "h": 297.0,
        "margin": 10.0,
        "tb_x": 298.0,
        "tb_y": 245.0,
        "cols": [60.96, 154.94, 248.92, 342.90],
        "start_y": 25.40,
        "notes_bottom_y": 280.04,
    },
}


def _snap(val: float, grid: float = 1.27) -> float:
    return round(val / grid) * grid


def _try_auto_layout(
    comp_infos: list[dict[str, Any]],
    paper_spec: dict[str, Any],
    notes_height: float,
) -> tuple[bool, dict[int, tuple[float, float]]]:
    """Place components lacking explicit x/y inside the paper safe area with column balancing."""
    cols: list[float] = list(paper_spec["cols"])
    col_y: list[float] = [float(paper_spec["start_y"]) for _ in cols]
    margin = float(paper_spec["margin"])
    tb_x = float(paper_spec["tb_x"])
    tb_y = float(paper_spec["tb_y"])
    h = float(paper_spec["h"])

    col_max_y: list[float] = []
    for idx_c, x_c in enumerate(cols):
        # Rightmost columns that can intrude into the title block stop above tb_y;
        # leftmost columns reserve room for bottom-left notes when present.
        if x_c + 40.0 > tb_x:
            col_max_y.append(tb_y - 3.81)
        elif idx_c <= 1 and notes_height > 0:
            col_max_y.append(h - margin - 3.81 - notes_height - 5.08)
        else:
            col_max_y.append(h - margin - 5.08)

    placed: dict[int, tuple[float, float]] = {}
    for info in comp_infos:
        if info["has_xy"]:
            continue
        half_h = info["half_h"]
        half_w = info["half_w"]
        right_reach = half_w + (10.16 if info["right_pins"] else 1.27)

        pref = info.get("pref_col")
        cand_order: list[int] = []
        if pref is not None:
            cand_order.append(max(0, min(len(cols) - 1, pref)))
        # Append remaining columns sorted by current vertical fill (most room first)
        for c_idx in sorted(range(len(cols)), key=lambda c: col_y[c]):
            if c_idx not in cand_order:
                cand_order.append(c_idx)

        chosen: tuple[int, float, float] | None = None
        for c_idx in cand_order:
            cx = cols[c_idx]
            cy = _snap(col_y[c_idx] + half_h + 2.54, 2.54)
            bottom_edge = cy + half_h + 3.81
            limit_y = min(col_max_y[c_idx], tb_y - 3.81) if (cx + right_reach > tb_x) else col_max_y[c_idx]
            if bottom_edge <= limit_y:
                chosen = (c_idx, cx, cy)
                break

        if chosen is None:
            return False, {}
        c_idx, cx, cy = chosen
        placed[info["idx"]] = (cx, cy)
        col_y[c_idx] = cy + half_h + 12.70

    return True, placed


def _check_frame_bounds(
    comp_infos: list[dict[str, Any]],
    coords: dict[int, tuple[float, float]],
    paper_name: str,
    paper_spec: dict[str, Any],
) -> list[str]:
    """Verify every component (body, pin stubs, Reference/Value labels) fits inside the KiCad frame."""
    w = float(paper_spec["w"])
    h = float(paper_spec["h"])
    m = float(paper_spec["margin"])
    tb_x = float(paper_spec["tb_x"])
    tb_y = float(paper_spec["tb_y"])

    errors: list[str] = []
    for info in comp_infos:
        cx, cy = coords[info["idx"]]
        half_w = info["half_w"]
        half_h = info["half_h"]
        left = cx - half_w - (10.16 if info["left_pins"] else 1.27)
        right = cx + half_w + (10.16 if info["right_pins"] else 1.27)
        top = cy - half_h - 3.81
        bottom = cy + half_h + 3.81
        ref = info["ref"]

        if left < m or right > (w - m) or top < m or bottom > (h - m):
            errors.append(
                f"{ref} at ({cx:.1f}, {cy:.1f}) mm overflows {paper_name} frame "
                f"(bbox x=[{left:.1f},{right:.1f}], y=[{top:.1f},{bottom:.1f}] vs safe [{m:.0f}..{w-m:.0f}]×[{m:.0f}..{h-m:.0f}])"
            )
        elif right > tb_x and bottom > tb_y:
            errors.append(
                f"{ref} at ({cx:.1f}, {cy:.1f}) mm overlaps {paper_name} title block "
                f"(right={right:.1f} > {tb_x:.0f} and bottom={bottom:.1f} > {tb_y:.0f})"
            )
    return errors


def generate_kicad_sch(manifest: dict[str, Any]) -> str:
    """Generate a valid KiCad 9 `.kicad_sch` string from a declarative JSON manifest."""
    title = manifest.get("title", "Hardware Schematic")
    rev = manifest.get("rev", "v1.0")
    date = manifest.get("date", "2026-12-09")
    company = manifest.get("company", "Chaihuo Makerspace x Seeed Studio")
    requested_paper = str(manifest.get("paper", "A4")).strip().upper()
    paper = requested_paper if requested_paper in _PAPER_SPECS else "A4"
    components = manifest.get("components", [])

    # Pre-wrap notes so auto-layout knows bottom-left clearance
    wrapped_notes: list[str] = []
    for note in manifest.get("notes", []):
        lines = textwrap.wrap(str(note), width=76, subsequent_indent="   ")
        wrapped_notes.extend(lines or [""])
    notes_height = len(wrapped_notes) * 3.81 if wrapped_notes else 0.0

    # Pre-compute symbol geometries
    comp_infos: list[dict[str, Any]] = []
    lib_blocks: list[str] = []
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
        half_h = _snap(((rows - 1) * 2.54) / 2.0 + 2.54, 1.27)
        half_w = _snap(body_w / 2.0, 1.27)
        has_xy = "x" in comp and "y" in comp
        pref_col = int(comp["col"]) if "col" in comp and comp["col"] is not None else None
        comp_infos.append({
            "idx": idx,
            "ref": ref,
            "val": val,
            "fp": fp,
            "sym_name": sym_name,
            "left_pins": left_pins,
            "right_pins": right_pins,
            "pin_eps": pin_eps,
            "half_w": half_w,
            "half_h": half_h,
            "has_xy": has_xy,
            "x": _snap(float(comp["x"]), 1.27) if has_xy else 0.0,
            "y": _snap(float(comp["y"]), 1.27) if has_xy else 0.0,
            "pref_col": pref_col,
        })

    # Place auto-layout components; auto-upgrade A4 -> A3 if auto-placed components overflow A4
    has_auto = any(not c["has_xy"] for c in comp_infos)
    coords: dict[int, tuple[float, float]] = {c["idx"]: (c["x"], c["y"]) for c in comp_infos if c["has_xy"]}
    if has_auto:
        ok, auto_coords = _try_auto_layout(comp_infos, _PAPER_SPECS[paper], notes_height)
        if not ok and paper == "A4":
            ok_a3, auto_coords_a3 = _try_auto_layout(comp_infos, _PAPER_SPECS["A3"], notes_height)
            if ok_a3:
                paper = "A3"
                auto_coords = auto_coords_a3
                ok = True
                print(
                    f"[FAB-SCH] Auto-upgraded paper A4 -> A3 ({len(comp_infos)} components) to prevent frame overflow.",
                    file=sys.stderr,
                )
        if not ok:
            raise ValueError(
                f"Auto-layout overflowed {paper} frame with {len(comp_infos)} components. "
                f"Split into hierarchical sheets or provide explicit x/y coordinates on A3."
            )
        coords.update(auto_coords)

    # Hard frame & title-block bounds check for all components (catches explicit x/y overflow too)
    bound_errors = _check_frame_bounds(comp_infos, coords, paper, _PAPER_SPECS[paper])
    if bound_errors:
        raise ValueError(
            "Schematic frame bounds check failed:\n  - "
            + "\n  - ".join(bound_errors)
            + '\nFix: adjust component x/y coordinates or set "paper": "A3" in schematic-manifest.json.'
        )

    inst_blocks: list[str] = []
    wire_blocks: list[str] = []
    label_blocks: list[str] = []
    nc_blocks: list[str] = []
    note_blocks: list[str] = []

    for info in comp_infos:
        cx, cy = coords[info["idx"]]
        ref = info["ref"]
        val = info["val"]
        fp = info["fp"]
        sym_name = info["sym_name"]
        half_h = info["half_h"]
        all_pins = info["left_pins"] + info["right_pins"]
        pin_eps = info["pin_eps"]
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

    # Place notes cleanly inside left-of-title-block safe box
    notes_bottom = float(_PAPER_SPECS[paper]["notes_bottom_y"])
    start_y = max(notes_bottom - 38.10, notes_bottom - len(wrapped_notes) * 3.81)
    for i, line in enumerate(wrapped_notes):
        ny = start_y + i * 3.81
        note_blocks.append(
            f'  (text "{_esc(line)}" (exclude_from_sim no) (at 17.78 {ny:.2f} 0)\n'
            f'    (effects (font (size 1.25 1.25)) (justify left)) (uuid "{_u()}"))'
        )

    # Keep title within <= 38 chars and wrap subtitle cleanly across KiCad comment 1..4 (no mid-word truncation)
    tb_title = title.strip()
    subtitle_raw = str(manifest.get("subtitle", "")).strip()
    overflow_title = ""
    if len(tb_title) > 38:
        parts_t = textwrap.wrap(tb_title, width=38, break_long_words=False, break_on_hyphens=False)
        tb_title = parts_t[0]
        overflow_title = " ".join(parts_t[1:]).strip()

    full_comment = " · ".join(x for x in (overflow_title, subtitle_raw) if x)
    comment_lines_list: list[str] = []
    if full_comment:
        wrapped_c = textwrap.wrap(full_comment, width=54, break_long_words=False, break_on_hyphens=False)
        for c_idx, c_txt in enumerate(wrapped_c[:4], start=1):
            comment_lines_list.append(f'    (comment {c_idx} "{_esc(c_txt)}")\n')
    comment_block = "".join(comment_lines_list)

    sch_uuid = _u()
    return (
        f'(kicad_sch (version 20250114) (generator "fab_sch") (generator_version "1.1")\n'
        f'  (uuid "{sch_uuid}")\n'
        f'  (paper "{_esc(paper)}")\n'
        f'  (title_block\n'
        f'    (title "{_esc(tb_title)}")\n'
        f'    (date "{_esc(date)}")\n'
        f'    (rev "{_esc(rev)}")\n'
        f'    (company "{_esc(company)}")\n'
        f'{comment_block}'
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
    try:
        sch_text = generate_kicad_sch(manifest)
    except ValueError as exc:
        print(f"[FAB-SCH][ERROR] {exc}", file=sys.stderr)
        return 1
    out_sch.write_text(sch_text, encoding="utf-8")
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
