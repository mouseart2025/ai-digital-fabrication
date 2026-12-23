#!/usr/bin/env python3
"""Zero-Dependency WebGL 1.0 Studio PBR + 9-Layer Exploded Stack HTML Builder.

Upstream reusable stage engine in `ai-digital-fabrication/tools/fab_cockpit/`.
Supports:
  - `classic_enig` (black/navy/green soldermask + 24K ENIG gold + silkscreen + bare FR-4)
  - `uv_color_relief` (dual-face full-color UV artwork + tactile ink relief normals)
  - Standalone full cockpit mode AND lightweight `embed_mode=True` (iframe + postMessage API)
"""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any


def png_to_data_uri(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def build_pbr_cockpit_html(
    *,
    title: str,
    subtitle: str,
    project_id: str = "pcb-pbr-board",
    version: str = "1.0.0",
    eyebrow_left: str = "AI DIGITAL FABRICATION · PCB PBR COCKPIT",
    eyebrow_right: str = "WEBGL 1.0 · OFFLINE",
    badge_chip: str = "黑油白墨沉金",
    process_mode: str = "classic_enig",
    mesh: dict[str, Any],
    components: list[dict[str, Any]],
    textures_b64: dict[str, str],
    model_library: dict[str, Any] | None = None,
    qa_cards: list[dict[str, Any]] | None = None,
    assembly_steps: list[dict[str, Any]] | None = None,
    embed_mode: bool = False,
    full_url: str = "",
    disclaimer: str = "数字渲染预览 · 非实物签样",
) -> str:
    """Compile a self-contained single-file WebGL 1.0 PBR + 9-Layer Exploded Stack HTML page."""
    is_uv = process_mode == "uv_color_relief"
    layer_defs = (
        [
            {"id": "B_components", "label": "展示面器件 (屏 / 灯)", "color": "#38bdf8"},
            {"id": "B_top",        "label": "B_UV 全彩 UV 浮雕",   "color": "#f43f5e"},
            {"id": "B_mask",       "label": "B.Mask 阻焊开窗",     "color": "#1e3a5f"},
            {"id": "B_cu",         "label": "B.Cu 铜箔与沉金焊盘", "color": "#eab308"},
            {"id": "core_fr4",     "label": "FR-4 1.6mm 基板",     "color": "#b7aa86"},
            {"id": "F_cu",         "label": "F.Cu 走线与 NFC 线圈", "color": "#d97706"},
            {"id": "F_mask",       "label": "F.Mask 阻焊开窗",     "color": "#1e3a5f"},
            {"id": "F_top",        "label": "F_UV 背面全彩 UV",    "color": "#ec4899"},
            {"id": "F_components", "label": "器件面模组 (主控/IC)", "color": "#94a3b8"},
        ]
        if is_uv
        else [
            {"id": "B_components", "label": "展示面器件 (屏 / LED)", "color": "#38bdf8"},
            {"id": "B_top",        "label": "B.Silkscreen 白墨丝印", "color": "#f3f1ea"},
            {"id": "B_mask",       "label": "B.Mask 黑油阻焊开窗",   "color": "#1f2937"},
            {"id": "B_cu",         "label": "B.Cu 铜箔与沉金露铜",   "color": "#e6be6a"},
            {"id": "core_fr4",     "label": f"FR-4 {mesh.get('thickness_mm', 1.6)}mm 基板", "color": "#b7aa86"},
            {"id": "F_cu",         "label": "F.Cu 走线与 NFC 线圈",  "color": "#d4a147"},
            {"id": "F_mask",       "label": "F.Mask 黑油阻焊开窗",   "color": "#1f2937"},
            {"id": "F_top",        "label": "F.Silkscreen 品牌极性", "color": "#f3f1ea"},
            {"id": "F_components", "label": "器件面模组 (主控/SMD)", "color": "#94a3b8"},
        ]
    )

    payload = {
        "id": project_id,
        "version": version,
        "full_url": full_url,
        "title": title,
        "process_mode": process_mode,
        "embed_mode": embed_mode,
        "mesh": mesh,
        "components": components,
        "models": model_library or {},
        "textures": {
            "B_albedo": textures_b64["B_albedo"],
            "B_mrha": textures_b64["B_mrha"],
            "F_albedo": textures_b64["F_albedo"],
            "F_mrha": textures_b64["F_mrha"],
            "B_cu": textures_b64["B_cu"],
            "B_mask": textures_b64["B_mask"],
            "B_top": textures_b64.get("B_top") or textures_b64.get("B_uv") or textures_b64["B_silk"],
            "F_cu": textures_b64["F_cu"],
            "F_mask": textures_b64["F_mask"],
            "F_top": textures_b64.get("F_top") or textures_b64.get("F_uv") or textures_b64["F_silk"],
        },
        "layers": layer_defs,
        "qa_cards": qa_cards or [],
        "assembly_steps": assembly_steps or [],
    }

    html = _HTML_SHELL
    replacements = {
        "__TITLE__": title,
        "__SUBTITLE__": subtitle,
        "__EYEBROW_L__": eyebrow_left,
        "__EYEBROW_R__": eyebrow_right,
        "__BADGE_CHIP__": badge_chip,
        "__DISCLAIMER__": disclaimer,
        "__BODY_CLASS__": "embed" if embed_mode else "",
        "__PAYLOAD_JSON__": json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
    }
    for k, v in replacements.items():
        html = html.replace(k, v)
    return html


_HTML_SHELL = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>__TITLE__</title>
<style>
  :root {
    --bg: #f6f1e6; --panel: #fffdf8; --ink: #161a22; --muted: #647082;
    --border: rgba(22, 26, 34, 0.12); --accent: #1d4ed8; --ok: #15803d; --warn: #b45309; --danger: #dc2626;
    --stage-bg: radial-gradient(circle at 52% 40%, #fffaf0 0%, #f1e6d2 55%, #e5d5bc 100%);
    --pill-bg: rgba(255, 253, 248, 0.92); --pill-ink: #161a22;
  }
  body.dark {
    --bg: #0c1118; --panel: #131a24; --ink: #f1f5f9; --muted: #94a3b8;
    --border: rgba(241, 245, 249, 0.12); --accent: #38bdf8; --warn: #fbbf24;
    --stage-bg: radial-gradient(circle at 52% 40%, #1d2736 0%, #111824 60%, #090d14 100%);
    --pill-bg: rgba(19, 26, 36, 0.90); --pill-ink: #f1f5f9;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; height: 100%; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif; background: var(--bg); color: var(--ink); overflow: hidden; }
  .app { display: grid; grid-template-columns: minmax(340px, 36%) 1fr; height: 100vh; }
  body.embed .app { grid-template-columns: 1fr; }
  body.embed .sidebar { display: none; }
  @media (max-width: 980px) { .app { grid-template-columns: 1fr; grid-template-rows: 56vh 44vh; } .stage-wrap { order: -1; } }

  .sidebar { background: var(--panel); border-right: 1px solid var(--border); display: flex; flex-direction: column; overflow: hidden; }
  .brand { padding: 18px 22px 14px; border-bottom: 1px solid var(--border); }
  .eyebrow { display: flex; justify-content: space-between; font-size: 11px; letter-spacing: .07em; color: var(--muted); font-weight: 700; }
  .brand h1 { margin: 6px 0 4px; font-size: 20px; letter-spacing: -0.02em; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .badge-chip { font-size: 11px; padding: 2px 8px; border-radius: 999px; background: rgba(217,155,38,0.16); color: #9a6700; font-weight: 700; }
  body.dark .badge-chip { color: #fbbf24; }
  .subtitle { font-size: 12px; color: var(--muted); line-height: 1.5; }
  .tabs { display: flex; gap: 4px; padding: 10px 22px 0; border-bottom: 1px solid var(--border); }
  .tab-btn { border: none; background: transparent; color: var(--muted); padding: 8px 12px 10px; font-size: 13px; font-weight: 700; cursor: pointer; border-bottom: 2px solid transparent; }
  .tab-btn.active { color: var(--ink); border-bottom-color: var(--ink); }
  .tab-body { flex: 1; overflow-y: auto; padding: 16px 22px 24px; }
  .tab-pane { display: none; }
  .tab-pane.active { display: block; }

  .oled-frame { background: #0a0d14; border-radius: 12px; padding: 12px; border: 2px solid #2b3444; }
  #simCanvas { width: 100%; height: auto; aspect-ratio: 2/1; display: block; border-radius: 6px; image-rendering: pixelated; background: #05070b; }
  .sim-meta { display: flex; justify-content: space-between; align-items: center; margin: 10px 0 12px; font-size: 13px; font-weight: 600; }
  .btn-row { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
  .hw-btn { border: 1.5px solid var(--border); background: transparent; color: var(--ink); border-radius: 999px; padding: 7px 14px; font-size: 12px; font-weight: 600; cursor: pointer; }
  .hw-btn.primary { background: var(--ink); color: var(--panel); border-color: var(--ink); }
  .hw-btn.active { background: var(--accent); color: #fff; border-color: var(--accent); }
  .card { border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; margin-bottom: 12px; background: rgba(128,128,128,0.03); }
  .card h3 { margin: 0 0 8px; font-size: 13px; display: flex; justify-content: space-between; align-items: center; }
  .hint { font-size: 12px; color: var(--muted); line-height: 1.58; }
  .tone-ok { color: var(--ok); font-weight: 700; }
  .tone-warn { color: var(--warn); font-weight: 700; }
  .tone-danger { color: var(--danger); font-weight: 700; }
  .step-item { padding: 10px 12px; border: 1px solid var(--border); border-radius: 8px; margin-bottom: 8px; cursor: pointer; }
  .step-item:hover, .step-item.active { border-color: var(--accent); background: rgba(56,189,248,0.08); }
  .step-item strong { font-size: 13px; display: block; margin-bottom: 3px; }
  .step-item small { font-size: 12px; color: var(--muted); line-height: 1.45; display: block; }

  .stage-wrap { position: relative; background: var(--stage-bg); overflow: hidden; user-select: none; }
  #glCanvas { width: 100%; height: 100%; display: block; cursor: grab; }
  #glCanvas:active { cursor: grabbing; }
  .top-left-hud { position: absolute; top: 14px; left: 16px; display: flex; gap: 8px; z-index: 10; }
  .hud-pill { background: var(--pill-bg); color: var(--pill-ink); border: 1px solid var(--border); border-radius: 999px; padding: 5px 11px; font-size: 11px; font-weight: 700; backdrop-filter: blur(8px); cursor: pointer; }
  .top-right-hud { position: absolute; top: 14px; right: 16px; z-index: 10; pointer-events: none; }
  .watermark { background: var(--pill-bg); color: var(--muted); border: 1px solid var(--border); border-radius: 999px; padding: 4px 10px; font-size: 11px; font-weight: 600; backdrop-filter: blur(8px); }

  .explode-bar { position: absolute; bottom: 72px; left: 50%; transform: translateX(-50%); z-index: 12; background: var(--pill-bg); color: var(--pill-ink); border: 1.5px solid var(--border); border-radius: 14px; padding: 10px 14px; display: none; align-items: center; gap: 12px; box-shadow: 0 10px 28px rgba(0,0,0,0.14); backdrop-filter: blur(12px); flex-wrap: wrap; max-width: 92%; }
  .explode-bar.show { display: flex; }
  .seg { display: inline-flex; background: rgba(128,128,128,0.12); border-radius: 999px; padding: 2px; }
  .seg button { border: none; background: transparent; color: var(--muted); padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; cursor: pointer; }
  .seg button.active { background: var(--ink); color: var(--panel); }
  .slider-wrap { display: flex; align-items: center; gap: 8px; font-size: 12px; font-weight: 600; }
  .slider-wrap input[type=range] { width: 150px; accent-color: var(--ink); cursor: pointer; }

  .layer-drawer { position: absolute; top: 56px; right: 16px; width: 244px; z-index: 12; background: var(--pill-bg); color: var(--pill-ink); border: 1px solid var(--border); border-radius: 12px; padding: 10px; box-shadow: 0 10px 26px rgba(0,0,0,0.14); backdrop-filter: blur(12px); display: none; }
  .layer-drawer.show { display: block; }
  .layer-drawer-hd { display: flex; justify-content: space-between; font-size: 11px; font-weight: 700; color: var(--muted); padding-bottom: 6px; border-bottom: 1px solid var(--border); margin-bottom: 6px; }
  .layer-drawer-hd button { border: none; background: transparent; color: var(--accent); font-size: 11px; font-weight: 700; cursor: pointer; }
  .layer-row { display: flex; align-items: center; gap: 6px; padding: 4px 5px; border-radius: 6px; font-size: 11.5px; cursor: pointer; }
  .layer-row:hover { background: rgba(128,128,128,0.10); }
  .layer-row.muted { opacity: 0.42; }
  .layer-dot { width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; border: 1px solid rgba(0,0,0,0.2); }
  .layer-name { flex: 1; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .mini-btn { border: 1px solid var(--border); background: transparent; color: var(--muted); border-radius: 4px; padding: 1px 5px; font-size: 10px; cursor: pointer; }
  .mini-btn.on { background: var(--ink); color: var(--panel); border-color: var(--ink); }

  .dock { position: absolute; bottom: 16px; left: 50%; transform: translateX(-50%); z-index: 15; background: var(--pill-bg); border: 1.5px solid var(--ink); border-radius: 999px; padding: 4px 6px; display: flex; align-items: center; gap: 3px; box-shadow: 0 12px 30px rgba(0,0,0,0.16); backdrop-filter: blur(12px); max-width: 96%; overflow-x: auto; }
  .dock button { border: none; background: transparent; color: var(--pill-ink); padding: 6px 12px; border-radius: 999px; font-size: 12.5px; font-weight: 700; cursor: pointer; white-space: nowrap; }
  .dock button.active { background: var(--ink); color: var(--panel); }
  .dock .sep { width: 1px; height: 18px; background: var(--border); margin: 0 3px; flex-shrink: 0; }
  .dock-caption { position: absolute; bottom: 1px; left: 50%; transform: translateX(-50%); font-size: 10.5px; color: var(--muted); white-space: nowrap; pointer-events: none; }
</style>
</head>
<body class="__BODY_CLASS__">
<div class="app">
  <aside class="sidebar">
    <div class="brand">
      <div class="eyebrow"><span>__EYEBROW_L__</span><span>__EYEBROW_R__</span></div>
      <h1>__TITLE__ <span class="badge-chip">__BADGE_CHIP__</span></h1>
      <div class="subtitle">__SUBTITLE__</div>
    </div>
    <div class="tabs">
      <button class="tab-btn active" data-tab="sim">交互试玩</button>
      <button class="tab-btn" data-tab="qa">工艺与门禁</button>
      <button class="tab-btn" data-tab="asm">制造与装配</button>
    </div>
    <div class="tab-body">
      <section class="tab-pane active" id="tab-sim">
        <div class="oled-frame"><canvas id="simCanvas" width="240" height="120"></canvas></div>
        <div class="sim-meta"><span id="simStatus">通电演示</span><span style="font-family:monospace;font-size:11px;color:var(--muted)">LIVE EMISSIVE</span></div>
        <div class="btn-row">
          <button class="hw-btn primary" id="btnA">A · 切换画面</button>
          <button class="hw-btn" id="btnB">B · 车灯/状态</button>
          <button class="hw-btn" id="btnAuto">A+B 自动轮播</button>
        </div>
        <div class="card">
          <h3>硬件与 3D 联动</h3>
          <div class="hint">点按 A/B 键（或键盘 A/B）实时驱动板面 0.95" OLED 与 LED 发光；开启底部「工艺爆炸」可分层检查铜箔、阻焊开窗、丝印与 1.6mm FR-4 基板。</div>
        </div>
      </section>
      <section class="tab-pane" id="tab-qa"><div id="qaCards"></div></section>
      <section class="tab-pane" id="tab-asm"><div id="asmSteps"></div></section>
    </div>
  </aside>

  <main class="stage-wrap">
    <canvas id="glCanvas"></canvas>
    <div class="top-left-hud">
      <button class="hud-pill" id="btnTheme">深色工程视图</button>
      <button class="hud-pill" id="btnSweep">45° 沉金扫光</button>
      <button class="hud-pill" id="btnOpenFull" style="display:none">完整驾驶舱 ↗</button>
    </div>
    <div class="top-right-hud"><div class="watermark">__DISCLAIMER__</div></div>

    <div class="layer-drawer" id="layerDrawer">
      <div class="layer-drawer-hd"><span>工艺分层显隐 / 独显</span><button id="btnAllLayers">全部显示</button></div>
      <div id="layerList"></div>
    </div>

    <div class="explode-bar" id="explodeBar">
      <div class="seg">
        <button class="active" data-emode="process">工艺叠层 (9层)</button>
        <button data-emode="assembly">装配工序 (3步)</button>
      </div>
      <div class="slider-wrap">
        <span>展开</span>
        <input type="range" id="explodeSlider" min="0" max="100" value="0" />
        <span id="explodePct" style="min-width:34px;font-family:monospace">0%</span>
      </div>
    </div>

    <div class="dock">
      <button class="active" data-view="dual">双面</button>
      <button data-view="front">正面</button>
      <button data-view="back">背面</button>
      <button data-view="nfc">NFC</button>
      <span class="sep"></span>
      <button id="btnExplode">工艺爆炸</button>
      <button class="active" id="btnPower">通电</button>
      <button data-view="white30">30cm白光</button>
      <span class="sep"></span>
      <button id="btnZoomOut">−</button>
      <button id="btnZoomIn">+</button>
    </div>
    <div class="dock-caption" id="dockCaption">左为展示面 (B面) · 右为器件面 (F面) · 拖动同步旋转 · 滚轮缩放 · 快捷键 A/B/E/L/R</div>
  </main>
</div>

<script>
const PAYLOAD = __PAYLOAD_JSON__;

// Populate QA Cards & Assembly Steps
const qaWrap = document.getElementById('qaCards');
for (const c of PAYLOAD.qa_cards) {
  const d = document.createElement('div'); d.className = 'card';
  const badge = c.badge ? `<span class="tone-${c.tone || 'ok'}">${c.badge}</span>` : '';
  d.innerHTML = `<h3>${c.title} ${badge}</h3><div class="hint">${c.body_html}</div>`;
  qaWrap.appendChild(d);
}
const asmWrap = document.getElementById('asmSteps');
for (const s of PAYLOAD.assembly_steps) {
  const d = document.createElement('div'); d.className = 'step-item'; d.dataset.step = String(s.step);
  d.innerHTML = `<strong>${s.title}</strong><small>${s.desc}</small>`;
  asmWrap.appendChild(d);
}

// Live OLED Simulator
const simCanvas = document.getElementById('simCanvas');
const simCtx = simCanvas.getContext('2d');
const simState = { scene: 0, ledOn: true, auto: false, t: 0 };
const SCENES = ['主控巡航待机', '25:00 专注计时', 'NFC 碰一碰名片', '硬件门禁状态'];

function drawSimFrame(dt) {
  simState.t += dt;
  if (simState.auto && Math.floor(simState.t / 4) !== Math.floor((simState.t - dt) / 4)) {
    simState.scene = (simState.scene + 1) % SCENES.length;
  }
  const c = simCtx, w = 240, h = 120;
  c.fillStyle = '#060911'; c.fillRect(0, 0, w, h);
  if (simState.scene === 0) {
    const grad = c.createLinearGradient(0, 0, 0, 80);
    grad.addColorStop(0, '#1e1b4b'); grad.addColorStop(0.6, '#be185d'); grad.addColorStop(1, '#f59e0b');
    c.fillStyle = grad; c.fillRect(0, 0, w, 82);
    c.fillStyle = '#fde047'; c.beginPath(); c.arc(185, 48, 18, 0, Math.PI * 2); c.fill();
    c.fillStyle = '#0f172a'; c.fillRect(0, 82, w, 38);
    c.fillStyle = '#facc15';
    const rs = (simState.t * 80) % 32;
    for (let x = -32; x < w + 32; x += 32) c.fillRect(x - rs, 99, 16, 3);
    const bob = Math.sin(simState.t * 10) * 1.2;
    c.fillStyle = '#f8fafc'; c.fillRect(58, 66 + bob, 48, 22);
    c.fillStyle = '#38bdf8'; c.fillRect(88, 70 + bob, 14, 10);
    c.fillStyle = '#eab308'; c.beginPath(); c.arc(70, 89 + bob, 6, 0, Math.PI * 2); c.arc(96, 89 + bob, 6, 0, Math.PI * 2); c.fill();
    c.fillStyle = '#fff'; c.font = 'bold 11px monospace'; c.fillText('MFSZ EVO · nRF52840', 10, 18);
  } else if (simState.scene === 1) {
    c.fillStyle = '#38bdf8'; c.font = 'bold 11px monospace'; c.fillText('FOCUS TIMER · BLE 5.0', 14, 22);
    c.fillStyle = '#fef08a'; c.font = 'bold 42px monospace'; c.fillText('25:00', 48, 76);
    c.fillStyle = '#22c55e'; c.fillRect(14, 92, 168, 10);
  } else if (simState.scene === 2) {
    c.fillStyle = '#38bdf8'; c.font = 'bold 12px monospace'; c.fillText('NFC READY · NT3H2211', 14, 24);
    c.fillStyle = '#f8fafc'; c.font = 'bold 15px sans-serif'; c.fillText('Seeed Fusion Badge', 14, 54);
    c.fillStyle = '#94a3b8'; c.font = '11px monospace'; c.fillText('https://badge.imydeep.com', 14, 76);
    const r = 10 + (simState.t * 18) % 24;
    c.strokeStyle = `rgba(56,189,248,${1 - (r - 10) / 24})`; c.lineWidth = 2;
    c.beginPath(); c.arc(204, 60, r, 0, Math.PI * 2); c.stroke();
  } else {
    c.fillStyle = '#facc15'; c.font = 'bold 12px monospace'; c.fillText('DIRECT GERBER PBR V1.00', 14, 24);
    c.fillStyle = '#f8fafc'; c.font = '12px monospace';
    c.fillText('BOARD: ' + PAYLOAD.mesh.width_mm + 'x' + PAYLOAD.mesh.height_mm + 'mm', 14, 54);
    c.fillText('DRILLS: ' + (PAYLOAD.mesh.holes || []).length + ' PTH/NPTH', 14, 76);
    c.fillStyle = '#4ade80'; c.fillText('LED1-4: ' + (simState.ledOn ? 'ON' : 'OFF'), 14, 98);
  }
  const stEl = document.getElementById('simStatus');
  if (stEl) stEl.textContent = SCENES[simState.scene] + (simState.ledOn ? ' · LED 亮' : ' · LED 灭');
}

// WebGL 1.0 Studio PBR + 9-Layer Exploded Engine
const canvas = document.getElementById('glCanvas');
const gl = canvas.getContext('webgl', { antialias: true, alpha: true, preserveDrawingBuffer: true });
function sh(t, s) { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; }
function prog(vs, fs) { const p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(p); return p; }

const pbrProg = prog(`
  attribute vec3 aPos; attribute vec3 aNorm; attribute vec2 aUV;
  uniform mat4 uMVP; uniform mat4 uModel;
  varying vec3 vWP; varying vec3 vN; varying vec2 vUV;
  void main() {
    vec4 wp = uModel * vec4(aPos, 1.0); vWP = wp.xyz;
    vN = normalize((uModel * vec4(aNorm, 0.0)).xyz); vUV = aUV;
    gl_Position = uMVP * vec4(aPos, 1.0);
  }
`, `
  precision highp float;
  uniform sampler2D uAlbedo; uniform sampler2D uMRHA;
  uniform vec2 uTexel; uniform vec3 uCamPos; uniform float uSweep; uniform float uWhiteMode; uniform float uBumpScale;
  varying vec3 vWP; varying vec3 vN; varying vec2 vUV;
  float stripReflect(vec3 R, vec3 d, float w) { return pow(max(dot(R, normalize(d)), 0.0), w); }
  void main() {
    vec4 alb = texture2D(uAlbedo, vUV);
    vec4 mrha = texture2D(uMRHA, vUV);
    if (mrha.a < 0.08) discard;
    float metal = mrha.r, rough = clamp(mrha.g, 0.08, 0.98);
    float hL = texture2D(uMRHA, vUV - vec2(uTexel.x, 0.0)).b;
    float hR = texture2D(uMRHA, vUV + vec2(uTexel.x, 0.0)).b;
    float hD = texture2D(uMRHA, vUV - vec2(0.0, uTexel.y)).b;
    float hU = texture2D(uMRHA, vUV + vec2(0.0, uTexel.y)).b;
    vec3 N = normalize(vN);
    vec3 T = normalize(cross(abs(N.y) < 0.99 ? vec3(0.0,1.0,0.0) : vec3(1.0,0.0,0.0), N));
    vec3 B = cross(N, T);
    N = normalize(N + (T * (hL - hR) + B * (hD - hU)) * uBumpScale);

    vec3 V = normalize(uCamPos - vWP), R = reflect(-V, N);
    float NdotV = max(dot(N, V), 0.001);
    float sa = uSweep * 1.15;
    vec3 L1 = normalize(vec3(0.42 + sin(sa)*0.55, 0.62, 0.72));
    vec3 L2 = normalize(vec3(-0.58, -0.25, 0.68));
    vec3 H1 = normalize(L1 + V), H2 = normalize(L2 + V);

    vec3 baseColor = alb.rgb;
    vec3 goldF0 = vec3(1.00, 0.80, 0.30);
    vec3 F0 = mix(vec3(0.04), mix(baseColor, goldF0, 0.55), metal);
    vec3 F = F0 + (1.0 - F0) * pow(1.0 - NdotV, 5.0);
    float shin = mix(140.0, 8.0, rough * rough);
    float spec1 = pow(max(dot(N, H1), 0.0), shin) * (1.55 - rough * 0.85);
    float spec2 = pow(max(dot(N, H2), 0.0), shin * 0.65) * 0.85;

    float dome = smoothstep(-0.35, 0.85, R.y * 0.65 + R.z * 0.55);
    vec3 studioDome = mix(vec3(0.46, 0.36, 0.20), vec3(1.05, 0.99, 0.88), dome);
    float band1 = smoothstep(0.55, 0.96, dot(R, normalize(vec3(0.28 + sin(sa)*0.72, 0.58, 0.72))));
    float band2 = smoothstep(0.62, 0.97, dot(R, normalize(vec3(-0.55 - sin(sa)*0.45, 0.25, 0.78))));
    float envSharp = mix(28.0, 4.0, rough);
    float g1 = stripReflect(R, vec3(0.28 + sin(sa)*0.72, 0.58, 0.72), envSharp);
    float g2 = stripReflect(R, vec3(-0.55 - sin(sa)*0.45, 0.25, 0.78), envSharp * 0.75);
    vec3 envColor = studioDome + vec3(1.15, 1.06, 0.85) * (band1 * 0.65 + band2 * 0.45 + g1 * 1.45 + g2 * 0.90);
    envColor = mix(envColor, vec3(0.95, 0.92, 0.84), uWhiteMode * 0.55);

    float diff = max(dot(N, L1), 0.0) * 0.78 + max(dot(N, L2), 0.0) * 0.35 + 0.26;
    vec3 kd = (1.0 - F) * (1.0 - metal);
    vec3 goldBounce = baseColor * metal * (0.28 + 0.22 * max(dot(N, L1), 0.0));
    vec3 col = kd * baseColor * diff + goldBounce + F * (spec1 * vec3(1.15, 1.05, 0.82) + spec2 * vec3(0.95, 0.96, 1.0) + envColor * mix(0.20, 1.12, metal));
    if (mrha.a < 0.85) col += vec3(0.08, 0.06, 0.02) * (1.0 - NdotV);
    col = col / (col + vec3(0.82)) * 1.42;
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), 1.0);
  }
`);

const solidProg = prog(`
  attribute vec3 aPos; attribute vec3 aNorm; uniform mat4 uMVP; uniform mat4 uModel;
  varying vec3 vN; varying vec3 vWP;
  void main() { vWP=(uModel*vec4(aPos,1.0)).xyz; vN=normalize((uModel*vec4(aNorm,0.0)).xyz); gl_Position=uMVP*vec4(aPos,1.0); }
`, `
  precision highp float; uniform vec4 uColor; uniform vec3 uCamPos; uniform float uMetal; uniform float uEmissive;
  varying vec3 vN; varying vec3 vWP;
  void main() {
    vec3 N=normalize(vN), V=normalize(uCamPos-vWP), L=normalize(vec3(0.45,0.65,0.75));
    float d=max(dot(N,L),0.0)*0.65+0.38;
    float s=pow(max(dot(N,normalize(L+V)),0.0),mix(18.0,64.0,uMetal))*mix(0.18,0.85,uMetal);
    gl_FragColor=vec4(clamp(uColor.rgb*d+vec3(1.0,0.98,0.92)*s+uColor.rgb*uEmissive,0.0,1.0),uColor.a);
  }
`);

const sheetProg = prog(`
  attribute vec3 aPos; attribute vec2 aUV; uniform mat4 uMVP; varying vec2 vUV;
  void main() { vUV=aUV; gl_Position=uMVP*vec4(aPos,1.0); }
`, `
  precision mediump float; uniform sampler2D uTex; uniform float uAlpha; uniform float uTint; varying vec2 vUV;
  void main() { vec4 t=texture2D(uTex,vUV); if(t.a<0.06) discard; gl_FragColor=vec4(mix(t.rgb,vec3(0.22,0.74,0.97),uTint),t.a*uAlpha); }
`);

function mIdent(){return new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]);}
function mMul(a,b){const o=new Float32Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++)o[c*4+r]=a[r]*b[c*4]+a[4+r]*b[c*4+1]+a[8+r]*b[c*4+2]+a[12+r]*b[c*4+3];return o;}
function mPersp(fov,asp,n,f){const k=1/Math.tan(fov/2),o=new Float32Array(16);o[0]=k/asp;o[5]=k;o[10]=(f+n)/(n-f);o[11]=-1;o[14]=2*f*n/(n-f);return o;}
function mTrans(x,y,z){const m=mIdent();m[12]=x;m[13]=y;m[14]=z;return m;}
function mRotX(a){const m=mIdent(),c=Math.cos(a),s=Math.sin(a);m[5]=c;m[6]=s;m[9]=-s;m[10]=c;return m;}
function mRotY(a){const m=mIdent(),c=Math.cos(a),s=Math.sin(a);m[0]=c;m[2]=-s;m[8]=s;m[10]=c;return m;}
function mRotZ(a){const m=mIdent(),c=Math.cos(a),s=Math.sin(a);m[0]=c;m[1]=s;m[4]=-s;m[5]=c;return m;}
function mScale(x,y,z){const m=mIdent();m[0]=x;m[5]=y;m[10]=z;return m;}
function mkBuf(arr){const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(arr),gl.STATIC_DRAW);return b;}

function loadTex(src){
  const t=gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D,t);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([20,24,30,255]));
  const im=new Image();
  im.onload=()=>{gl.bindTexture(gl.TEXTURE_2D,t);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,0);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,im);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);t._w=im.width;t._h=im.height;};
  im.src=src; return t;
}
const tex={}; for(const [k,v] of Object.entries(PAYLOAD.textures)) tex[k]=loadTex(v);
const simTex=gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D,simTex);
gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);

