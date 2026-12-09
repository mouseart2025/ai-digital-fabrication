#!/usr/bin/env python3
"""Standardized Offline Hardware Cockpit Compiler (Chaihuo Makerspace x Seeed Studio).

Compiles a declarative `guide/cockpit-manifest.json` + genuine engineering assets
(binary STLs, optional translucent context volumes for laser panels/PCB/COTS,
KiCad-exported F.Cu/B.Cu SVGs, wiring SVG, concept SVG, BOM CSV) into a unified,
100% offline, zero-CDN `guide/index.html` powered by a native WebGL 1.0 hardware
Z-buffer CAD viewport (studio lighting, floor grid, camera presets, Ghost & Glow).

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


def _load_binary_stl_webgl(stl_path: Path, max_tris: int = 8000) -> dict[str, Any]:
    """Read binary STL into compact base64 Float32Array (positions + flat face normals) for WebGL."""
    raw = stl_path.read_bytes()
    if len(raw) < 84:
        raise ValueError(f"Invalid binary STL: {stl_path}")
    n_tris = struct.unpack("<I", raw[80:84])[0]
    if len(raw) != 84 + n_tris * 50:
        raise ValueError(f"Non-binary or corrupt STL ({len(raw)} B vs {n_tris} tris): {stl_path}")

    step = max(1, (n_tris + max_tris - 1) // max_tris)
    pos_buf = bytearray()
    nrm_buf = bytearray()
    min_x = min_y = min_z = 1e9
    max_x = max_y = max_z = -1e9
    sampled = 0

    for i in range(0, n_tris, step):
        off = 84 + i * 50
        v = struct.unpack("<9f", raw[off + 12 : off + 48])
        x0, y0, z0, x1, y1, z1, x2, y2, z2 = v
        # Recompute exact geometric face normal from triangle vertices (never trust STL header normal)
        ux, uy, uz = x1 - x0, y1 - y0, z1 - z0
        vx, vy, vz = x2 - x0, y2 - y0, z2 - z0
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        nl = math.sqrt(nx * nx + ny * ny + nz * nz)
        if nl < 1e-9:
            continue
        nx /= nl; ny /= nl; nz /= nl

        pos_buf.extend(struct.pack("<9f", x0, y0, z0, x1, y1, z1, x2, y2, z2))
        nrm_buf.extend(struct.pack("<9f", nx, ny, nz, nx, ny, nz, nx, ny, nz))
        sampled += 1

        for x, y, z in ((x0, y0, z0), (x1, y1, z1), (x2, y2, z2)):
            if x < min_x: min_x = x
            if x > max_x: max_x = x
            if y < min_y: min_y = y
            if y > max_y: max_y = y
            if z < min_z: min_z = z
            if z > max_z: max_z = z

    return {
        "n_tris": n_tris,
        "sampled_tris": sampled,
        "bbox": [round(min_x, 2), round(max_x, 2), round(min_y, 2), round(max_y, 2), round(min_z, 2), round(max_z, 2)],
        "pos_b64": base64.b64encode(bytes(pos_buf)).decode("ascii"),
        "nrm_b64": base64.b64encode(bytes(nrm_buf)).decode("ascii"),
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
            "id": f"part-{idx}",
            "name": p.get("name", stl_p.stem),
            "file": stl_p.name,
            "href": rel,
            "color": p.get("color", palette[idx % len(palette)]),
            "process": p.get("process", "FDM 3D 打印"),
            "qty": p.get("qty", 1),
            "note": p.get("note", ""),
            "offset": pos,
            "bbox": mesh["bbox"],
            "n_tris": mesh["n_tris"],
            "sampled_tris": mesh["sampled_tris"],
            "pos_b64": mesh["pos_b64"],
            "nrm_b64": mesh["nrm_b64"],
        })

    # Load genuine KiCad SVG blueprints (MANDATORY: no hand-drawn JSON stick figures)
    pcb = m.get("pcb", {})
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
    for k, lbl in (("kicad_pcb", "KiCad PCB 源文件"), ("kicad_dru", "KiCad DRU 规则"), ("gerber_zip", "Gerber 制造包 ZIP"), ("fcu_svg", "F.Cu 顶层蓝图 SVG"), ("bcu_svg", "B.Cu 底层蓝图 SVG")):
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
    storage_key = f"fab_cockpit_chk_{case_id or title}"

    page = f"""<!DOCTYPE html>
