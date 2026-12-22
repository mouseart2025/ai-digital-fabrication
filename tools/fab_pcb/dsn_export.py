#!/usr/bin/env python3
"""Zero-Dependency Specctra DSN Exporter & SES Session Importer for `fab_pcb`.

Enables a zero-GUI external high-density routing loop (FreeRouting CLI,
EasyEDA Pro, KiCad GUI) using standard ASCII Specctra S-expressions:
  - `export_specctra_dsn(...)`: emits a valid `.dsn` directly from `fab_pcb`
    `BoardOutline`, `placed` footprints, `net_pads`, and optional pre-routed
    `Segment`/`Via` items (using `resolution um 10`, Y-up Specctra convention).
  - `parse_specctra_ses(...)`: parses a `.ses` session file back into `fab_pcb`
    `Segment` and `Via` objects with automatic unit conversion and Y-down
    KiCad coordinate restoration.
"""

from __future__ import annotations

import math
import re
from typing import Any

from tools.fab_pcb.footprints import FootprintDef
from tools.fab_pcb.router import BoardOutline, PadObstacle, Segment, Via

_UNIT_TO_MM: dict[str, float] = {
    "um": 1e-3,
    "mm": 1.0,
    "cm": 10.0,
    "mil": 0.0254,
    "inch": 25.4,
    "in": 25.4,
}


def _q(token: str) -> str:
    """Quote a Specctra identifier if it contains spaces or special chars."""
    s = str(token)
    if not s or any(c in s for c in ' \t\r\n()"'):
        return '"' + s.replace('"', '\\"') + '"'
    return s


def _mm_to_um_x(x_mm: float) -> int:
    return int(round(x_mm * 1000.0))


def _mm_to_um_y(y_mm: float) -> int:
    # KiCad PCB Y increases downward; Specctra DSN Y increases upward
    return int(round(-y_mm * 1000.0))


def _boundary_polygon_mm(outline: BoardOutline) -> list[tuple[float, float]]:
    if outline.shape == "circle":
        segs = 72
        return [
            (
                outline.cx + outline.radius * math.cos(2.0 * math.pi * i / segs),
                outline.cy + outline.radius * math.sin(2.0 * math.pi * i / segs),
            )
            for i in range(segs)
        ]
    if outline.shape in ("rect", "rounded_rect"):
        return outline.pour_polygon(inset=0.0)
    return list(outline.points)


