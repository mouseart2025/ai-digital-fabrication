#!/usr/bin/env python3
"""Multi-page offline cockpit helpers (v1.5): Markdown-to-HTML compiler,
structured delivery file matrix, manufacturing readiness verdict, and
standalone Manufacturing Plan (`guide/manufacturing.html`) generator.

Zero external dependencies; shares exact CSS variables & dark-theme/i18n sync
with `build_cockpit.py`.
"""

from __future__ import annotations

import html
import json
import os
import re
from pathlib import Path
from typing import Any


def format_file_size(path: Path) -> str:
    """Return human-readable file size string."""
    if not path.exists():
        return "—"
    sz = path.stat().st_size
    if sz < 1024:
        return f"{sz} B"
    if sz < 1024 * 1024:
        return f"{sz / 1024:.1f} KB"
    return f"{sz / (1024 * 1024):.2f} MB"


def slugify_doc_filename(label: str, src_path: Path, used: set[str]) -> str:
    """Derive a clean, deterministic sibling HTML filename like `doc-prd.html`."""
    low_name = src_path.name.lower()
    low_path = src_path.as_posix().lower()
    low_lbl = label.lower()
    if low_name == "prd.md" or "prd" in low_lbl:
        base = "doc-prd"
    elif "firmware" in low_path or "固件" in label or "烧录" in label:
        base = "doc-firmware"
    else:
        stem = re.sub(r"[^a-z0-9]+", "-", src_path.stem.lower()).strip("-")
        if not stem or stem == "readme":
            parent = re.sub(r"[^a-z0-9]+", "-", src_path.parent.name.lower()).strip("-")
            stem = f"{parent}-{stem}" if parent else (stem or "doc")
        base = f"doc-{stem}"
    cand = f"{base}.html"
    idx = 2
    while cand in used:
        cand = f"{base}-{idx}.html"
        idx += 1
    used.add(cand)
    return cand