<!-- fab-cockpit-builder:v1.1-webgl -->
<html lang="{html.escape(m.get('language', 'zh-CN'))}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · 柴火×Seeed 制造驾驶舱</title>
<style>
:root {{
  --bg: #FBF8F1; --card: #FFFFFF; --ink: #18181B; --muted: #52525B;
  --line: #E4E4E7; --accent: #D97706; --accent-soft: #FEF3C7;
  --green: #059669; --green-soft: #D1FAE5;
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Noto Sans SC", sans-serif; background: var(--bg); color: var(--ink); line-height: 1.6; }}
.wrap {{ max-width: 1240px; margin: 0 auto; padding: 24px 20px 64px; }}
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
.viewport-grid {{ display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 16px; }}
@media (max-width: 900px) {{ .viewport-grid {{ grid-template-columns: 1fr; }} }}
.canvas-box {{ position: relative; background: linear-gradient(180deg, #F5F2EB 0%, #E7E2D6 100%); border-radius: 12px; overflow: hidden; border: 1.5px solid var(--ink); min-height: 480px; }}
#cad3d {{ width: 100%; height: 480px; display: block; cursor: grab; }}
#cad3d:active {{ cursor: grabbing; }}
.cam-bar {{ position: absolute; top: 12px; left: 12px; display: flex; gap: 6px; flex-wrap: wrap; }}
.cam-bar button {{ background: rgba(255,255,255,0.92); color: var(--ink); border: 1px solid #A1A1AA; border-radius: 7px; padding: 4px 10px; cursor: pointer; font-size: 12px; font-weight: 600; }}
.cam-bar button:hover {{ background: var(--accent-soft); border-color: var(--ink); }}
.hud {{ position: absolute; left: 12px; bottom: 12px; right: 12px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; background: rgba(24,24,27,0.88); color: #F4F4F5; padding: 8px 12px; border-radius: 10px; font-size: 12px; }}
.hud button {{ background: #27272A; color: #FAFAFA; border: 1px solid #52525B; border-radius: 6px; padding: 4px 10px; cursor: pointer; font-size: 12px; }}
.hud button.on {{ background: var(--accent); color: #18181B; border-color: var(--accent); font-weight: 700; }}
.part-list {{ display: flex; flex-direction: column; gap: 8px; max-height: 480px; overflow-y: auto; }}
.part-item {{ border: 1px solid var(--line); border-radius: 10px; padding: 9px 11px; cursor: pointer; transition: 0.15s; background: var(--bg); }}
.part-item.active {{ border-color: var(--ink); background: var(--accent-soft); box-shadow: 2px 2px 0 var(--ink); }}
.part-head {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 13px; font-weight: 700; }}
.swatch {{ width: 12px; height: 12px; border-radius: 3px; border: 1px solid var(--ink); display: inline-block; margin-right: 6px; }}
.part-meta {{ font-size: 11px; color: var(--muted); margin-top: 3px; }}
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
      <span style="font-size:12px;color:var(--muted);">左键旋转 · 滚轮缩放 · 右侧点击零件 Ghost &amp; Glow 高亮</span>
    </div>
    <div class="viewport-grid">
      <div class="canvas-box">
        <canvas id="cad3d"></canvas>
        <div class="cam-bar">
          <button type="button" data-cam="iso">等轴测</button>
          <button type="button" data-cam="front">正视</button>
          <button type="button" data-cam="side">侧视</button>
          <button type="button" data-cam="top">俯视</button>
        </div>
        <div class="hud">
          <label>爆炸系数 <input id="explodeRange" type="range" min="0" max="100" value="0" style="vertical-align:middle;"></label>
          <button id="btnGhost" type="button">幽灵透视 (Ghost)</button>
          {'<button id="btnContext" type="button" class="on">参考壳/板卡</button>' if context_volumes else ''}
          <span id="hudInfo" style="margin-left:auto;color:#D4D4D8;"></span>
        </div>
      </div>
      <div class="part-list" id="partList"></div>
    </div>
  </section>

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
    {f"<h4 style='margin:0 0 8px;font-size:13px;color:var(--muted);'>电子工程标准接线图</h4><div class='svg-stage' style='margin-bottom:14px;'>{wiring_svg}</div>" if wiring_svg else ""}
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
// Zero-CDN Native WebGL 1.0 Hardware-Depth CAD Engine (Studio Lighting + Floor Grid + Context Volumes)
const PARTS = {parts_json};
const CTX_VOLS = {ctx_json};
const canvas = document.getElementById('cad3d');
const gl = canvas.getContext('webgl', {{ antialias: true, preserveDrawingBuffer: true, alpha: true }});

function b64ToF32(b64) {{
  const bin = atob(b64), u8 = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
  return new Float32Array(u8.buffer);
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

// Compute global bounding box across STL parts + context volumes
let gMin = [1e9,1e9,1e9], gMax = [-1e9,-1e9,-1e9];
PARTS.forEach(p => {{
  const [ox, oy, oz] = p.offset; const b = p.bbox;
  p.center = [(b[0]+b[1])/2 + ox, (b[2]+b[3])/2 + oy, (b[4]+b[5])/2 + oz];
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

let yaw = 0.72, pitch = 0.45, dist = gSpan * 1.45, explode = 0.0, ghost = false, showCtx = true, selectedId = null;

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

  // Upload STL meshes
  PARTS.forEach(p => {{
    const pos = b64ToF32(p.pos_b64), nrm = b64ToF32(p.nrm_b64);
    p.vBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, p.vBuf); gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
    p.nBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, p.nBuf); gl.bufferData(gl.ARRAY_BUFFER, nrm, gl.STATIC_DRAW);
    p.vCount = p.sampled_tris * 3;
    p.rgb = hexRgb(p.color);
  }});
  // Upload context volumes (translucent enclosure / PCB + crisp wireframe edges)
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
  // Floor reference grid at gMin[2]
  const step = Math.pow(10, Math.floor(Math.log10(gSpan / 6)));
  const half = Math.ceil((gSpan * 0.75) / step) * step;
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
  const cw = canvas.clientWidth || 880, ch = canvas.clientHeight || 480;
  if (canvas.width !== cw*dpr || canvas.height !== ch*dpr) {{ canvas.width = cw*dpr; canvas.height = ch*dpr; }}
  gl.viewport(0, 0, canvas.width, canvas.height);
  gl.clearColor(0, 0, 0, 0);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);

  const eye = [
    gCenter[0] + dist * Math.cos(pitch) * Math.cos(yaw),
    gCenter[1] + dist * Math.cos(pitch) * Math.sin(yaw),
    gCenter[2] + dist * Math.sin(pitch)
  ];
  const mvp = mul4(perspective(0.68, cw/ch, gSpan*0.02, gSpan*20), lookAt(eye, gCenter, [0, 0, 1]));
  gl.uniformMatrix4fv(uMVP, false, mvp);

  // 1. Floor grid
  drawMesh(gridBuf, null, gridCount, [0,0,0], [0.55, 0.53, 0.48, 0.35], true);

  // 2. Opaque solid STL parts first (proper Z-buffer!)
  const transparent = [];
  for (const p of PARTS) {{
    const isSel = selectedId && p.id === selectedId;
    const isDim = (selectedId && !isSel) || (ghost && !isSel);
    const shift = [
      p.offset[0] + (p.center[0] - gCenter[0]) * explode * 0.7,
      p.offset[1] + (p.center[1] - gCenter[1]) * explode * 0.7,
      p.offset[2] + (p.center[2] - gCenter[2]) * explode * 0.7
    ];
    if (isDim) {{ transparent.push([p.vBuf, p.nBuf, p.vCount, shift, [p.rgb[0], p.rgb[1], p.rgb[2], 0.14]]); }}
    else {{ drawMesh(p.vBuf, p.nBuf, p.vCount, shift, [p.rgb[0], p.rgb[1], p.rgb[2], 1.0], false); }}
  }}

  // 3. Translucent pass (ghost parts + optional laser enclosure/PCB context volumes)
  gl.depthMask(false);
  for (const t of transparent) drawMesh(t[0], t[1], t[2], t[3], t[4], false);
  if (showCtx) {{
    for (const v of CTX_VOLS) {{
      drawMesh(v.vBuf, v.nBuf, v.vCount, [0,0,0], [v.rgb[0], v.rgb[1], v.rgb[2], v.alpha], false);
      drawMesh(v.eBuf, null, v.eCount, [0,0,0], [v.rgb[0]*0.55, v.rgb[1]*0.55, v.rgb[2]*0.55, 0.55], true);
    }}
  }}
  gl.depthMask(true);

  document.getElementById('hudInfo').textContent = `${{PARTS.length}} 件 STL · 包络 ${{(gMax[0]-gMin[0]).toFixed(0)}}×${{(gMax[1]-gMin[1]).toFixed(0)}}×${{(gMax[2]-gMin[2]).toFixed(0)}} mm`;
}}

// Build part catalog
const partList = document.getElementById('partList');
PARTS.forEach(p => {{
  const el = document.createElement('div');
  el.className = 'part-item';
  el.innerHTML = `<div class="part-head"><span><i class="swatch" style="background:${{p.color}}"></i>${{p.name}}</span><span style="font-size:11px;color:#71717A;">×${{p.qty}}</span></div><div class="part-meta">${{p.process}} · ${{p.n_tris}} tris${{p.note ? ' · ' + p.note : ''}}</div>`;
  el.onclick = () => {{
    selectedId = (selectedId === p.id) ? null : p.id;
    document.querySelectorAll('.part-item').forEach(x => x.classList.remove('active'));
    if (selectedId) el.classList.add('active');
    render3D();
  }};
  partList.appendChild(el);
}});

// Orbit & camera controls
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
  dist = Math.max(gSpan*0.4, Math.min(gSpan*4.0, dist * (e.deltaY > 0 ? 1.08 : 0.92)));
  render3D();
}}, {{ passive: false }});
document.getElementById('explodeRange').oninput = e => {{ explode = e.target.value / 100; render3D(); }};
document.getElementById('btnGhost').onclick = e => {{ ghost = !ghost; e.target.classList.toggle('on', ghost); render3D(); }};
const btnCtx = document.getElementById('btnContext');
if (btnCtx) btnCtx.onclick = e => {{ showCtx = !showCtx; e.target.classList.toggle('on', showCtx); render3D(); }};
const presets = {{ iso: [0.72, 0.45], front: [-1.57, 0.05], side: [0.0, 0.05], top: [0.0, 1.44] }};
document.querySelectorAll('[data-cam]').forEach(b => {{
  b.onclick = () => {{ [yaw, pitch] = presets[b.dataset.cam]; dist = gSpan * 1.45; render3D(); }};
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

render3D();
</script>
</body>
</html>
"""
    out_html = guide_dir / "index.html"
    out_html.write_text(page, encoding="utf-8")
    return out_html


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python3 tools/fab_cockpit/build_cockpit.py <guide/cockpit-manifest.json>", file=sys.stderr)
        return 2
    out = compile_cockpit(Path(sys.argv[1]))
    print(f"[FAB-COCKPIT] Compiled standardized WebGL offline cockpit: {out} ({out.stat().st_size:,d} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