def export_specctra_dsn(
    board_name: str,
    outline: BoardOutline,
    placed: list[dict[str, Any]],
    net_pads: dict[str, list[PadObstacle]],
    rules: dict[str, Any] | None = None,
    segments: list[Segment] | None = None,
    vias: list[Via] | None = None,
) -> str:
    """Emit a Specctra `.dsn` string from `fab_pcb` board, footprints, and nets."""
    r = rules or {}
    clearance_um = int(round(float(r.get("clearance", 0.25)) * 1000.0))
    signal_w_um = int(round(float(r.get("signal_width", 0.30)) * 1000.0))
    via_size_um = int(round(float(r.get("via_size", 0.60)) * 1000.0))
    via_drill_um = int(round(float(r.get("via_drill", 0.30)) * 1000.0))
    via_name = f"Via[0-1]_{via_size_um}:{via_drill_um}_um"

    poly = _boundary_polygon_mm(outline)
    if poly and poly[0] != poly[-1]:
        poly.append(poly[0])
    boundary_coords = " ".join(f"{_mm_to_um_x(x)} {_mm_to_um_y(y)}" for x, y in poly)

    # Deduplicate footprint images and padstacks
    images: dict[str, list[str]] = {}
    padstacks: dict[str, str] = {}
    placements_by_img: dict[str, list[tuple[str, float, float, float, str]]] = {}

    # Standard via padstack
    padstacks[via_name] = (
        f"    (padstack {_q(via_name)}\n"
        f"      (shape (circle F.Cu {via_size_um}))\n"
        f"      (shape (circle B.Cu {via_size_um}))\n"
        f"      (attach off)\n"
        f"    )"
    )

    for item in placed:
        fp_def: FootprintDef = item["fp_def"]
        fp_lib = str(getattr(fp_def, "lib_id", getattr(fp_def, "name", item["type"])))
        img_name = f"{item['type']}_{fp_lib}".replace(":", "_").replace(" ", "_")
        side = "back" if str(item.get("layer", "F.Cu")) == "B.Cu" else "front"
        placements_by_img.setdefault(img_name, []).append(
            (item["ref"], float(item["x"]), float(item["y"]), float(item.get("rot", 0.0)), side)
        )
        if img_name in images:
            continue
        pin_lines: list[str] = []
        for pad in fp_def.pads:
            if not pad.num or pad.pad_type == "np_thru_hole":
                continue
            w_um = max(100, int(round(pad.w * 1000.0)))
            h_um = max(100, int(round(pad.h * 1000.0)))
            if pad.pad_type == "smd":
                ps_name = f"Rect[T]Pad_{w_um}x{h_um}_um"
                if ps_name not in padstacks:
                    hw, hh = w_um // 2, h_um // 2
                    padstacks[ps_name] = (
                        f"    (padstack {_q(ps_name)}\n"
                        f"      (shape (rect F.Cu {-hw} {-hh} {hw} {hh}))\n"
                        f"      (attach off)\n"
                        f"    )"
                    )
            else:
                d_um = max(w_um, h_um)
                ps_name = f"Round[A]Pad_{d_um}_um"
                if ps_name not in padstacks:
                    padstacks[ps_name] = (
                        f"    (padstack {_q(ps_name)}\n"
                        f"      (shape (circle F.Cu {d_um}))\n"
                        f"      (shape (circle B.Cu {d_um}))\n"
                        f"      (attach off)\n"
                        f"    )"
                    )
            # Local pad Y is also flipped in Specctra
            pin_lines.append(
                f"      (pin {_q(ps_name)} {_q(pad.num)} {_mm_to_um_x(pad.lx)} {_mm_to_um_y(pad.ly)})"
            )
        images[img_name] = pin_lines

    lines: list[str] = [
        f"(pcb {_q(board_name + '.dsn')}",
        "  (parser",
        '    (string_quote ")',
        "    (space_in_quoted_tokens on)",
        '    (host_cad "fab_pcb")',
        '    (host_version "1.0")',
        "  )",
        "  (resolution um 10)",
        "  (unit um)",
        "  (structure",
        "    (layer F.Cu",
        "      (type signal)",
        "      (property (index 0))",
        "    )",
        "    (layer B.Cu",
        "      (type signal)",
        "      (property (index 1))",
        "    )",
        "    (boundary",
        f"      (path pcb 0 {boundary_coords})",
        "    )",
        f"    (via {_q(via_name)})",
        "    (rule",
        f"      (width {signal_w_um})",
        f"      (clearance {clearance_um})",
        "    )",
        "  )",
        "  (placement",
    ]

    for img_name, insts in placements_by_img.items():
        lines.append(f"    (component {_q(img_name)}")
        for ref, cx, cy, rot, side in insts:
            # KiCad CCW vs Specctra rotation normalization
            spec_rot = round((-rot) % 360.0, 2)
            lines.append(f"      (place {_q(ref)} {_mm_to_um_x(cx)} {_mm_to_um_y(cy)} {side} {spec_rot})")
        lines.append("    )")
    lines.append("  )")

    lines.append("  (library")
    for img_name, pin_lines in images.items():
        lines.append(f"    (image {_q(img_name)}")
        lines.extend(pin_lines)
        lines.append("    )")
    for ps_sexp in padstacks.values():
        lines.append(ps_sexp)
    lines.append("  )")

    lines.append("  (network")
    net_names_for_class: list[str] = []
    for net_name in sorted(net_pads.keys()):
        pads_in_net = [p for p in net_pads[net_name] if p.pad_num]
        if not pads_in_net:
            continue
        net_names_for_class.append(_q(net_name))
        pin_tokens = " ".join(f"{_q(p.ref)}-{_q(p.pad_num)}" for p in pads_in_net)
        lines.append(f"    (net {_q(net_name)}")
        lines.append(f"      (pins {pin_tokens})")
        lines.append("    )")
    if net_names_for_class:
        lines.append(f"    (class kicad_default {' '.join(net_names_for_class)}")
        lines.append(f"      (circuit (use_via {_q(via_name)}))")
        lines.append(f"      (rule (width {signal_w_um}) (clearance {clearance_um}))")
        lines.append("    )")
    lines.append("  )")

    lines.append("  (wiring")
    for seg in segments or []:
        w_um = max(100, int(round(seg.width * 1000.0)))
        lines.append(
            f"    (wire (path {_q(seg.layer)} {w_um} "
            f"{_mm_to_um_x(seg.x1)} {_mm_to_um_y(seg.y1)} {_mm_to_um_x(seg.x2)} {_mm_to_um_y(seg.y2)}) "
            f"(net {_q(seg.net_name)}) (type protect))"
        )
    for via in vias or []:
        lines.append(
            f"    (via {_q(via_name)} {_mm_to_um_x(via.x)} {_mm_to_um_y(via.y)} (net {_q(via.net_name)}))"
        )
    lines.append("  )")
    lines.append(")")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Pure-Stdlib S-Expression Parser for Specctra `.ses`
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(r'\s*(?:(\()|(\))|"((?:\\.|[^"\\])*)"|([^\s()"]+))')


