#!/usr/bin/env python3
"""Zero-Flake Headless Browser Visual Regression Gate for Offline WebGL Cockpits (RES-0026).

Replaces brittle cross-OS pixel-diff baselines with 6 deterministic invariants
evaluated via Playwright headless Chromium (SwiftShader WebGL) + pure-Python PNG
variance analysis:
  - V1_CONSOLE_CLEAN       : Zero uncaught JS/Three.js errors (filters benign SwiftShader warnings)
  - V2_WEBGL_NONBLANK      : WebGL canvas >= 300x200 & first-frame PNG pixel std_dev > 3.0
  - V3_NO_OVERFLOW_CLIPPING: Zero horizontal page overflow & no clipped visible buttons/pills
  - V4_HUD_NO_COLLISION    : Zero non-nested overlap (> 16 px^2) between floating HUD panels
  - V5_THEME_CONTRAST      : WCAG 2.1 contrast >= 4.5 (normal text) / >= 3.0 (large / UI controls)
  - V6_KINEMATICS_SMOKE    : Moving kinematics range sliders triggers zero runtime errors

When Python `playwright` (or Chromium) is not installed, returns structured
`SKIPPED_NO_PLAYWRIGHT` with install instructions so zero-dependency core checks
never break or emit false PASS.

Usage:
    python3 tools/fab_gates/cockpit_visual_regression.py --html showcase/index.html --json
    python3 tools/fab_gates/cockpit_visual_regression.py --audit-showcases --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from tools.fab_gates.visual_gate import _analyze_png_nonblank

WEBGL_LAUNCH_ARGS = [
    "--headless=new",
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--enable-unsafe-swiftshader",
    "--enable-webgl",
    "--ignore-gpu-blocklist",
]

_BENIGN_WEBGL_ERROR_PATTERNS = (
    re.compile(r"WEBGL_debug_renderer_info", re.IGNORECASE),
    re.compile(r"swiftshader", re.IGNORECASE),
    re.compile(r"GPU stall due to ReadPixels", re.IGNORECASE),
    re.compile(r"favicon\.ico", re.IGNORECASE),
)

_RGB_RE = re.compile(r"rgba?\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)(?:\s*,\s*(\d+(?:\.\d+)?))?\s*\)")


# ---------------------------------------------------------------------------
# Pure-Python Deterministic Visual Invariant Evaluators (Unit-Testable Offline)
# ---------------------------------------------------------------------------


def filter_webgl_console_errors(errors: list[str]) -> list[str]:
    """Filter benign headless SwiftShader/driver messages, keeping real app errors."""
    out: list[str] = []
    for err in errors:
        s = str(err or "").strip()
        if not s:
            continue
        if any(p.search(s) for p in _BENIGN_WEBGL_ERROR_PATTERNS):
            continue
        out.append(s)
    return out


def parse_css_rgb(color_str: str) -> tuple[float, float, float, float] | None:
    m = _RGB_RE.search(str(color_str or ""))
    if not m:
        return None
    r, g, b = float(m.group(1)), float(m.group(2)), float(m.group(3))
    a = float(m.group(4)) if m.group(4) is not None else 1.0
    return r, g, b, a


def _rel_luminance(r: float, g: float, b: float) -> float:
    def _lin(c: float) -> float:
        s = max(0.0, min(1.0, c / 255.0))
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def wcag_contrast_ratio(fg_rgb: tuple[float, float, float], bg_rgb: tuple[float, float, float]) -> float:
    """Compute WCAG 2.1 contrast ratio in [1.0, 21.0]."""
    l1 = _rel_luminance(*fg_rgb)
    l2 = _rel_luminance(*bg_rgb)
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return round((hi + 0.05) / (lo + 0.05), 2)


def evaluate_contrast_samples(samples: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit foreground/background samples against WCAG AA (4.5 normal / 3.0 large or UI)."""
    failures: list[dict[str, Any]] = []
    checked = 0
    for s in samples:
        fg = parse_css_rgb(str(s.get("fg", "")))
        bg = parse_css_rgb(str(s.get("bg", "")))
        if not fg or not bg or fg[3] < 0.1 or bg[3] < 0.1:
            continue
        checked += 1
        ratio = wcag_contrast_ratio((fg[0], fg[1], fg[2]), (bg[0], bg[1], bg[2]))
        is_large = bool(s.get("large_or_ui", False))
        min_req = 3.0 if is_large else 4.5
        if ratio < min_req:
            failures.append({
                "label": str(s.get("label", ""))[:40],
                "ratio": ratio,
                "required": min_req,
                "fg": s.get("fg"),
                "bg": s.get("bg"),
            })
    return {
        "status": "PASS" if not failures else "FAIL",
        "checked": checked,
        "failures": failures[:12],
    }