const M=PAYLOAD.mesh, W=M.width_mm, H=M.height_mm, T=M.thickness_mm;
function buildFace(side, zPos){
  const pos=[],norm=[],uv=[]; const nz=side==='B'?1:-1;
  for(const [i0,i1,i2] of M.tris){
    const tri=side==='B'?[i0,i2,i1]:[i0,i1,i2];
    for(const idx of tri){
      const [gx,gy]=M.pts[idx], wx=-gx, wy=gy;
      const u=side==='B'?(wx+W/2)/W:(gx+W/2)/W, v=(H/2-wy)/H;
      pos.push(wx,wy,zPos); norm.push(0,0,nz); uv.push(u,v);
    }
  }
  return {pos:mkBuf(pos),norm:mkBuf(norm),uv:mkBuf(uv),count:pos.length/3};
}
const bFace=buildFace('B',T/2), fFace=buildFace('F',-T/2), bSheet=buildFace('B',0), fSheet=buildFace('F',0);
const wallMesh=(()=>{
  const pos=[],norm=[],n=M.pts.length;
  for(let i=0;i<n;i++){
    const p0=M.pts[i],p1=M.pts[(i+1)%n],x0=-p0[0],y0=p0[1],x1=-p1[0],y1=p1[1];
    const dx=x1-x0,dy=y1-y0,ln=Math.hypot(dx,dy)||1,nx=-dy/ln,ny=dx/ln;
    for(const v of [[x0,y0,-T/2],[x1,y1,-T/2],[x1,y1,T/2],[x0,y0,-T/2],[x1,y1,T/2],[x0,y0,T/2]]){pos.push(...v);norm.push(nx,ny,0);}
  }
  return {pos:mkBuf(pos),norm:mkBuf(norm),count:pos.length/3};
})();
const unitCube=(()=>{
  const fs=[[[0,0,1],[[-.5,-.5,.5],[.5,-.5,.5],[.5,.5,.5],[-.5,.5,.5]]],[[0,0,-1],[[.5,-.5,-.5],[-.5,-.5,-.5],[-.5,.5,-.5],[.5,.5,-.5]]],[[0,1,0],[[-.5,.5,.5],[.5,.5,.5],[.5,.5,-.5],[-.5,.5,-.5]]],[[0,-1,0],[[-.5,-.5,-.5],[.5,-.5,-.5],[.5,-.5,.5],[-.5,-.5,.5]]],[[1,0,0],[[.5,-.5,.5],[.5,-.5,-.5],[.5,.5,-.5],[.5,.5,.5]]],[[-1,0,0],[[-.5,-.5,-.5],[-.5,-.5,.5],[-.5,.5,.5],[-.5,.5,-.5]]]];
  const pos=[],norm=[]; for(const [n,v] of fs) for(const i of [0,1,2,0,2,3]){pos.push(...v[i]);norm.push(...n);}
  return {pos:mkBuf(pos),norm:mkBuf(norm),count:36};
})();
const quadMesh={pos:mkBuf([-.5,-.5,0,.5,-.5,0,.5,.5,0,-.5,-.5,0,.5,.5,0,-.5,.5,0]),uv:mkBuf([0,1,1,1,1,0,0,1,1,0,0,0]),count:6};
function hexRgb(h){const v=parseInt(h.slice(1),16);return[(v>>16&255)/255,(v>>8&255)/255,(v&255)/255];}
function b64ToBytes(s){const b=atob(s),u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return u;}
const glModels={};
for(const [mid,md] of Object.entries(PAYLOAD.models||{})){
  const sc=md.pos_scale||100;
  glModels[mid]=(md.submeshes||[]).map(sm=>{
    const pb=b64ToBytes(sm.pos_b64), nb=b64ToBytes(sm.nrm_b64), ib=b64ToBytes(sm.idx_b64);
    const pi=new Int16Array(pb.buffer,pb.byteOffset,pb.byteLength/2);
    const ni=new Int8Array(nb.buffer,nb.byteOffset,nb.byteLength);
    const pf=new Float32Array(pi.length); for(let i=0;i<pi.length;i++) pf[i]=pi[i]/sc;
    const nf=new Float32Array(ni.length); for(let i=0;i<ni.length;i++) nf[i]=ni[i]/127;
    const idx=new Uint16Array(ib.buffer,ib.byteOffset,ib.byteLength/2);
    const ebo=gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ebo); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,idx,gl.STATIC_DRAW);
    return {pos:mkBuf(pf),norm:mkBuf(nf),ebo,count:sm.idx_count,rgba:sm.rgba,metal:sm.metal};
  });
}

