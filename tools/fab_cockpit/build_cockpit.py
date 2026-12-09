#!/usr/bin/env python3
"""Standardized Offline Hardware Cockpit Compiler v1.2 (Chaihuo Makerspace x Seeed Studio).

Compiles a declarative `guide/cockpit-manifest.json` + genuine engineering assets
(binary STLs, optional translucent context volumes for laser panels/PCB/COTS,
optional KiCad schematic SVG, KiCad-exported F.Cu/B.Cu SVGs, wiring SVG,
concept SVG, BOM CSV) into a unified, 100% offline, zero-CDN `guide/index.html`
powered by a native WebGL 1.0 hardware Z-buffer CAD viewport featuring:
  - Studio lighting + floor reference grid + camera presets (iso/front/side/top)
  - Knolling Parts Matrix Mode (zero-config flat grid layout of all STL parts)
  - Categorized Parts & Hardware Catalog (printed / electronics / fasteners)
  - Step-by-Step Assembly Guide (prev/next/autoplay, per-step highlight without
    leaving step mode, and dynamic installed/current/pending status badges)
  - Separated 3-drawing electronics review (Schematic + Dual-Layer PCB + Wiring)

Usage:
    python3 tools/fab_cockpit/build_cockpit.py <workspace>/guide/cockpit-manifest.json
"""

from __future__ import annotations

import base64
import csv
import html
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any