def _render_inline_md(
    text: str,
    doc_href_map: dict[str, str] | None = None,
) -> str:
    """Render inline Markdown (code, bold, italic, strike, links) safely."""
    doc_href_map = doc_href_map or {}
    code_slots: list[str] = []

    def _stash_code(m: re.Match[str]) -> str:
        code_slots.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00CODE{len(code_slots) - 1}\x00"

    s = re.sub(r"`([^`\n]+)`", _stash_code, text)
    s = html.escape(s)

    # Links [text](url) — keep http(s)/# links clickable; map compiled .md docs;
    # turn other relative links into inline code to guarantee 0 broken/raw-.md links.
    def _rep_link(m: re.Match[str]) -> str:
        lbl = m.group(1)
        url = html.unescape(m.group(2)).strip()
        if url.startswith(("http://", "https://")):
            return f'<a href="{html.escape(url)}" target="_blank" rel="noopener">{lbl}</a>'
        if url.startswith("#"):
            return f'<a href="{html.escape(url)}">{lbl}</a>'
        base_name = Path(url.split("#", 1)[0]).name.lower()
        if base_name in doc_href_map:
            return f'<a href="{html.escape(doc_href_map[base_name])}">{lbl}</a>'
        return f"{lbl} (<code>{html.escape(url)}</code>)"

    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _rep_link, s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"__([^_]+)__", r"<strong>\1</strong>", s)
    s = re.sub(r"~~([^~]+)~~", r"<del>\1</del>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)

    for i, slot in enumerate(code_slots):
        s = s.replace(f"\x00CODE{i}\x00", slot)
    return s


def render_markdown(
    md_text: str,
    doc_href_map: dict[str, str] | None = None,
) -> tuple[str, list[tuple[int, str, str]]]:
    """Convert Markdown text into clean, styled HTML + TOC entries [(level, id, title)]."""
    lines = md_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out: list[str] = []
    toc: list[tuple[int, str, str]] = []
    i = 0
    n = len(lines)
    sec_counter = 0

    def _is_table_sep(line: str) -> bool:
        s = line.strip()
        if "|" not in s:
            return False
        parts = [p.strip() for p in s.strip("|").split("|")]
        return bool(parts) and all(re.match(r"^:?-{2,}:?$", p) for p in parts)

    def _split_table_row(line: str) -> list[str]:
        return [c.strip() for c in line.strip().strip("|").split("|")]

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Fenced code block
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < n:
                i += 1
            lang_badge = f'<div class="code-lang">{html.escape(lang)}</div>' if lang else ""
            out.append(
                f'<div class="code-block">{lang_badge}'
                f'<pre><code>{html.escape(chr(10).join(code_lines))}</code></pre></div>'
            )
            continue

        # Horizontal rule
        if re.match(r"^(?:-{3,}|\*{3,}|_{3,})$", stripped):
            out.append("<hr>")
            i += 1
            continue

        # Heading
        hm = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if hm:
            lvl = len(hm.group(1))
            raw_title = hm.group(2).strip().rstrip("#").strip()
            sec_counter += 1
            hid = f"sec-{sec_counter}"
            if lvl in (2, 3):
                toc.append((lvl, hid, raw_title))
            out.append(f'<h{lvl} id="{hid}">{_render_inline_md(raw_title, doc_href_map)}</h{lvl}>')
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            q_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            q_html = "<br>".join(_render_inline_md(ql, doc_href_map) for ql in q_lines if ql)
            out.append(f"<blockquote>{q_html}</blockquote>")
            continue

        # Table
        if "|" in stripped and i + 1 < n and _is_table_sep(lines[i + 1]):
            hdr_cells = _split_table_row(lines[i])
            i += 2
            body_rows: list[list[str]] = []
            while i < n and lines[i].strip() and "|" in lines[i]:
                body_rows.append(_split_table_row(lines[i]))
                i += 1
            th_html = "".join(f"<th>{_render_inline_md(c, doc_href_map)}</th>" for c in hdr_cells)
            tb_html = "".join(
                "<tr>" + "".join(f"<td>{_render_inline_md(c, doc_href_map)}</td>" for c in r) + "</tr>"
                for r in body_rows
            )
            out.append(
                f'<div class="table-wrap"><table><thead><tr>{th_html}</tr></thead>'
                f"<tbody>{tb_html}</tbody></table></div>"
            )
            continue

        # Unordered / Task list
        if re.match(r"^[-*+]\s+", stripped):
            items: list[str] = []
            while i < n and re.match(r"^\s*[-*+]\s+", lines[i]):
                item_txt = re.sub(r"^\s*[-*+]\s+", "", lines[i]).strip()
                chk_m = re.match(r"^\[(x|X| )\]\s+(.+)$", item_txt)
                if chk_m:
                    checked = chk_m.group(1).lower() == "x"
                    mark = "☑" if checked else "☐"
                    cls = "task-done" if checked else "task-open"
                    items.append(
                        f'<li class="task-li {cls}"><span class="task-box">{mark}</span>'
                        f'{_render_inline_md(chk_m.group(2), doc_href_map)}</li>'
                    )
                else:
                    items.append(f"<li>{_render_inline_md(item_txt, doc_href_map)}</li>")
                i += 1
            out.append(f"<ul>{''.join(items)}</ul>")
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                item_txt = re.sub(r"^\s*\d+\.\s+", "", lines[i]).strip()
                items.append(f"<li>{_render_inline_md(item_txt, doc_href_map)}</li>")
                i += 1
            out.append(f"<ol>{''.join(items)}</ol>")
            continue

        # Paragraph
        p_lines: list[str] = []
        while i < n:
            cur = lines[i].strip()
            if (
                not cur
                or cur.startswith(("```", ">", "#"))
                or re.match(r"^(?:-{3,}|\*{3,}|_{3,})$", cur)
                or re.match(r"^[-*+]\s+", cur)
                or re.match(r"^\d+\.\s+", cur)
                or ("|" in cur and i + 1 < n and _is_table_sep(lines[i + 1]))
            ):
                break
            p_lines.append(cur)
            i += 1
        if p_lines:
            out.append(f"<p>{_render_inline_md(' '.join(p_lines), doc_href_map)}</p>")

    return "\n".join(out), toc


def _is_pcb_reference_part(p: dict[str, Any]) -> bool:
    """Detect non-printable PCB/reference STLs so they are separated from FDM print jobs."""
    cat = str(p.get("category", "")).lower()
    href = str(p.get("href", "")).lower()
    fname = str(p.get("file", "")).lower()
    proc = str(p.get("process", "")).lower()
    if cat in ("pcb", "electronics", "fasteners", "reference"):
        return True
    if "/boards/" in href or "reference-models/" in href or fname.startswith("pcb-"):
        return True
    if "参考" in proc or "fr-4" in proc or "fr4" in proc:
        return True
    return False


def compute_manufacturing_readiness(
    cur_stage: int,
    norm_actions: list[dict[str, Any]],
    parts_payload: list[dict[str, Any]],
    pcb_boards: list[dict[str, Any]],
    manifest: dict[str, Any],
) -> dict[str, Any]:
    """Derive authoritative Go / Conditional / No-Go manufacturing readiness state."""
    blockers = [a for a in norm_actions if str(a.get("kind", "")).lower() == "blocker"]
    verifies = [a for a in norm_actions if str(a.get("kind", "")).lower() == "verify"]
    procures = [a for a in norm_actions if str(a.get("kind", "")).lower() == "procurement"]
    decisions = [a for a in norm_actions if str(a.get("kind", "")).lower() == "decision"]
    caveats = verifies + procures + decisions

    if cur_stage < 5 or blockers:
        status = "blocked"
        badge = "🔴 暂不可进入制造 · NOT READY"
        headline = "当前存在未清零阻塞项或未到 Stage 5，请先完成门禁闭环"
        reasons = []
        if cur_stage < 5:
            reasons.append(f"当前处于 Stage {cur_stage}/5，尚未完成全部硬门禁")
        if blockers:
            reasons.append(f"{len(blockers)} 项硬阻塞待修复")
        summary = "；".join(reasons) + "。"
    elif caveats:
        status = "conditional"
        badge = "🟡 可分批启动制造 · CONDITIONAL GO"
        headline = "设计硬门禁已通过，可先打板/打印非阻塞件；部分件需等实物核验后定稿"
        bits = []
        if procures:
            bits.append(f"{len(procures)} 项待采购/试片")
        if verifies:
            bits.append(f"{len(verifies)} 项待实物卡尺复核")
        if decisions:
            bits.append(f"{len(decisions)} 项待人工确认")
        summary = "当前剩余 " + "、".join(bits) + "，建议按《制造计划》分批次启动。"
    else:
        status = "ready"
        badge = "🟢 可全面进入制造 · READY TO MANUFACTURE"
        headline = "Stage 5 全部门禁与前置核验已闭环，可直接下单制板与 3D 打印"
        summary = "0 阻塞、0 待实测、0 未采购项，请直接按《制造计划与工艺卡》执行下单、切片与总装。"

    # Determine Batch A (can start now) vs Batch B (gated)
    mplan = manifest.get("manufacturing_plan") if isinstance(manifest.get("manufacturing_plan"), dict) else {}
    can_start_now: list[str] = list(mplan.get("can_start_now") or [])
    gated_items: list[str] = list(mplan.get("gated_items") or [])

    if not gated_items and caveats:
        for a in caveats:
            ttl = str(a.get("title", "")).strip()
            blk = str(a.get("blocks", "")).strip()
            gated_items.append(f"{ttl}（影响：{blk}）" if blk else ttl)

    if not can_start_now and status in ("ready", "conditional"):
        blocked_text = " ".join(
            f"{a.get('title', '')} {a.get('blocks', '')} {a.get('detail', '')}"
            for a in (blockers + verifies + procures)
        ).lower()
        if pcb_boards:
            b_names = " / ".join(b["name"] for b in pcb_boards if b.get("name")) or f"{len(pcb_boards)} 块 PCB"
            can_start_now.append(f"PCB 制板打样：{b_names}（Gerber 已通过 DRC 0 错误）")
        printable = [p for p in parts_payload if not _is_pcb_reference_part(p)]
        unblocked_parts = []
        for p in printable:
            pname = str(p.get("name", ""))
            pid = str(p.get("id", "")).lower()
            # Simple heuristic: if part name or id is explicitly mentioned as blocked, hold it for Batch B
            is_gated = False
            for token in (pid, pname.split("（")[0].split("(")[0].strip().lower()):
                if token and len(token) >= 2 and token in blocked_text:
                    is_gated = True
                    break
            if not is_gated:
                unblocked_parts.append(pname)
        if unblocked_parts:
            can_start_now.append(f"3D 打印非阻塞结构件：{'、'.join(unblocked_parts)}")
        elif printable and status == "ready":
            can_start_now.append(f"3D 打印全部 {len(printable)} 件结构 STL")
        if manifest.get("bom_csv"):
            can_start_now.append("按 BOM 采购全部标准电子件、五金紧固件与耗材")

    return {
        "status": status,
        "badge": badge,
        "headline": headline,
        "summary": summary,
        "blockers_count": len(blockers),
        "caveats_count": len(caveats),
        "can_start_now": can_start_now,
        "gated_items": gated_items,
    }


DELIVERY_GROUPS: list[tuple[str, str, str]] = [
    ("print_stl", "01 · 3D 打印件 STL", "直接导入 Bambu Studio / 切片软件打印"),
    ("pcb_fab", "02 · PCB 制板包（Gerber）", "直接上传嘉立创 / PCB 板厂下单"),
    ("pcb_src", "03 · 电子工程源文件与蓝图", "KiCad 原理图 / PCB / 规则与矢量蓝图"),
    ("firmware", "04 · 固件源码与烧录指引", "PlatformIO 编译、烧录与串口自检"),
    ("ref_bom", "05 · BOM 与 3D 装配参考模型（⚠️ 勿直接打印）", "采购清单及板卡参考模型，请勿拖入切片打印"),
    ("docs", "06 · 工程文档、制造计划与避坑账本", "独立阅读子页、设计约束、剖面图与复盘账本"),
]


def _classify_download(
    href: str,
    label: str,
    kind: str,
    explicit_group: str = "",
    explicit_role: str = "",
) -> tuple[str, str]:
    """Assign canonical delivery group + clear action/purpose hint."""
    if explicit_group in {g[0] for g in DELIVERY_GROUPS}:
        return explicit_group, explicit_role or "工程交付文件"

    h = href.lower()
    l = label.lower()
    k = kind.lower()

    if h.endswith(".html"):
        if "firmware" in h:
            return "firmware", explicit_role or "在线阅读：固件架构、引脚映射与烧录命令"
        return "docs", explicit_role or "独立格式化页面阅读"

    if k == "gerber" or ("gerber" in h and h.endswith(".zip")) or "gerber" in l:
        return "pcb_fab", explicit_role or "直接上传板厂下单（2 层 FR-4 制板包）"

    if k == "firmware" or "firmware" in h or "固件" in label:
        return "firmware", explicit_role or "解压后用 PlatformIO 编译并烧录至主控"

    if h.endswith(".stl"):
        if "/boards/" in h or "reference-models/" in h or Path(h).name.startswith("pcb-") or "参考" in label or k == "pcb_ref":
            return "ref_bom", explicit_role or "⚠️ 仅 3D 装配参考模型，勿直接 3D 打印"
        return "print_stl", explicit_role or "导入切片软件进行 FDM 3D 打印"

    if h.endswith(".csv") or k == "bom" or "bom" in Path(h).name:
        return "ref_bom", explicit_role or "1:1 物料采购与备料清单（表格可用 Excel/Numbers 打开）"

    if h.endswith((".kicad_sch", ".kicad_pcb", ".kicad_dru")):
        if h.endswith(".kicad_sch"):
            return "pcb_src", explicit_role or "KiCad 9 原理图源文件"
        if h.endswith(".kicad_dru"):
            return "pcb_src", explicit_role or "KiCad 9 板厂工艺 DRC 规则"
        return "pcb_src", explicit_role or "KiCad 9 PCB 布线源文件"

    if h.endswith(".svg"):
        if any(tok in h for tok in ("schematic", "blueprint", "fcu", "bcu", "wiring")) or k == "pcb":
            return "pcb_src", explicit_role or "矢量电路 / PCB 覆铜蓝图（可无损缩放核查）"
        return "docs", explicit_role or "1:1 工程剖面 / 概念矢量图"

    if h.endswith((".yaml", ".yml", ".json")):
        if "pitfall" in h:
            return "docs", explicit_role or "项目避坑账本（改版必读与门禁回归依据）"
        if "constraint" in h:
            return "docs", explicit_role or "机电单一真相源参数约束文件"
        return "docs", explicit_role or "结构化工程配置文件"

    if h.endswith(".zip"):
        return "docs", explicit_role or "归档交付压缩包"

    return "docs", explicit_role or "工程参考文件"


def render_delivery_matrix_html(entries: list[dict[str, Any]]) -> str:
    """Render grouped, role-indexed file delivery matrix replacing flat .dl-chip soup."""
    buckets: dict[str, list[dict[str, Any]]] = {g[0]: [] for g in DELIVERY_GROUPS}
    for e in entries:
        grp = e["group"]
        if grp not in buckets:
            grp = "docs"
        buckets[grp].append(e)

    blocks: list[str] = []
    for g_key, g_title, g_desc in DELIVERY_GROUPS:
        rows = buckets[g_key]
        if not rows:
            continue
        tr_list: list[str] = []
        for r in rows:
            is_page = bool(r.get("is_page"))
            warn_cls = " dl-role-warn" if "勿" in r["role"] else ""
            if is_page:
                act_btn = f'<a class="dl-btn dl-btn-page" href="{html.escape(r["href"])}">打开阅读 →</a>'
            else:
                act_btn = f'<a class="dl-btn" href="{html.escape(r["href"])}" download>下载</a>'
            tr_list.append(
                "<tr>"
                f'<td class="dl-col-name"><strong>{html.escape(r["label"])}</strong>'
                f'<div class="dl-path"><code>{html.escape(r["display_path"])}</code></div></td>'
                f'<td class="dl-col-role"><span class="dl-role{warn_cls}">{html.escape(r["role"])}</span></td>'
                f'<td class="dl-col-size">{html.escape(r["size"])}</td>'
                f'<td class="dl-col-act">{act_btn}</td>'
                "</tr>"
            )
        blocks.append(
            f'<div class="dl-group" data-group="{g_key}">'
            f'<div class="dl-group-h"><strong>{html.escape(g_title)}</strong>'
            f'<span>{html.escape(g_desc)} · {len(rows)} 项</span></div>'
            f'<div class="table-wrap"><table class="dl-table">'
            f'<thead><tr><th>文件与相对路径</th><th>用途与去向</th><th>大小</th><th>操作</th></tr></thead>'
            f'<tbody>{"".join(tr_list)}</tbody></table></div></div>'
        )
    return "".join(blocks)


SUBPAGE_SHARED_CSS = """
:root {
  --bg: #FBF8F1; --card: #FFFFFF; --ink: #18181B; --muted: #52525B;
  --line: #E4E4E7; --accent: #D97706; --accent-soft: #FEF3C7;
  --green: #059669; --green-soft: #D1FAE5; --teal: #0F766E;
  --red: #DC2626; --red-soft: #FEE2E2;
  --surface-soft: #F5F2EB; --code-bg: #F4F4F5;
}
html[data-theme="dark"] {
  --bg: #0D1117; --card: #161B22; --ink: #E6EDF3; --muted: #8B949E;
  --line: #30363D; --accent: #F59E0B; --accent-soft: #3B2A11;
  --green: #34D399; --green-soft: #0D3326; --teal: #2DD4BF;
  --red: #F87171; --red-soft: #3B1219;
  --surface-soft: #1C232D; --code-bg: #21262D;
}
* { box-sizing: border-box; }
body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Noto Sans SC", sans-serif; background: var(--bg); color: var(--ink); line-height: 1.7; }
#fabThemeBtn {
  position: fixed; top: 14px; right: 112px; z-index: 9998;
  border: 1.5px solid var(--ink); border-radius: 999px;
  background: var(--card); color: var(--ink);
  padding: 5px 11px; font-size: 12px; font-weight: 700;
  cursor: pointer; box-shadow: 0 4px 12px rgba(0,0,0,0.14); line-height: 1.2;
}
#fabThemeBtn:hover { border-color: var(--accent); }
.topbar {
  position: sticky; top: 0; z-index: 900;
  background: var(--card); border-bottom: 1.5px solid var(--line);
  padding: 10px 20px; display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
  padding-right: 210px;
}
.nav-back {
  text-decoration: none; color: var(--ink); background: var(--accent-soft);
  border: 1.5px solid var(--ink); border-radius: 999px;
  padding: 4px 12px; font-size: 12.5px; font-weight: 800;
}
.nav-back:hover { background: var(--accent); color: #FFF; }
.nav-pills { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.nav-pill {
  text-decoration: none; color: var(--muted); background: var(--surface-soft);
  border: 1px solid var(--line); border-radius: 999px;
  padding: 3px 10px; font-size: 12px; font-weight: 700;
}
.nav-pill:hover { border-color: var(--accent); color: var(--ink); }
.nav-pill.active { background: var(--teal); color: #FFF; border-color: var(--teal); }
.wrap { max-width: 1040px; margin: 0 auto; padding: 24px 20px 64px; }
.page-hero {
  background: var(--card); border: 1.5px solid var(--ink); border-radius: 16px;
  padding: 22px 26px; box-shadow: 4px 4px 0 var(--ink); margin-bottom: 22px;
}
.kicker { font-size: 12px; font-weight: 700; letter-spacing: 0.06em; color: var(--accent); text-transform: uppercase; }
.page-hero h1 { margin: 4px 0 6px; font-size: 26px; line-height: 1.25; }
.page-hero .sub { margin: 0; font-size: 14px; color: var(--muted); }
.toc-bar {
  display: flex; flex-wrap: wrap; gap: 6px; margin-top: 14px; padding-top: 12px;
  border-top: 1px dashed var(--line);
}
.toc-bar a {
  text-decoration: none; font-size: 12px; font-weight: 600; color: var(--teal);
  background: var(--surface-soft); border: 1px solid var(--line); border-radius: 6px;
  padding: 2px 8px;
}
.toc-bar a:hover { border-color: var(--teal); }
.doc-card, .sec {
  background: var(--card); border: 1.5px solid var(--ink); border-radius: 16px;
  padding: 22px 26px; margin-bottom: 20px;
}
.doc-card h1 { font-size: 22px; margin: 22px 0 10px; padding-bottom: 6px; border-bottom: 1px solid var(--line); }
.doc-card h2 { font-size: 18px; margin: 22px 0 10px; padding-bottom: 5px; border-bottom: 1px dashed var(--line); color: var(--ink); }
.doc-card h3 { font-size: 15.5px; margin: 16px 0 8px; color: var(--teal); }
.doc-card h4 { font-size: 14px; margin: 12px 0 6px; }
.doc-card p { margin: 8px 0; font-size: 14px; }
.doc-card ul, .doc-card ol { margin: 8px 0 12px; padding-left: 22px; font-size: 14px; }
.doc-card li { margin: 4px 0; }
.doc-card li.task-li { list-style: none; margin-left: -18px; }
.doc-card .task-box { display: inline-block; width: 18px; font-weight: 700; color: var(--teal); }
.doc-card li.task-done { color: var(--muted); }
.doc-card blockquote {
  margin: 12px 0; padding: 10px 14px; border-left: 4px solid var(--accent);
  background: var(--surface-soft); border-radius: 0 8px 8px 0; font-size: 13.5px;
}
.doc-card hr { border: 0; border-top: 1px dashed var(--line); margin: 18px 0; }
.code-block { margin: 12px 0; border: 1px solid var(--line); border-radius: 10px; overflow: hidden; background: var(--surface-soft); }
.code-lang { font-size: 11px; font-weight: 700; color: var(--muted); padding: 4px 12px; border-bottom: 1px solid var(--line); text-transform: uppercase; }
.code-block pre { margin: 0; padding: 12px 14px; overflow-x: auto; font-size: 12.5px; line-height: 1.55; }
code { background: var(--code-bg); padding: 1px 5px; border-radius: 4px; font-size: 12.5px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
.code-block pre code { background: transparent; padding: 0; }
.table-wrap { overflow-x: auto; margin: 10px 0; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { border-bottom: 1px solid var(--line); padding: 8px 10px; text-align: left; vertical-align: top; }
th { background: var(--surface-soft); font-weight: 700; white-space: nowrap; }
.sec-h { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
.sec-title { margin: 0; font-size: 17px; font-weight: 800; display: flex; align-items: center; gap: 8px; }
.sec-num { background: var(--accent-soft); color: #92400E; border: 1px solid var(--ink); border-radius: 7px; padding: 1px 7px; font-size: 12px; }
.verdict-box { border-radius: 14px; padding: 16px 20px; border: 2px solid var(--ink); margin-bottom: 20px; }
.verdict-ready { background: var(--green-soft); border-color: var(--green); }
.verdict-conditional { background: var(--accent-soft); border-color: var(--accent); }
.verdict-blocked { background: var(--red-soft); border-color: var(--red); }
.verdict-badge { display: inline-block; font-size: 13px; font-weight: 800; padding: 3px 10px; border-radius: 999px; background: var(--card); border: 1.5px solid currentColor; margin-bottom: 6px; }
.verdict-ready .verdict-badge { color: var(--green); }
.verdict-conditional .verdict-badge { color: #92400E; }
.verdict-blocked .verdict-badge { color: var(--red); }
.batch-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 14px; }
.batch-card { background: var(--surface-soft); border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; }
.batch-card.batch-go { border-left: 5px solid var(--green); }
.batch-card.batch-wait { border-left: 5px solid var(--accent); }
.batch-card h4 { margin: 0 0 8px; font-size: 14px; }
.batch-card ul { margin: 0; padding-left: 18px; font-size: 13px; }
.batch-card li { margin: 4px 0; }
.dl-btn {
  display: inline-block; text-decoration: none; font-size: 12px; font-weight: 700;
  color: var(--ink); background: var(--surface-soft); border: 1.5px solid var(--ink);
  border-radius: 7px; padding: 3px 10px; white-space: nowrap;
}
.dl-btn:hover { background: var(--accent-soft); }
.chk-list { display: flex; flex-direction: column; gap: 8px; }
.chk-row { display: flex; align-items: center; gap: 10px; padding: 9px 12px; border: 1px solid var(--line); border-radius: 10px; cursor: pointer; background: var(--surface-soft); font-size: 13px; }
.chk-gate { font-weight: 800; background: var(--ink); color: #FFF; padding: 2px 7px; border-radius: 6px; font-size: 11px; }
html[data-theme="dark"] .page-hero, html[data-theme="dark"] .doc-card, html[data-theme="dark"] .sec { border-color: #30363D; box-shadow: 0 8px 24px rgba(0,0,0,0.35); }
html[data-theme="dark"] .verdict-conditional .verdict-badge { color: var(--accent); }
html[data-theme="dark"] .nav-back { border-color: var(--accent); color: var(--accent); }
html[data-theme="dark"] .nav-back:hover { background: var(--accent); color: #111827; }
html[data-theme="dark"] .nav-pill.active { background: var(--teal); color: #0B1117; }
html[data-theme="dark"] .sec-num { background: var(--accent-soft); color: var(--accent); border-color: var(--accent); }
html[data-theme="dark"] .chk-gate { background: var(--accent); color: #111827; }
html[data-theme="dark"] .dl-btn { border-color: var(--line); }
html[data-theme="dark"] code { color: #FDE68A; }
@media print { #fabThemeBtn, #fabLangBar, .topbar { display: none !important; } .wrap { max-width: 100%; padding: 0; } }
"""

SUBPAGE_THEME_JS = """
<script>
(function initSubpageTheme() {
  const btn = document.getElementById('fabThemeBtn');
  if (!btn) return;
  function applyTheme(t) {
    const isDk = t === 'dark';
    document.documentElement.dataset.theme = isDk ? 'dark' : 'light';
    btn.textContent = isDk ? '☀ 浅色' : '🌙 暗房';
    try { localStorage.setItem('fab_theme', t); } catch (e) {}
  }
  btn.onclick = () => applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
  const q = new URLSearchParams(window.location.search).get('theme');
  let savedT = null;
  try { savedT = localStorage.getItem('fab_theme'); } catch (e) {}
  if (q === 'dark' || (!q && savedT === 'dark')) applyTheme('dark');
})();
</script>
"""


def render_subpage_shell(
    *,
    page_title: str,
    project_title: str,
    version: str,
    subtitle: str,
    index_href: str,
    nav_items: list[tuple[str, str, bool]],
    body_html: str,
    toc_html: str = "",
    extra_js: str = "",
    lang: str = "zh-CN",
) -> str:
    """Wrap subpage content in the shared offline Cockpit v1.5 chrome."""
    pills = "".join(
        f'<a class="nav-pill{" active" if is_cur else ""}" href="{html.escape(href)}">{html.escape(lbl)}</a>'
        for lbl, href, is_cur in nav_items
    )
    return f"""<!DOCTYPE html>
<!-- fab-cockpit-subpage:v1.5 -->
<html lang="{html.escape(lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(page_title)} · {html.escape(project_title)}</title>
<style>{SUBPAGE_SHARED_CSS}</style>
</head>
<body>
<button id="fabThemeBtn" type="button" title="切换浅色图纸 / 深色暗房模式">🌙 暗房</button>
<header class="topbar">
  <a class="nav-back" href="{html.escape(index_href)}">← 返回驾驶舱主页</a>
  <nav class="nav-pills" aria-label="Companion Pages">{pills}</nav>
</header>
<main class="wrap">
  <section class="page-hero">
    <div class="kicker">{html.escape(project_title)} ({html.escape(version)}) · 独立离线工程子页</div>
    <h1>{html.escape(page_title)}</h1>
    <p class="sub">{html.escape(subtitle)}</p>
    {toc_html}
  </section>
  {body_html}
</main>
{SUBPAGE_THEME_JS}
{extra_js}
</body>
</html>
"""


def build_markdown_subpage_html(
    *,
    doc_label: str,
    src_display_path: str,
    md_text: str,
    project_title: str,
    version: str,
    index_href: str,
    nav_items: list[tuple[str, str, bool]],
    doc_href_map: dict[str, str],
    lang: str = "zh-CN",
) -> str:
    """Compile a Markdown file into a standalone styled offline HTML page."""
    body_md, toc = render_markdown(md_text, doc_href_map=doc_href_map)
    toc_html = ""
    if toc:
        links = "".join(f'<a href="#{hid}">{html.escape(t)}</a>' for _, hid, t in toc[:14])
        toc_html = f'<div class="toc-bar" aria-label="Table of Contents">{links}</div>'
    return render_subpage_shell(
        page_title=doc_label,
        project_title=project_title,
        version=version,
        subtitle=f"源文件相对路径：{src_display_path} · 已由驾驶舱编译器转为离线阅读页面",
        index_href=index_href,
        nav_items=nav_items,
        body_html=f'<article class="doc-card">{body_md}</article>',
        toc_html=toc_html,
        lang=lang,
    )


def build_manufacturing_plan_html(
    *,
    project_title: str,
    version: str,
    manifest: dict[str, Any],
    readiness: dict[str, Any],
    parts_payload: list[dict[str, Any]],
    pcb_boards: list[dict[str, Any]],
    bom_hdr: list[str],
    bom_rows: list[list[str]],
    hardware_items: list[dict[str, Any]],
    assembly_steps: list[dict[str, Any]],
    checklist: list[dict[str, Any]],
    storage_key: str,
    index_href: str,
    nav_items: list[tuple[str, str, bool]],
    firmware_doc_href: str = "",
    lang: str = "zh-CN",
) -> str:
    """Compile the standalone Manufacturing Plan & Fabrication Playbook (`manufacturing.html`)."""
    mplan = manifest.get("manufacturing_plan") if isinstance(manifest.get("manufacturing_plan"), dict) else {}
    msum = manifest.get("maker_summary") if isinstance(manifest.get("maker_summary"), dict) else {}

    # 1. Verdict & Batch Roadmap
    v_cls = f"verdict-{readiness['status']}"
    go_items = "".join(f"<li>{html.escape(x)}</li>" for x in readiness["can_start_now"]) or "<li>请先清零阻塞项后启动制造。</li>"
    wait_items = "".join(f"<li>{html.escape(x)}</li>" for x in readiness["gated_items"]) or "<li>无待核验阻塞项，可一次性全量启动。</li>"
    sec1_html = f"""
    <section class="verdict-box {v_cls}">
      <span class="verdict-badge">{html.escape(readiness['badge'])}</span>
      <h2 style="margin:4px 0 6px;font-size:19px;">{html.escape(readiness['headline'])}</h2>
      <p style="margin:0;font-size:13.5px;">{html.escape(readiness['summary'])}</p>
    </section>
    <section class="sec">
      <div class="sec-h">
        <h2 class="sec-title"><span class="sec-num">01</span> 分批启动路线图</h2>
        <span style="font-size:12px;color:var(--muted);">设备需求：{html.escape(' · '.join(str(x) for x in msum.get('equipment', [])) or 'FDM 3D 打印 / 2 层 PCB 打样')}</span>
      </div>
      <div class="batch-grid">
        <div class="batch-card batch-go">
          <h4>✅ 批次 A｜现在即可启动</h4>
          <ul>{go_items}</ul>
        </div>
        <div class="batch-card batch-wait">
          <h4>⏳ 批次 B｜需等实物核验 / 采购后定稿</h4>
          <ul>{wait_items}</ul>
        </div>
      </div>
    </section>
    """

    # 2. 3D Printing Fabrication Table (strictly printable STLs only)
    printable_parts = [p for p in parts_payload if not _is_pcb_reference_part(p)]
    custom_print_jobs = mplan.get("print_jobs") if isinstance(mplan.get("print_jobs"), list) else []
    print_rows_html = []
    if custom_print_jobs:
        for j in custom_print_jobs:
            print_rows_html.append(
                "<tr>"
                f"<td><strong>{html.escape(str(j.get('name', '')))}</strong></td>"
                f"<td><code>{html.escape(str(j.get('stl', '')))}</code></td>"
                f"<td>{html.escape(str(j.get('material', 'PLA / PETG')))}</td>"
                f"<td>{html.escape(str(j.get('orientation', '底面平放')))}</td>"
                f"<td>{html.escape(str(j.get('settings', '0.2mm 层高 · 3 墙 · 15–20% 填充')))}</td>"
                f"<td>{html.escape(str(j.get('qty', 1)))}</td>"
                "</tr>"
            )
    else:
        for p in printable_parts:
            b = p["bbox"]
            dims = f"{b[1]-b[0]:.1f}×{b[3]-b[2]:.1f}×{b[5]-b[4]:.1f} mm"
            print_rows_html.append(
                "<tr>"
                f"<td><strong>{html.escape(str(p['name']))}</strong><div style='font-size:11.5px;color:var(--muted);'>{dims}</div></td>"
                f"<td><code>{html.escape(str(p['href']))}</code></td>"
                f"<td>{html.escape(str(p.get('process', 'FDM PLA')))}</td>"
                f"<td>{html.escape(str(p.get('note') or '默认平放，按 DFM 无悬空打印'))}</td>"
                f"<td>×{html.escape(str(p.get('qty', 1)))}</td>"
                f'<td><a class="dl-btn" href="{html.escape(str(p["href"]))}" download>下载 STL</a></td>'
                "</tr>"
            )
    if custom_print_jobs:
        print_thead = "<tr><th>零件</th><th>STL 路径</th><th>材料/颜色</th><th>摆放朝向</th><th>切片参数</th><th>数量</th></tr>"
    else:
        print_thead = "<tr><th>零件与尺寸</th><th>STL 相对路径</th><th>材料/工艺</th><th>打印说明</th><th>数量</th><th>文件</th></tr>"
    sec2_html = f"""
    <section class="sec">
      <div class="sec-h">
        <h2 class="sec-title"><span class="sec-num">02</span> 3D 打印工艺卡（仅含可打印件 · 已隔离 PCB 参考模型）</h2>
        <span style="font-size:12px;color:var(--muted);">共 {len(custom_print_jobs) or len(printable_parts)} 件可打印 STL</span>
      </div>
      {f'<div class="table-wrap"><table><thead>{print_thead}</thead><tbody>{"".join(print_rows_html)}</tbody></table></div>' if print_rows_html else '<p style="color:var(--muted);font-size:13px;">当前阶段尚未生成可打印 STL。</p>'}
    </section>
    """

    # 3. PCB Ordering Spec Cards
    custom_pcb_orders = mplan.get("pcb_orders") if isinstance(mplan.get("pcb_orders"), list) else []
    pcb_rows_html = []
    if custom_pcb_orders:
        for o in custom_pcb_orders:
            gz = str(o.get("gerber_zip", ""))
            dl = f'<a class="dl-btn" href="{html.escape(gz)}" download>下载 Gerber</a>' if gz else "—"
            pcb_rows_html.append(
                "<tr>"
                f"<td><strong>{html.escape(str(o.get('name', '')))}</strong></td>"
                f"<td>{html.escape(str(o.get('spec', '2 层 · 1.6mm · 1oz · FR-4')))}</td>"
                f"<td>{html.escape(str(o.get('qty', '5 片（板厂起订）')))}</td>"
                f"<td><code>{html.escape(gz or '—')}</code></td>"
                f"<td>{dl}</td>"
                "</tr>"
            )
    else:
        for b in pcb_boards:
            braw = b.get("raw", {}) if isinstance(b.get("raw"), dict) else {}
            gz = str(braw.get("gerber_zip", "") or manifest.get("pcb", {}).get("gerber_zip", ""))
            dl = f'<a class="dl-btn" href="{html.escape(gz)}" download>下载 Gerber</a>' if gz else "—"
            pcb_rows_html.append(
                "<tr>"
                f"<td><strong>{html.escape(str(b.get('name') or '主控 PCB'))}</strong></td>"
                f"<td>{html.escape(str(b.get('desc') or '2 层 FR-4 · 1.6mm · 1oz 铜厚 · 喷锡/沉金'))}</td>"
                f"<td>5 片（板厂起订）</td>"
                f"<td><code>{html.escape(gz or '—')}</code></td>"
                f"<td>{dl}</td>"
                "</tr>"
            )
    sec3_html = f"""
    <section class="sec">
      <div class="sec-h">
        <h2 class="sec-title"><span class="sec-num">03</span> PCB 制板下单参数卡</h2>
        <span style="font-size:12px;color:var(--muted);">上传 Gerber ZIP 至嘉立创 / PCB 板厂即可打样</span>
      </div>
      {f'<div class="table-wrap"><table><thead><tr><th>板卡名称</th><th>工艺规格</th><th>建议数量</th><th>Gerber 相对路径</th><th>下载</th></tr></thead><tbody>{"".join(pcb_rows_html)}</tbody></table></div>' if pcb_rows_html else '<p style="color:var(--muted);font-size:13px;">当前项目无自制 PCB 制板任务。</p>'}
    </section>
    """

    # 4. Procurement & BOM Overview
    if bom_hdr and bom_rows:
        bom_thead = "".join(f"<th>{html.escape(c)}</th>" for c in bom_hdr)
        bom_tbody = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in r) + "</tr>" for r in bom_rows)
        proc_body = f'<div class="table-wrap"><table><thead><tr>{bom_thead}</tr></thead><tbody>{bom_tbody}</tbody></table></div>'
    elif hardware_items:
        hw_rows = "".join(
            f"<tr><td><strong>{html.escape(str(h.get('name','')))}</strong></td>"
            f"<td>{html.escape(str(h.get('spec','')))}</td>"
            f"<td>×{html.escape(str(h.get('qty',1)))}</td>"
            f"<td>{html.escape(str(h.get('category','')))}</td></tr>"
            for h in hardware_items
        )
        proc_body = f'<div class="table-wrap"><table><thead><tr><th>物料</th><th>规格</th><th>数量</th><th>分类</th></tr></thead><tbody>{hw_rows}</tbody></table></div>'
    else:
        proc_body = '<p style="color:var(--muted);font-size:13px;">暂无 BOM 数据。</p>'

    sec4_html = f"""
    <section class="sec">
      <div class="sec-h">
        <h2 class="sec-title"><span class="sec-num">04</span> 采购与备料清单（1:1 BOM）</h2>
        <span style="font-size:12px;color:var(--muted);">按清单备齐外购电子料、接插件、紧固件与耗材</span>
      </div>
      {proc_body}
    </section>
    """

    # 5. Soldering, Flashing & Safe Bring-up
    bringup_steps = mplan.get("bringup_steps") if isinstance(mplan.get("bringup_steps"), list) else []
    if not bringup_steps:
        bringup_steps = [
            "空板目检与万用表蜂鸣档测 5V / 3V3 与 GND 间无短路，再开始焊接。",
            "先焊低矮贴片/电阻/电容，再焊排母、接插件与开发板/编码器；焊后复测电源对地阻值。",
            "首次上电务必使用带限流保护的 5V 电源或 USB 电流表，确认静态电流正常、无器件异常发热。",
            "通过 USB-C 编译并烧录固件，按串口日志与最小功能测试逐项验证输入输出。",
        ]
    fw_btn = (
        f'<a class="dl-btn" href="{html.escape(firmware_doc_href)}">打开固件烧录指引 →</a>'
        if firmware_doc_href
        else ""
    )
    bringup_ol = "<ol>" + "".join(f"<li>{html.escape(str(s))}</li>" for s in bringup_steps) + "</ol>"
    sec5_html = f"""
    <section class="sec">
      <div class="sec-h">
        <h2 class="sec-title"><span class="sec-num">05</span> 焊接、烧录与首次限流通电顺序</h2>
        {fw_btn}
      </div>
      <div class="doc-card" style="border:0;padding:0;margin:0;box-shadow:none;">{bringup_ol}</div>
    </section>
    """

    # 6. Assembly & G1-G5 Checklist (synced with homepage localStorage)
    asm_html = ""
    if assembly_steps:
        asm_rows = "".join(
            f"<li><strong>第 {html.escape(str(st.get('step', idx + 1)))} 步｜{html.escape(str(st.get('title', '')))}</strong>"
            f"：{html.escape(str(st.get('desc', '')))}</li>"
            for idx, st in enumerate(assembly_steps)
        )
        asm_html = f'<div class="doc-card" style="border:0;padding:0;margin:0 0 14px;box-shadow:none;"><ol>{asm_rows}</ol></div>'
    chk_html = "".join(
        f'<label class="chk-row"><input type="checkbox" data-chk="{i}">'
        f'<span class="chk-gate">{html.escape(str(c.get("gate", f"G{i+1}")))}</span>'
        f'<span>{html.escape(str(c.get("item", "")))}</span></label>'
        for i, c in enumerate(checklist)
    )
    sec6_html = f"""
    <section class="sec">
      <div class="sec-h">
        <h2 class="sec-title"><span class="sec-num">06</span> 总装顺序与 G1–G5 现场验收闭环</h2>
        <span style="font-size:12px;color:var(--muted);">勾选进度与驾驶舱主页自动同步</span>
      </div>
      {asm_html}
      <div class="chk-list">{chk_html}</div>
    </section>
    """

    chk_js = f"""
<script>
(function syncChecklist() {{
  const key = {json.dumps(storage_key)};
  const saved = JSON.parse(localStorage.getItem(key) || '{{}}');
  document.querySelectorAll('[data-chk]').forEach(cb => {{
    const k = cb.dataset.chk;
    if (saved[k]) cb.checked = true;
    cb.onchange = () => {{ saved[k] = cb.checked; localStorage.setItem(key, JSON.stringify(saved)); }};
  }});
}})();
</script>
"""

    return render_subpage_shell(
        page_title="制造计划与工艺卡（Manufacturing Plan）",
        project_title=project_title,
        version=version,
        subtitle="分批启动建议 · 3D 打印工艺表 · PCB 下单参数 · 采购备料 · 限流通电与 G1–G5 验收",
        index_href=index_href,
        nav_items=nav_items,
        body_html=sec1_html + sec2_html + sec3_html + sec4_html + sec5_html + sec6_html,
        extra_js=chk_js,
        lang=lang,
    )