def _parse_sexp(text: str) -> list[Any]:
    stack: list[list[Any]] = [[]]
    pos = 0
    n = len(text)
    while pos < n:
        m = _TOKEN_RE.match(text, pos)
        if not m:
            break
        pos = m.end()
        lp, rp, qstr, atom = m.groups()
        if lp:
            lst: list[Any] = []
            stack[-1].append(lst)
            stack.append(lst)
        elif rp:
            if len(stack) > 1:
                stack.pop()
        elif qstr is not None:
            stack[-1].append(qstr.replace('\\"', '"'))
        elif atom is not None:
            stack[-1].append(atom)
    return stack[0]


def _find_child(node: list[Any], tag: str) -> list[Any] | None:
    for item in node[1:]:
        if isinstance(item, list) and item and item[0] == tag:
            return item
    return None


def _parse_via_dims(padstack_name: str, default_size: float, default_drill: float) -> tuple[float, float]:
    m = re.search(r"(\d+(?:\.\d+)?):(\d+(?:\.\d+)?)_(um|mm)", str(padstack_name))
    if not m:
        return default_size, default_drill
    s_val, d_val, unit = float(m.group(1)), float(m.group(2)), m.group(3)
    scale = 1e-3 if unit == "um" else 1.0
    return round(s_val * scale, 4), round(d_val * scale, 4)


def parse_specctra_ses(
    ses_text: str,
    net_map: dict[str, int],
    default_via_size: float = 0.60,
    default_via_drill: float = 0.30,
) -> tuple[list[Segment], list[Via], list[str]]:
    """Parse a Specctra `.ses` session file into `(segments, vias, warnings)`."""
    roots = _parse_sexp(ses_text)
    session = next((r for r in roots if isinstance(r, list) and r and r[0] == "session"), None)
    if session is None:
        raise ValueError("Invalid Specctra .ses file: missing top-level '(session ...)' block.")

    routes = _find_child(session, "routes")
    if routes is None:
        return [], [], ["Specctra .ses contains no '(routes ...)' block."]

    # Determine resolution: (resolution <unit> <units_per_unit>) -> mm per raw coordinate
    res_node = _find_child(routes, "resolution") or _find_child(session, "resolution")
    unit = "um"
    divisor = 10.0
    if res_node and len(res_node) >= 3:
        unit = str(res_node[1]).lower()
        try:
            divisor = float(res_node[2])
        except ValueError:
            divisor = 1.0
    mm_per_unit = _UNIT_TO_MM.get(unit, 1e-3) / (divisor if divisor > 0 else 1.0)

    net_out = _find_child(routes, "network_out")
    if net_out is None:
        return [], [], ["Specctra .ses contains no '(network_out ...)' block."]

    segments: list[Segment] = []
    vias: list[Via] = []
    warnings: list[str] = []

    for child in net_out[1:]:
        if not (isinstance(child, list) and len(child) >= 2 and child[0] == "net"):
            continue
        net_name = str(child[1])
        if net_name not in net_map:
            warnings.append(f"Ignored .ses routes for unknown net '{net_name}'.")
            continue
        net_id = net_map[net_name]

        for entry in child[2:]:
            if not (isinstance(entry, list) and entry):
                continue
            tag = entry[0]
            if tag == "wire":
                path_node = _find_child(entry, "path")
                if not path_node or len(path_node) < 7:
                    continue
                layer = str(path_node[1])
                if layer not in ("F.Cu", "B.Cu"):
                    warnings.append(f"Skipped unsupported layer '{layer}' on net '{net_name}'.")
                    continue
                try:
                    width_mm = round(float(path_node[2]) * mm_per_unit, 4)
                    coords = [float(tok) for tok in path_node[3:]]
                except ValueError:
                    continue
                if len(coords) < 4 or len(coords) % 2 != 0:
                    continue
                pts = [
                    (round(coords[i] * mm_per_unit, 4), round(-coords[i + 1] * mm_per_unit, 4))
                    for i in range(0, len(coords), 2)
                ]
                for i in range(len(pts) - 1):
                    x1, y1 = pts[i]
                    x2, y2 = pts[i + 1]
                    if math.hypot(x2 - x1, y2 - y1) < 1e-4:
                        continue
                    segments.append(Segment(x1, y1, x2, y2, max(0.15, width_mm), layer, net_id, net_name))
            elif tag == "via" and len(entry) >= 4:
                ps_name = str(entry[1])
                try:
                    vx = round(float(entry[2]) * mm_per_unit, 4)
                    vy = round(-float(entry[3]) * mm_per_unit, 4)
                except ValueError:
                    continue
                v_size, v_drill = _parse_via_dims(ps_name, default_via_size, default_via_drill)
                vias.append(Via(vx, vy, v_size, v_drill, net_id, net_name))

    return segments, vias, warnings