const state={view:'dual',rx:0.14,ry:-0.10,trx:0.14,try_:-0.10,zoom:1.0,tzoom:1.0,panX:0,panY:0,tpanX:0,tpanY:0,explodeOpen:false,explodeMode:'process',explode:0,texplode:0,powerOn:true,sweepOn:false,whiteMode:0,hoverLayer:null,soloLayer:null,layerVis:{}};
PAYLOAD.layers.forEach(l=>state.layerVis[l.id]=true);
function isVis(id){return state.soloLayer?state.soloLayer===id:!!state.layerVis[id];}
function renderLayers(){
  const list=document.getElementById('layerList'); list.innerHTML='';
  for(const l of PAYLOAD.layers){
    const row=document.createElement('div'); row.className='layer-row'+(isVis(l.id)?'':' muted');
    row.innerHTML=`<span class="layer-dot" style="background:${l.color}"></span><span class="layer-name">${l.label}</span><button class="mini-btn ${state.soloLayer===l.id?'on':''}" data-s="${l.id}">独显</button><button class="mini-btn ${state.layerVis[l.id]?'on':''}" data-e="${l.id}">${state.layerVis[l.id]?'显':'隐'}</button>`;
    row.onmouseenter=()=>state.hoverLayer=l.id; row.onmouseleave=()=>state.hoverLayer=null;
    row.querySelector('[data-e]').onclick=e=>{e.stopPropagation();state.soloLayer=null;state.layerVis[l.id]=!state.layerVis[l.id];renderLayers();};
    row.querySelector('[data-s]').onclick=e=>{e.stopPropagation();state.soloLayer=(state.soloLayer===l.id?null:l.id);renderLayers();};
    list.appendChild(row);
  }
}
renderLayers();