def _load_binary_stl_webgl(stl_path: Path) -> dict[str, Any]:
    """Read 100% of binary STL triangles into compact base64 Float32Array positions for WebGL.

    Flat face normals are computed in JS on load (cutting embedded HTML size by ~50% while
    guaranteeing zero stride-dropped triangles / Swiss-cheese holes on high-poly parts).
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


def _read_bom_rows(path: Path) -> tuple[list[str], list[list[str]]]:
    if not path.exists():
        return [], []
    with path.open("r", encoding="utf-8", errors="ignore", newline="") as f:
        rows = list(csv.reader(f))
    if not rows:
        return [], []
    return rows[0], rows[1:]


def compile_cockpit(manifest_path: Path) -> Path:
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
        asm_p = (guide_dir / m["assembly_json"]).resolve()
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
        stl_p = (guide_dir / rel).resolve()
        if not stl_p.exists():
            raise FileNotFoundError(f"Missing STL declared in manifest: {rel}")
        mesh = _load_binary_stl_webgl(stl_p)
        pos = p.get("offset") or asm_map.get(stl_p.name) or [0.0, 0.0, 0.0]
        parts_payload.append({
            "id": p.get("id") or f"part-{idx}",
            "name": p.get("name", stl_p.stem),
            "file": stl_p.name,
            "href": rel,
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

    # Load genuine KiCad SVG blueprints + optional schematic SVG
    pcb = m.get("pcb", {})
    sch_svg = _read_svg_clean((guide_dir / pcb["schematic_svg"]).resolve()) if pcb.get("schematic_svg") else ""
    fcu_svg = _read_svg_clean((guide_dir / pcb["fcu_svg"]).resolve()) if pcb.get("fcu_svg") else ""
    bcu_svg = _read_svg_clean((guide_dir / pcb["bcu_svg"]).resolve()) if pcb.get("bcu_svg") else ""
    if not fcu_svg:
        raise ValueError("Missing pcb.fcu_svg (must be exported via `kicad-cli pcb export svg`).")

    wiring_svg = _read_svg_clean((guide_dir / m["wiring_svg"]).resolve()) if m.get("wiring_svg") else ""
    concept_svg = _read_svg_clean((guide_dir / m["concept_svg"]).resolve()) if m.get("concept_svg") else ""
    bom_hdr, bom_rows = _read_bom_rows((guide_dir / m["bom_csv"]).resolve()) if m.get("bom_csv") else ([], [])

    # Safe downloads (inline markdown docs instead of raw .md href)
    safe_downloads = []
    inline_docs = []
    for d in m.get("downloads", []):
        href = d.get("href", "")
        if not href:
            continue
        tgt = (guide_dir / href).resolve()
        if not tgt.exists():
            continue
        if href.lower().endswith(".md"):
            inline_docs.append({
                "label": d.get("label", tgt.name),
                "content": tgt.read_text(encoding="utf-8", errors="ignore"),
            })
        else:
            safe_downloads.append({"label": d.get("label", tgt.name), "href": href, "kind": d.get("kind", "file")})

    seen_hrefs = {d["href"] for d in safe_downloads}
    for k, lbl in (
        ("kicad_sch", "KiCad 原理图源文件 (.kicad_sch)"),
        ("schematic_svg", "电路原理图 SVG"),
        ("kicad_pcb", "KiCad PCB 源文件"),
        ("kicad_dru", "KiCad DRU 规则"),
        ("gerber_zip", "Gerber 制造包 ZIP"),
        ("fcu_svg", "F.Cu 顶层蓝图 SVG"),
        ("bcu_svg", "B.Cu 底层蓝图 SVG"),
    ):
        h = pcb.get(k)
        if h and h not in seen_hrefs and (guide_dir / h).resolve().exists():
            safe_downloads.append({"label": lbl, "href": h, "kind": "pcb"})
            seen_hrefs.add(h)
    if m.get("bom_csv") and m["bom_csv"] not in seen_hrefs and (guide_dir / m["bom_csv"]).resolve().exists():
        safe_downloads.append({"label": "1:1 物料清单 BOM (CSV)", "href": m["bom_csv"], "kind": "bom"})
        seen_hrefs.add(m["bom_csv"])
    for p in parts_payload:
        if p["href"] not in seen_hrefs:
            safe_downloads.append({"label": f"STL · {p['name']} ({p['file']})", "href": p["href"], "kind": "stl"})
            seen_hrefs.add(p["href"])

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
    dl_html = "".join(
        f'<a class="dl-chip" href="{html.escape(d["href"])}" download>{html.escape(d["label"])}</a>'
        for d in safe_downloads
    )
    inline_docs_html = "".join(
        f'<details class="doc-fold"><summary>{html.escape(doc["label"])}</summary>'
        f'<pre class="doc-pre">{html.escape(doc["content"])}</pre></details>'
        for doc in inline_docs
    )

    parts_json = json.dumps(parts_payload, ensure_ascii=False)
    ctx_json = json.dumps(context_volumes, ensure_ascii=False)
    hw_json = json.dumps(hardware_items, ensure_ascii=False)
    steps_json = json.dumps(assembly_steps, ensure_ascii=False)
    storage_key = f"fab_cockpit_chk_{case_id or title}"

    ctx_btn_html = '<button id="btnContext" type="button" class="on">参考壳/板卡</button>' if context_volumes else ''
    step_panel_html = """
    <div id="stepPanel" class="step-panel">
      <div class="step-top">
        <div class="step-title">分步细化装配引导（步内点选零件高亮，不跳转整机）</div>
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

    sch_section_html = f"""
  <section class="sec">
    <div class="sec-h">
      <h2 class="sec-title"><span class="sec-num">02A</span> KiCad 原生电路原理图（板内电气逻辑）</h2>
      <span style="font-size:12px;color:var(--muted);">由 kicad-cli sch export svg 原生导出，与板外线束接线图独立分离</span>
    </div>
    <div class="svg-stage">{sch_svg}</div>
  </section>
    """ if sch_svg else ""

    page = f"""<!DOCTYPE html>
<!-- fab-cockpit-builder:v1.2-webgl -->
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
}}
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
.viewport-grid {{ display: grid; grid-template-columns: minmax(0, 1fr) 320px; gap: 16px; }}
@media (max-width: 920px) {{ .viewport-grid {{ grid-template-columns: 1fr; }} }}
.canvas-box {{ position: relative; background: linear-gradient(180deg, #F5F2EB 0%, #E7E2D6 100%); border-radius: 12px; overflow: hidden; border: 1.5px solid var(--ink); min-height: 500px; }}
#cad3d {{ width: 100%; height: 500px; display: block; cursor: grab; }}
#cad3d:active {{ cursor: grabbing; }}
.cam-bar {{ position: absolute; top: 12px; left: 12px; right: 12px; display: flex; gap: 6px; flex-wrap: wrap; align-items: center; pointer-events: none; }}
.cam-bar button {{ pointer-events: auto; background: rgba(255,255,255,0.92); color: var(--ink); border: 1px solid #A1A1AA; border-radius: 7px; padding: 4px 10px; cursor: pointer; font-size: 12px; font-weight: 600; }}
.cam-bar button:hover {{ background: var(--accent-soft); border-color: var(--ink); }}
.cam-bar button.on {{ background: var(--teal); color: #FFFFFF; border-color: var(--teal); }}
.hud {{ position: absolute; left: 12px; bottom: 12px; right: 12px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; background: rgba(24,24,27,0.88); color: #F4F4F5; padding: 8px 12px; border-radius: 10px; font-size: 12px; }}
.hud button {{ background: #27272A; color: #FAFAFA; border: 1px solid #52525B; border-radius: 6px; padding: 4px 10px; cursor: pointer; font-size: 12px; }}
.hud button.on {{ background: var(--accent); color: #18181B; border-color: var(--accent); font-weight: 700; }}
.part-list {{ display: flex; flex-direction: column; gap: 6px; max-height: 500px; overflow-y: auto; padding-right: 2px; }}
.cat-hdr {{ font-size: 11px; font-weight: 800; color: var(--teal); text-transform: uppercase; letter-spacing: 0.04em; margin: 6px 0 2px; display: flex; justify-content: space-between; }}
.part-item {{ border: 1px solid var(--line); border-radius: 10px; padding: 8px 10px; cursor: pointer; transition: 0.15s; background: var(--bg); }}
.part-item.active {{ border-color: var(--ink); background: var(--accent-soft); box-shadow: 2px 2px 0 var(--ink); }}
.part-item.hw-static {{ cursor: default; opacity: 0.92; }}
.part-head {{ display: flex; align-items: center; justify-content: space-between; gap: 6px; font-size: 13px; font-weight: 700; }}
.swatch {{ width: 11px; height: 11px; border-radius: 3px; border: 1px solid var(--ink); display: inline-block; margin-right: 6px; flex-shrink: 0; }}
.part-meta {{ font-size: 11px; color: var(--muted); margin-top: 2px; }}
.st-pill {{ font-size: 10px; font-weight: 700; padding: 1px 6px; border-radius: 999px; border: 1px solid #D4D4D8; background: #FFF; color: #52525B; white-space: nowrap; }}
.st-pill.done {{ background: var(--green-soft); color: #065F46; border-color: #6EE7B7; }}
.st-pill.curr {{ background: var(--teal); color: #FFFFFF; border-color: var(--teal); }}
.step-panel {{ margin-top: 14px; border: 1.5px solid var(--ink); border-radius: 12px; padding: 14px 16px; background: var(--bg); }}
.step-top {{ display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; }}
.step-title {{ font-size: 13px; font-weight: 800; color: var(--teal); }}
.step-btns {{ display: flex; gap: 5px; flex-wrap: wrap; }}
.step-btns button {{ min-width: 30px; height: 28px; border-radius: 7px; border: 1px solid #A1A1AA; background: #FFF; font-weight: 700; font-size: 12px; cursor: pointer; }}
.step-btns button.active {{ background: var(--teal); color: #FFF; border-color: var(--teal); }}
.step-body {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }}
.step-desc-wrap {{ flex: 1; min-width: 240px; }}
.step-chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.step-chip {{ font-size: 12px; font-weight: 600; padding: 3px 9px; border-radius: 999px; border: 1px solid var(--ink); background: #FFF; cursor: pointer; }}
.step-chip.active {{ background: var(--accent-soft); box-shadow: 1px 1px 0 var(--ink); }}
.step-nav {{ display: flex; gap: 8px; flex-wrap: wrap; }}
.step-nav button {{ border: 1.5px solid var(--ink); border-radius: 8px; padding: 6px 12px; font-size: 12px; font-weight: 700; background: #FFF; cursor: pointer; }}
.step-nav button.primary {{ background: var(--teal); color: #FFF; border-color: var(--teal); }}
.tabs {{ display: flex; gap: 8px; flex-wrap: wrap; }}
.tab-btn {{ background: var(--bg); border: 1.5px solid var(--ink); border-radius: 8px; padding: 5px 12px; font-size: 13px; font-weight: 700; cursor: pointer; }}
.tab-btn.active {{ background: var(--ink); color: #FFFFFF; }}
.svg-stage {{ border: 1px solid var(--line); border-radius: 12px; background: #FFFFFF; padding: 14px; overflow: auto; text-align: center; }}
.svg-stage svg {{ max-width: 100%; height: auto; display: inline-block; }}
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
.dl-grid {{ display: flex; flex-wrap: wrap; gap: 8px; }}
.dl-chip {{ text-decoration: none; color: var(--ink); background: var(--bg); border: 1.5px solid var(--ink); border-radius: 8px; padding: 6px 12px; font-size: 12px; font-weight: 700; }}
.dl-chip:hover {{ background: var(--accent-soft); }}
.doc-fold {{ margin-top: 12px; border: 1px solid var(--line); border-radius: 10px; padding: 8px 12px; background: var(--bg); }}
.doc-fold summary {{ font-weight: 700; cursor: pointer; font-size: 13px; }}
.doc-pre {{ white-space: pre-wrap; font-size: 12px; overflow-x: auto; max-height: 360px; margin: 10px 0 0; }}
</style>
</head>
<body>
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
  </section>

  <section class="sec">
    <div class="sec-h">
      <h2 class="sec-title"><span class="sec-num">01</span> 交互式 3D 装配视口（WebGL 硬件深度缓冲 · 真 STL 离线渲染）</h2>
      <span style="font-size:12px;color:var(--muted);">左键旋转 · 滚轮缩放 · 支持零件矩阵平铺与分步装配引导</span>
    </div>
    <div class="viewport-grid">
      <div class="canvas-box">
        <canvas id="cad3d"></canvas>
        <div class="cam-bar">
          <button type="button" data-cam="iso">等轴测</button>
          <button type="button" data-cam="front">正视</button>
          <button type="button" data-cam="side">侧视</button>
          <button type="button" data-cam="top">俯视</button>
          <button type="button" id="btnMatrix" style="margin-left:auto;">零件矩阵：关</button>
        </div>
        <div class="hud">
          <label>爆炸系数 <input id="explodeRange" type="range" min="0" max="100" value="0" style="vertical-align:middle;"></label>
          <button id="btnGhost" type="button">幽灵透视 (Ghost)</button>
          {ctx_btn_html}
          <span id="hudInfo" style="margin-left:auto;color:#D4D4D8;"></span>
        </div>
      </div>
      <div class="part-list" id="partList"></div>
    </div>
    {step_panel_html}
  </section>

  {sch_section_html}

  <section class="sec">
    <div class="sec-h">
      <h2 class="sec-title"><span class="sec-num">02</span> KiCad 原生双面覆铜 PCB 蓝图（F.Cu / B.Cu）</h2>
      <div class="tabs">
        <button class="tab-btn active" data-pcb="dual" type="button">双面并排</button>
        <button class="tab-btn" data-pcb="fcu" type="button">仅 F.Cu 顶层</button>
        <button class="tab-btn" data-pcb="bcu" type="button">仅 B.Cu 底层</button>
      </div>
    </div>
    <p style="margin:0 0 12px;font-size:13px;color:var(--muted);">{html.escape(str(pcb.get("title", "KiCad 9 原生导出覆铜蓝图")))}</p>
    <div id="pcbView" class="pcb-dual">
      <div class="pcb-pane" id="paneFcu"><h4>F.Cu 顶层覆铜 + 丝印 + 板框</h4><div class="svg-stage">{fcu_svg}</div></div>
      <div class="pcb-pane" id="paneBcu"><h4>B.Cu 底层覆铜 + 板框</h4><div class="svg-stage">{bcu_svg or "<p style='color:#71717A;'>未提供 B.Cu 蓝图</p>"}</div></div>
    </div>
  </section>

  {"" if not (wiring_svg or concept_svg) else f'''
  <section class="sec">
    <div class="sec-h">
      <h2 class="sec-title"><span class="sec-num">03</span> 电子工程接线图与外观概念图</h2>
    </div>
    {f"<h4 style='margin:0 0 8px;font-size:13px;color:var(--muted);'>电子工程标准接线图（板外线束与接插件）</h4><div class='svg-stage' style='margin-bottom:14px;'>{wiring_svg}</div>" if wiring_svg else ""}
    {f"<h4 style='margin:0 0 8px;font-size:13px;color:var(--muted);'>多视角概念草图</h4><div class='svg-stage'>{concept_svg}</div>" if concept_svg else ""}
  </section>
  '''}

  <section class="sec">
    <div class="sec-h">
      <h2 class="sec-title"><span class="sec-num">04</span> 引脚映射表与 1:1 物料清单（BOM）</h2>
    </div>
    {f"<table><thead><tr><th>引脚</th><th>网络信号</th><th>连接器件</th><th>备注</th></tr></thead><tbody>{pins_html}</tbody></table>" if pins_html else ""}
    {f"<h4 style='margin:18px 0 8px;font-size:14px;'>物料清单（BOM）</h4><table><thead><tr>{bom_thead}</tr></thead><tbody>{bom_tbody}</tbody></table>" if bom_thead else ""}
  </section>

  <section class="sec">
    <div class="sec-h">
      <h2 class="sec-title"><span class="sec-num">05</span> G1–G5 现场制造验收单与源文件下载</h2>
    </div>
    <div class="chk-list" id="chkList">{chk_html}</div>
    <h4 style="margin:18px 0 10px;font-size:14px;">全部制造与工程文件（相对路径本地交付）</h4>
    <div class="dl-grid">{dl_html}</div>
    {inline_docs_html}
  </section>
</div>

<script>
// Zero-CDN Native WebGL 1.0 Hardware-Depth CAD Engine v1.2
// Features: Studio Lighting, Floor Grid, Context Volumes, Knolling Parts Matrix & Step-by-Step Assembly Guide
const PARTS = {parts_json};
const CTX_VOLS = {ctx_json};
const HW_ITEMS = {hw_json};
const STEPS = {steps_json};
const canvas = document.getElementById('cad3d');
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

// Compute assembly bounding box + automatic Knolling Parts Matrix offsets
let gMin = [1e9,1e9,1e9], gMax = [-1e9,-1e9,-1e9];
let maxCellW = 20, maxCellD = 20;
PARTS.forEach(p => {{
  const [ox, oy, oz] = p.offset; const b = p.bbox;
  p.size = [b[1]-b[0], b[3]-b[2], b[5]-b[4]];
  p.center = [(b[0]+b[1])/2 + ox, (b[2]+b[3])/2 + oy, (b[4]+b[5])/2 + oz];
  maxCellW = Math.max(maxCellW, p.size[0]);
  maxCellD = Math.max(maxCellD, p.size[1]);
  gMin[0] = Math.min(gMin[0], b[0]+ox); gMax[0] = Math.max(gMax[0], b[1]+ox);
  gMin[1] = Math.min(gMin[1], b[2]+oy); gMax[1] = Math.max(gMax[1], b[3]+oy);
  gMin[2] = Math.min(gMin[2], b[4]+oz); gMax[2] = Math.max(gMax[2], b[5]+oz);
}});
CTX_VOLS.forEach(v => {{
  const [cx,cy,cz] = v.center || [0,0,0], [sx,sy,sz] = v.size || [10,10,10];
  gMin[0] = Math.min(gMin[0], cx-sx/2); gMax[0] = Math.max(gMax[0], cx+sx/2);
  gMin[1] = Math.min(gMin[1], cy-sy/2); gMax[1] = Math.max(gMax[1], cy+sy/2);
  gMin[2] = Math.min(gMin[2], cz-sz/2); gMax[2] = Math.max(gMax[2], cz+sz/2);
}});
const gCenter = [(gMin[0]+gMax[0])/2, (gMin[1]+gMax[1])/2, (gMin[2]+gMax[2])/2];
const gSpan = Math.max(20, Math.hypot(gMax[0]-gMin[0], gMax[1]-gMin[1], gMax[2]-gMin[2]));

// Precompute Knolling Matrix layout (flat grid resting on Z = gMin[2])
const mCols = Math.max(1, Math.ceil(Math.sqrt(PARTS.length)));
const mRows = Math.max(1, Math.ceil(PARTS.length / mCols));
const cellX = maxCellW + 18, cellY = maxCellD + 18;
PARTS.forEach((p, idx) => {{
  const col = idx % mCols, row = Math.floor(idx / mCols);
  const tx = gCenter[0] + (col - (mCols - 1) / 2) * cellX;
  const ty = gCenter[1] + ((mRows - 1) / 2 - row) * cellY;
  const b = p.bbox;
  p.matrixShift = [tx - (b[0]+b[1])/2, ty - (b[2]+b[3])/2, gMin[2] - b[4]];
}});
const matrixSpan = Math.max(gSpan, Math.hypot(mCols * cellX, mRows * cellY) * 0.95);

// Map parts to assembly steps (if assembly_steps provided)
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

let yaw = 0.72, pitch = 0.45, dist = gSpan * 1.45, explode = 0.0;
let ghost = false, showCtx = true, matrixMode = false, selectedId = null;
let activeStepIdx = -1; // -1 = full assembly view
let playTimer = null;

// Build WebGL shaders
const vsSrc = `
  attribute vec3 aPos; attribute vec3 aNrm;
  uniform mat4 uMVP; uniform vec3 uShift;
  varying vec3 vNrm;
  void main() {{
    vNrm = aNrm;
    gl_Position = uMVP * vec4(aPos + uShift, 1.0);
  }}`;
const fsSrc = `
  precision mediump float;
  uniform vec4 uColor; uniform float uUnlit;
  varying vec3 vNrm;
  void main() {{
    if (uUnlit > 0.5) {{ gl_FragColor = uColor; return; }}
    vec3 n = normalize(vNrm);
    vec3 l1 = normalize(vec3(0.55, -0.45, 0.72));
    vec3 l2 = normalize(vec3(-0.60, 0.55, 0.35));
    float d1 = abs(dot(n, l1)) * 0.58;
    float d2 = abs(dot(n, l2)) * 0.24;
    float hemi = 0.30 + 0.12 * (n.z * 0.5 + 0.5);
    vec3 col = uColor.rgb * min(1.18, hemi + d1 + d2);
    gl_FragColor = vec4(col, uColor.a);
  }}`;

function compile(type, src) {{
  const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s;
}}
let prog, aPos, aNrm, uMVP, uShift, uColor, uUnlit, gridBuf, gridCount = 0;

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

  PARTS.forEach(p => {{
    const pos = b64ToF32(p.pos_b64);
    const nrm = p.nrm_b64 ? b64ToF32(p.nrm_b64) : computeFlatNormals(pos);
    p.vBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, p.vBuf); gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
    p.nBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, p.nBuf); gl.bufferData(gl.ARRAY_BUFFER, nrm, gl.STATIC_DRAW);
    p.vCount = p.sampled_tris * 3;
    p.rgb = hexRgb(p.color);
  }});
  CTX_VOLS.forEach(v => {{
    const [cx,cy,cz] = v.center || [0,0,0], [sx,sy,sz] = v.size || [10,10,10];
    const b = makeBoxBuffers(cx,cy,cz,sx,sy,sz);
    v.vBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, v.vBuf); gl.bufferData(gl.ARRAY_BUFFER, b.pos, gl.STATIC_DRAW);
    v.nBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, v.nBuf); gl.bufferData(gl.ARRAY_BUFFER, b.nrm, gl.STATIC_DRAW);
    v.eBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, v.eBuf); gl.bufferData(gl.ARRAY_BUFFER, b.edges, gl.STATIC_DRAW);
    v.vCount = b.count;
    v.eCount = b.edgeCount;
    v.rgb = hexRgb(v.color || '#C8A97E');
    v.alpha = v.alpha ?? 0.16;
  }});
  const step = Math.pow(10, Math.floor(Math.log10(matrixSpan / 6)));
  const half = Math.ceil((matrixSpan * 0.85) / step) * step;
  const gLines = [];
  for (let t = -half; t <= half + 0.01; t += step) {{
    gLines.push(gCenter[0]+t, gCenter[1]-half, gMin[2]-0.5, gCenter[0]+t, gCenter[1]+half, gMin[2]-0.5);
    gLines.push(gCenter[0]-half, gCenter[1]+t, gMin[2]-0.5, gCenter[0]+half, gCenter[1]+t, gMin[2]-0.5);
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

function drawMesh(vBuf, nBuf, count, shift, rgba, unlit) {{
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
  gl.drawArrays(unlit ? gl.LINES : gl.TRIANGLES, 0, count);
}}

function render3D() {{
  if (!gl) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const cw = canvas.clientWidth || 880, ch = canvas.clientHeight || 500;
  if (canvas.width !== cw*dpr || canvas.height !== ch*dpr) {{ canvas.width = cw*dpr; canvas.height = ch*dpr; }}
  gl.viewport(0, 0, canvas.width, canvas.height);
  gl.clearColor(0, 0, 0, 0);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);

  const curSpan = matrixMode ? matrixSpan : gSpan;
  const eye = [
    gCenter[0] + dist * Math.cos(pitch) * Math.cos(yaw),
    gCenter[1] + dist * Math.cos(pitch) * Math.sin(yaw),
    gCenter[2] + dist * Math.sin(pitch)
  ];
  const mvp = mul4(perspective(0.68, cw/ch, curSpan*0.02, curSpan*20), lookAt(eye, gCenter, [0, 0, 1]));
  gl.uniformMatrix4fv(uMVP, false, mvp);

  drawMesh(gridBuf, null, gridCount, [0,0,0], [0.55, 0.53, 0.48, 0.35], true);

  const curStepObj = (activeStepIdx >= 0 && STEPS[activeStepIdx]) ? STEPS[activeStepIdx] : null;
  const curStepNum = curStepObj ? (curStepObj.step ?? (activeStepIdx + 1)) : null;

  const transparent = [];
  for (const p of PARTS) {{
    const shift = matrixMode ? p.matrixShift : [
      p.offset[0] + (p.center[0] - gCenter[0]) * explode * 0.7,
      p.offset[1] + (p.center[1] - gCenter[1]) * explode * 0.7,
      p.offset[2] + (p.center[2] - gCenter[2]) * explode * 0.7
    ];
    let alpha = 1.0;
    if (curStepNum !== null && !matrixMode) {{
      const pStep = p.step || 1;
      if (pStep > curStepNum) alpha = 0.05;
      else if (pStep < curStepNum) alpha = selectedId ? (p.id === selectedId ? 1.0 : 0.16) : 0.65;
      else alpha = (selectedId && p.id !== selectedId) ? 0.20 : 1.0;
    }} else {{
      const isSel = selectedId && p.id === selectedId;
      const isDim = (selectedId && !isSel) || (ghost && !isSel);
      if (isDim) alpha = 0.14;
    }}

    if (alpha < 0.99) {{
      transparent.push([p.vBuf, p.nBuf, p.vCount, shift, [p.rgb[0], p.rgb[1], p.rgb[2], alpha]]);
    }} else {{
      drawMesh(p.vBuf, p.nBuf, p.vCount, shift, [p.rgb[0], p.rgb[1], p.rgb[2], 1.0], false);
    }}
  }}

  gl.depthMask(false);
  for (const t of transparent) drawMesh(t[0], t[1], t[2], t[3], t[4], false);
  if (showCtx && !matrixMode) {{
    for (const v of CTX_VOLS) {{
      drawMesh(v.vBuf, v.nBuf, v.vCount, [0,0,0], [v.rgb[0], v.rgb[1], v.rgb[2], v.alpha], false);
      drawMesh(v.eBuf, null, v.eCount, [0,0,0], [v.rgb[0]*0.55, v.rgb[1]*0.55, v.rgb[2]*0.55, 0.55], true);
    }}
  }}
  gl.depthMask(true);

  const modeTag = matrixMode ? '矩阵平铺' : (curStepNum !== null ? `第 ${{curStepNum}}/${{STEPS.length}} 步` : '整机装配');
  document.getElementById('hudInfo').textContent = `${{modeTag}} · ${{PARTS.length}} 件 STL · 包络 ${{(gMax[0]-gMin[0]).toFixed(0)}}×${{(gMax[1]-gMin[1]).toFixed(0)}}×${{(gMax[2]-gMin[2]).toFixed(0)}} mm`;
}}

// Build categorized part & hardware catalog with dynamic step status pills
const CAT_LABELS = {{ printed: '3D 打印与结构件', electronics: '外购电子与模组', fasteners: '标准五金紧固件' }};
const partList = document.getElementById('partList');

function renderPartList() {{
  partList.innerHTML = '';
  const curStepNum = (activeStepIdx >= 0 && STEPS[activeStepIdx]) ? (STEPS[activeStepIdx].step ?? (activeStepIdx + 1)) : null;
  const groups = {{ printed: [], electronics: [], fasteners: [] }};
  PARTS.forEach(p => {{ (groups[p.category] || groups.printed).push({{ ...p, _isStl: true }}); }});
  HW_ITEMS.forEach(h => {{ (groups[h.category || 'fasteners'] || groups.fasteners).push({{ ...h, _isStl: false }}); }});

  for (const [cat, items] of Object.entries(groups)) {{
    if (!items.length) continue;
    const hdr = document.createElement('div');
    hdr.className = 'cat-hdr';
    hdr.innerHTML = `<span>${{CAT_LABELS[cat] || cat}}</span><span>${{items.length}} 项</span>`;
    partList.appendChild(hdr);

    items.forEach(item => {{
      const el = document.createElement('div');
      el.className = 'part-item' + (item._isStl ? '' : ' hw-static') + (selectedId && item.id === selectedId ? ' active' : '');
      let pillHtml = '';
      if (curStepNum !== null && item.step) {{
        if (item.step < curStepNum) pillHtml = '<span class="st-pill done">已装</span>';
        else if (item.step === curStepNum) pillHtml = '<span class="st-pill curr">本步</span>';
        else pillHtml = `<span class="st-pill">第${{item.step}}步</span>`;
      }} else if (item.step) {{
        pillHtml = `<span class="st-pill">第${{item.step}}步</span>`;
      }}
      const sw = item.color ? `<i class="swatch" style="background:${{item.color}}"></i>` : '';
      const meta = item._isStl ? `${{item.process}} · ${{item.n_tris}} tris${{item.note ? ' · ' + item.note : ''}}` : `${{item.spec || ''}}`;
      el.innerHTML = `<div class="part-head"><span>${{sw}}${{item.name}}</span><span style="display:flex;align-items:center;gap:5px;">${{pillHtml}}<span style="font-size:11px;color:#71717A;">×${{item.qty || 1}}</span></span></div><div class="part-meta">${{meta}}</div>`;
      if (item._isStl) {{
        el.onclick = () => {{
          selectedId = (selectedId === item.id) ? null : item.id;
          renderPartList();
          renderStepPanel();
          render3D();
        }};
      }}
      partList.appendChild(el);
    }});
  }}
}}

// Step-by-step Assembly Guide controller
function setStep(idx) {{
  activeStepIdx = idx;
  if (idx >= 0 && matrixMode) {{
    matrixMode = false;
    document.getElementById('btnMatrix').classList.remove('on');
    document.getElementById('btnMatrix').textContent = '零件矩阵：关';
    dist = gSpan * 1.45;
  }}
  selectedId = null;
  renderPartList();
  renderStepPanel();
  render3D();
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
    desc.textContent = '点击上方步骤号或「下一步」开始逐层拆解装配；也可点击右上角「零件矩阵」一键平铺清点全部零件。';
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
      c.onclick = () => {{ selectedId = (selectedId === p.id) ? null : p.id; renderPartList(); renderStepPanel(); render3D(); }};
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

// Orbit, camera & matrix controls
let drag = false, lx = 0, ly = 0;
canvas.addEventListener('mousedown', e => {{ drag = true; lx = e.clientX; ly = e.clientY; }});
window.addEventListener('mouseup', () => drag = false);
window.addEventListener('mousemove', e => {{
  if (!drag) return;
  yaw -= (e.clientX - lx) * 0.01;
  pitch = Math.max(-1.45, Math.min(1.45, pitch + (e.clientY - ly) * 0.01));
  lx = e.clientX; ly = e.clientY;
  render3D();
}});
canvas.addEventListener('wheel', e => {{
  e.preventDefault();
  const s = matrixMode ? matrixSpan : gSpan;
  dist = Math.max(s*0.4, Math.min(s*4.5, dist * (e.deltaY > 0 ? 1.08 : 0.92)));
  render3D();
}}, {{ passive: false }});

document.getElementById('explodeRange').oninput = e => {{ explode = e.target.value / 100; render3D(); }};
document.getElementById('btnGhost').onclick = e => {{ ghost = !ghost; e.target.classList.toggle('on', ghost); render3D(); }};
const btnCtx = document.getElementById('btnContext');
if (btnCtx) btnCtx.onclick = e => {{ showCtx = !showCtx; e.target.classList.toggle('on', showCtx); render3D(); }};

document.getElementById('btnMatrix').onclick = e => {{
  stopPlay();
  matrixMode = !matrixMode;
  e.target.classList.toggle('on', matrixMode);
  e.target.textContent = matrixMode ? '零件矩阵：开' : '零件矩阵：关';
  if (matrixMode) {{ yaw = 0.78; pitch = 0.88; dist = matrixSpan * 1.45; }}
  else {{ yaw = 0.72; pitch = 0.45; dist = gSpan * 1.45; }}
  render3D();
}};

const presets = {{ iso: [0.72, 0.45], front: [-1.57, 0.05], side: [0.0, 0.05], top: [0.0, 1.44] }};
document.querySelectorAll('[data-cam]').forEach(b => {{
  b.onclick = () => {{
    [yaw, pitch] = presets[b.dataset.cam];
    dist = (matrixMode ? matrixSpan : gSpan) * 1.45;
    render3D();
  }};
}});
window.addEventListener('resize', render3D);

// PCB view tabs
document.querySelectorAll('.tab-btn').forEach(btn => {{
  btn.onclick = () => {{
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    const mode = btn.dataset.pcb;
    const view = document.getElementById('pcbView');
    const fcu = document.getElementById('paneFcu');
    const bcu = document.getElementById('paneBcu');
    view.className = (mode === 'dual') ? 'pcb-dual' : '';
    fcu.style.display = (mode === 'bcu') ? 'none' : 'block';
    bcu.style.display = (mode === 'fcu') ? 'none' : 'block';
  }};
}});

// Persistent G1-G5 checklist
const saved = JSON.parse(localStorage.getItem({json.dumps(storage_key)}) || '{{}}');
document.querySelectorAll('[data-chk]').forEach(cb => {{
  const k = cb.dataset.chk;
  if (saved[k]) cb.checked = true;
  cb.onchange = () => {{ saved[k] = cb.checked; localStorage.setItem({json.dumps(storage_key)}, JSON.stringify(saved)); }};
}});

renderPartList();
renderStepPanel();
render3D();
</script>
</body>
</html>
"""
    from cockpit_i18n import inject_html  # local sibling module
    out_html = guide_dir / "index.html"
    out_html.write_text(inject_html(page), encoding="utf-8")
    return out_html


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python3 tools/fab_cockpit/build_cockpit.py <guide/cockpit-manifest.json>", file=sys.stderr)
        return 2
    out = compile_cockpit(Path(sys.argv[1]))
    print(f"[FAB-COCKPIT] Compiled standardized WebGL v1.2 offline cockpit: {out} ({out.stat().st_size:,d} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