def detect_rect_overlaps(
    rects: list[dict[str, Any]],
    min_overlap_area_px2: float = 16.0,
) -> list[dict[str, Any]]:
    """Detect non-nested bounding-box collisions among floating HUD panels."""
    collisions: list[dict[str, Any]] = []
    n = len(rects)
    for i in range(n):
        a = rects[i]
        ax1, ay1 = float(a["x"]), float(a["y"])
        ax2, ay2 = ax1 + float(a["w"]), ay1 + float(a["h"])
        for j in range(i + 1, n):
            b = rects[j]
            bx1, by1 = float(b["x"]), float(b["y"])
            bx2, by2 = bx1 + float(b["w"]), by1 + float(b["h"])
            ox = min(ax2, bx2) - max(ax1, bx1)
            oy = min(ay2, by2) - max(ay1, by1)
            if ox > 0 and oy > 0:
                area = ox * oy
                # Ignore containment (one box fully inside another = parent/child container)
                a_area = max(1.0, (ax2 - ax1) * (ay2 - ay1))
                b_area = max(1.0, (bx2 - bx1) * (by2 - by1))
                if area >= 0.92 * min(a_area, b_area):
                    continue
                if area > min_overlap_area_px2:
                    collisions.append({
                        "a": str(a.get("id", f"panel_{i}")),
                        "b": str(b.get("id", f"panel_{j}")),
                        "overlap_px2": round(area, 1),
                    })
    return collisions


def evaluate_dom_snapshot(snapshot: dict[str, Any], png_info: dict[str, Any] | None = None) -> dict[str, Any]:
    """Evaluate V1–V6 deterministic visual invariants from a collected DOM snapshot."""
    app_errors = filter_webgl_console_errors(list(snapshot.get("console_errors") or []))
    v1_pass = len(app_errors) == 0

    canvas = snapshot.get("canvas") or {}
    cw = float(canvas.get("width", 0))
    ch = float(canvas.get("height", 0))
    has_canvas = bool(canvas.get("present")) and cw >= 300 and ch >= 200
    png_ok = True if png_info is None else bool(png_info.get("non_blank"))
    v2_pass = has_canvas and png_ok

    scroll_w = float(snapshot.get("scroll_width", 0))
    inner_w = float(snapshot.get("inner_width", 1440))
    clipped_btns = list(snapshot.get("clipped_buttons") or [])
    v3_pass = (scroll_w <= inner_w + 2.0) and (len(clipped_btns) == 0)

    hud_overlaps = detect_rect_overlaps(list(snapshot.get("hud_rects") or []))
    v4_pass = len(hud_overlaps) == 0

    contrast_res = evaluate_contrast_samples(list(snapshot.get("contrast_samples") or []))
    v5_pass = contrast_res["status"] == "PASS"

    kin = snapshot.get("kinematics") or {}
    v6_pass = len(filter_webgl_console_errors(list(kin.get("errors_after_drag") or []))) == 0

    all_pass = all((v1_pass, v2_pass, v3_pass, v4_pass, v5_pass, v6_pass))
    return {
        "status": "PASS" if all_pass else "FAIL",
        "invariants": {
            "V1_CONSOLE_CLEAN": {"status": "PASS" if v1_pass else "FAIL", "errors": app_errors[:10]},
            "V2_WEBGL_NONBLANK": {
                "status": "PASS" if v2_pass else "FAIL",
                "canvas_px": [int(cw), int(ch)],
                "png": png_info,
            },
            "V3_NO_OVERFLOW_CLIPPING": {
                "status": "PASS" if v3_pass else "FAIL",
                "scroll_width": int(scroll_w),
                "inner_width": int(inner_w),
                "clipped_buttons": clipped_btns[:10],
            },
            "V4_HUD_NO_COLLISION": {"status": "PASS" if v4_pass else "FAIL", "overlaps": hud_overlaps[:10]},
            "V5_THEME_CONTRAST": contrast_res,
            "V6_KINEMATICS_SMOKE": {
                "status": "PASS" if v6_pass else "FAIL",
                "sliders_tested": int(kin.get("sliders_tested", 0)),
            },
        },
    }