function drawPBR(mesh,alb,mrha,mvp,mod,cam,sw){
  gl.useProgram(pbrProg);
  const p=gl.getAttribLocation(pbrProg,'aPos'),n=gl.getAttribLocation(pbrProg,'aNorm'),u=gl.getAttribLocation(pbrProg,'aUV');
  gl.bindBuffer(gl.ARRAY_BUFFER,mesh.pos);gl.enableVertexAttribArray(p);gl.vertexAttribPointer(p,3,gl.FLOAT,false,0,0);
  gl.bindBuffer(gl.ARRAY_BUFFER,mesh.norm);gl.enableVertexAttribArray(n);gl.vertexAttribPointer(n,3,gl.FLOAT,false,0,0);
  gl.bindBuffer(gl.ARRAY_BUFFER,mesh.uv);gl.enableVertexAttribArray(u);gl.vertexAttribPointer(u,2,gl.FLOAT,false,0,0);
  gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,alb);gl.uniform1i(gl.getUniformLocation(pbrProg,'uAlbedo'),0);
  gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,mrha);gl.uniform1i(gl.getUniformLocation(pbrProg,'uMRHA'),1);
  gl.uniform2f(gl.getUniformLocation(pbrProg,'uTexel'),1/(mrha._w||1280),1/(mrha._h||916));
  gl.uniform3fv(gl.getUniformLocation(pbrProg,'uCamPos'),cam);
  gl.uniform1f(gl.getUniformLocation(pbrProg,'uSweep'),sw);
  gl.uniform1f(gl.getUniformLocation(pbrProg,'uWhiteMode'),state.whiteMode);
  gl.uniform1f(gl.getUniformLocation(pbrProg,'uBumpScale'),PAYLOAD.process_mode==='uv_color_relief'?3.4:2.4);
  gl.uniformMatrix4fv(gl.getUniformLocation(pbrProg,'uMVP'),false,mvp);
  gl.uniformMatrix4fv(gl.getUniformLocation(pbrProg,'uModel'),false,mod);
  gl.drawArrays(gl.TRIANGLES,0,mesh.count);
}
function drawSol(mesh,mvp,mod,cam,rgba,met=0.1,em=0){
  gl.useProgram(solidProg);
  const p=gl.getAttribLocation(solidProg,'aPos'),n=gl.getAttribLocation(solidProg,'aNorm');
  gl.bindBuffer(gl.ARRAY_BUFFER,mesh.pos);gl.enableVertexAttribArray(p);gl.vertexAttribPointer(p,3,gl.FLOAT,false,0,0);
  gl.bindBuffer(gl.ARRAY_BUFFER,mesh.norm);gl.enableVertexAttribArray(n);gl.vertexAttribPointer(n,3,gl.FLOAT,false,0,0);
  gl.uniformMatrix4fv(gl.getUniformLocation(solidProg,'uMVP'),false,mvp);gl.uniformMatrix4fv(gl.getUniformLocation(solidProg,'uModel'),false,mod);
  gl.uniform3fv(gl.getUniformLocation(solidProg,'uCamPos'),cam);gl.uniform4fv(gl.getUniformLocation(solidProg,'uColor'),rgba);
  gl.uniform1f(gl.getUniformLocation(solidProg,'uMetal'),met);gl.uniform1f(gl.getUniformLocation(solidProg,'uEmissive'),em);
  gl.drawArrays(gl.TRIANGLES,0,mesh.count);
}
function drawIndexedSol(sub,mvp,mod,cam,rgba,met=0.1,em=0){
  gl.useProgram(solidProg);
  const p=gl.getAttribLocation(solidProg,'aPos'),n=gl.getAttribLocation(solidProg,'aNorm');
  gl.bindBuffer(gl.ARRAY_BUFFER,sub.pos);gl.enableVertexAttribArray(p);gl.vertexAttribPointer(p,3,gl.FLOAT,false,0,0);
  gl.bindBuffer(gl.ARRAY_BUFFER,sub.norm);gl.enableVertexAttribArray(n);gl.vertexAttribPointer(n,3,gl.FLOAT,false,0,0);
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,sub.ebo);
  gl.uniformMatrix4fv(gl.getUniformLocation(solidProg,'uMVP'),false,mvp);gl.uniformMatrix4fv(gl.getUniformLocation(solidProg,'uModel'),false,mod);
  gl.uniform3fv(gl.getUniformLocation(solidProg,'uCamPos'),cam);gl.uniform4fv(gl.getUniformLocation(solidProg,'uColor'),rgba);
  gl.uniform1f(gl.getUniformLocation(solidProg,'uMetal'),met);gl.uniform1f(gl.getUniformLocation(solidProg,'uEmissive'),em);
  gl.drawElements(gl.TRIANGLES,sub.count,gl.UNSIGNED_SHORT,0);
}
function drawSht(mesh,tx,mvp,al=1,tn=0){
  gl.useProgram(sheetProg);
  const p=gl.getAttribLocation(sheetProg,'aPos'),u=gl.getAttribLocation(sheetProg,'aUV');
  gl.bindBuffer(gl.ARRAY_BUFFER,mesh.pos);gl.enableVertexAttribArray(p);gl.vertexAttribPointer(p,3,gl.FLOAT,false,0,0);
  gl.bindBuffer(gl.ARRAY_BUFFER,mesh.uv);gl.enableVertexAttribArray(u);gl.vertexAttribPointer(u,2,gl.FLOAT,false,0,0);
  gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,tx);gl.uniform1i(gl.getUniformLocation(sheetProg,'uTex'),0);
  gl.uniform1f(gl.getUniformLocation(sheetProg,'uAlpha'),al);gl.uniform1f(gl.getUniformLocation(sheetProg,'uTint'),tn);
  gl.uniformMatrix4fv(gl.getUniformLocation(sheetProg,'uMVP'),false,mvp);
  gl.drawArrays(gl.TRIANGLES,0,mesh.count);
}

