#!/usr/bin/env python3
"""Standardized Offline Hardware Cockpit Compiler (Chaihuo Makerspace x Seeed Studio).

Compiles a declarative `guide/cockpit-manifest.json` + genuine engineering assets
(binary STLs, KiCad-exported F.Cu/B.Cu SVGs, wiring SVG, concept SVG, BOM CSV)
into a unified, 100% offline, zero-CDN `guide/index.html`.

Usage:
    python3 tools/fab_cockpit/build_cockpit.py <workspace>/guide/cockpit-manifest.json
"""

from __future__ import annotations

import csv
import html
import json
import struct
import sys
from pathlib import Path
from typing import Any


def _load_binary_stl_compact(stl_path: Path, max_tris: int = 3500) -> dict[str, Any]:
    """Read binary STL and return compact rounded flat triangle coordinates for zero-CDN 3D viewer."""
    raw = stl_path.read_bytes()
    if len(raw) < 84:
        raise ValueError(f"Invalid binary STL: {stl_path}")
    n_tris = struct.unpack("<I", raw[80:84])[0]
    if len(raw) != 84 + n_tris * 50:
        raise ValueError(f"Non-binary or corrupt STL ({len(raw)} B vs {n_tris} tris): {stl_path}")

    step = max(1, (n_tris + max_tris - 1) // max_tris)
    tris: list[list[float]] = []
    min_x = min_y = min_z = 1e9
    max_x = max_y = max_z = -1e9

    for i in range(0, n_tris, step):
        off = 84 + i * 50
        v = struct.unpack("<9f", raw[off + 12 : off + 48])
        coords = [round(x, 2) for x in v]
        tris.append(coords)
        for k in (0, 3, 6):
            x, y, z = coords[k], coords[k + 1], coords[k + 2]
            if x < min_x: min_x = x
            if x > max_x: max_x = x
            if y < min_y: min_y = y
            if y > max_y: max_y = y
            if z < min_z: min_z = z
            if z > max_z: max_z = z

    return {
        "n_tris": n_tris,
        "sampled_tris": len(tris),
        "bbox": [round(min_x, 2), round(max_x, 2), round(min_y, 2), round(max_y, 2), round(min_z, 2), round(max_z, 2)],
        "tris": tris,
    }


def _read_svg_clean(path: Path) -> str:
    if not path.exists():
        return ""
    txt = path.read_text(encoding="utf-8", errors="ignore").strip()
    # Strip XML declaration if present for clean inline HTML5 embedding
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

    # Load all STL meshes
    parts_payload = []
    palette = ["#F59E0B", "#059669", "#2563EB", "#DC2626", "#7C3AED", "#0891B2", "#EA580C", "#4F46E5"]
    for idx, p in enumerate(m.get("parts", [])):
        rel = p["stl"]
        stl_p = (guide_dir / rel).resolve()
        if not stl_p.exists():
            raise FileNotFoundError(f"Missing STL declared in manifest: {rel}")
        mesh = _load_binary_stl_compact(stl_p)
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
            "tris": mesh["tris"],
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

    # Safe downloads (filter out raw .md links per package_gate; inline markdown docs if listed)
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

    # Add PCB & STL downloads automatically if present and not duplicated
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

    # HTML fragments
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
    storage_key = f"fab_cockpit_chk_{case_id or title}"

    page = f"""<!DOCTYPE html>
<!-- fab-cockpit-builder:v1.0 -->
<html lang="{html.escape(m.get('language', 'zh-CN'))}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} · 柴火×Seeed 制造驾驶舱</title>
<style>
:root {{
  --bg: #FBF8F1; --card: #FFFFFF; --ink: #18181B; --muted: #52525B;
  --line: #E4E4E7; --accent: #D97706; --accent-soft: #FEF3C7;
  --green: #059669; --green-soft: #D1FAE5; --blue: #2563EB;
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Noto Sans SC", sans-serif; background: var(--bg); color: var(--ink); line-height: 1.6; }}
.wrap {{ max-width: 1220px; margin: 0 auto; padding: 24px 20px 64px; }}
.hero {{ background: var(--card); border: 1.5px solid var(--ink); border-radius: 16px; padding: 24px 28px; box-shadow: 4px 4px 0 var(--ink); margin-bottom: 24px; }}
.hero-top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; flex-wrap: wrap; }}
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
.viewport-grid {{ display: grid; grid-template-columns: minmax(0, 1fr) 290px; gap: 16px; }}
@media (max-width: 900px) {{ .viewport-grid {{ grid-template-columns: 1fr; }} }}
.canvas-box {{ position: relative; background: #111827; border-radius: 12px; overflow: hidden; border: 1px solid var(--ink); min-height: 440px; }}
#cad3d {{ width: 100%; height: 440px; display: block; cursor: grab; }}
#cad3d:active {{ cursor: grabbing; }}
.hud {{ position: absolute; left: 12px; bottom: 12px; right: 12px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; background: rgba(24,24,27,0.82); color: #F4F4F5; padding: 8px 12px; border-radius: 10px; font-size: 12px; }}
.hud button {{ background: #27272A; color: #FAFAFA; border: 1px solid #52525B; border-radius: 6px; padding: 4px 10px; cursor: pointer; font-size: 12px; }}
.hud button.on {{ background: var(--accent); color: #18181B; border-color: var(--accent); font-weight: 700; }}
.part-list {{ display: flex; flex-direction: column; gap: 8px; max-height: 440px; overflow-y: auto; }}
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
    <div class="hero-top">
      <div>
        <div class="kicker">柴火创客空间 × Seeed Studio · 数字制造交互驾驶舱 ({html.escape(version)})</div>
        <h1>{html.escape(title)}</h1>
        <p class="sub">{html.escape(subtitle)}</p>
        <div class="badges">{badge_html}</div>
      </div>
    </div>
    <div class="meta-grid">
      <div class="meta-box"><div class="meta-k">适用场景</div><div class="meta-v">{html.escape(str(msum.get("audience", "创客空间 / 桌面互动")))}</div></div>
      <div class="meta-box"><div class="meta-k">所需制造设备</div><div class="meta-v">{equip_html}</div></div>
      <div class="meta-box"><div class="meta-k">供电与安全预算</div><div class="meta-v">{html.escape(str(msum.get("power", "USB-C 5V")))}</div></div>
      <div class="meta-box"><div class="meta-k">可维护性指标</div><div class="meta-v">{html.escape(str(msum.get("serviceability", "免胶水可拆装配")))}</div></div>
    </div>
  </section>

  <section class="sec">
    <div class="sec-h">
      <h2 class="sec-title"><span class="sec-num">01</span> 交互式 3D 装配视口（真 STL 离线渲染）</h2>
      <span style="font-size:12px;color:var(--muted);">左键拖拽旋转 · 滚轮缩放 · 点击右侧零件 Ghost &amp; Glow 高亮</span>
    </div>
    <div class="viewport-grid">
      <div class="canvas-box">
        <canvas id="cad3d" width="880" height="440"></canvas>
        <div class="hud">
          <label>爆炸系数 <input id="explodeRange" type="range" min="0" max="100" value="0" style="vertical-align:middle;"></label>
          <button id="btnGhost" type="button">幽灵透视 (Ghost)</button>
          <button id="btnReset" type="button">重置视角</button>
          <span id="hudInfo" style="margin-left:auto;color:#A1A1AA;"></span>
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
// Zero-CDN Offline 3D Shaded STL Engine + PCB View Switcher + LocalStorage Checklist
const PARTS = {parts_json};
const canvas = document.getElementById('cad3d');
const ctx = canvas.getContext('2d');
let yaw = 0.65, pitch = 0.52, zoom = 1.0, explode = 0.0, ghost = false, selectedId = null;

// Compute global assembly center & scale
let gMin = [1e9,1e9,1e9], gMax = [-1e9,-1e9,-1e9];
PARTS.forEach(p => {{
  const [ox, oy, oz] = p.offset;
  const b = p.bbox;
  p.center = [(b[0]+b[1])/2 + ox, (b[2]+b[3])/2 + oy, (b[4]+b[5])/2 + oz];
  gMin[0] = Math.min(gMin[0], b[0]+ox); gMax[0] = Math.max(gMax[0], b[1]+ox);
  gMin[1] = Math.min(gMin[1], b[2]+oy); gMax[1] = Math.max(gMax[1], b[3]+oy);
  gMin[2] = Math.min(gMin[2], b[4]+oz); gMax[2] = Math.max(gMax[2], b[5]+oz);
}});
const gCenter = [(gMin[0]+gMax[0])/2, (gMin[1]+gMax[1])/2, (gMin[2]+gMax[2])/2];
const gSpan = Math.max(10, Math.hypot(gMax[0]-gMin[0], gMax[1]-gMin[1], gMax[2]-gMin[2]));

function hexToRgb(hex) {{
  const c = hex.replace('#','');
  return [parseInt(c.slice(0,2),16)||180, parseInt(c.slice(2,4),16)||180, parseInt(c.slice(4,6),16)||180];
}}

function render3D() {{
  const W = canvas.width, H = canvas.height;
  ctx.fillStyle = '#0F172A';
  ctx.fillRect(0, 0, W, H);
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
  const scale = (Math.min(W, H) * 0.72 / gSpan) * zoom;
  const drawList = [];

  for (const p of PARTS) {{
    if (p.hidden) continue;
    const isSel = selectedId && p.id === selectedId;
    const isDim = (selectedId && !isSel) || (ghost && !isSel);
    const alpha = isDim ? 0.14 : 0.95;
    const [r0, g0, b0] = hexToRgb(p.color);
    const [ox, oy, oz] = p.offset;
    const ex = (p.center[0] - gCenter[0]) * explode * 0.8;
    const ey = (p.center[1] - gCenter[1]) * explode * 0.8;
    const ez = (p.center[2] - gCenter[2]) * explode * 0.8;

    for (const t of p.tris) {{
      const pts = [];
      let zAvg = 0;
      for (let k = 0; k < 9; k += 3) {{
        const x = t[k] + ox + ex - gCenter[0];
        const y = t[k+1] + oy + ey - gCenter[1];
        const z = t[k+2] + oz + ez - gCenter[2];
        const rx = x * cy - y * sy;
        const ry = x * sy + y * cy;
        const rz = z * cp - ry * sp;
        const py = z * sp + ry * cp;
        pts.push([W/2 + rx * scale, H/2 - rz * scale, py]);
        zAvg += py;
      }}
      // Flat shading from screen-space normal
      const ux = pts[1][0]-pts[0][0], uy = pts[1][1]-pts[0][1];
      const vx = pts[2][0]-pts[0][0], vy = pts[2][1]-pts[0][1];
      const nz = ux*vy - uy*vx;
      const shade = 0.55 + 0.45 * Math.min(1, Math.abs(nz) / (Math.hypot(ux,uy)*Math.hypot(vx,vy) + 1e-5));
      drawList.push([zAvg / 3, pts, r0*shade|0, g0*shade|0, b0*shade|0, alpha, isSel]);
    }}
  }}
  drawList.sort((a, b) => a[0] - b[0]);
  for (const d of drawList) {{
    const pts = d[1];
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    ctx.lineTo(pts[1][0], pts[1][1]);
    ctx.lineTo(pts[2][0], pts[2][1]);
    ctx.closePath();
    ctx.fillStyle = `rgba(${{d[2]}},${{d[3]}},${{d[4]}},${{d[5]}})`;
    ctx.fill();
    if (d[6]) {{
      ctx.strokeStyle = 'rgba(255,255,255,0.28)';
      ctx.lineWidth = 0.6;
      ctx.stroke();
    }}
  }}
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

// Orbit & controls
let drag = false, lx = 0, ly = 0;
canvas.addEventListener('mousedown', e => {{ drag = true; lx = e.clientX; ly = e.clientY; }});
window.addEventListener('mouseup', () => drag = false);
window.addEventListener('mousemove', e => {{
  if (!drag) return;
  yaw += (e.clientX - lx) * 0.01;
  pitch = Math.max(-1.4, Math.min(1.4, pitch + (e.clientY - ly) * 0.01));
  lx = e.clientX; ly = e.clientY;
  render3D();
}});
canvas.addEventListener('wheel', e => {{
  e.preventDefault();
  zoom = Math.max(0.4, Math.min(3.0, zoom * (e.deltaY > 0 ? 0.92 : 1.08)));
  render3D();
}}, {{ passive: false }});
document.getElementById('explodeRange').oninput = e => {{ explode = e.target.value / 100; render3D(); }};
document.getElementById('btnGhost').onclick = e => {{ ghost = !ghost; e.target.classList.toggle('on', ghost); render3D(); }};
document.getElementById('btnReset').onclick = () => {{ yaw = 0.65; pitch = 0.52; zoom = 1.0; explode = 0; selectedId = null; document.getElementById('explodeRange').value = 0; document.querySelectorAll('.part-item').forEach(x => x.classList.remove('active')); render3D(); }};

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
    print(f"[FAB-COCKPIT] Compiled standardized offline cockpit: {out} ({out.stat().st_size:,d} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
