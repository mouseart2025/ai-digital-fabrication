#!/usr/bin/env python3
"""Standardized Offline Hardware Cockpit Compiler v1.5 (Chaihuo Makerspace x Seeed Studio).

Compiles a declarative `guide/cockpit-manifest.json` + genuine engineering assets
into a 100% offline, zero-CDN multi-page hardware cockpit (`guide/index.html`,
`guide/manufacturing.html`, and styled sibling `guide/doc-*.html` pages):
  - Native WebGL 1.0 CAD viewport (Blinn-Phong + Fresnel, crease edges, 3D picking, solo, matrix, steps)
  - Separated 3-drawing electronics review (Schematic + Multi-Board Dual-Layer PCB + Wiring)
  - Explicit Manufacturing Readiness Gate (READY / CONDITIONAL GO / NOT READY) + standalone Manufacturing Plan
  - Path-deduplicated 6-group Delivery File Matrix (3D Print STLs vs PCB Ref STLs, Gerber, KiCad, Firmware, Docs)
  - Dedicated formatted HTML subpages for PRD, Firmware & Flashing Guide, and other Markdown docs

Usage:
    python3 tools/fab_cockpit/build_cockpit.py <workspace>/guide/cockpit-manifest.json
"""

from __future__ import annotations

import base64
import csv
import html
import json
import os
import struct
import sys
from pathlib import Path
from typing import Any


def _resolve_asset(guide_dir: Path, rel: str) -> tuple[Path, str]:
    """Resolve manifest path relative to guide_dir, falling back to workspace root (guide_dir.parent)."""
    cand = (guide_dir / rel).resolve()
    if cand.exists():
        return cand, rel
    cand2 = (guide_dir.parent / rel).resolve()
    if cand2.exists():
        return cand2, os.path.relpath(cand2, guide_dir).replace(os.sep, "/")
    return cand, rel


def _load_binary_stl_webgl(stl_path: Path) -> dict[str, Any]:
    """Read 100% of binary STL triangles into compact base64 Float32Array positions for WebGL.

    Flat face normals and CAD crease edges are computed in JS on load (keeping embedded HTML
    compact while guaranteeing zero stride-dropped triangles on high-poly parts).
    """
    raw = stl_path.read_bytes()
    if len(raw) < 84:
        raise ValueError(f"Invalid binary STL: {stl_path}")
    n_tris = struct.unpack("<I", raw[80:84])[0]
    if len(raw) != 84 + n_tris * 50:
        raise ValueError(f"Non-binary or corrupt STL ({len(raw)} B vs {n_tris} tris): {stl_path}")

    pos_buf = bytearray()
    min_x = min_y = min_z = 1e9
    max_x = max_y = max_z = -1e9
    valid_tris = 0

    for i in range(n_tris):
        off = 84 + i * 50
        v = struct.unpack("<9f", raw[off + 12 : off + 48])
        x0, y0, z0, x1, y1, z1, x2, y2, z2 = v
        ux, uy, uz = x1 - x0, y1 - y0, z1 - z0
        vx, vy, vz = x2 - x0, y2 - y0, z2 - z0
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        if nx * nx + ny * ny + nz * nz < 1e-18:
            continue

        pos_buf.extend(raw[off + 12 : off + 48])
        valid_tris += 1

        for x, y, z in ((x0, y0, z0), (x1, y1, z1), (x2, y2, z2)):
            if x < min_x: min_x = x
            if x > max_x: max_x = x
            if y < min_y: min_y = y
            if y > max_y: max_y = y
            if z < min_z: min_z = z
            if z > max_z: max_z = z

    return {
        "n_tris": n_tris,
        "sampled_tris": valid_tris,
        "bbox": [round(min_x, 2), round(max_x, 2), round(min_y, 2), round(max_y, 2), round(min_z, 2), round(max_z, 2)],
        "pos_b64": base64.b64encode(bytes(pos_buf)).decode("ascii"),
    }


def _read_svg_clean(path: Path) -> str:
    if not path.exists():
        return ""
    txt = path.read_text(encoding="utf-8", errors="ignore").strip()
    if txt.startswith("<?xml"):
        end = txt.find("?>")
        if end != -1:
            txt = txt[end + 2 :].strip()
    if txt.startswith("<!DOCTYPE"):
        end = txt.find(">")
        if end != -1:
            txt = txt[end + 1 :].strip()
    return txt


def _embed_image_data_uri(path: Path) -> str:
    """Embed a local PNG/JPG/WEBP/SVG image as an offline data URI for zero-CDN HTML."""
    if not path.exists():
        return ""
    ext = path.suffix.lower()
    mime_map = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".gif": "image/gif",
        ".svg": "image/svg+xml",
    }
    mime = mime_map.get(ext)
    if not mime:
        return ""
    raw = path.read_bytes()
    if ext != ".svg" and len(raw) > 400 * 1024:
        print(
            f"[FAB-COCKPIT][WARN] Inline image '{path.name}' is {len(raw) / 1024:.0f} KB (> 400 KB budget). "
            f"Convert cockpit display image to JPG (q85, <=1600px) while keeping original PNG for ortho_measure.py.",
            file=sys.stderr,
        )
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _read_bom_rows(path: Path) -> tuple[list[str], list[list[str]]]:
    if not path.exists():
        return [], []
    with path.open("r", encoding="utf-8", errors="ignore", newline="") as f:
        rows = list(csv.reader(f))
    if not rows:
        return [], []
    return rows[0], rows[1:]


def _load_open_pitfalls(guide_dir: Path) -> list[dict[str, str]]:
    """Auto-surface any `status: open` entries from ../log/pitfalls.yaml as top-banner blockers."""
    pit_path = (guide_dir.parent / "log" / "pitfalls.yaml").resolve()
    if not pit_path.exists():
        return []
    text = pit_path.read_text(encoding="utf-8", errors="ignore")
    entries: list[dict[str, Any]] = []
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(text) or {}
        if isinstance(data, dict):
            raw = data.get("entries") or data.get("pitfalls") or []
            if isinstance(raw, list):
                entries = [x for x in raw if isinstance(x, dict)]
    except Exception:
        cur: dict[str, str] | None = None
        for line in text.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if s.startswith("- id:"):
                if cur:
                    entries.append(cur)
                cur = {"id": s.split(":", 1)[1].strip().strip('"\'')}
            elif cur is not None and ":" in s and not s.startswith("-"):
                k, v = s.split(":", 1)
                cur[k.strip()] = v.strip().strip('"\'')
        if cur:
            entries.append(cur)

    blockers: list[dict[str, str]] = []
    for e in entries:
        if str(e.get("status", "")).strip().lower() != "open":
            continue
        pid = str(e.get("id", "PIT")).strip()
        ttl = " ".join(str(e.get("title") or e.get("symptom") or "").split())
        sym = " ".join(str(e.get("symptom", "")).split())
        stg = str(e.get("stage", "")).strip()
        blockers.append({
            "kind": "blocker",
            "title": f"{pid}｜{ttl}" if ttl else pid,
            "detail": sym,
            "blocks": f"Stage {stg}" if stg else "当前阶段",
            "owner": "账本未闭环 (pitfalls.yaml)",
        })
    return blockers