function drawComps(pv,base,cam,sideFilter,zExtra){
  for(const c of PAYLOAD.components){
    if(c.side!==sideFilter) continue;
    const isB=c.side==='B', zSign=isB?1:-1, wx=-c.x, wy=c.y;
    const lift=(state.explodeMode==='assembly'&&state.explode>0.01)?((c.step===1?0:(c.step===2?12:22))*state.explode):0;
    const zSurf=zSign*(T/2+zExtra+lift);
    const zb=zSurf+zSign*(c.h/2);
    const subs=c.model_id?glModels[c.model_id]:null;
    if(subs && subs.length){
      const flip=isB?mIdent():mRotX(Math.PI);
      const deg=(c.model_rot!=null)?c.model_rot:(isB?(c.rot||0):-(c.rot||0));
      const rot=mRotZ(deg*Math.PI/180);
      const sc=c.model_scale?mScale(c.model_scale[0],c.model_scale[1],c.model_scale[2]):mIdent();
      const mod=mMul(base,mMul(mTrans(wx,wy,zSurf),mMul(rot,mMul(flip,sc))));
      const mvp=mMul(pv,mod);
      gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK);
      for(const sub of subs) drawIndexedSol(sub,mvp,mod,cam,sub.rgba,sub.metal,0);
      gl.disable(gl.CULL_FACE);
    } else {
      const rr=(c.rot||0)*Math.PI/180;
      const mod=mMul(base,mMul(mMul(mTrans(wx,wy,zb),mRotZ(isB?rr:-rr)),mScale(c.w,c.d,c.h)));
      const lit=c.kind==='led'&&state.powerOn&&simState.ledOn;
      drawSol(unitCube,mMul(pv,mod),mod,cam,[...hexRgb(c.color),1],c.kind==='xiao'?0.55:0.15,lit?0.85:0);
      if(c.kind==='xiao'){
        const usb=mMul(base,mMul(mTrans(wx,wy-c.d*0.36,zb+zSign*0.6),mScale(9.0,7.2,3.2)));
        drawSol(unitCube,mMul(pv,usb),usb,cam,[0.78,0.82,0.86,1],0.92,0);
      }
    }
    if(c.kind==='screen'&&state.powerOn){
      const sc=mMul(base,mMul(mTrans(wx,wy,zb+c.h/2+0.08),mScale(22.2,11.1,1)));
      drawSht(quadMesh,simTex,mMul(pv,sc),1,0);
    }
  }
}