_DOM_AUDIT_JS = r"""
() => {
  const cvs = document.querySelector('canvas');
  const cr = cvs ? cvs.getBoundingClientRect() : null;
  const clipped = [];
  for (const btn of document.querySelectorAll('button, .tab-btn, .pill')) {
    const st = getComputedStyle(btn);
    if (st.display === 'none' || st.visibility === 'hidden') continue;
    const r = btn.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    if (btn.scrollWidth > btn.clientWidth + 4) {
      clipped.push((btn.innerText || btn.id || 'button').trim().slice(0, 32));
    }
  }
  const hudRects = [];
  for (const el of document.querySelectorAll('.hud-stack > *, .kinematics-panel, .hud-card')) {
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width >= 20 && r.height >= 20) {
      hudRects.push({
        id: el.id || el.className || el.tagName,
        x: r.left, y: r.top, w: r.width, h: r.height,
      });
    }
  }
  const effectiveBg = (node) => {
    let cur = node;
    while (cur && cur.nodeType === 1) {
      const bg = getComputedStyle(cur).backgroundColor;
      if (bg && bg !== 'transparent' && !/rgba\([^)]*,\s*0(?:\.0+)?\s*\)/.test(bg)) return bg;
      cur = cur.parentElement;
    }
    return 'rgb(255, 255, 255)';
  };
  const samples = [];
  for (const el of document.querySelectorAll('h1, h2, h3, button, .badge, .pill')) {
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden') continue;
    const r = el.getBoundingClientRect();
    if (r.width < 10 || r.height < 10) continue;
    const fs = parseFloat(st.fontSize) || 14;
    const fw = parseInt(st.fontWeight, 10) || 400;
    samples.push({
      label: (el.innerText || el.tagName).trim().slice(0, 32),
      fg: st.color,
      bg: effectiveBg(el),
      large_or_ui: (fs >= 18 || (fs >= 14 && fw >= 700) || el.tagName === 'BUTTON'),
    });
    if (samples.length >= 24) break;
  }
  return {
    scroll_width: document.documentElement.scrollWidth,
    inner_width: window.innerWidth,
    canvas: { present: !!cvs, width: cr ? cr.width : 0, height: cr ? cr.height : 0 },
    clipped_buttons: clipped,
    hud_rects: hudRects,
    contrast_samples: samples,
  };
}
"""


def run_cockpit_visual_regression(html_path: Path, viewport: tuple[int, int] = (1440, 1080)) -> dict[str, Any]:
    """Run Playwright headless V1–V6 visual regression on an offline cockpit HTML file."""
    target = html_path.resolve()
    if not target.is_file():
        return {"status": "FAIL", "file": str(target), "error": f"HTML file not found: {target}"}

    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except Exception:
        return {
            "status": "SKIPPED_NO_PLAYWRIGHT",
            "file": str(target),
            "install_hint": "Install optional Playwright (`pip install playwright && playwright install chromium`) to enable V1–V6 headless WebGL visual regression.",
        }

    console_errors: list[str] = []
    kin_errors: list[str] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=WEBGL_LAUNCH_ARGS)
            page = browser.new_page(viewport={"width": viewport[0], "height": viewport[1]})
            page.on("pageerror", lambda exc: console_errors.append(str(exc)))
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

            page.goto(target.as_uri(), wait_until="domcontentloaded", timeout=15000)
            page.wait_for_timeout(1500)

            dom_snap = page.evaluate(_DOM_AUDIT_JS)
            dom_snap["console_errors"] = list(console_errors)

            with tempfile.TemporaryDirectory(prefix="fab_pw_vis_") as td:
                shot = Path(td) / "cockpit.png"
                page.screenshot(path=str(shot), full_page=False)
                png_info = _analyze_png_nonblank(shot)

            # V6: Kinematics range slider smoke test
            sliders = page.locator('input[type="range"]')
            n_sliders = sliders.count()
            err_before = len(console_errors)
            for idx in range(min(n_sliders, 4)):
                s_loc = sliders.nth(idx)
                if s_loc.is_visible():
                    s_loc.evaluate("el => { el.value = (Number(el.min||0)+Number(el.max||100))/2; el.dispatchEvent(new Event('input', {bubbles:true})); }")
                    page.wait_for_timeout(120)
            kin_errors = console_errors[err_before:]
            dom_snap["kinematics"] = {"sliders_tested": min(n_sliders, 4), "errors_after_drag": kin_errors}
            browser.close()
    except Exception as exc:
        return {
            "status": "SKIPPED_NO_PLAYWRIGHT" if "Executable doesn't exist" in str(exc) else "FAIL",
            "file": str(target),
            "error": str(exc)[:300],
        }

    evaluated = evaluate_dom_snapshot(dom_snap, png_info=png_info)
    evaluated["file"] = str(target)
    return evaluated


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Offline WebGL Cockpit Headless Visual Regression Gate (V1–V6)")
    parser.add_argument("--html", default=None, help="Path to a single cockpit HTML file")
    parser.add_argument("--audit-showcases", action="store_true", help="Audit all showcase/*/index.html and showcase/index.html")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    targets: list[Path] = []
    if args.html:
        targets.append(Path(args.html).resolve())
    elif args.audit_showcases:
        showcase_dir = _REPO_ROOT / "showcase"
        if showcase_dir.is_dir():
            targets.extend(sorted(showcase_dir.glob("*/index.html")))
    else:
        parser.error("Provide --html <file> or --audit-showcases.")

    results = [run_cockpit_visual_regression(t) for t in targets]
    statuses = [r["status"] for r in results]
    if any(s == "FAIL" for s in statuses):
        overall = "FAIL"
    elif statuses and all(s == "SKIPPED_NO_PLAYWRIGHT" for s in statuses):
        overall = "SKIPPED_NO_PLAYWRIGHT"
    else:
        overall = "PASS"

    payload = {"status": overall, "checked": len(results), "results": results}
    if args.json or True:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0 if overall in ("PASS", "SKIPPED_NO_PLAYWRIGHT") else 1


if __name__ == "__main__":
    raise SystemExit(main())