def compile_cockpit(manifest_path: Path, out_path: Path | None = None) -> Path:
    manifest_path = manifest_path.resolve()
    guide_dir = manifest_path.parent
    m = json.loads(manifest_path.read_text(encoding="utf-8"))

    title = m.get("title", "硬件制造驾驶舱")
    subtitle = m.get("subtitle", "")
    case_id = m.get("case_id", "")
    version = m.get("version", "v1.0")
    badges = m.get("badges", [])
    msum = m.get("maker_summary", {})
    pins = m.get("pins", [])
    checklist = m.get("checklist", [])
    context_volumes = m.get("context_volumes", [])
    hardware_items = m.get("hardware_items", [])
    assembly_steps = m.get("assembly_steps", [])

    # Optional assembly transforms
    asm_map: dict[str, list[float]] = {}
    if m.get("assembly_json"):
        asm_p, _ = _resolve_asset(guide_dir, m["assembly_json"])
        if asm_p.exists():
            try:
                asm_raw = json.loads(asm_p.read_text(encoding="utf-8"))
                if isinstance(asm_raw, dict):
                    items = asm_raw.get("parts", asm_raw.get("transforms", []))
                    if isinstance(items, list):
                        for it in items:
                            fn = it.get("file") or it.get("stl") or it.get("name")
                            pos = it.get("pos") or it.get("translate") or [0, 0, 0]
                            if fn and isinstance(pos, list) and len(pos) == 3:
                                asm_map[Path(fn).name] = [float(pos[0]), float(pos[1]), float(pos[2])]
            except Exception:
                pass

    # Load all STL meshes into WebGL Float32 buffers
    parts_payload = []
    palette = ["#E07A22", "#2A9D8F", "#3B82F6", "#D97706", "#6366F1", "#0891B2", "#DC2626", "#16A34A"]
    for idx, p in enumerate(m.get("parts", [])):
        rel = p["stl"]
        stl_p, safe_href = _resolve_asset(guide_dir, rel)
        if not stl_p.exists():
            raise FileNotFoundError(f"Missing STL declared in manifest: {rel}")
        mesh = _load_binary_stl_webgl(stl_p)
        pos = p.get("offset") or asm_map.get(stl_p.name) or [0.0, 0.0, 0.0]
        parts_payload.append({
            "id": p.get("id") or f"part-{idx}",
            "name": p.get("name", stl_p.stem),
            "file": stl_p.name,
            "href": safe_href,
            "color": p.get("color", palette[idx % len(palette)]),
            "category": p.get("category", "printed"),
            "step": p.get("step"),
            "process": p.get("process", "FDM 3D 打印"),
            "qty": p.get("qty", 1),
            "note": p.get("note", ""),
            "offset": pos,
            "bbox": mesh["bbox"],
            "n_tris": mesh["n_tris"],
            "sampled_tris": mesh["sampled_tris"],
            "pos_b64": mesh["pos_b64"],
        })

    # Load genuine KiCad SVG blueprints + optional schematic SVG (v1.4.5: native multi-board pcb.boards)
    pcb = m.get("pcb", {})
    sch_svg = _read_svg_clean(_resolve_asset(guide_dir, pcb["schematic_svg"])[0]) if pcb.get("schematic_svg") else ""
    fcu_svg = _read_svg_clean(_resolve_asset(guide_dir, pcb["fcu_svg"])[0]) if pcb.get("fcu_svg") else ""
    bcu_svg = _read_svg_clean(_resolve_asset(guide_dir, pcb["bcu_svg"])[0]) if pcb.get("bcu_svg") else ""
    pcb_boards: list[dict[str, Any]] = []
    raw_boards = pcb.get("boards") if isinstance(pcb.get("boards"), list) else []
    if raw_boards:
        for b_idx, b in enumerate(raw_boards):
            if not isinstance(b, dict):
                continue
            bfcu = _read_svg_clean(_resolve_asset(guide_dir, b["fcu_svg"])[0]) if b.get("fcu_svg") else ""
            bbcu = _read_svg_clean(_resolve_asset(guide_dir, b["bcu_svg"])[0]) if b.get("bcu_svg") else ""
            pcb_boards.append({
                "id": str(b.get("id") or f"board-{b_idx}"),
                "name": str(b.get("name") or b.get("title") or f"板卡 {b_idx + 1}"),
                "desc": str(b.get("subtitle") or b.get("desc") or b.get("spec") or ""),
                "fcu_svg": bfcu,
                "bcu_svg": bbcu,
                "raw": b,
            })
    elif fcu_svg or bcu_svg:
        pcb_boards.append({
            "id": "main",
            "name": str(pcb.get("title") or ""),
            "desc": "",
            "fcu_svg": fcu_svg,
            "bcu_svg": bcu_svg,
            "raw": pcb,
        })
    has_pcb = any(b["fcu_svg"] or b["bcu_svg"] for b in pcb_boards)
    # v1.4 Progressive Living Cockpit: allow Stage 0/1/2 manifests without fcu_svg or STLs yet
    concept_options = m.get("concept_options", [])
    prd_summary = m.get("prd_summary", {})
    if "stage" in m and m["stage"] is not None:
        try:
            cur_stage = max(0, min(5, int(m["stage"])))
        except Exception:
            cur_stage = 5
    else:
        if parts_payload and has_pcb:
            cur_stage = 5
        elif parts_payload:
            cur_stage = 3
        elif concept_options or m.get("concept_svg"):
            cur_stage = 1
        else:
            cur_stage = 0

    wiring_svg = _read_svg_clean(_resolve_asset(guide_dir, m["wiring_svg"])[0]) if m.get("wiring_svg") else ""
    concept_svg = _read_svg_clean(_resolve_asset(guide_dir, m["concept_svg"])[0]) if m.get("concept_svg") else ""
    section_svg = _read_svg_clean(_resolve_asset(guide_dir, m["section_svg"])[0]) if m.get("section_svg") else ""
    ortho_uri = _embed_image_data_uri(_resolve_asset(guide_dir, m["ortho_image"])[0]) if m.get("ortho_image") else ""
    bom_hdr, bom_rows = _read_bom_rows(_resolve_asset(guide_dir, m["bom_csv"])[0]) if m.get("bom_csv") else ([], [])

    # Ensure sibling helper modules are importable regardless of cwd
    _tool_dir = str(Path(__file__).resolve().parent)
    if _tool_dir not in sys.path:
        sys.path.insert(0, _tool_dir)
    from cockpit_i18n import inject_html  # local sibling module
    from subpages import (
        _classify_download,
        _is_pcb_reference_part,
        build_manufacturing_plan_html,
        build_markdown_subpage_html,
        compute_manufacturing_readiness,
        format_file_size,
        render_delivery_matrix_html,
        slugify_doc_filename,
    )

    # Normalize gerber_zip paths on pcb_boards so manufacturing.html links stay valid
    for b_info in pcb_boards:
        b_raw = dict(b_info.get("raw") or {})
        if b_raw.get("gerber_zip"):
            gp, gsh = _resolve_asset(guide_dir, str(b_raw["gerber_zip"]))
            if gp.exists():
                b_raw["gerber_zip"] = gsh
        b_info["raw"] = b_raw

    out_html = out_path.resolve() if out_path else (guide_dir / "index.html")
    out_html.parent.mkdir(parents=True, exist_ok=True)
    index_href = out_html.name

    # Collect Markdown docs (compiled to standalone sibling HTML pages) & deduplicated delivery files
    delivery_entries: list[dict[str, Any]] = []
    seen_paths: set[Path] = set()
    compiled_docs: list[dict[str, Any]] = []
    used_doc_files: set[str] = {index_href, "manufacturing.html"}
    seen_doc_paths: set[Path] = set()

    def _add_delivery(
        tgt: Path,
        safe_href: str,
        label: str,
        kind: str = "file",
        explicit_group: str = "",
        explicit_role: str = "",
        is_page: bool = False,
    ) -> None:
        rp = tgt.resolve()
        if rp in seen_paths or not tgt.exists():
            return
        seen_paths.add(rp)
        grp, role = _classify_download(safe_href, label, kind, explicit_group, explicit_role)
        delivery_entries.append({
            "label": label,
            "href": safe_href,
            "display_path": safe_href,
            "group": grp,
            "role": role,
            "size": format_file_size(tgt),
            "is_page": is_page,
        })

    def _register_md_doc(tgt: Path, safe_href: str, label: str, explicit_role: str = "") -> None:
        rp = tgt.resolve()
        if rp in seen_doc_paths or not tgt.exists():
            return
        seen_doc_paths.add(rp)
        html_name = slugify_doc_filename(label, tgt, used_doc_files)
        compiled_docs.append({
            "label": label,
            "src_path": tgt,
            "src_href": safe_href,
            "html_name": html_name,
            "role": explicit_role,
            "content": tgt.read_text(encoding="utf-8", errors="ignore"),
        })

    for d in list(m.get("docs", [])) + list(m.get("downloads", [])):
        if not isinstance(d, dict):
            continue
        href = str(d.get("href") or d.get("path") or "").strip()
        if not href:
            continue
        tgt, safe_href = _resolve_asset(guide_dir, href)
        if not tgt.exists():
            continue
        lbl = str(d.get("label") or d.get("title") or tgt.name)
        if href.lower().endswith(".md"):
            _register_md_doc(tgt, safe_href, lbl, str(d.get("role", "")))
        else:
            _add_delivery(
                tgt,
                safe_href,
                lbl,
                kind=str(d.get("kind", "file")),
                explicit_group=str(d.get("group", "")),
                explicit_role=str(d.get("role", "")),
            )

    pcb_dl_fields = (
        ("kicad_sch", "KiCad 原理图源文件 (.kicad_sch)", "pcb"),
        ("schematic_svg", "电路原理图 SVG", "pcb"),
        ("kicad_pcb", "KiCad PCB 源文件", "pcb"),
        ("kicad_dru", "KiCad DRU 规则", "pcb"),
        ("gerber_zip", "Gerber 制造包 ZIP", "gerber"),
        ("fcu_svg", "F.Cu 顶层蓝图 SVG", "pcb"),
        ("bcu_svg", "B.Cu 底层蓝图 SVG", "pcb"),
    )
    for k, lbl, dk in pcb_dl_fields:
        h = pcb.get(k)
        if h:
            hp, sh = _resolve_asset(guide_dir, h)
            _add_delivery(hp, sh, lbl, kind=dk)
    if raw_boards:
        for b_info in pcb_boards:
            b_raw = b_info["raw"]
            b_lbl = b_info["name"]
            for k, lbl, dk in pcb_dl_fields:
                h = b_raw.get(k)
                if h:
                    hp, sh = _resolve_asset(guide_dir, h)
                    _add_delivery(hp, sh, f"{b_lbl} · {lbl}", kind=dk)
    if m.get("bom_csv"):
        bp, sh = _resolve_asset(guide_dir, m["bom_csv"])
        _add_delivery(bp, sh, "1:1 物料清单 BOM (CSV)", kind="bom")
    for p in parts_payload:
        sp, sh = _resolve_asset(guide_dir, p["href"])
        is_ref = _is_pcb_reference_part(p)
        _add_delivery(
            sp,
            sh,
            f"STL · {p['name']} ({p['file']})",
            kind="pcb_ref" if is_ref else "stl",
        )

    badge_html = "".join(
        f'<span class="badge badge-{html.escape(b.get("tone","ok"))}">{html.escape(b.get("label",""))}</span>'
        for b in badges
    )
    equip_html = " · ".join(html.escape(str(x)) for x in msum.get("equipment", [])) or "FDM 3D 打印 / 2 层 PCB 打样"
    pins_html = "".join(
        f"<tr><td><code>{html.escape(str(r.get('pin','')))}</code></td>"
        f"<td><strong>{html.escape(str(r.get('signal','')))}</strong></td>"
        f"<td>{html.escape(str(r.get('device','')))}</td>"
        f"<td>{html.escape(str(r.get('note','')))}</td></tr>"
        for r in pins
    )
    bom_thead = "".join(f"<th>{html.escape(c)}</th>" for c in bom_hdr)
    bom_tbody = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in row) + "</tr>" for row in bom_rows)
    chk_html = "".join(
        f'<label class="chk-row"><input type="checkbox" data-chk="{i}">'
        f'<span class="chk-gate">{html.escape(str(c.get("gate", f"G{i+1}")))}</span>'
        f'<span>{html.escape(str(c.get("item", "")))}</span></label>'
        for i, c in enumerate(checklist)
    )

    parts_json = json.dumps(parts_payload, ensure_ascii=False)
    ctx_json = json.dumps(context_volumes, ensure_ascii=False)
    hw_json = json.dumps(hardware_items, ensure_ascii=False)
    steps_json = json.dumps(assembly_steps, ensure_ascii=False)
    storage_key = f"fab_cockpit_chk_{case_id or title}"

    # 6-Stage Progressive Stepper HTML
    stage_defs = [
        (0, "S0 需求 PRD"),
        (1, "S1 外观与方案"),
        (2, "S2 实测与约束"),
        (3, "S3 机电软生成"),
        (4, "S4 硬门禁体检"),
        (5, "S5 交付就绪"),
    ]
    stage_pills = []
    for s_idx, s_lbl in stage_defs:
        cls = "st-done" if s_idx < cur_stage or cur_stage == 5 else ("st-cur" if s_idx == cur_stage else "st-todo")
        icon = "✓" if cls == "st-done" else ("●" if cls == "st-cur" else "○")
        stage_pills.append(f'<span class="stage-pill {cls}"><span>{icon}</span> {html.escape(s_lbl)}</span>')
    stage_bar_html = '<div class="stage-bar" aria-label="Project Stage">' + "".join(stage_pills) + '</div>'

    # Top Action Required / Pending Decisions Banner (manifest pending_actions + auto open pitfalls)
    raw_actions = list(m.get("pending_actions") or m.get("open_decisions") or [])
    seen_act_titles = {str(a.get("title", "")).strip() for a in raw_actions if isinstance(a, dict)}
    for pit_blk in _load_open_pitfalls(guide_dir):
        if pit_blk["title"] not in seen_act_titles:
            raw_actions.append(pit_blk)
            seen_act_titles.add(pit_blk["title"])

    kind_order = {"blocker": 0, "decision": 1, "verify": 2, "procurement": 3}
    kind_meta = {
        "blocker": ("阻塞待修", "act-blocker"),
        "decision": ("待拍板", "act-decision"),
        "verify": ("待实测", "act-verify"),
        "procurement": ("待采购", "act-procure"),
    }
    norm_actions = [a for a in raw_actions if isinstance(a, dict) and str(a.get("title", "")).strip()]
    norm_actions.sort(key=lambda a: kind_order.get(str(a.get("kind", "decision")).lower(), 9))
    action_cards = []
    for a in norm_actions:
        k = str(a.get("kind", "decision")).lower()
        k_lbl, k_cls = kind_meta.get(k, ("待处理", "act-decision"))
        a_title = html.escape(str(a.get("title", "")))
        a_detail = html.escape(str(a.get("detail", "")))
        a_blocks = str(a.get("blocks", "")).strip()
        a_owner = str(a.get("owner", "")).strip()
        meta_bits = []
        if a_blocks:
            meta_bits.append(f"影响：{html.escape(a_blocks)}")
        if a_owner:
            meta_bits.append(f"负责：{html.escape(a_owner)}")
        meta_html = f'<div class="act-meta">{" · ".join(meta_bits)}</div>' if meta_bits else ""
        detail_html = f'<p class="act-detail">{a_detail}</p>' if a_detail else ""
        action_cards.append(
            f'<div class="act-item {k_cls}">'
            f'<div class="act-head"><span class="act-tag {k_cls}">{k_lbl}</span><strong>{a_title}</strong></div>'
            f'{detail_html}{meta_html}</div>'
        )
    action_banner_html = (
        f'<section class="action-banner" aria-label="Pending Decisions and Blockers">'
        f'<div class="action-banner-h">'
        f'<h2 class="action-banner-title">⚡ 重要待办与待拍板决策（Action Required）</h2>'
        f'<span class="badge badge-warn">{len(action_cards)} 项待处理</span>'
        f'</div>'
        f'<div class="action-grid">{"".join(action_cards)}</div>'
        f'</section>'
    ) if action_cards else ""

    # v1.5 Manufacturing Readiness Gate + Standalone Subpages (manufacturing.html + doc-*.html)
    readiness = compute_manufacturing_readiness(cur_stage, norm_actions, parts_payload, pcb_boards, m)
    doc_href_map = {d["src_path"].name.lower(): d["html_name"] for d in compiled_docs}
    firmware_doc_href = next((d["html_name"] for d in compiled_docs if d["html_name"] == "doc-firmware.html"), "")

    def _nav_for(active_file: str) -> list[tuple[str, str, bool]]:
        items: list[tuple[str, str, bool]] = [("制造计划与工艺卡", "manufacturing.html", active_file == "manufacturing.html")]
        for d in compiled_docs:
            short = d["label"].split("（")[0].split("(")[0].strip()
            if len(short) > 18:
                short = short[:17] + "…"
            items.append((short, d["html_name"], active_file == d["html_name"]))
        return items

    generated_subpages: list[Path] = []
    mfg_file = out_html.parent / "manufacturing.html"
    mfg_html = build_manufacturing_plan_html(
        project_title=title,
        version=version,
        manifest=m,
        readiness=readiness,
        parts_payload=parts_payload,
        pcb_boards=pcb_boards,
        bom_hdr=bom_hdr,
        bom_rows=bom_rows,
        hardware_items=hardware_items,
        assembly_steps=assembly_steps,
        checklist=checklist,
        storage_key=storage_key,
        index_href=index_href,
        nav_items=_nav_for("manufacturing.html"),
        firmware_doc_href=firmware_doc_href,
        lang=str(m.get("language", "zh-CN")),
    )
    mfg_file.write_text(inject_html(mfg_html), encoding="utf-8")
    generated_subpages.append(mfg_file)

    for d in compiled_docs:
        sub_file = out_html.parent / d["html_name"]
        sub_html = build_markdown_subpage_html(
            doc_label=d["label"],
            src_display_path=d["src_href"],
            md_text=d["content"],
            project_title=title,
            version=version,
            index_href=index_href,
            nav_items=_nav_for(d["html_name"]),
            doc_href_map=doc_href_map,
            lang=str(m.get("language", "zh-CN")),
        )
        sub_file.write_text(inject_html(sub_html), encoding="utf-8")
        generated_subpages.append(sub_file)

    # Add companion subpages into the Delivery Matrix so users see them cleanly indexed
    delivery_entries.insert(0, {
        "label": "制造计划与工艺卡（Manufacturing Plan）",
        "href": "manufacturing.html",
        "display_path": "guide/manufacturing.html",
        "group": "docs",
        "role": "独立页面：是否可制造判定、分批计划、3D 打印/PCB 下单与限流通电指引",
        "size": format_file_size(mfg_file),
        "is_page": True,
    })
    for d in compiled_docs:
        sub_file = out_html.parent / d["html_name"]
        grp, role = _classify_download(d["html_name"], d["label"], "doc", "", d["role"])
        delivery_entries.append({
            "label": d["label"],
            "href": d["html_name"],
            "display_path": f"guide/{d['html_name']}（源自 {d['src_href']}）",
            "group": grp,
            "role": role,
            "size": format_file_size(sub_file),
            "is_page": True,
        })

    delivery_matrix_html = render_delivery_matrix_html(delivery_entries)

    # Readiness Gate Banner + Companion Subpage Strip right below Hero
    r_go_html = "".join(f"<li>{html.escape(x)}</li>" for x in readiness["can_start_now"][:3])
    r_wait_html = "".join(f"<li>{html.escape(x)}</li>" for x in readiness["gated_items"][:3])
    r_cols = []
    if r_go_html:
        r_cols.append(f'<div class="rg-col rg-go"><strong>✅ 现在即可启动</strong><ul>{r_go_html}</ul></div>')
    if r_wait_html:
        r_cols.append(f'<div class="rg-col rg-wait"><strong>⏳ 需核验/采买后再定稿</strong><ul>{r_wait_html}</ul></div>')
    r_cols_html = f'<div class="rg-cols">{"".join(r_cols)}</div>' if r_cols else ""

    subpage_links = [
        f'<a class="subpage-link subpage-primary" href="manufacturing.html">📋 打开完整制造计划与工艺卡 →</a>'
    ]
    for d in compiled_docs:
        subpage_links.append(
            f'<a class="subpage-link" href="{html.escape(d["html_name"])}">📄 {html.escape(d["label"])} →</a>'
        )
    readiness_banner_html = (
        f'<section class="readiness-banner rg-{readiness["status"]}" aria-label="Manufacturing Readiness Gate">'
        f'<div class="rg-top">'
        f'<div><span class="rg-badge">{html.escape(readiness["badge"])}</span>'
        f'<h2 class="rg-title">{html.escape(readiness["headline"])}</h2>'
        f'<p class="rg-summary">{html.escape(readiness["summary"])}</p></div>'
        f'<a class="rg-cta" href="manufacturing.html">查看完整制造计划 →</a>'
        f'</div>'
        f'{r_cols_html}'
        f'<div class="subpage-bar"><span class="subpage-bar-lbl">独立工程子页：</span>{"".join(subpage_links)}</div>'
        f'</section>'
    )

    # Optional Stage 0 PRD Summary HTML
    prd_cards = []
    if isinstance(prd_summary, dict) and prd_summary:
        for k_lbl, k_key in (
            ("产品目标", "goal"),
            ("核心状态机", "states"),
            ("本期范围（做）", "in_scope"),
            ("边界排除（不做）", "out_of_scope"),
        ):
            val = prd_summary.get(k_key)
            if not val:
                continue
            if isinstance(val, list):
                body = "<ul>" + "".join(f"<li>{html.escape(str(x))}</li>" for x in val) + "</ul>"
            else:
                body = f"<p>{html.escape(str(val))}</p>"
            prd_cards.append(f'<div class="prd-box"><h4>{k_lbl}</h4>{body}</div>')
    elif isinstance(prd_summary, list) and prd_summary:
        for item in prd_summary:
            if isinstance(item, dict) and (item.get("label") or item.get("value")):
                lbl = html.escape(str(item.get("label", "")))
                val = item.get("value", "")
                if isinstance(val, list):
                    body = "<ul>" + "".join(f"<li>{html.escape(str(x))}</li>" for x in val) + "</ul>"
                else:
                    body = f"<p>{html.escape(str(val))}</p>"
                prd_cards.append(f'<div class="prd-box"><h4>{lbl}</h4>{body}</div>')
    prd_section_html = (
        f'<section class="sec"><div class="sec-h"><h2 class="sec-title"><span class="sec-num">00</span> 需求基线与边界（Stage 0 PRD）</h2>'
        f'<span style="font-size:12px;color:var(--muted);">Gate 0 对齐结果 · 确认后进入外观与概念方案</span></div>'
        f'<div class="prd-grid">{"".join(prd_cards)}</div></section>'
    ) if prd_cards else ""

    # Optional Stage 1 Multi-Concept Industrial Design Options Gallery
    concept_cards = []
    for c_idx, opt in enumerate(concept_options):
        c_title = str(opt.get("title") or opt.get("name") or f"方案 {chr(65+c_idx)}")
        c_desc = str(opt.get("summary") or opt.get("tagline") or "")
        img_html = ""
        if opt.get("image"):
            img_p, _ = _resolve_asset(guide_dir, opt["image"])
            uri = _embed_image_data_uri(img_p)
            if uri:
                img_html = f'<div class="concept-img"><img src="{uri}" alt="{html.escape(c_title)}" loading="lazy" /></div>'
        style_tag = f'<span class="badge badge-info">{html.escape(str(opt.get("style", "")))}</span>' if opt.get("style") else ""
        rec_tag = '<span class="badge badge-ok">推荐方案</span>' if opt.get("recommended") else ""
        sel_tag = '<span class="badge badge-warn">已选定</span>' if opt.get("selected") else ""
        pros_html = "".join(f'<li class="pro">+ {html.escape(str(x))}</li>' for x in (opt.get("pros") or []))
        cons_html = "".join(f'<li class="con">- {html.escape(str(x))}</li>' for x in (opt.get("cons") or []))
        concept_list_html = f'<ul class="concept-list">{pros_html}{cons_html}</ul>' if (pros_html or cons_html) else ""
        meta_foot = f'<div class="concept-meta">{html.escape(str(opt.get("print_time", "")))}</div>' if opt.get("print_time") else ""
        sel_cls = " selected" if opt.get("selected") else ""
        concept_cards.append(
            f'<article class="concept-card{sel_cls}" data-concept-idx="{c_idx}">'
            f'{img_html}'
            f'<div class="concept-body">'
            f'<div class="badges" style="margin-bottom:8px;">{style_tag}{rec_tag}{sel_tag}</div>'
            f'<h3>{html.escape(c_title)}</h3>'
            f'<p class="concept-desc">{html.escape(c_desc)}</p>'
            f'{concept_list_html}'
            f'{meta_foot}'
            f'</div></article>'
        )
    id_subblocks = []
    if concept_cards:
        id_subblocks.append(f'<div class="concept-grid">{"".join(concept_cards)}</div>')
    if ortho_uri:
        sep_style = "margin-top:18px;padding-top:14px;border-top:1px dashed var(--line);" if id_subblocks else ""
        id_subblocks.append(
            f'<div style="{sep_style}">'
            f'<h4 style="margin:0 0 8px;font-size:13.5px;color:var(--muted);">Stage 1B 正交三视图标定卡（FRONT | SIDE | TOP）</h4>'
            f'<div class="svg-stage"><img src="{ortho_uri}" alt="Orthographic 3-View Reference Sheet" style="max-width:100%;height:auto;border-radius:8px;"/></div>'
            f'</div>'
        )
    if concept_svg:
        sep_style = "margin-top:18px;padding-top:14px;border-top:1px dashed var(--line);" if id_subblocks else ""
        id_subblocks.append(
            f'<div style="{sep_style}">'
            f'<h4 style="margin:0 0 8px;font-size:13.5px;color:var(--muted);">多视角概念草图</h4>'
            f'<div class="svg-stage">{concept_svg}</div>'
            f'</div>'
        )
    id_section_html = (
        f'<section class="sec"><div class="sec-h">'
        f'<h2 class="sec-title"><span class="sec-num">01</span> 外观与工业设计定型（概念方案 + 正交三视图）</h2>'
        f'<span style="font-size:12px;color:var(--muted);">Stage 1 外观方案对比与正交三视图标定，拍板后进入参数化 3D 建模</span></div>'
        f'{"".join(id_subblocks)}</section>'
    ) if id_subblocks else ""

    # Warn when 3D parts + PCB/hardware exist without context_volumes (prevents empty-shell 3D viewports)
    if parts_payload and not context_volumes and (pcb or hardware_items):
        print(
            "[FAB-COCKPIT][WARN] Manifest declares 3D parts + PCB/hardware_items but `context_volumes` is empty! "
            "Add cylindrical/box `context_volumes` for internal PCB, key COTS modules, and screw/standoff columns "
            "so the 3D viewport clearly shows internal assembly (see tools/fab_cockpit/manifest-schema.md).",
            file=sys.stderr,
        )

    # Progressive placeholders for 3D Viewport and PCB when not yet built
    has_parts = len(parts_payload) > 0

    # Build multi-board or single-board PCB HTML blocks (v1.4.5)
    is_multi_board = len(pcb_boards) > 1
    pcb_board_bar_html = ""
    if is_multi_board:
        b_pills = [f'<button class="board-btn active" data-board="all" type="button">全部板卡 ({len(pcb_boards)})</button>']
        for b_info in pcb_boards:
            b_pills.append(
                f'<button class="board-btn" data-board="{html.escape(b_info["id"])}" type="button">{html.escape(b_info["name"])}</button>'
            )
        pcb_board_bar_html = '<div class="pcb-board-bar" role="group" aria-label="PCB Boards">' + "".join(b_pills) + '</div>'

    pcb_groups_html_list: list[str] = []
    for b_idx, b_info in enumerate(pcb_boards):
        b_id_esc = html.escape(b_info["id"])
        b_hdr_html = ""
        if is_multi_board:
            b_desc_html = f'<span>{html.escape(b_info["desc"])}</span>' if b_info["desc"] else ""
            b_hdr_html = f'<div class="pcb-board-hdr"><strong>{html.escape(b_info["name"])}</strong>{b_desc_html}</div>'
        fcu_id_attr = ' id="paneFcu"' if b_idx == 0 else ''
        bcu_id_attr = ' id="paneBcu"' if b_idx == 0 else ''
        fcu_body = b_info["fcu_svg"] or "<p style='color:#71717A;'>未提供 F.Cu 蓝图</p>"
        bcu_body = b_info["bcu_svg"] or "<p style='color:#71717A;'>未提供 B.Cu 蓝图</p>"
        pcb_groups_html_list.append(
            f'<div class="pcb-board-group" data-board-id="{b_id_esc}">'
            f'{b_hdr_html}'
            f'<div class="pcb-board-grid pcb-dual">'
            f'<div class="pcb-pane pane-fcu"{fcu_id_attr}><h4>F.Cu 顶层覆铜 + 丝印 + 板框</h4><div class="svg-stage">{fcu_body}</div></div>'
            f'<div class="pcb-pane pane-bcu"{bcu_id_attr}><h4>B.Cu 底层覆铜 + 板框</h4><div class="svg-stage">{bcu_body}</div></div>'
            f'</div></div>'
        )
    pcb_groups_html = "".join(pcb_groups_html_list)

    ctx_btn_html = '<button id="btnContext" type="button" class="on">参考壳/板卡</button>' if context_volumes else '' 
    step_panel_html = """
    <div id="stepPanel" class="step-panel">
      <div class="step-top">
        <div class="step-title">分步细化装配引导（步内点选零件高亮，双击可独显聚焦）</div>
        <div class="step-btns" id="stepBtns"></div>
      </div>
      <div class="step-body">
        <div class="step-desc-wrap">
          <h4 id="stepHead" style="margin:0 0 4px;font-size:15px;"></h4>
          <p id="stepDesc" style="margin:0 0 8px;font-size:13px;color:var(--muted);"></p>
          <div id="stepChips" class="step-chips"></div>
        </div>
        <div class="step-nav">
          <button id="btnStepPrev" type="button">← 上一步</button>
          <button id="btnStepNext" type="button" class="primary">下一步 →</button>
          <button id="btnStepPlay" type="button">▶ 自动播放</button>
          <button id="btnStepAll" type="button">整机视图</button>
        </div>
      </div>
    </div>
    """ if assembly_steps else ""

    section_cut_html = (
        '<div style="margin-top:18px;padding-top:14px;border-top:1px dashed var(--line);">'
        '<h4 style="margin:0 0 8px;font-size:13.5px;color:var(--muted);">1:1 真实 STL 工程剖面图（壁厚 / 轴插入 / 接口穿孔核验）</h4>'
        f'<div class="svg-stage">{section_svg}</div></div>'
    ) if section_svg else ""

    sch_subblock_html = (
        '<div style="margin-bottom:16px;padding-bottom:14px;border-bottom:1px dashed var(--line);">'
        '<h4 style="margin:0 0 8px;font-size:13.5px;color:var(--muted);">KiCad 原生电路原理图（板内电气逻辑 · kicad-cli sch export svg）</h4>'
        f'<div class="svg-stage">{sch_svg}</div></div>'
    ) if sch_svg else ""

    wiring_section_html = f"""
  <section class="sec">
    <div class="sec-h">
      <h2 class="sec-title"><span class="sec-num">04</span> 电子工程标准接线图（板外线束与接插件）</h2>
      <span style="font-size:12px;color:var(--muted);">板外线束、供电与接插件连接关系，与板内 KiCad 原理图独立分离</span>
    </div>
    <div class="svg-stage">{wiring_svg}</div>
  </section>
    """ if wiring_svg else ""

    page = f"""<!DOCTYPE html>
<!-- fab-cockpit-builder:v1.5-multipage-cad -->
<html lang="{html.escape(m.get('language', 'zh-CN'))}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · 柴火×Seeed 制造驾驶舱</title>
<style>
:root {{
  --bg: #FBF8F1; --card: #FFFFFF; --ink: #18181B; --muted: #52525B;
  --line: #E4E4E7; --accent: #D97706; --accent-soft: #FEF3C7;
  --green: #059669; --green-soft: #D1FAE5; --teal: #0F766E;
  --surface-soft: #F5F2EB; --code-bg: #F4F4F5;
  --canvas-bg: radial-gradient(circle at 50% 38%, #FFFFFF 0%, #F1EFEA 72%, #E5E1D8 100%);
  --shadow-ink: #18181B;
}}
html[data-theme="dark"] {{
  --bg: #0D1117; --card: #161B22; --ink: #E6EDF3; --muted: #8B949E;
  --line: #30363D; --accent: #F59E0B; --accent-soft: #3B2A11;
  --green: #34D399; --green-soft: #0D3326; --teal: #2DD4BF;
  --surface-soft: #1C232D; --code-bg: #21262D;
  --canvas-bg: radial-gradient(circle at 50% 38%, #1E2633 0%, #131922 72%, #0B0F15 100%);
  --shadow-ink: #010409;
}}
#fabThemeBtn {{
  position: fixed; top: 14px; right: 112px; z-index: 9998;
  border: 1.5px solid var(--ink); border-radius: 999px;
  background: var(--card); color: var(--ink);
  padding: 5px 11px; font-size: 12px; font-weight: 700;
  cursor: pointer; box-shadow: 0 4px 12px rgba(0, 0, 0, 0.14);
  line-height: 1.2;
}}
#fabThemeBtn:hover {{ border-color: var(--accent); }}
.stage-bar {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 14px; padding-top: 12px; border-top: 1px dashed var(--line); }}
.action-banner {{ background: var(--card); border: 1.5px solid var(--accent); border-left: 6px solid var(--accent); border-radius: 16px; padding: 18px 22px; margin-bottom: 22px; box-shadow: 0 4px 14px rgba(217, 119, 6, 0.10); }}
.action-banner-h {{ display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }}
.action-banner-title {{ margin: 0; font-size: 16px; font-weight: 800; color: var(--ink); }}
.action-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 10px; }}
.act-item {{ background: var(--surface-soft); border: 1px solid var(--line); border-left: 4px solid var(--accent); border-radius: 10px; padding: 10px 12px; font-size: 13px; }}
.act-item.act-blocker {{ border-left-color: #DC2626; }}
.act-item.act-decision {{ border-left-color: #D97706; }}
.act-item.act-verify {{ border-left-color: #2563EB; }}
.act-item.act-procure {{ border-left-color: #0F766E; }}
.act-head {{ display: flex; align-items: center; gap: 7px; flex-wrap: wrap; margin-bottom: 4px; }}
.act-tag {{ display: inline-block; font-size: 11px; font-weight: 800; padding: 1px 7px; border-radius: 999px; color: #FFFFFF; }}
.act-tag.act-blocker {{ background: #DC2626; }}
.act-tag.act-decision {{ background: #D97706; }}
.act-tag.act-verify {{ background: #2563EB; }}
.act-tag.act-procure {{ background: #0F766E; }}
.act-detail {{ margin: 0 0 6px; font-size: 12.5px; color: var(--muted); line-height: 1.45; }}
.act-meta {{ font-size: 11.5px; font-weight: 600; color: var(--ink); opacity: 0.78; }}
html[data-theme="dark"] .action-banner {{ background: #1B1813; border-color: var(--accent); box-shadow: 0 6px 20px rgba(0,0,0,0.4); }}
html[data-theme="dark"] .act-item {{ background: var(--surface-soft); border-color: var(--line); }}
.stage-pill {{ display: inline-flex; align-items: center; gap: 5px; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 700; border: 1px solid var(--line); background: var(--surface-soft); color: var(--muted); }}
.stage-pill.st-done {{ background: var(--green-soft); color: var(--green); border-color: var(--green); }}
.stage-pill.st-cur {{ background: var(--accent-soft); color: var(--accent); border-color: var(--accent); }}
.prd-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; }}
.prd-box {{ background: var(--surface-soft); border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; font-size: 13px; }}
.prd-box h4 {{ margin: 0 0 6px; font-size: 12.5px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
.prd-box p, .prd-box ul {{ margin: 0; padding-left: 16px; }}
.prd-box p {{ padding-left: 0; }}
.concept-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 16px; }}
.concept-card {{ background: var(--card); border: 1.5px solid var(--line); border-radius: 14px; overflow: hidden; display: flex; flex-direction: column; transition: border-color .15s, transform .15s; cursor: pointer; }}
.concept-card:hover {{ transform: translateY(-2px); border-color: var(--accent); }}
.concept-card.selected {{ border: 2px solid var(--teal); box-shadow: 0 0 0 3px rgba(15, 118, 110, 0.14); }}
.concept-img {{ aspect-ratio: 4 / 3; background: var(--surface-soft); overflow: hidden; border-bottom: 1px solid var(--line); }}
.concept-img img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
.concept-body {{ padding: 14px 16px; display: flex; flex-direction: column; flex: 1; }}
.concept-body h3 {{ margin: 0 0 6px; font-size: 16px; }}
.concept-desc {{ margin: 0 0 10px; font-size: 13px; color: var(--muted); }}
.concept-list {{ margin: 0; padding: 0; list-style: none; font-size: 12.5px; display: flex; flex-direction: column; gap: 4px; }}
.concept-list .pro {{ color: var(--green); }}
.concept-list .con {{ color: var(--accent); }}
.concept-meta {{ margin-top: auto; padding-top: 10px; font-size: 12px; color: var(--muted); border-top: 1px dashed var(--line); }}
.pending-stage {{ border: 1.5px dashed var(--line); border-radius: 12px; background: var(--surface-soft); padding: 26px 20px; text-align: center; color: var(--muted); font-size: 13.5px; }}
.pending-stage strong {{ display: block; color: var(--ink); font-size: 15px; margin-bottom: 6px; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Noto Sans SC", sans-serif; background: var(--bg); color: var(--ink); line-height: 1.6; }}
.wrap {{ max-width: 1280px; margin: 0 auto; padding: 24px 20px 64px; }}
.hero {{ background: var(--card); border: 1.5px solid var(--ink); border-radius: 16px; padding: 24px 28px; box-shadow: 4px 4px 0 var(--ink); margin-bottom: 24px; }}
.kicker {{ font-size: 12px; font-weight: 700; letter-spacing: 0.08em; color: var(--accent); text-transform: uppercase; }}
h1 {{ margin: 4px 0 8px; font-size: 28px; line-height: 1.2; }}
.sub {{ margin: 0 0 14px; color: var(--muted); font-size: 15px; }}
.badges {{ display: flex; flex-wrap: wrap; gap: 8px; }}
.badge {{ display: inline-flex; align-items: center; font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 999px; border: 1px solid var(--ink); }}
.badge-ok {{ background: var(--green-soft); color: #065F46; }}
.badge-warn {{ background: var(--accent-soft); color: #92400E; }}
.meta-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; margin-top: 18px; padding-top: 16px; border-top: 1px dashed var(--line); }}
.meta-box {{ background: var(--bg); border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; }}
.meta-k {{ font-size: 11px; color: var(--muted); font-weight: 600; }}
.meta-v {{ font-size: 13px; font-weight: 600; margin-top: 2px; }}
.sec {{ background: var(--card); border: 1.5px solid var(--ink); border-radius: 16px; padding: 20px 24px; margin-bottom: 22px; }}
.sec-h {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }}
.sec-title {{ font-size: 18px; font-weight: 800; display: flex; align-items: center; gap: 10px; margin: 0; }}
.sec-num {{ background: var(--accent-soft); color: #92400E; border: 1px solid var(--ink); border-radius: 8px; padding: 2px 8px; font-size: 12px; }}
.viewport-grid {{ display: grid; grid-template-columns: minmax(0, 1fr) 336px; gap: 16px; }}
@media (max-width: 960px) {{ .viewport-grid {{ grid-template-columns: 1fr; }} }}
.canvas-box {{ position: relative; background: var(--canvas-bg); border-radius: 12px; overflow: hidden; border: 1.5px solid var(--ink); min-height: 540px; user-select: none; }}
#cad3d {{ width: 100%; height: 540px; display: block; cursor: grab; }}
#cad3d:active {{ cursor: grabbing; }}
#cadGizmo {{ position: absolute; right: 14px; bottom: 62px; width: 64px; height: 64px; pointer-events: auto; cursor: pointer; }}
.cam-bar {{ position: absolute; top: 12px; left: 12px; right: 12px; display: flex; gap: 6px; flex-wrap: wrap; align-items: center; pointer-events: none; }}
.cam-bar button {{ pointer-events: auto; background: rgba(255,255,255,0.92); color: var(--ink); border: 1px solid #A1A1AA; border-radius: 7px; padding: 4px 10px; cursor: pointer; font-size: 12px; font-weight: 600; backdrop-filter: blur(4px); }}
.cam-bar button:hover {{ background: var(--accent-soft); border-color: var(--ink); }}
.cam-bar button.on {{ background: var(--teal); color: #FFFFFF; border-color: var(--teal); }}
.part-inspector {{ position: absolute; left: 12px; top: 48px; right: 12px; display: none; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; background: rgba(255,255,255,0.95); border: 1.5px solid var(--ink); border-radius: 10px; padding: 7px 12px; box-shadow: 0 4px 14px rgba(24,24,27,0.12); font-size: 12px; backdrop-filter: blur(6px); }}
.part-inspector.show {{ display: flex; }}
.pi-main {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
.pi-name {{ font-weight: 800; font-size: 13px; color: var(--ink); }}
.pi-dims {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 11px; background: var(--bg); border: 1px solid var(--line); border-radius: 6px; padding: 1px 6px; color: var(--muted); }}
.pi-actions {{ display: flex; gap: 5px; flex-wrap: wrap; }}
.pi-actions button, .pi-actions a {{ text-decoration: none; background: #FFF; color: var(--ink); border: 1px solid #A1A1AA; border-radius: 6px; padding: 3px 8px; font-size: 11px; font-weight: 700; cursor: pointer; }}
.pi-actions button:hover, .pi-actions a:hover {{ background: var(--accent-soft); border-color: var(--ink); }}
.pi-actions button.on {{ background: var(--teal); color: #FFF; border-color: var(--teal); }}
.hud {{ position: absolute; left: 12px; bottom: 12px; right: 12px; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; background: rgba(24,24,27,0.88); color: #F4F4F5; padding: 8px 12px; border-radius: 10px; font-size: 12px; backdrop-filter: blur(4px); }}
.hud button {{ background: #27272A; color: #FAFAFA; border: 1px solid #52525B; border-radius: 6px; padding: 4px 9px; cursor: pointer; font-size: 12px; }}
.hud button:hover {{ border-color: #D4D4D8; }}
.hud button.on {{ background: var(--accent); color: #18181B; border-color: var(--accent); font-weight: 700; }}
.part-list-wrap {{ display: flex; flex-direction: column; max-height: 540px; }}
.part-list-bar {{ display: flex; align-items: center; justify-content: space-between; gap: 6px; margin-bottom: 6px; font-size: 11px; color: var(--muted); }}
.part-list-bar button {{ background: var(--bg); border: 1px solid var(--ink); border-radius: 6px; padding: 2px 8px; font-size: 11px; font-weight: 700; cursor: pointer; color: var(--ink); }}
.part-list-bar button:hover {{ background: var(--accent-soft); }}
.part-list {{ display: flex; flex-direction: column; gap: 6px; overflow-y: auto; padding-right: 2px; flex: 1; }}
.cat-hdr {{ font-size: 11px; font-weight: 800; color: var(--teal); text-transform: uppercase; letter-spacing: 0.04em; margin: 6px 0 2px; display: flex; justify-content: space-between; }}
.part-item {{ border: 1px solid var(--line); border-radius: 10px; padding: 8px 10px; cursor: pointer; transition: 0.15s; background: var(--bg); }}
.part-item:hover {{ border-color: #A1A1AA; }}
.part-item.active {{ border-color: var(--ink); background: var(--accent-soft); box-shadow: 2px 2px 0 var(--ink); }}
.part-item.solo {{ border-color: var(--teal); background: #CCFBF1; box-shadow: 2px 2px 0 var(--teal); }}
.part-item.hidden-part {{ opacity: 0.45; background: #F4F4F5; }}
.part-item.hw-static {{ cursor: default; opacity: 0.92; }}
.part-head {{ display: flex; align-items: center; justify-content: space-between; gap: 6px; font-size: 13px; font-weight: 700; }}
.part-tools {{ display: inline-flex; align-items: center; gap: 4px; flex-shrink: 0; }}
.pt-btn {{ background: #FFF; border: 1px solid #D4D4D8; border-radius: 5px; padding: 1px 5px; font-size: 11px; cursor: pointer; line-height: 1.3; color: var(--ink); }}
.pt-btn:hover {{ border-color: var(--ink); background: var(--accent-soft); }}
.pt-btn.on {{ background: var(--teal); color: #FFF; border-color: var(--teal); }}
.swatch {{ width: 11px; height: 11px; border-radius: 3px; border: 1px solid var(--ink); display: inline-block; margin-right: 6px; flex-shrink: 0; }}
.part-meta {{ font-size: 11px; color: var(--muted); margin-top: 2px; }}
.st-pill {{ font-size: 10px; font-weight: 700; padding: 1px 6px; border-radius: 999px; border: 1px solid #D4D4D8; background: #FFF; color: #52525B; white-space: nowrap; }}
.st-pill.done {{ background: var(--green-soft); color: #065F46; border-color: #6EE7B7; }}
.st-pill.curr {{ background: var(--teal); color: #FFFFFF; border-color: var(--teal); }}
.step-panel {{ margin-top: 14px; border: 1.5px solid var(--ink); border-radius: 12px; padding: 14px 16px; background: var(--bg); }}
.step-top {{ display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; }}
.step-title {{ font-size: 13px; font-weight: 800; color: var(--teal); }}
.step-btns {{ display: flex; gap: 5px; flex-wrap: wrap; }}
.step-btns button {{ min-width: 30px; height: 28px; border-radius: 7px; border: 1px solid #A1A1AA; background: #FFF; color: var(--ink); font-weight: 700; font-size: 12px; cursor: pointer; }}
.step-btns button.active {{ background: var(--teal); color: #FFF; border-color: var(--teal); }}
.step-body {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }}
.step-desc-wrap {{ flex: 1; min-width: 240px; }}
.step-chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.step-chip {{ font-size: 12px; font-weight: 600; padding: 3px 9px; border-radius: 999px; border: 1px solid var(--ink); background: #FFF; color: var(--ink); cursor: pointer; }}
.step-chip.active {{ background: var(--accent-soft); color: var(--ink); box-shadow: 1px 1px 0 var(--ink); }}
.step-nav {{ display: flex; gap: 8px; flex-wrap: wrap; }}
.step-nav button {{ border: 1.5px solid var(--ink); border-radius: 8px; padding: 6px 12px; font-size: 12px; font-weight: 700; background: #FFF; color: var(--ink); cursor: pointer; }}
.step-nav button.primary {{ background: var(--teal); color: #FFF; border-color: var(--teal); }}
.tabs {{ display: flex; gap: 8px; flex-wrap: wrap; }}
.tab-btn {{ background: var(--bg); color: var(--ink); border: 1.5px solid var(--ink); border-radius: 8px; padding: 5px 12px; font-size: 13px; font-weight: 700; cursor: pointer; }}
.tab-btn.active {{ background: var(--ink); color: #FFFFFF; }}
.svg-stage {{ border: 1px solid var(--line); border-radius: 12px; background: #FFFFFF; padding: 14px; overflow: auto; text-align: center; }}
.svg-stage svg {{ max-width: 100%; height: auto; display: inline-block; }}
.pcb-board-bar {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }}
.board-btn {{ background: var(--surface-soft); color: var(--ink); border: 1px solid var(--line); border-radius: 999px; padding: 4px 12px; font-size: 12.5px; font-weight: 700; cursor: pointer; }}
.board-btn:hover {{ border-color: var(--accent); }}
.board-btn.active {{ background: var(--teal); color: #FFFFFF; border-color: var(--teal); }}
.pcb-board-group + .pcb-board-group {{ margin-top: 16px; padding-top: 14px; border-top: 1px dashed var(--line); }}
.pcb-board-hdr {{ display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; font-size: 13.5px; }}
.pcb-board-hdr span {{ font-size: 12px; color: var(--muted); }}
.pcb-dual {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
@media (max-width: 820px) {{ .pcb-dual {{ grid-template-columns: 1fr; }} }}
.pcb-pane {{ border: 1px solid var(--line); border-radius: 10px; padding: 10px; background: #FFFFFF; }}
.pcb-pane h4 {{ margin: 0 0 8px; font-size: 13px; color: var(--muted); }}
table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
th, td {{ border-bottom: 1px solid var(--line); padding: 8px 10px; text-align: left; }}
th {{ background: var(--bg); font-weight: 700; }}
code {{ background: #F4F4F5; padding: 1px 5px; border-radius: 4px; font-size: 12px; }}
.chk-list {{ display: flex; flex-direction: column; gap: 8px; }}
.chk-row {{ display: flex; align-items: center; gap: 10px; padding: 9px 12px; border: 1px solid var(--line); border-radius: 10px; cursor: pointer; background: var(--bg); font-size: 13px; }}
.chk-gate {{ font-weight: 800; background: var(--ink); color: #FFF; padding: 2px 7px; border-radius: 6px; font-size: 11px; }}
/* v1.5 Manufacturing Readiness Gate & Structured Delivery Matrix */
.readiness-banner {{ border-radius: 16px; padding: 18px 22px; margin-bottom: 22px; border: 2px solid var(--ink); background: var(--card); }}
.readiness-banner.rg-ready {{ background: var(--green-soft); border-color: var(--green); }}
.readiness-banner.rg-conditional {{ background: var(--accent-soft); border-color: var(--accent); }}
.readiness-banner.rg-blocked {{ background: #FEE2E2; border-color: #DC2626; }}
.rg-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 14px; flex-wrap: wrap; }}
.rg-badge {{ display: inline-block; font-size: 12.5px; font-weight: 800; padding: 3px 10px; border-radius: 999px; background: var(--card); border: 1.5px solid currentColor; margin-bottom: 6px; }}
.rg-ready .rg-badge {{ color: var(--green); }}
.rg-conditional .rg-badge {{ color: #92400E; }}
.rg-blocked .rg-badge {{ color: #DC2626; }}
.rg-title {{ margin: 2px 0 4px; font-size: 17px; font-weight: 800; color: var(--ink); }}
.rg-summary {{ margin: 0; font-size: 13px; color: var(--ink); opacity: 0.88; }}
.rg-cta {{ text-decoration: none; background: var(--ink); color: #FFFFFF; border-radius: 10px; padding: 9px 15px; font-size: 13px; font-weight: 800; white-space: nowrap; align-self: center; }}
.rg-cta:hover {{ opacity: 0.9; }}
.rg-cols {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 10px; margin-top: 12px; }}
.rg-col {{ background: rgba(255,255,255,0.78); border: 1px solid rgba(24,24,27,0.12); border-radius: 10px; padding: 10px 12px; font-size: 12.5px; }}
.rg-col ul {{ margin: 4px 0 0; padding-left: 18px; }}
.rg-col li {{ margin: 2px 0; }}
.subpage-bar {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 14px; padding-top: 12px; border-top: 1px dashed rgba(24,24,27,0.22); }}
.subpage-bar-lbl {{ font-size: 12px; font-weight: 700; color: var(--ink); opacity: 0.8; }}
.subpage-link {{ text-decoration: none; font-size: 12.5px; font-weight: 700; color: var(--ink); background: var(--card); border: 1.5px solid var(--ink); border-radius: 999px; padding: 4px 12px; }}
.subpage-link:hover {{ background: var(--accent-soft); }}
.subpage-link.subpage-primary {{ background: var(--teal); color: #FFFFFF; border-color: var(--teal); }}
.table-wrap {{ overflow-x: auto; }}
.dl-group {{ margin-top: 14px; border: 1px solid var(--line); border-radius: 12px; overflow: hidden; background: var(--card); }}
.dl-group-h {{ display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; padding: 9px 14px; background: var(--surface-soft); border-bottom: 1px solid var(--line); font-size: 13.5px; }}
.dl-group-h span {{ font-size: 12px; color: var(--muted); }}
.dl-table th {{ font-size: 12px; color: var(--muted); }}
.dl-table td {{ vertical-align: middle; }}
.dl-path {{ margin-top: 3px; }}
.dl-path code {{ font-size: 11.5px; word-break: break-all; }}
.dl-role {{ font-size: 12.5px; color: var(--muted); }}
.dl-role-warn {{ color: #B45309; font-weight: 700; }}
.dl-col-size {{ white-space: nowrap; font-size: 12px; color: var(--muted); font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
.dl-col-act {{ white-space: nowrap; text-align: right; }}
.dl-btn {{ display: inline-block; text-decoration: none; color: var(--ink); background: var(--bg); border: 1.5px solid var(--ink); border-radius: 7px; padding: 4px 10px; font-size: 12px; font-weight: 700; }}
.dl-btn:hover {{ background: var(--accent-soft); }}
.dl-btn-page {{ background: var(--teal); color: #FFFFFF; border-color: var(--teal); }}
.dl-btn-page:hover {{ opacity: 0.92; background: var(--teal); color: #FFFFFF; }}
/* Studio Dark Mode Overrides (v1.4.1 — placed after base rules for guaranteed contrast) */
html[data-theme="dark"] .hero, html[data-theme="dark"] .sec {{ border-color: #30363D; box-shadow: 0 8px 24px rgba(0,0,0,0.35); }}
html[data-theme="dark"] .meta-box, html[data-theme="dark"] .part-list-wrap, html[data-theme="dark"] .step-panel, html[data-theme="dark"] .pcb-pane, html[data-theme="dark"] .prd-box, html[data-theme="dark"] .concept-card, html[data-theme="dark"] .pending-stage, html[data-theme="dark"] .doc-fold {{ background: var(--surface-soft); border-color: var(--line); }}
html[data-theme="dark"] .part-item, html[data-theme="dark"] .step-chip, html[data-theme="dark"] .step-nav button, html[data-theme="dark"] .dl-chip, html[data-theme="dark"] .chk-row {{ background: var(--card); color: var(--ink); border-color: var(--line); }}
html[data-theme="dark"] .part-item:hover, html[data-theme="dark"] .dl-chip:hover, html[data-theme="dark"] .step-chip:hover, html[data-theme="dark"] .step-nav button:hover {{ background: #21262D; border-color: var(--accent); }}
html[data-theme="dark"] .part-item.active, html[data-theme="dark"] .step-chip.active {{ background: #1E293B; color: var(--ink); border-color: var(--accent); box-shadow: 2px 2px 0 var(--accent); }}
html[data-theme="dark"] .part-item.solo {{ background: #103230; color: var(--ink); border-color: var(--teal); box-shadow: 2px 2px 0 var(--teal); }}
html[data-theme="dark"] .part-item.hidden-part {{ background: #11161D; opacity: 0.48; }}
html[data-theme="dark"] .cam-bar button {{ background: rgba(22, 27, 34, 0.92); color: var(--ink); border-color: #484F58; }}
html[data-theme="dark"] .cam-bar button:hover {{ background: #26303D; border-color: var(--accent); color: #FFFFFF; }}
html[data-theme="dark"] .cam-bar button.on {{ background: var(--teal); color: #0B1117; border-color: var(--teal); }}
html[data-theme="dark"] .part-inspector {{ background: rgba(22, 27, 34, 0.96); border-color: #484F58; box-shadow: 0 6px 18px rgba(0,0,0,0.45); }}
html[data-theme="dark"] .pi-actions button, html[data-theme="dark"] .pi-actions a {{ background: var(--surface-soft); color: var(--ink); border-color: #484F58; }}
html[data-theme="dark"] .pi-actions button:hover, html[data-theme="dark"] .pi-actions a:hover {{ background: #26303D; border-color: var(--accent); }}
html[data-theme="dark"] .pi-actions button.on {{ background: var(--teal); color: #0B1117; border-color: var(--teal); }}
html[data-theme="dark"] .pt-btn {{ background: var(--surface-soft); color: var(--ink); border-color: #484F58; }}
html[data-theme="dark"] .pt-btn:hover {{ background: #26303D; border-color: var(--accent); }}
html[data-theme="dark"] .pt-btn.on {{ background: var(--teal); color: #0B1117; border-color: var(--teal); }}
html[data-theme="dark"] .part-list-bar button {{ background: var(--card); color: var(--ink); border-color: #484F58; }}
html[data-theme="dark"] .st-pill {{ background: var(--surface-soft); color: #C9D1D9; border-color: #484F58; }}
html[data-theme="dark"] .st-pill.done {{ background: var(--green-soft); color: var(--green); border-color: var(--green); }}
html[data-theme="dark"] .st-pill.curr {{ background: var(--teal); color: #0B1117; border-color: var(--teal); }}
html[data-theme="dark"] .step-btns button {{ background: var(--card); color: var(--ink); border-color: #484F58; }}
html[data-theme="dark"] .step-btns button:hover {{ background: #26303D; border-color: var(--accent); }}
html[data-theme="dark"] .step-btns button.active {{ background: var(--teal); color: #0B1117; border-color: var(--teal); }}
html[data-theme="dark"] .step-nav button.primary {{ background: var(--teal); color: #0B1117; border-color: var(--teal); }}
html[data-theme="dark"] .tab-btn {{ background: var(--card); color: var(--ink); border-color: var(--line); }}
html[data-theme="dark"] .tab-btn.active {{ background: var(--accent); color: #111827; border-color: var(--accent); }}
html[data-theme="dark"] .board-btn {{ background: var(--card); color: var(--ink); border-color: var(--line); }}
html[data-theme="dark"] .board-btn.active {{ background: var(--teal); color: #0B1117; border-color: var(--teal); }}
html[data-theme="dark"] .badge {{ border-color: var(--line); }}
html[data-theme="dark"] .badge-ok {{ background: var(--green-soft); color: var(--green); border-color: var(--green); }}
html[data-theme="dark"] .badge-warn {{ background: var(--accent-soft); color: var(--accent); border-color: var(--accent); }}
html[data-theme="dark"] .sec-num {{ background: var(--accent-soft); color: var(--accent); border-color: var(--accent); }}
html[data-theme="dark"] .chk-gate {{ background: var(--accent); color: #111827; }}
html[data-theme="dark"] code {{ background: var(--code-bg); color: #FDE68A; }}
html[data-theme="dark"] .svg-stage {{ background: #FFFFFF; border-color: #30363D; }}
html[data-theme="dark"] .readiness-banner.rg-ready {{ background: #0D2A20; border-color: var(--green); }}
html[data-theme="dark"] .readiness-banner.rg-conditional {{ background: #261D0D; border-color: var(--accent); }}
html[data-theme="dark"] .readiness-banner.rg-blocked {{ background: #2E1117; border-color: #F87171; }}
html[data-theme="dark"] .rg-conditional .rg-badge {{ color: var(--accent); }}
html[data-theme="dark"] .rg-blocked .rg-badge {{ color: #F87171; }}
html[data-theme="dark"] .rg-cta {{ background: var(--accent); color: #111827; }}
html[data-theme="dark"] .rg-col {{ background: rgba(22, 27, 34, 0.78); border-color: var(--line); }}
html[data-theme="dark"] .subpage-bar {{ border-top-color: var(--line); }}
html[data-theme="dark"] .subpage-link {{ background: var(--card); color: var(--ink); border-color: var(--line); }}
html[data-theme="dark"] .subpage-link:hover {{ border-color: var(--accent); background: #21262D; }}
html[data-theme="dark"] .subpage-link.subpage-primary {{ background: var(--teal); color: #0B1117; border-color: var(--teal); }}
html[data-theme="dark"] .dl-group {{ background: var(--card); border-color: var(--line); }}
html[data-theme="dark"] .dl-role-warn {{ color: #FBBF24; }}
html[data-theme="dark"] .dl-btn {{ background: var(--surface-soft); color: var(--ink); border-color: var(--line); }}
html[data-theme="dark"] .dl-btn:hover {{ border-color: var(--accent); background: #21262D; }}
html[data-theme="dark"] .dl-btn-page {{ background: var(--teal); color: #0B1117; border-color: var(--teal); }}
</style>
</head>
<body>
<button id="fabThemeBtn" type="button" title="切换浅色图纸 / 深色暗房模式">🌙 暗房</button>
<div class="wrap">
  <section class="hero">
    <div class="kicker">柴火创客空间 × Seeed Studio · 数字制造交互驾驶舱 ({html.escape(version)})</div>
    <h1>{html.escape(title)}</h1>
    <p class="sub">{html.escape(subtitle)}</p>
    <div class="badges">{badge_html}</div>
    <div class="meta-grid">
      <div class="meta-box"><div class="meta-k">适用场景</div><div class="meta-v">{html.escape(str(msum.get("audience", "创客空间 / 桌面互动")))}</div></div>
      <div class="meta-box"><div class="meta-k">所需制造设备</div><div class="meta-v">{equip_html}</div></div>
      <div class="meta-box"><div class="meta-k">供电与安全预算</div><div class="meta-v">{html.escape(str(msum.get("power", "USB-C 5V")))}</div></div>
      <div class="meta-box"><div class="meta-k">可维护性指标</div><div class="meta-v">{html.escape(str(msum.get("serviceability", "免胶水可拆装配")))}</div></div>
    </div>
    {stage_bar_html}
  </section>

  {readiness_banner_html}
  {action_banner_html}
  {prd_section_html}
  {id_section_html}

  <section class="sec">
    <div class="sec-h">
      <h2 class="sec-title"><span class="sec-num">02</span> 3D 机械结构装配与 1:1 工程剖面（WebGL 硬件深度缓冲 · 真 STL）</h2>
      <span style="font-size:12px;color:var(--muted);">左键旋转 · 右键/Shift平移 · 滚轮缩放 · 点击/双击零件聚焦独显</span>
    </div>
    {"" if has_parts else '<div class="pending-stage"><strong>⏳ 等待 Stage 3 点亮 · 3D 参数化结构装配</strong>完成外观方案拍板与实测尺寸锁参后，AI 将生成流形封闭 STL 并自动点亮本交互式 WebGL 3D 视口。</div>'}
    <div class="viewport-grid" style="{'' if has_parts else 'display:none;'}">
      <div class="canvas-box">
        <canvas id="cad3d"></canvas>
        <canvas id="cadGizmo" width="128" height="128" title="点击重置视角 (R)"></canvas>
        <div class="cam-bar">
          <button type="button" data-cam="iso">等轴测</button>
          <button type="button" data-cam="front">正视</button>
          <button type="button" data-cam="side">侧视</button>
          <button type="button" data-cam="top">俯视</button>
          <button type="button" id="btnResetCam" title="快捷键 R">重置视角</button>
          <button type="button" id="btnMatrix" style="margin-left:auto;">零件矩阵：关</button>
        </div>
        <div id="partInspector" class="part-inspector">
          <div class="pi-main">
            <i id="piSwatch" class="swatch"></i>
            <span id="piName" class="pi-name"></span>
            <span id="piDims" class="pi-dims"></span>
          </div>
          <div class="pi-actions">
            <button type="button" id="btnPiFocus" title="快捷键 F">居中聚焦</button>
            <button type="button" id="btnPiSolo" title="快捷键 I">仅看此件</button>
            <button type="button" id="btnPiHide" title="快捷键 H">隐藏此件</button>
            <a id="btnPiDl" href="#" download>下载 STL</a>
            <button type="button" id="btnPiClose" title="快捷键 Esc">✕</button>
          </div>
        </div>
        <div class="hud">
          <label>爆炸系数 <input id="explodeRange" type="range" min="0" max="100" value="0" style="vertical-align:middle;"></label>
          <button id="btnEdges" type="button" class="on" title="快捷键 E">特征棱线</button>
          <button id="btnGhost" type="button">幽灵透视 (Ghost)</button>
          {ctx_btn_html}
          <span id="hudInfo" style="margin-left:auto;color:#D4D4D8;"></span>
        </div>
      </div>
      <div class="part-list-wrap">
        <div class="part-list-bar">
          <span>单击选中 · 双击或点 🎯 独显聚焦 · 👁 隐藏</span>
          <button type="button" id="btnShowAll" style="display:none;">显示全部</button>
        </div>
        <div class="part-list" id="partList"></div>
      </div>
    </div>
    {step_panel_html}
    {section_cut_html}
  </section>

  <section class="sec">
    <div class="sec-h">
      <h2 class="sec-title"><span class="sec-num">03</span> 电路原理图与双面覆铜 PCB 蓝图（KiCad 9 原生导出）</h2>
      <div class="tabs">
        <button class="tab-btn active" data-pcb="dual" type="button">双面并排</button>
        <button class="tab-btn" data-pcb="fcu" type="button">仅 F.Cu 顶层</button>
        <button class="tab-btn" data-pcb="bcu" type="button">仅 B.Cu 底层</button>
      </div>
    </div>
    {sch_subblock_html}
    <p style="margin:0 0 12px;font-size:13px;color:var(--muted);">{html.escape(str(pcb.get("title", "KiCad 9 原生导出覆铜蓝图")))}</p>
    {"" if has_pcb else '<div class="pending-stage"><strong>⏳ 等待 Stage 3–4 点亮 · KiCad 9 双面覆铜 PCB 蓝图</strong>完成原理图 ERC 与 2 层 PCB 布线铺铜（DRC 0 错误）后，F.Cu / B.Cu 蓝图与 Gerber 制造包将自动点亮。</div>'}
    {pcb_board_bar_html}
    <div id="pcbView" style="{'' if has_pcb else 'display:none;'}">
      {pcb_groups_html}
    </div>
  </section>

  {wiring_section_html}

  <section class="sec">
    <div class="sec-h">
      <h2 class="sec-title"><span class="sec-num">05</span> 引脚映射表与 1:1 物料清单（BOM）</h2>
    </div>
    {f"<table><thead><tr><th>引脚</th><th>网络信号</th><th>连接器件</th><th>备注</th></tr></thead><tbody>{pins_html}</tbody></table>" if pins_html else ""}
    {f"<h4 style='margin:18px 0 8px;font-size:14px;'>物料清单（BOM）</h4><table><thead><tr>{bom_thead}</tr></thead><tbody>{bom_tbody}</tbody></table>" if bom_thead else ""}
  </section>

  <section class="sec">
    <div class="sec-h">
      <h2 class="sec-title"><span class="sec-num">06</span> G1–G5 现场制造验收单与分类交付清单</h2>
      <a class="dl-btn dl-btn-page" href="manufacturing.html">打开完整制造计划 →</a>
    </div>
    <div class="chk-list" id="chkList">{chk_html}</div>
    <h4 style="margin:20px 0 6px;font-size:14.5px;">全部制造与工程文件（按用途分组 · 相对路径本地交付）</h4>
    <p style="margin:0 0 10px;font-size:12.5px;color:var(--muted);">PRD、固件烧录指引与制造计划已编译为独立离线子页；3D 打印件与 PCB 装配参考模型已分组隔离，避免误打印。</p>
    {delivery_matrix_html}
  </section>
</div>

<script>
// Zero-CDN Native WebGL 1.0 Industrial CAD Engine v1.3
// Features: Blinn-Phong + Fresnel Studio Shading, Crease-Edge Overlay, 3D ID-Picking,
// Single-Part Solo/Isolate & Smooth Camera Focus, Pan/Orbit/Zoom, XYZ Gizmo, Matrix & Steps
const PARTS = {parts_json};
const CTX_VOLS = {ctx_json};
const HW_ITEMS = {hw_json};
const STEPS = {steps_json};
const canvas = document.getElementById('cad3d');
const gizmoCanvas = document.getElementById('cadGizmo');
const gizmoCtx = gizmoCanvas ? gizmoCanvas.getContext('2d') : null;
const gl = canvas.getContext('webgl', {{ antialias: true, preserveDrawingBuffer: true, alpha: true }});

function b64ToF32(b64) {{
  const bin = atob(b64), u8 = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
  return new Float32Array(u8.buffer);
}}
function computeFlatNormals(pos) {{
  const nrm = new Float32Array(pos.length);
  for (let i = 0; i < pos.length; i += 9) {{
    const ux = pos[i+3]-pos[i], uy = pos[i+4]-pos[i+1], uz = pos[i+5]-pos[i+2];
    const vx = pos[i+6]-pos[i], vy = pos[i+7]-pos[i+1], vz = pos[i+8]-pos[i+2];
    let nx = uy*vz - uz*vy, ny = uz*vx - ux*vz, nz = ux*vy - uy*vx;
    const nl = Math.hypot(nx, ny, nz) || 1;
    nx /= nl; ny /= nl; nz /= nl;
    nrm[i]=nrm[i+3]=nrm[i+6]=nx; nrm[i+1]=nrm[i+4]=nrm[i+7]=ny; nrm[i+2]=nrm[i+5]=nrm[i+8]=nz;
  }}
  return nrm;
}}
function extractCreaseEdges(pos, nrm, cosThresh) {{
  // Extract sharp CAD edges (dihedral > ~28 deg) and boundary edges for crisp silhouette clarity
  const edgeMap = new Map();
  const q = x => Math.round(x * 100);
  const vKey = (x, y, z) => q(x) + ',' + q(y) + ',' + q(z);
  const out = [];
  for (let i = 0; i < pos.length; i += 9) {{
    const nx = nrm[i], ny = nrm[i+1], nz = nrm[i+2];
    const verts = [
      [pos[i], pos[i+1], pos[i+2]],
      [pos[i+3], pos[i+4], pos[i+5]],
      [pos[i+6], pos[i+7], pos[i+8]],
    ];
    for (let e = 0; e < 3; e++) {{
      const a = verts[e], b = verts[(e + 1) % 3];
      const ka = vKey(a[0], a[1], a[2]), kb = vKey(b[0], b[1], b[2]);
      const ek = ka < kb ? (ka + '|' + kb) : (kb + '|' + ka);
      const prev = edgeMap.get(ek);
      if (!prev) {{
        edgeMap.set(ek, [nx, ny, nz, a[0], a[1], a[2], b[0], b[1], b[2], 1]);
      }} else {{
        prev[9] += 1;
        const dot = prev[0]*nx + prev[1]*ny + prev[2]*nz;
        if (dot < cosThresh) {{
          out.push(a[0], a[1], a[2], b[0], b[1], b[2]);
          prev[9] = 99; // already emitted
        }}
      }}
    }}
  }}
  for (const v of edgeMap.values()) {{
    if (v[9] === 1) out.push(v[3], v[4], v[5], v[6], v[7], v[8]);
  }}
  return new Float32Array(out);
}}
function hexRgb(hex) {{
  const c = (hex || '#888888').replace('#','');
  return [(parseInt(c.slice(0,2),16)||136)/255, (parseInt(c.slice(2,4),16)||136)/255, (parseInt(c.slice(4,6),16)||136)/255];
}}
function makeBoxBuffers(cx, cy, cz, sx, sy, sz) {{
  const hx = sx/2, hy = sy/2, hz = sz/2;
  const faces = [
    [[cx-hx,cy-hy,cz+hz],[cx+hx,cy-hy,cz+hz],[cx+hx,cy+hy,cz+hz],[cx-hx,cy+hy,cz+hz],[0,0,1]],
    [[cx-hx,cy+hy,cz-hz],[cx+hx,cy+hy,cz-hz],[cx+hx,cy-hy,cz-hz],[cx-hx,cy-hy,cz-hz],[0,0,-1]],
    [[cx-hx,cy-hy,cz-hz],[cx+hx,cy-hy,cz-hz],[cx+hx,cy-hy,cz+hz],[cx-hx,cy-hy,cz+hz],[0,-1,0]],
    [[cx+hx,cy+hy,cz-hz],[cx-hx,cy+hy,cz-hz],[cx-hx,cy+hy,cz+hz],[cx+hx,cy+hy,cz+hz],[0,1,0]],
    [[cx+hx,cy-hy,cz-hz],[cx+hx,cy+hy,cz-hz],[cx+hx,cy+hy,cz+hz],[cx+hx,cy-hy,cz+hz],[1,0,0]],
    [[cx-hx,cy+hy,cz-hz],[cx-hx,cy-hy,cz-hz],[cx-hx,cy-hy,cz+hz],[cx-hx,cy+hy,cz+hz],[-1,0,0]],
  ];
  const pos = [], nrm = [];
  for (const [a,b,c,d,n] of faces) {{
    pos.push(...a,...b,...c, ...a,...c,...d);
    for (let k=0;k<6;k++) nrm.push(...n);
  }}
  const x0=cx-hx, x1=cx+hx, y0=cy-hy, y1=cy+hy, z0=cz-hz, z1=cz+hz;
  const edges = new Float32Array([
    x0,y0,z0, x1,y0,z0,  x1,y0,z0, x1,y1,z0,  x1,y1,z0, x0,y1,z0,  x0,y1,z0, x0,y0,z0,
    x0,y0,z1, x1,y0,z1,  x1,y0,z1, x1,y1,z1,  x1,y1,z1, x0,y1,z1,  x0,y1,z1, x0,y0,z1,
    x0,y0,z0, x0,y0,z1,  x1,y0,z0, x1,y0,z1,  x1,y1,z0, x1,y1,z1,  x0,y1,z0, x0,y1,z1
  ]);
  return {{ pos: new Float32Array(pos), nrm: new Float32Array(nrm), count: 36, edges, edgeCount: 24 }};
}}

function makeCylinderBuffers(cx, cy, cz, r, h, segs = 40) {{
  const z0 = cz - h/2, z1 = cz + h/2;
  const pos = [], nrm = [], edges = [];
  for (let i = 0; i < segs; i++) {{
    const a0 = (i / segs) * Math.PI * 2, a1 = ((i + 1) / segs) * Math.PI * 2;
    const c0 = Math.cos(a0), s0 = Math.sin(a0), c1 = Math.cos(a1), s1 = Math.sin(a1);
    const x0 = cx + r*c0, y0 = cy + r*s0, x1 = cx + r*c1, y1 = cy + r*s1;
    const am = (a0 + a1) / 2, nx = Math.cos(am), ny = Math.sin(am);
    pos.push(x0,y0,z0, x1,y1,z0, x1,y1,z1, x0,y0,z0, x1,y1,z1, x0,y0,z1);
    for (let k=0;k<6;k++) nrm.push(nx, ny, 0);
    pos.push(cx,cy,z1, x0,y0,z1, x1,y1,z1);
    for (let k=0;k<3;k++) nrm.push(0, 0, 1);
    pos.push(cx,cy,z0, x1,y1,z0, x0,y0,z0);
    for (let k=0;k<3;k++) nrm.push(0, 0, -1);
    edges.push(x0,y0,z0, x1,y1,z0, x0,y0,z1, x1,y1,z1);
  }}
  return {{ pos: new Float32Array(pos), nrm: new Float32Array(nrm), count: pos.length / 3, edges: new Float32Array(edges), edgeCount: edges.length / 3 }};
}}

function ctxVolumeDims(v) {{
  const [cx,cy,cz] = v.center || [0,0,0];
  if ((v.shape || '').toLowerCase() === 'cylinder') {{
    const d = v.diameter_mm ?? (v.radius_mm ? v.radius_mm * 2 : ((v.size && v.size[0]) || 20));
    const h = v.height_mm ?? ((v.size && v.size[2]) || 1.6);
    return {{ isCyl: true, cx, cy, cz, r: d / 2, sx: d, sy: d, sz: h }};
  }}
  const [sx,sy,sz] = v.size || [10,10,10];
  return {{ isCyl: false, cx, cy, cz, r: sx / 2, sx, sy, sz }};
}}

// Compute assembly bounding box + per-part span + Knolling Parts Matrix offsets
let gMin = [1e9,1e9,1e9], gMax = [-1e9,-1e9,-1e9];
let maxCellW = 20, maxCellD = 20;
PARTS.forEach((p, idx) => {{
  p._idx = idx;
  const [ox, oy, oz] = p.offset; const b = p.bbox;
  p.size = [b[1]-b[0], b[3]-b[2], b[5]-b[4]];
  p.span = Math.max(8, Math.hypot(p.size[0], p.size[1], p.size[2]));
  p.center = [(b[0]+b[1])/2 + ox, (b[2]+b[3])/2 + oy, (b[4]+b[5])/2 + oz];
  maxCellW = Math.max(maxCellW, p.size[0]);
  maxCellD = Math.max(maxCellD, p.size[1]);
  gMin[0] = Math.min(gMin[0], b[0]+ox); gMax[0] = Math.max(gMax[0], b[1]+ox);
  gMin[1] = Math.min(gMin[1], b[2]+oy); gMax[1] = Math.max(gMax[1], b[3]+oy);
  gMin[2] = Math.min(gMin[2], b[4]+oz); gMax[2] = Math.max(gMax[2], b[5]+oz);
}});
CTX_VOLS.forEach(v => {{
  const d = ctxVolumeDims(v);
  v._dims = d;
  v.size = [d.sx, d.sy, d.sz];
  maxCellW = Math.max(maxCellW, d.sx);
  maxCellD = Math.max(maxCellD, d.sy);
  gMin[0] = Math.min(gMin[0], d.cx-d.sx/2); gMax[0] = Math.max(gMax[0], d.cx+d.sx/2);
  gMin[1] = Math.min(gMin[1], d.cy-d.sy/2); gMax[1] = Math.max(gMax[1], d.cy+d.sy/2);
  gMin[2] = Math.min(gMin[2], d.cz-d.sz/2); gMax[2] = Math.max(gMax[2], d.cz+d.sz/2);
}});
const gCenter = [(gMin[0]+gMax[0])/2, (gMin[1]+gMax[1])/2, (gMin[2]+gMax[2])/2];
const gSpan = Math.max(20, Math.hypot(gMax[0]-gMin[0], gMax[1]-gMin[1], gMax[2]-gMin[2]));

// Compute Knolling Matrix layout (includes both STL PARTS and CTX_VOLS PCBs/COTS when showCtx is ON)
let matrixSpan = gSpan;
function recomputeMatrixLayout(includeCtx) {{
  const items = includeCtx ? [...PARTS, ...CTX_VOLS] : [...PARTS];
  if (!items.length) {{ matrixSpan = gSpan; return; }}
  let cw = 20, cd = 20;
  items.forEach(it => {{ cw = Math.max(cw, it.size[0]); cd = Math.max(cd, it.size[1]); }});
  const mCols = Math.max(1, Math.ceil(Math.sqrt(items.length)));
  const mRows = Math.max(1, Math.ceil(items.length / mCols));
  const cellX = cw + 16, cellY = cd + 16;
  items.forEach((it, idx) => {{
    const col = idx % mCols, row = Math.floor(idx / mCols);
    const tx = gCenter[0] + (col - (mCols - 1) / 2) * cellX;
    const ty = gCenter[1] + ((mRows - 1) / 2 - row) * cellY;
    if (it.bbox) {{
      const b = it.bbox;
      it.matrixShift = [tx - (b[0]+b[1])/2, ty - (b[2]+b[3])/2, gMin[2] - b[4]];
    }} else if (it._dims) {{
      const d = it._dims;
      it.matrixShift = [tx - d.cx, ty - d.cy, gMin[2] - (d.cz - d.sz/2)];
    }}
  }});
  matrixSpan = Math.max(gSpan, Math.hypot(mCols * cellX, mRows * cellY) * 0.95);
}}
recomputeMatrixLayout(true);

function partMatchesToken(p, tok) {{
  const t = String(tok || '').toLowerCase();
  return t === p.id.toLowerCase() || t === p.name.toLowerCase() || t === p.file.toLowerCase();
}}
if (STEPS.length) {{
  STEPS.forEach((st, idx) => {{
    const sNum = st.step ?? (idx + 1);
    (st.parts || []).forEach(tok => {{
      PARTS.forEach(p => {{ if (partMatchesToken(p, tok) && !p.step) p.step = sNum; }});
    }});
  }});
}}

// Dynamic camera state (supports dynamic orbit pivot, smooth animation, panning & solo focus)
let target = [...gCenter];
let yaw = 0.72, pitch = 0.45, dist = gSpan * 1.42, explode = 0.0;
let ghost = false, showCtx = true, showEdges = true, matrixMode = false;
let selectedId = null, soloId = null;
const hiddenIds = new Set();
let activeStepIdx = -1;
let playTimer = null;
let animFrame = null;

function getPartShift(p) {{
  if (soloId === p.id) {{
    // Center isolated part cleanly at origin of local inspect space (its own offset)
    return [p.offset[0], p.offset[1], p.offset[2]];
  }}
  if (matrixMode) return p.matrixShift;
  return [
    p.offset[0] + (p.center[0] - gCenter[0]) * explode * 0.7,
    p.offset[1] + (p.center[1] - gCenter[1]) * explode * 0.7,
    p.offset[2] + (p.center[2] - gCenter[2]) * explode * 0.7
  ];
}}
function getPartWorldCenter(p) {{
  const sh = getPartShift(p), b = p.bbox;
  return [(b[0]+b[1])/2 + sh[0], (b[2]+b[3])/2 + sh[1], (b[4]+b[5])/2 + sh[2]];
}}
function getActiveSpan() {{
  if (soloId) {{
    const p = PARTS.find(x => x.id === soloId);
    if (p) return p.span;
  }}
  if (selectedId) {{
    const p = PARTS.find(x => x.id === selectedId);
    if (p) return Math.min(matrixMode ? matrixSpan : gSpan, Math.max(p.span, gSpan * 0.25));
  }}
  return matrixMode ? matrixSpan : gSpan;
}}

function animateCamTo(toTarget, toDist, toYaw, toPitch, ms = 260) {{
  if (animFrame) cancelAnimationFrame(animFrame);
  const sT = [...target], sD = dist, sY = yaw, sP = pitch;
  const t0 = performance.now();
  function step(now) {{
    const u = Math.min(1, (now - t0) / ms);
    const e = 1 - Math.pow(1 - u, 3);
    target = [sT[0]+(toTarget[0]-sT[0])*e, sT[1]+(toTarget[1]-sT[1])*e, sT[2]+(toTarget[2]-sT[2])*e];
    dist = sD + (toDist - sD) * e;
    if (toYaw !== null && toYaw !== undefined) yaw = sY + (toYaw - sY) * e;
    if (toPitch !== null && toPitch !== undefined) pitch = sP + (toPitch - sP) * e;
    render3D();
    if (u < 1) animFrame = requestAnimationFrame(step);
    else animFrame = null;
  }}
  animFrame = requestAnimationFrame(step);
}}

// Build WebGL shaders (Blinn-Phong + Fresnel Studio Shading + Pick/Unlit mode)
const vsSrc = `
  attribute vec3 aPos; attribute vec3 aNrm;
  uniform mat4 uMVP; uniform vec3 uShift;
  varying vec3 vNrm; varying vec3 vWorldPos;
  void main() {{
    vec3 wp = aPos + uShift;
    vWorldPos = wp;
    vNrm = aNrm;
    gl_Position = uMVP * vec4(wp, 1.0);
  }}`;
const fsSrc = `
  precision mediump float;
  uniform vec4 uColor; uniform float uUnlit; uniform vec3 uEye; uniform float uBoost;
  varying vec3 vNrm; varying vec3 vWorldPos;
  void main() {{
    if (uUnlit > 0.5) {{ gl_FragColor = uColor; return; }}
    vec3 n = normalize(vNrm);
    if (!gl_FrontFacing) n = -n;
    vec3 v = normalize(uEye - vWorldPos);
    vec3 l1 = normalize(vec3(0.58, -0.46, 0.72));
    vec3 l2 = normalize(vec3(-0.62, 0.54, 0.36));
    float d1 = max(dot(n, l1), 0.0) * 0.56 + max(dot(-n, l1), 0.0) * 0.12;
    float d2 = max(dot(n, l2), 0.0) * 0.24;
    float hemi = 0.28 + 0.14 * (n.z * 0.5 + 0.5);
    vec3 h1 = normalize(l1 + v);
    float spec = pow(max(dot(n, h1), 0.0), 28.0) * 0.16;
    float rim = pow(1.0 - max(dot(n, v), 0.0), 3.0) * 0.11;
    vec3 base = uColor.rgb * min(1.16, hemi + d1 + d2) + vec3(spec) + uColor.rgb * rim;
    base = mix(base, vec3(1.0, 0.96, 0.86), uBoost * 0.18);
    gl_FragColor = vec4(min(base, vec3(1.0)), uColor.a);
  }}`;

function compile(type, src) {{
  const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s;
}}
let prog, aPos, aNrm, uMVP, uShift, uColor, uUnlit, uEye, uBoost;
let gridBuf, gridCount = 0, gridStepMm = 10;

if (gl) {{
  prog = gl.createProgram();
  gl.attachShader(prog, compile(gl.VERTEX_SHADER, vsSrc));
  gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, fsSrc));
  gl.linkProgram(prog);
  gl.useProgram(prog);
  aPos = gl.getAttribLocation(prog, 'aPos');
  aNrm = gl.getAttribLocation(prog, 'aNrm');
  uMVP = gl.getUniformLocation(prog, 'uMVP');
  uShift = gl.getUniformLocation(prog, 'uShift');
  uColor = gl.getUniformLocation(prog, 'uColor');
  uUnlit = gl.getUniformLocation(prog, 'uUnlit');
  uEye = gl.getUniformLocation(prog, 'uEye');
  uBoost = gl.getUniformLocation(prog, 'uBoost');

  PARTS.forEach(p => {{
    const pos = b64ToF32(p.pos_b64);
    const nrm = p.nrm_b64 ? b64ToF32(p.nrm_b64) : computeFlatNormals(pos);
    const edges = extractCreaseEdges(pos, nrm, 0.88);
    p.vBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, p.vBuf); gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
    p.nBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, p.nBuf); gl.bufferData(gl.ARRAY_BUFFER, nrm, gl.STATIC_DRAW);
    p.eBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, p.eBuf); gl.bufferData(gl.ARRAY_BUFFER, edges, gl.STATIC_DRAW);
    p.vCount = p.sampled_tris * 3;
    p.eCount = edges.length / 3;
    p.rgb = hexRgb(p.color);
  }});
  CTX_VOLS.forEach(v => {{
    const d = ctxVolumeDims(v);
    const b = d.isCyl ? makeCylinderBuffers(d.cx,d.cy,d.cz,d.r,d.sz) : makeBoxBuffers(d.cx,d.cy,d.cz,d.sx,d.sy,d.sz);
    v.vBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, v.vBuf); gl.bufferData(gl.ARRAY_BUFFER, b.pos, gl.STATIC_DRAW);
    v.nBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, v.nBuf); gl.bufferData(gl.ARRAY_BUFFER, b.nrm, gl.STATIC_DRAW);
    v.eBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, v.eBuf); gl.bufferData(gl.ARRAY_BUFFER, b.edges, gl.STATIC_DRAW);
    v.vCount = b.count;
    v.eCount = b.edgeCount;
    v.rgb = hexRgb(v.color || '#C8A97E');
    v.alpha = v.alpha ?? 0.16;
  }});
  gridStepMm = Math.pow(10, Math.floor(Math.log10(matrixSpan / 6)));
  const half = Math.ceil((matrixSpan * 0.9) / gridStepMm) * gridStepMm;
  const gLines = [];
  for (let t = -half; t <= half + 0.01; t += gridStepMm) {{
    gLines.push(gCenter[0]+t, gCenter[1]-half, gMin[2]-0.4, gCenter[0]+t, gCenter[1]+half, gMin[2]-0.4);
    gLines.push(gCenter[0]-half, gCenter[1]+t, gMin[2]-0.4, gCenter[0]+half, gCenter[1]+t, gMin[2]-0.4);
  }}
  gridBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, gridBuf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(gLines), gl.STATIC_DRAW);
  gridCount = gLines.length / 3;
}}

function mul4(a, b) {{
  const o = new Float32Array(16);
  for (let c=0;c<4;c++) for (let r=0;r<4;r++)
    o[c*4+r] = a[r]*b[c*4] + a[4+r]*b[c*4+1] + a[8+r]*b[c*4+2] + a[12+r]*b[c*4+3];
  return o;
}}
function perspective(fov, asp, n, f) {{
  const t = 1 / Math.tan(fov/2), m = new Float32Array(16);
  m[0]=t/asp; m[5]=t; m[10]=(f+n)/(n-f); m[11]=-1; m[14]=(2*f*n)/(n-f); return m;
}}
function lookAt(eye, ctr, up) {{
  let zx=eye[0]-ctr[0], zy=eye[1]-ctr[1], zz=eye[2]-ctr[2];
  let zl=Math.hypot(zx,zy,zz)||1; zx/=zl; zy/=zl; zz/=zl;
  let xx=up[1]*zz-up[2]*zy, xy=up[2]*zx-up[0]*zz, xz=up[0]*zy-up[1]*zx;
  let xl=Math.hypot(xx,xy,xz)||1; xx/=xl; xy/=xl; xz/=xl;
  let yx=zy*xz-zz*xy, yy=zz*xx-zx*xz, yz=zx*xy-zy*xx;
  return new Float32Array([
    xx,yx,zx,0, xy,yy,zy,0, xz,yz,zz,0,
    -(xx*eye[0]+xy*eye[1]+xz*eye[2]), -(yx*eye[0]+yy*eye[1]+yz*eye[2]), -(zx*eye[0]+zy*eye[1]+zz*eye[2]), 1
  ]);
}}

function drawMesh(vBuf, nBuf, count, shift, rgba, unlit, boost = 0.0) {{
  if (!count) return;
  gl.bindBuffer(gl.ARRAY_BUFFER, vBuf);
  gl.enableVertexAttribArray(aPos);
  gl.vertexAttribPointer(aPos, 3, gl.FLOAT, false, 0, 0);
  if (nBuf) {{
    gl.bindBuffer(gl.ARRAY_BUFFER, nBuf);
    gl.enableVertexAttribArray(aNrm);
    gl.vertexAttribPointer(aNrm, 3, gl.FLOAT, false, 0, 0);
  }} else {{
    gl.disableVertexAttribArray(aNrm);
  }}
  gl.uniform3fv(uShift, shift);
  gl.uniform4fv(uColor, rgba);
  gl.uniform1f(uUnlit, unlit ? 1.0 : 0.0);
  gl.uniform1f(uBoost, boost);
  gl.drawArrays(unlit ? gl.LINES : gl.TRIANGLES, 0, count);
}}

function getCameraEye() {{
  return [
    target[0] + dist * Math.cos(pitch) * Math.cos(yaw),
    target[1] + dist * Math.cos(pitch) * Math.sin(yaw),
    target[2] + dist * Math.sin(pitch)
  ];
}}

function drawGizmo() {{
  if (!gizmoCtx) return;
  const ctx = gizmoCtx, w = gizmoCanvas.width, h = gizmoCanvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.beginPath();
  ctx.arc(w/2, h/2, 50, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(255,255,255,0.78)';
  ctx.fill();
  ctx.strokeStyle = 'rgba(24,24,27,0.18)';
  ctx.lineWidth = 2;
  ctx.stroke();

  const eye = getCameraEye();
  const vm = lookAt(eye, target, [0, 0, 1]);
  const axes = [
    {{ lbl: 'X', v: [1,0,0], col: '#DC2626' }},
    {{ lbl: 'Y', v: [0,1,0], col: '#16A34A' }},
    {{ lbl: 'Z', v: [0,0,1], col: '#2563EB' }},
  ].map(a => {{
    const x = vm[0]*a.v[0] + vm[4]*a.v[1] + vm[8]*a.v[2];
    const y = vm[1]*a.v[0] + vm[5]*a.v[1] + vm[9]*a.v[2];
    const z = vm[2]*a.v[0] + vm[6]*a.v[1] + vm[10]*a.v[2];
    return {{ ...a, sx: w/2 + x*34, sy: h/2 - y*34, z }};
  }}).sort((a, b) => a.z - b.z);

  axes.forEach(a => {{
    ctx.beginPath();
    ctx.moveTo(w/2, h/2);
    ctx.lineTo(a.sx, a.sy);
    ctx.strokeStyle = a.col;
    ctx.lineWidth = 3;
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(a.sx, a.sy, 9, 0, Math.PI*2);
    ctx.fillStyle = a.col;
    ctx.fill();
    ctx.fillStyle = '#FFF';
    ctx.font = 'bold 11px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(a.lbl, a.sx, a.sy + 0.5);
  }});
}}

function render3D(pickMode = false) {{
  if (!gl) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const cw = canvas.clientWidth || 880, ch = canvas.clientHeight || 540;
  if (canvas.width !== cw*dpr || canvas.height !== ch*dpr) {{ canvas.width = cw*dpr; canvas.height = ch*dpr; }}
  gl.viewport(0, 0, canvas.width, canvas.height);
  gl.clearColor(0, 0, 0, 0);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);

  const curSpan = Math.max(8, getActiveSpan());
  const eye = getCameraEye();
  const mvp = mul4(perspective(0.66, cw/ch, Math.max(0.2, curSpan*0.01), Math.max(gSpan, matrixSpan)*25), lookAt(eye, target, [0, 0, 1]));
  gl.uniformMatrix4fv(uMVP, false, mvp);
  gl.uniform3fv(uEye, eye);

  if (pickMode) {{
    gl.disable(gl.BLEND);
    gl.disable(gl.POLYGON_OFFSET_FILL);
    for (const p of PARTS) {{
      if (hiddenIds.has(p.id)) continue;
      if (soloId && p.id !== soloId) continue;
      const code = p._idx + 1;
      const rgba = [(code & 255) / 255, ((code >> 8) & 255) / 255, 0.0, 1.0];
      drawMesh(p.vBuf, p.nBuf, p.vCount, getPartShift(p), rgba, true);
    }}
    return;
  }}

  gl.enable(gl.BLEND);
  gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);

  if (!soloId) {{
    const isDk = document.documentElement.dataset.theme === 'dark';
    drawMesh(gridBuf, null, gridCount, [0,0,0], isDk ? [0.55, 0.64, 0.78, 0.24] : [0.52, 0.50, 0.45, 0.32], true);
  }}

  const curStepObj = (activeStepIdx >= 0 && STEPS[activeStepIdx]) ? STEPS[activeStepIdx] : null;
  const curStepNum = curStepObj ? (curStepObj.step ?? (activeStepIdx + 1)) : null;

  const transparent = [];
  gl.enable(gl.POLYGON_OFFSET_FILL);
  gl.polygonOffset(1.0, 1.0);

  for (const p of PARTS) {{
    if (hiddenIds.has(p.id)) continue;
    if (soloId && p.id !== soloId) continue;
    const shift = getPartShift(p);
    let alpha = 1.0;
    const isSel = selectedId && p.id === selectedId;

    if (soloId === p.id) {{
      alpha = 1.0;
    }} else if (curStepNum !== null && !matrixMode) {{
      const pStep = p.step || 1;
      if (pStep > curStepNum) alpha = 0.05;
      else if (pStep < curStepNum) alpha = selectedId ? (isSel ? 1.0 : 0.16) : 0.65;
      else alpha = (selectedId && !isSel) ? 0.20 : 1.0;
    }} else {{
      const isDim = (selectedId && !isSel) || (ghost && !isSel);
      if (isDim) alpha = 0.14;
    }}

    if (alpha < 0.99) {{
      transparent.push([p, shift, alpha]);
    }} else {{
      drawMesh(p.vBuf, p.nBuf, p.vCount, shift, [p.rgb[0], p.rgb[1], p.rgb[2], 1.0], false, isSel ? 1.0 : 0.0);
      if (showEdges && p.eCount) {{
        drawMesh(p.eBuf, null, p.eCount, shift, isSel ? [0.06, 0.46, 0.43, 0.62] : [0.09, 0.09, 0.11, 0.34], true);
      }}
    }}
  }}
  gl.disable(gl.POLYGON_OFFSET_FILL);

  if (showCtx && matrixMode && !soloId) {{
    for (const v of CTX_VOLS) {{
      const vs = v.matrixShift || [0,0,0];
      drawMesh(v.vBuf, v.nBuf, v.vCount, vs, [v.rgb[0], v.rgb[1], v.rgb[2], Math.max(v.alpha, 0.88)], false);
      drawMesh(v.eBuf, null, v.eCount, vs, [v.rgb[0]*0.45, v.rgb[1]*0.45, v.rgb[2]*0.45, 0.85], true);
    }}
  }}
  gl.depthMask(false);
  for (const [p, shift, alpha] of transparent) {{
    drawMesh(p.vBuf, p.nBuf, p.vCount, shift, [p.rgb[0], p.rgb[1], p.rgb[2], alpha], false, 0.0);
    if (showEdges && alpha >= 0.45 && p.eCount) {{
      drawMesh(p.eBuf, null, p.eCount, shift, [0.09, 0.09, 0.11, alpha * 0.28], true);
    }}
  }}
  if (showCtx && !matrixMode && !soloId) {{
    for (const v of CTX_VOLS) {{
      drawMesh(v.vBuf, v.nBuf, v.vCount, [0,0,0], [v.rgb[0], v.rgb[1], v.rgb[2], v.alpha], false);
      drawMesh(v.eBuf, null, v.eCount, [0,0,0], [v.rgb[0]*0.55, v.rgb[1]*0.55, v.rgb[2]*0.55, 0.55], true);
    }}
  }}
  gl.depthMask(true);

  drawGizmo();

  let modeTag = matrixMode ? '矩阵平铺' : (curStepNum !== null ? `第 ${{curStepNum}}/${{STEPS.length}} 步` : '整机装配');
  let dimStr = `包络 ${{(gMax[0]-gMin[0]).toFixed(0)}}×${{(gMax[1]-gMin[1]).toFixed(0)}}×${{(gMax[2]-gMin[2]).toFixed(0)}} mm · 网格 ${{gridStepMm}} mm`;
  if (soloId) {{
    const sp = PARTS.find(x => x.id === soloId);
    if (sp) {{
      modeTag = `独显检视 · ${{sp.name}}`;
      dimStr = `${{sp.size[0].toFixed(1)}}×${{sp.size[1].toFixed(1)}}×${{sp.size[2].toFixed(1)}} mm · ${{sp.n_tris}} tris`;
    }}
  }}
  document.getElementById('hudInfo').textContent = `${{modeTag}} · ${{dimStr}}`;
}}

function pickPartAt(clientX, clientY) {{
  if (!gl) return null;
  const rect = canvas.getBoundingClientRect();
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const px = Math.floor((clientX - rect.left) * dpr);
  const py = Math.floor((rect.height - (clientY - rect.top)) * dpr);
  if (px < 0 || py < 0 || px >= canvas.width || py >= canvas.height) return null;
  render3D(true);
  const pixel = new Uint8Array(4);
  gl.readPixels(px, py, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
  render3D(false);
  const code = pixel[0] + (pixel[1] << 8);
  return (code >= 1 && code <= PARTS.length) ? PARTS[code - 1] : null;
}}

// Single-part inspection & camera actions
function updateInspector() {{
  const bar = document.getElementById('partInspector');
  const p = PARTS.find(x => x.id === (soloId || selectedId));
  if (!p) {{
    bar.classList.remove('show');
    return;
  }}
  bar.classList.add('show');
  document.getElementById('piSwatch').style.background = p.color;
  document.getElementById('piName').textContent = p.name;
  document.getElementById('piDims').textContent = `${{p.size[0].toFixed(1)}} × ${{p.size[1].toFixed(1)}} × ${{p.size[2].toFixed(1)}} mm · ${{p.n_tris}} tris`;
  const btnSolo = document.getElementById('btnPiSolo');
  btnSolo.classList.toggle('on', soloId === p.id);
  btnSolo.textContent = (soloId === p.id) ? '退出独显' : '仅看此件';
  document.getElementById('btnPiDl').href = p.href;
}}

function focusPart(id, isolate = false) {{
  const p = PARTS.find(x => x.id === id);
  if (!p) return;
  hiddenIds.delete(id);
  selectedId = id;
  if (isolate) soloId = id;
  const ctr = getPartWorldCenter(p);
  animateCamTo(ctr, Math.max(18, p.span * 1.75), null, null);
  updateInspector();
  renderPartList();
  renderStepPanel();
}}

function exitSoloAndReset(resetAngles = false) {{
  soloId = null;
  selectedId = null;
  const baseSpan = matrixMode ? matrixSpan : gSpan;
  animateCamTo([...gCenter], baseSpan * 1.42, resetAngles ? 0.72 : null, resetAngles ? 0.45 : null);
  updateInspector();
  renderPartList();
  renderStepPanel();
}}

// Build categorized part & hardware catalog with eye & solo-focus buttons
const CAT_LABELS = {{ printed: '3D 打印与结构件', pcb: '自制 PCB 板卡', electronics: '外购电子与模组', fasteners: '标准五金紧固件' }};
const partList = document.getElementById('partList');

function renderPartList() {{
  partList.innerHTML = '';
  const btnShowAll = document.getElementById('btnShowAll');
  if (btnShowAll) btnShowAll.style.display = hiddenIds.size ? 'inline-block' : 'none';
  const curStepNum = (activeStepIdx >= 0 && STEPS[activeStepIdx]) ? (STEPS[activeStepIdx].step ?? (activeStepIdx + 1)) : null;
  const groups = {{ printed: [], pcb: [], electronics: [], fasteners: [] }};
  PARTS.forEach(p => {{ (groups[p.category] || groups.printed).push({{ ...p, _isStl: true }}); }});
  HW_ITEMS.forEach(h => {{ (groups[h.category || 'fasteners'] || groups.fasteners).push({{ ...h, _isStl: false }}); }});

  for (const [cat, items] of Object.entries(groups)) {{
    if (!items.length) continue;
    const hdr = document.createElement('div');
    hdr.className = 'cat-hdr';
    hdr.innerHTML = `<span>${{CAT_LABELS[cat] || cat}}</span><span>${{items.length}} 项</span>`;
    partList.appendChild(hdr);

    items.forEach(item => {{
      const isHidden = item._isStl && hiddenIds.has(item.id);
      const isSolo = item._isStl && soloId === item.id;
      const isActive = item._isStl && selectedId === item.id;
      const el = document.createElement('div');
      el.className = 'part-item' + (item._isStl ? '' : ' hw-static') + (isSolo ? ' solo' : (isActive ? ' active' : '')) + (isHidden ? ' hidden-part' : '');
      let pillHtml = '';
      if (curStepNum !== null && item.step) {{
        if (item.step < curStepNum) pillHtml = '<span class="st-pill done">已装</span>';
        else if (item.step === curStepNum) pillHtml = '<span class="st-pill curr">本步</span>';
        else pillHtml = `<span class="st-pill">第${{item.step}}步</span>`;
      }} else if (item.step) {{
        pillHtml = `<span class="st-pill">第${{item.step}}步</span>`;
      }}
      const sw = item.color ? `<i class="swatch" style="background:${{item.color}}"></i>` : '';
      const dims = item._isStl ? `${{item.size[0].toFixed(0)}}×${{item.size[1].toFixed(0)}}×${{item.size[2].toFixed(0)}}mm` : '';
      const meta = item._isStl ? `${{dims}} · ${{item.process}}${{item.note ? ' · ' + item.note : ''}}` : `${{item.spec || ''}}`;
      const tools = item._isStl
        ? `<button type="button" class="pt-btn${{isSolo ? ' on' : ''}}" data-act="solo" title="独显并聚焦此零件">🎯</button><button type="button" class="pt-btn" data-act="eye" title="${{isHidden ? '显示' : '隐藏'}}">${{isHidden ? '🚫' : '👁'}}</button>`
        : '';
      el.innerHTML = `<div class="part-head"><span>${{sw}}${{item.name}}</span><span class="part-tools">${{pillHtml}}<span style="font-size:11px;color:#71717A;">×${{item.qty || 1}}</span>${{tools}}</span></div><div class="part-meta">${{meta}}</div>`;

      if (item._isStl) {{
        el.onclick = (ev) => {{
          const actBtn = ev.target.closest('[data-act]');
          if (actBtn) {{
            ev.stopPropagation();
            const act = actBtn.dataset.act;
            if (act === 'solo') {{
              if (soloId === item.id) exitSoloAndReset(false);
              else focusPart(item.id, true);
            }} else if (act === 'eye') {{
              if (hiddenIds.has(item.id)) hiddenIds.delete(item.id);
              else {{
                hiddenIds.add(item.id);
                if (soloId === item.id) soloId = null;
                if (selectedId === item.id) selectedId = null;
              }}
              updateInspector(); renderPartList(); render3D();
            }}
            return;
          }}
          if (selectedId === item.id && !soloId) {{
            selectedId = null;
            updateInspector(); renderPartList(); renderStepPanel(); render3D();
          }} else {{
            if (soloId && soloId !== item.id) soloId = item.id;
            focusPart(item.id, Boolean(soloId));
          }}
        }};
        el.ondblclick = () => {{
          if (soloId === item.id) exitSoloAndReset(false);
          else focusPart(item.id, true);
        }};
      }}
      partList.appendChild(el);
    }});
  }}
}}

// Step-by-step Assembly Guide controller
function setStep(idx) {{
  activeStepIdx = idx;
  soloId = null;
  if (idx >= 0 && matrixMode) {{
    matrixMode = false;
    document.getElementById('btnMatrix').classList.remove('on');
    document.getElementById('btnMatrix').textContent = '零件矩阵：关';
  }}
  selectedId = null;
  animateCamTo([...gCenter], gSpan * 1.42, null, null);
  updateInspector();
  renderPartList();
  renderStepPanel();
}}

function renderStepPanel() {{
  if (!STEPS.length) return;
  const btns = document.getElementById('stepBtns');
  btns.innerHTML = '';
  STEPS.forEach((st, idx) => {{
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = String(st.step ?? (idx + 1));
    if (idx === activeStepIdx) b.className = 'active';
    b.onclick = () => {{ stopPlay(); setStep(idx); }};
    btns.appendChild(b);
  }});

  const head = document.getElementById('stepHead');
  const desc = document.getElementById('stepDesc');
  const chips = document.getElementById('stepChips');
  chips.innerHTML = '';
  if (activeStepIdx < 0) {{
    head.textContent = `整机装配总览（共 ${{STEPS.length}} 步）`;
    desc.textContent = '点击上方步骤号或「下一步」开始逐层拆解装配；单击或双击任意零件即可近距离聚焦独显。';
  }} else {{
    const st = STEPS[activeStepIdx];
    const sNum = st.step ?? (activeStepIdx + 1);
    head.textContent = `第 ${{sNum}} 步｜${{st.title || ''}}`;
    desc.textContent = st.desc || '';
    const stepParts = PARTS.filter(p => p.step === sNum);
    stepParts.forEach(p => {{
      const c = document.createElement('button');
      c.type = 'button';
      c.className = 'step-chip' + (selectedId === p.id ? ' active' : '');
      c.innerHTML = `<i class="swatch" style="background:${{p.color}};width:9px;height:9px;"></i>${{p.name}} ×${{p.qty}}`;
      c.onclick = () => {{ focusPart(p.id, false); }};
      c.ondblclick = () => {{ focusPart(p.id, true); }};
      chips.appendChild(c);
    }});
  }}
}}

function stopPlay() {{
  if (playTimer) {{ clearInterval(playTimer); playTimer = null; }}
  const bp = document.getElementById('btnStepPlay');
  if (bp) bp.textContent = '▶ 自动播放';
}}

if (STEPS.length) {{
  document.getElementById('btnStepPrev').onclick = () => {{ stopPlay(); setStep(activeStepIdx <= 0 ? STEPS.length - 1 : activeStepIdx - 1); }};
  document.getElementById('btnStepNext').onclick = () => {{ stopPlay(); setStep((activeStepIdx + 1) % STEPS.length); }};
  document.getElementById('btnStepAll').onclick = () => {{ stopPlay(); setStep(-1); }};
  document.getElementById('btnStepPlay').onclick = () => {{
    if (playTimer) {{ stopPlay(); return; }}
    document.getElementById('btnStepPlay').textContent = '⏸ 暂停播放';
    if (activeStepIdx < 0) setStep(0);
    playTimer = setInterval(() => setStep((activeStepIdx + 1) % STEPS.length), 2400);
  }};
}}

// Orbit, Pan, Zoom & 3D Canvas Click-to-Pick
let dragMode = null; // 'orbit' | 'pan'
let downX = 0, downY = 0, lx = 0, ly = 0, movedDist = 0;

canvas.addEventListener('contextmenu', e => e.preventDefault());
canvas.addEventListener('mousedown', e => {{
  if (animFrame) {{ cancelAnimationFrame(animFrame); animFrame = null; }}
  dragMode = (e.button === 2 || e.button === 1 || e.shiftKey) ? 'pan' : 'orbit';
  downX = lx = e.clientX; downY = ly = e.clientY; movedDist = 0;
}});
window.addEventListener('mouseup', e => {{
  if (dragMode && movedDist < 4 && e.target === canvas && e.button === 0) {{
    const picked = pickPartAt(e.clientX, e.clientY);
    if (picked) {{
      if (selectedId === picked.id && !soloId) {{
        selectedId = null;
        updateInspector(); renderPartList(); renderStepPanel(); render3D();
      }} else {{
        focusPart(picked.id, Boolean(soloId));
      }}
    }} else if (!soloId && selectedId) {{
      selectedId = null;
      updateInspector(); renderPartList(); renderStepPanel(); render3D();
    }}
  }}
  dragMode = null;
}});
canvas.addEventListener('dblclick', e => {{
  const picked = pickPartAt(e.clientX, e.clientY);
  if (picked) {{
    if (soloId === picked.id) exitSoloAndReset(false);
    else focusPart(picked.id, true);
  }} else {{
    exitSoloAndReset(true);
  }}
}});
window.addEventListener('mousemove', e => {{
  if (!dragMode) return;
  const dx = e.clientX - lx, dy = e.clientY - ly;
  movedDist += Math.hypot(dx, dy);
  if (dragMode === 'orbit') {{
    yaw -= dx * 0.01;
    pitch = Math.max(-1.48, Math.min(1.48, pitch + dy * 0.01));
  }} else if (dragMode === 'pan') {{
    const panScale = dist * 0.0014;
    const rx = -Math.sin(yaw), ry = Math.cos(yaw), rz = 0;
    const ux = -Math.sin(pitch) * Math.cos(yaw), uy = -Math.sin(pitch) * Math.sin(yaw), uz = Math.cos(pitch);
    target[0] += (-dx * rx + dy * ux) * panScale;
    target[1] += (-dx * ry + dy * uy) * panScale;
    target[2] += (-dx * rz + dy * uz) * panScale;
  }}
  lx = e.clientX; ly = e.clientY;
  render3D();
}});
canvas.addEventListener('wheel', e => {{
  e.preventDefault();
  if (animFrame) {{ cancelAnimationFrame(animFrame); animFrame = null; }}
  const s = getActiveSpan();
  const maxS = Math.max(gSpan, matrixSpan);
  dist = Math.max(s * 0.25, Math.min(maxS * 4.8, dist * (e.deltaY > 0 ? 1.08 : 0.92)));
  render3D();
}}, {{ passive: false }});

// Inspector bar & HUD controls
document.getElementById('btnPiFocus').onclick = () => {{
  const id = soloId || selectedId;
  if (id) focusPart(id, Boolean(soloId));
}};
document.getElementById('btnPiSolo').onclick = () => {{
  const id = soloId || selectedId;
  if (!id) return;
  if (soloId === id) exitSoloAndReset(false);
  else focusPart(id, true);
}};
document.getElementById('btnPiHide').onclick = () => {{
  const id = soloId || selectedId;
  if (!id) return;
  hiddenIds.add(id);
  if (soloId === id) soloId = null;
  selectedId = null;
  updateInspector(); renderPartList(); render3D();
}};
document.getElementById('btnPiClose').onclick = () => exitSoloAndReset(false);
document.getElementById('btnShowAll').onclick = () => {{
  hiddenIds.clear();
  renderPartList(); render3D();
}};
document.getElementById('btnResetCam').onclick = () => exitSoloAndReset(true);
if (gizmoCanvas) gizmoCanvas.onclick = () => exitSoloAndReset(true);

document.getElementById('explodeRange').oninput = e => {{ explode = e.target.value / 100; render3D(); }};
document.getElementById('btnEdges').onclick = e => {{ showEdges = !showEdges; e.target.classList.toggle('on', showEdges); render3D(); }};
document.getElementById('btnGhost').onclick = e => {{ ghost = !ghost; e.target.classList.toggle('on', ghost); render3D(); }};
const btnCtx = document.getElementById('btnContext');
if (btnCtx) btnCtx.onclick = e => {{
  showCtx = !showCtx;
  e.target.classList.toggle('on', showCtx);
  recomputeMatrixLayout(showCtx);
  if (matrixMode) animateCamTo([...gCenter], matrixSpan * 1.42, null, null);
  else render3D();
}};

document.getElementById('btnMatrix').onclick = e => {{
  stopPlay();
  soloId = null;
  matrixMode = !matrixMode;
  e.target.classList.toggle('on', matrixMode);
  e.target.textContent = matrixMode ? '零件矩阵：开' : '零件矩阵：关';
  updateInspector(); renderPartList();
  if (matrixMode) animateCamTo([...gCenter], matrixSpan * 1.42, 0.78, 0.88);
  else animateCamTo([...gCenter], gSpan * 1.42, 0.72, 0.45);
}};

const presets = {{ iso: [0.72, 0.45], front: [-1.57, 0.05], side: [0.0, 0.05], top: [0.0, 1.46] }};
document.querySelectorAll('[data-cam]').forEach(b => {{
  b.onclick = () => {{
    const [ny, np] = presets[b.dataset.cam];
    const p = soloId ? PARTS.find(x => x.id === soloId) : null;
    const ctr = p ? getPartWorldCenter(p) : [...gCenter];
    const d = p ? Math.max(18, p.span * 1.75) : (matrixMode ? matrixSpan : gSpan) * 1.42;
    animateCamTo(ctr, d, ny, np);
  }};
}});

// Keyboard shortcuts (F=Focus, I=Isolate, H=Hide, E=Edges, R/Esc=Reset)
window.addEventListener('keydown', e => {{
  if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) return;
  const k = e.key.toLowerCase();
  if (k === 'f') {{
    const id = soloId || selectedId;
    if (id) focusPart(id, Boolean(soloId));
    else exitSoloAndReset(false);
  }} else if (k === 'i' && (soloId || selectedId)) {{
    const id = soloId || selectedId;
    if (soloId === id) exitSoloAndReset(false);
    else focusPart(id, true);
  }} else if (k === 'h' && (soloId || selectedId)) {{
    const id = soloId || selectedId;
    hiddenIds.add(id);
    if (soloId === id) soloId = null;
    selectedId = null;
    updateInspector(); renderPartList(); render3D();
  }} else if (k === 'e') {{
    showEdges = !showEdges;
    document.getElementById('btnEdges').classList.toggle('on', showEdges);
    render3D();
  }} else if (k === 'r' || e.key === 'Escape') {{
    exitSoloAndReset(k === 'r');
  }}
}});

window.addEventListener('resize', () => render3D());

// PCB view tabs + multi-board selector (v1.4.5)
let pcbLayerMode = 'dual';
let pcbBoardFilter = 'all';
function applyPcbView() {{
  document.querySelectorAll('.pcb-board-group').forEach(g => {{
    g.style.display = (pcbBoardFilter === 'all' || g.dataset.boardId === pcbBoardFilter) ? 'block' : 'none';
  }});
  document.querySelectorAll('.pcb-board-grid').forEach(grid => {{
    grid.className = (pcbLayerMode === 'dual') ? 'pcb-board-grid pcb-dual' : 'pcb-board-grid';
  }});
  document.querySelectorAll('.pane-fcu').forEach(p => {{ p.style.display = (pcbLayerMode === 'bcu') ? 'none' : 'block'; }});
  document.querySelectorAll('.pane-bcu').forEach(p => {{ p.style.display = (pcbLayerMode === 'fcu') ? 'none' : 'block'; }});
}}
document.querySelectorAll('.tab-btn').forEach(btn => {{
  btn.onclick = () => {{
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    pcbLayerMode = btn.dataset.pcb;
    applyPcbView();
  }};
}});
document.querySelectorAll('.board-btn').forEach(btn => {{
  btn.onclick = () => {{
    document.querySelectorAll('.board-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    pcbBoardFilter = btn.dataset.board;
    applyPcbView();
  }};
}});

// Persistent G1-G5 checklist
const saved = JSON.parse(localStorage.getItem({json.dumps(storage_key)}) || '{{}}');
document.querySelectorAll('[data-chk]').forEach(cb => {{
  const k = cb.dataset.chk;
  if (saved[k]) cb.checked = true;
  cb.onchange = () => {{ saved[k] = cb.checked; localStorage.setItem({json.dumps(storage_key)}, JSON.stringify(saved)); }};
}});

// Studio Dark / Drafting Light Theme Toggle
(function initTheme() {{
  const btn = document.getElementById('fabThemeBtn');
  if (!btn) return;
  function applyTheme(t) {{
    const isDk = t === 'dark';
    document.documentElement.dataset.theme = isDk ? 'dark' : 'light';
    btn.textContent = isDk ? '☀ 浅色' : '🌙 暗房';
    try {{ localStorage.setItem('fab_theme', t); }} catch (e) {{}}
    if (PARTS.length && gl) render3D();
  }}
  btn.onclick = () => applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
  const q = new URLSearchParams(window.location.search).get('theme');
  let savedT = null;
  try {{ savedT = localStorage.getItem('fab_theme'); }} catch (e) {{}}
  if (q === 'dark' || (!q && savedT === 'dark')) applyTheme('dark');
}})();

// Interactive Concept Option card highlight
document.querySelectorAll('.concept-card').forEach(card => {{
  card.addEventListener('click', () => {{
    document.querySelectorAll('.concept-card').forEach(c => c.classList.remove('selected'));
    card.classList.add('selected');
  }});
}});

if (PARTS.length) {{
  renderPartList();
  renderStepPanel();
  render3D();
}}
</script>
</body>
</html>
"""
    out_html.write_text(inject_html(page), encoding="utf-8")
    if out_html.stat().st_size > 6 * 1024 * 1024:
        print(
            f"[FAB-COCKPIT][WARN] Compiled cockpit HTML is {out_html.stat().st_size / (1024 * 1024):.2f} MB (> 6 MB budget). "
            f"Check inline bitmap sizes or STL triangle density.",
            file=sys.stderr,
        )
    sub_names = ", ".join(p.name for p in generated_subpages)
    print(f"[FAB-COCKPIT] Companion subpages ({len(generated_subpages)}): {sub_names}")
    return out_html


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print("Usage: python3 tools/fab_cockpit/build_cockpit.py <guide/cockpit-manifest.json> [-o <out.html>]", file=sys.stderr)
        return 2
    manifest_arg = Path(args[0])
    out_arg: Path | None = None
    if len(args) >= 3 and args[1] in ("-o", "--output"):
        out_arg = Path(args[2])
    out = compile_cockpit(manifest_arg, out_arg)
    print(f"[FAB-COCKPIT] Compiled standardized WebGL v1.5 Multi-Page CAD cockpit: {out} ({out.stat().st_size:,d} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