function drawBoard(pv,base,cam,sw){
  const isExp=state.explodeMode==='process'&&state.explode>0.02;
  if(!isExp){
    const mvp=mMul(pv,base);
    drawPBR(bFace,tex.B_albedo,tex.B_mrha,mvp,base,cam,sw);
    drawPBR(fFace,tex.F_albedo,tex.F_mrha,mvp,base,cam,sw);
    drawSol(wallMesh,mvp,base,cam,[0.68,0.62,0.48,1],0.05,0);
    drawComps(pv,base,cam,'B',0); drawComps(pv,base,cam,'F',0);
    return;
  }
  const gap=6.8*state.explode;
  if(isVis('core_fr4')){
    const mvp=mMul(pv,base), hl=state.hoverLayer==='core_fr4'?0.25:0;
    drawSol(bFace,mvp,base,cam,[0.64,0.54,0.36,0.96],0.05,hl);
    drawSol(fFace,mvp,base,cam,[0.64,0.54,0.36,0.96],0.05,hl);
    drawSol(wallMesh,mvp,base,cam,[0.72,0.64,0.46,1],0.08,hl);
  }
  gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
  for(const s of [
    {id:'F_top',m:fSheet,t:tex.F_top,z:-3*gap},{id:'F_mask',m:fSheet,t:tex.F_mask,z:-2*gap},{id:'F_cu',m:fSheet,t:tex.F_cu,z:-1*gap},
    {id:'B_cu',m:bSheet,t:tex.B_cu,z:1*gap},{id:'B_mask',m:bSheet,t:tex.B_mask,z:2*gap},{id:'B_top',m:bSheet,t:tex.B_top,z:3*gap},
  ]){
    if(!isVis(s.id)) continue;
    drawSht(s.m,s.t,mMul(pv,mMul(base,mTrans(0,0,s.z))),0.96,state.hoverLayer===s.id?0.35:0);
  }
  gl.disable(gl.BLEND);
  if(isVis('B_components')) drawComps(pv,base,cam,'B',3.8*gap);
  if(isVis('F_components')) drawComps(pv,base,cam,'F',3.8*gap);
}

let last=performance.now(), sentReady=false;
function emitHost(type, payload){
  if(window.parent && window.parent !== window){
    window.parent.postMessage({ type, payload }, '*');
  }
}
function emitState(){
  emitHost('fusion:cockpit:state', {
    id: PAYLOAD.id, view: state.view, explode: Math.round(state.texplode*100),
    explodeMode: state.explodeMode, powerOn: state.powerOn, sweepOn: state.sweepOn,
    theme: document.body.classList.contains('dark') ? 'dark' : 'light'
  });
}
function loop(now){
  const dt=Math.min(0.05,(now-last)/1000); last=now;
  drawSimFrame(dt);
  gl.bindTexture(gl.TEXTURE_2D,simTex); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,0);
  gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,simCanvas);
  const k=1-Math.exp(-dt*11);
  state.rx+=(state.trx-state.rx)*k; state.ry+=(state.try_-state.ry)*k;
  state.zoom+=(state.tzoom-state.zoom)*k; state.panX+=(state.tpanX-state.panX)*k; state.panY+=(state.tpanY-state.panY)*k;
  state.explode+=(state.texplode-state.explode)*k;
  const dpr=Math.min(window.devicePixelRatio||1,2), cw=canvas.clientWidth||800, ch=canvas.clientHeight||600;
  if(canvas.width!==Math.round(cw*dpr)||canvas.height!==Math.round(ch*dpr)){canvas.width=Math.round(cw*dpr);canvas.height=Math.round(ch*dpr);}
  gl.viewport(0,0,canvas.width,canvas.height); gl.clearColor(0,0,0,0); gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST);
  const span=Math.max(W,H), dist=(state.view==='dual'?span*2.35:span*1.58)/state.zoom;
  const pv=mMul(mPersp(36*Math.PI/180,canvas.width/canvas.height,Math.max(2,dist*0.12),dist+span*4.5),mTrans(state.panX,state.panY,-dist));
  const cam=new Float32Array([-state.panX,-state.panY,dist]);
  const sw=state.sweepOn?now*0.0014:0;
  if(state.view==='dual'){
    const off=W*0.56, rot=mMul(mRotX(state.rx),mRotY(state.ry));
    drawBoard(pv,mMul(mTrans(-off,0,0),rot),cam,sw);
    drawBoard(pv,mMul(mTrans(off,0,0),mMul(rot,mRotY(Math.PI))),cam,sw);
  } else {
    drawBoard(pv,mMul(mRotX(state.rx),mRotY(state.ry)),cam,sw);
  }
  if(!sentReady){ sentReady=true; emitHost('fusion:cockpit:ready', { id: PAYLOAD.id, process: PAYLOAD.process_mode, version: PAYLOAD.version }); }
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);

if(PAYLOAD.embed_mode){
  const openBtn=document.getElementById('btnOpenFull');
  openBtn.style.display='inline-block';
  openBtn.onclick=()=>{
    emitHost('fusion:cockpit:openFull', { id: PAYLOAD.id, url: PAYLOAD.full_url || window.location.href });
    if(PAYLOAD.full_url && window.parent === window) window.open(PAYLOAD.full_url, '_blank');
  };
}

function setView(v){
  state.view=v; state.whiteMode=0; state.tpanX=0; state.tpanY=0;
  document.querySelectorAll('.dock button[data-view]').forEach(b=>b.classList.toggle('active',b.dataset.view===v));
  if(v==='dual'){state.trx=0.14;state.try_=-0.10;state.tzoom=1.0;}
  else if(v==='front'){state.trx=0.06;state.try_=0;state.tzoom=1.08;}
  else if(v==='back'){state.trx=0.06;state.try_=Math.PI;state.tzoom=1.08;}
  else if(v==='nfc'){state.trx=0.08;state.try_=Math.PI;state.tzoom=2.0;state.tpanY=16;}
  else if(v==='white30'){state.trx=0;state.try_=0;state.tzoom=1.12;state.whiteMode=1;state.sweepOn=false;}
  emitState();
}
document.querySelectorAll('.dock button[data-view]').forEach(b=>b.onclick=()=>setView(b.dataset.view));
const expBar=document.getElementById('explodeBar'),expSlider=document.getElementById('explodeSlider'),expPct=document.getElementById('explodePct'),drawer=document.getElementById('layerDrawer');
function updateExp(val){
  const v=Math.max(0,Math.min(100,val)); expSlider.value=v; expPct.textContent=Math.round(v)+'%';
  state.texplode=v<4?0:v/100;
  drawer.classList.toggle('show',state.explodeOpen&&state.explodeMode==='process'&&v>=4);
  emitState();
}
document.getElementById('btnExplode').onclick=()=>{
  state.explodeOpen=!state.explodeOpen; document.getElementById('btnExplode').classList.toggle('active',state.explodeOpen);
  expBar.classList.toggle('show',state.explodeOpen);
  if(state.explodeOpen){if(state.view==='dual')setView('front');state.trx=0.56;state.try_=-0.52;state.tzoom=0.92;updateExp(75);}
  else{updateExp(0);state.soloLayer=null;}
};
expSlider.oninput=e=>updateExp(Number(e.target.value));
expSlider.onchange=e=>{if(Number(e.target.value)<4)updateExp(0);};
document.querySelectorAll('.explode-bar .seg button').forEach(b=>b.onclick=()=>{state.explodeMode=b.dataset.emode;document.querySelectorAll('.explode-bar .seg button').forEach(x=>x.classList.toggle('active',x===b));updateExp(Number(expSlider.value));});
document.getElementById('btnAllLayers').onclick=()=>{state.soloLayer=null;PAYLOAD.layers.forEach(l=>state.layerVis[l.id]=true);renderLayers();};
document.getElementById('btnPower').onclick=e=>{state.powerOn=!state.powerOn;e.target.classList.toggle('active',state.powerOn);emitState();};
document.getElementById('btnTheme').onclick=e=>{document.body.classList.toggle('dark');e.target.textContent=document.body.classList.contains('dark')?'浅色文创视图':'深色工程视图';emitState();};
document.getElementById('btnSweep').onclick=e=>{state.sweepOn=!state.sweepOn;e.target.style.background=state.sweepOn?'var(--ink)':'';e.target.style.color=state.sweepOn?'var(--panel)':'';if(state.sweepOn){state.trx=0.42;state.try_=-0.68;state.whiteMode=0;}emitState();};
document.getElementById('btnZoomIn').onclick=()=>state.tzoom=Math.min(4.2,state.tzoom*1.22);
document.getElementById('btnZoomOut').onclick=()=>state.tzoom=Math.max(0.55,state.tzoom/1.22);
document.querySelectorAll('.tab-btn').forEach(b=>b.onclick=()=>{document.querySelectorAll('.tab-btn').forEach(x=>x.classList.toggle('active',x===b));document.querySelectorAll('.tab-pane').forEach(p=>p.classList.toggle('active',p.id==='tab-'+b.dataset.tab));});
document.querySelectorAll('.step-item').forEach(el=>el.onclick=()=>{
  document.querySelectorAll('.step-item').forEach(x=>x.classList.toggle('active',x===el));
  const st=Number(el.dataset.step);
  if(st===0){state.explodeOpen=false;expBar.classList.remove('show');document.getElementById('btnExplode').classList.remove('active');updateExp(0);setView('dual');}
  else{state.explodeOpen=true;state.explodeMode='assembly';expBar.classList.add('show');document.getElementById('btnExplode').classList.add('active');document.querySelectorAll('.explode-bar .seg button').forEach(x=>x.classList.toggle('active',x.dataset.emode==='assembly'));if(state.view==='dual')setView('back');state.trx=0.52;state.try_=Math.PI-0.48;updateExp(st*33);}
});
document.getElementById('btnA').onclick=()=>simState.scene=(simState.scene+1)%SCENES.length;
document.getElementById('btnB').onclick=()=>simState.ledOn=!simState.ledOn;
document.getElementById('btnAuto').onclick=e=>{simState.auto=!simState.auto;e.target.classList.toggle('active',simState.auto);};

// postMessage Embed Protocol (badge.imydeep.com contract v1)
function handleEmbedCommand(action, value, mode){
  if(action==='setView' && value) setView(value);
  else if(action==='setExplode'){
    const num=Number(value)||0;
    state.explodeOpen=num>0;
    expBar.classList.toggle('show',state.explodeOpen);
    document.getElementById('btnExplode').classList.toggle('active',state.explodeOpen);
    if(mode) state.explodeMode=mode;
    if(state.explodeOpen && state.view==='dual'){ setView('front'); state.trx=0.56; state.try_=-0.52; state.tzoom=0.92; }
    updateExp(num);
  } else if(action==='setPower'){
    state.powerOn=Boolean(value);
    document.getElementById('btnPower').classList.toggle('active',state.powerOn);
    emitState();
  } else if(action==='setTheme'){
    const dk=(value==='dark');
    document.body.classList.toggle('dark',dk);
    document.getElementById('btnTheme').textContent=dk?'浅色文创视图':'深色工程视图';
    emitState();
  } else if(action==='setSweep'){
    state.sweepOn=Boolean(value);
    const b=document.getElementById('btnSweep');
    b.style.background=state.sweepOn?'var(--ink)':''; b.style.color=state.sweepOn?'var(--panel)':'';
    if(state.sweepOn){state.trx=0.42;state.try_=-0.68;state.whiteMode=0;}
    emitState();
  }
}
window.addEventListener('message', e => {
  const msg = e.data;
  if (!msg || typeof msg !== 'object') return;
  if (msg.type === 'fusion:cockpit:command' && msg.payload) {
    handleEmbedCommand(msg.payload.action, msg.payload.value, msg.payload.mode);
  } else if (msg.type === 'setView') handleEmbedCommand('setView', msg.view);
  else if (msg.type === 'setExplode') handleEmbedCommand('setExplode', msg.value, msg.mode);
  else if (msg.type === 'setPower') handleEmbedCommand('setPower', msg.on);
  else if (msg.type === 'setTheme') handleEmbedCommand('setTheme', msg.theme);
});

let drag=null;
canvas.addEventListener('pointerdown',e=>{canvas.setPointerCapture(e.pointerId);drag={x:e.clientX,y:e.clientY,btn:e.button};});
canvas.addEventListener('pointermove',e=>{if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag.x=e.clientX;drag.y=e.clientY;if(drag.btn===2||e.shiftKey){state.tpanX+=dx*0.28/state.zoom;state.tpanY-=dy*0.28/state.zoom;}else{state.try_+=dx*0.008;state.trx=Math.max(-1.45,Math.min(1.45,state.trx+dy*0.008));}});
canvas.addEventListener('pointerup',()=>drag=null);
canvas.addEventListener('contextmenu',e=>e.preventDefault());
canvas.addEventListener('dblclick',()=>setView(state.view));
canvas.addEventListener('wheel',e=>{e.preventDefault();state.tzoom=Math.max(0.55,Math.min(4.2,state.tzoom*(e.deltaY<0?1.1:0.91)));},{passive:false});
window.addEventListener('keydown',e=>{const k=e.key.toLowerCase();if(k==='a')document.getElementById('btnA').click();else if(k==='b')document.getElementById('btnB').click();else if(k==='e')document.getElementById('btnExplode').click();else if(k==='l')document.getElementById('btnPower').click();else if(k==='r')setView(state.view);});
</script>
</body>
</html>
"""
