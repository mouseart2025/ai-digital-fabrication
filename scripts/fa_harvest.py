#!/usr/bin/env python3
"""Fab Academy  Harvest pipeline for ai-digital-fabrication.

Implements Stage 0 (manifest) and the mechanical parts of Stage 1/2 (fetch +
signal extraction) described in docs/harvest-methodology. Human/AI judgement
(triage score, extraction, distillation) is NOT automated here on purpose:
this script only fetches, caches and computes raw signals.

Subcommands
-----------
manifest  Build knowledge/harvest/manifest-<YEAR>.jsonl from people.html /
          highlights.html / prior.html.
probe     Fetch every pending student index page, cache it, extract nav links
          and raw signals -> knowledge/harvest/probe-<YEAR>.jsonl.
fetch     Fetch a list of URLs (from a probe file + link filter) into cache and
          dump plain text for reading.
text      Print cached plain text for one URL (used while reading).

Notes
-----
* fabacademy.org serves static student sites; gitlab.fabcloud.org year groups
  are (almost) empty publicly, so raw .md/.kicad_pcb sources are usually not
  reachable. Verified 2026-12-05.
* Cache lives outside the repo by default (~/.cache/fa-harvest) because it is
  large and not a deliverable.
"""

from __future__ import annotations

import argparse
import hashlib
import html as html_mod
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HARVEST = ROOT / "knowledge" / "harvest"
DEFAULT_CACHE = Path.home() / ".cache" / "fa-harvest"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) fa-harvest/1.0"
BASE = "https://fabacademy.org"

KEY_PAGE_PATTERNS = {
    "system-integration": r"system\s*integration|week\s*1[5-9].*integration|integration",
    "final-project": r"final\s*project|final\s*presentation",
    "electronics-design": r"electronics\s*design",
    "electronics-production": r"electronics\s*production",
    "input-devices": r"input\s*devices",
    "output-devices": r"output\s*devices",
    "mechanical-design": r"mechanical\s*design",
    "machine-design": r"machine\s*design",
    "group": r"group\s*(assignment|project)|group\s*work",
}

FAIL_WORDS = re.compile(
    r"\b(broke|broken|burned|burnt|failed|failure|mistake|error|bug|short(ed)?|"
    r"fix(ed|es)?|redesign(ed)?|rework(ed)?|debug(ged)?|wrong|drill(ed)?\s+through|"
    r"collision|interferen\w*|stall(ed|ing)?|overheat\w*)\b",
    re.I,
)
MEASURE_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s?(mm|mil|cm|um|µm|inch|in\b|kg|g\b|oz|V\b|mV|mA|A\b|W\b|"
    r"dB|Hz|kHz|MHz|°C|deg|psi|N\b|Nm|rpm|ms|s\b|%)",
    re.I,
)
SOURCE_FILE_RE = re.compile(
    r"\.(kicad_pcb|kicad_sch|sch|brd|pcb|stl|step|stp|3mf|f3d|dxf|svg|csv|ino|"
    r"py|c|cpp|hex|bin|zip|gcode|nc)\b",
    re.I,
)
TAG_RE = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.S | re.I)
LINKTAG_RE = re.compile(r"<a\s[^>]*href=[\"']?([^\"'> ]+)[\"']?[^>]*>(.*?)</a>", re.S | re.I)
IMG_RE = re.compile(r"<img\b", re.I)
VIDEO_RE = re.compile(r"<(video|iframe)\b|\.mp4|\.mov|youtube\.com|vimeo\.com", re.I)

# Domain keyword groups used by `scan` / `snippets`. They mirror the pain points
# of projects/01-fab-genome (limit switch over-travel, sensor window, harness,
# 2-layer PCB bugs, wiring diagrams, doc front page) plus process data.
DOMAINS: dict[str, re.Pattern] = {
    "limit-homing": re.compile(
        r"limit\s*switch|end\s*-?\s*stop|micro\s*-?\s*switch|homing|home\s+position|"
        r"over-?travel|hard\s+stop|bumper|stop\s+position|travel\s+limit", re.I),
    "sensor-window": re.compile(
        r"\btof\b|time[- ]of[- ]flight|VL53|VL6180|infrared|\bIR\b|photodiode|"
        r"light\s+sensor|ambient\s+light|\bLDR\b|aperture|baffle|light\s*pipe|"
        r"smoked\s+acrylic|opal|diffuser|window|sensor\s+gap", re.I),
    "wiring-harness": re.compile(
        r"wiring\s+diagram|wire\s+harness|harness|cable\s+routing|wire\s+routing|"
        r"strain\s+relief|grommet|\bJST\b|XT30|crimp|screw\s+terminal|pinout|"
        r"USB-?C|connector|through[- ]hole\s+slot|cable\s+slot", re.I),
    "pcb-layout": re.compile(
        r"\bDRC\b|\bERC\b|kicad|trace|routing|ground\s+plane|gnd\s+pour|pour|"
        r"\bvia\b|short\s+circuit|clearance|45\s*(?:°|deg|degree)|footprint|"
        r"courtyard|ratsnest|unconnected|net\s*list|isolation\s+milling|"
        r"trace\s+width|line\s+width", re.I),
    "enclosure-dfma": re.compile(
        r"snap[- ]fit|lip|tongue\s+and\s+groove|rabbet|screw\s+boss|standoff|"
        r"stand-?off|assembly\s+order|disassembl|serviceab|tolerance|"
        r"interference|collision|clearance", re.I),
    "process-data": re.compile(
        r"kerf|cut\s+width|line\s+width|layer\s+height|nozzle|infill|shrink|"
        r"measured|caliper|micrometer|group\s+assignment", re.I),
    "failure-fix": re.compile(
        r"broke|broken|burned|burnt|failed|failure|mistake|\berror\b|\bbug\b|"
        r"shorted|fix(?:ed|es)?|redesign(?:ed)?|rework(?:ed)?|debug(?:ged)?|"
        r"wrong|collision|interferen|stalled|overheat", re.I),
    "docs-bom": re.compile(
        r"how\s+to\s+use|getting\s+started|user\s+manual|bill\s+of\s+materials|"
        r"\bBOM\b|parts\s+list|usage|operat(?:e|ing)\s+instructions", re.I),
}



# --------------------------------------------------------------------------- #
# http + cache
# --------------------------------------------------------------------------- #
def cache_path(cache: Path, url: str) -> Path:
    digest = hashlib.sha256(url.encode()).hexdigest()[:16]
    return cache / (digest + ".html")


def fetch(url: str, cache: Path, delay: float = 0.0, retries: int = 2) -> tuple[int, str]:
    """Return (status, html). status 0 means network failure."""
    cp = cache_path(cache, url)
    meta = cp.with_suffix(".json")
    if cp.exists() and meta.exists():
        try:
            return json.loads(meta.read_text())["status"], cp.read_text(errors="ignore")
        except Exception:
            pass
    if delay:
        time.sleep(delay)
    status, body = 0, ""
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                status = r.getcode()
                body = r.read().decode("utf-8", errors="ignore")
            break
        except urllib.error.HTTPError as e:
            status = e.code
            body = ""
            break
        except Exception:
            if attempt == retries:
                break
            time.sleep(1.5 * (attempt + 1))
    cache.mkdir(parents=True, exist_ok=True)
    cp.write_text(body)
    meta.write_text(json.dumps({"url": url, "status": status}))
    return status, body


def html_to_text(h: str) -> str:
    h = TAG_RE.sub(" ", h)
    h = re.sub(r"<(br|/p|/div|/li|/h[1-6]|/tr)[^>]*>", "\n", h, flags=re.I)
    h = re.sub(r"<[^>]+>", " ", h)
    h = html_mod.unescape(h)
    h = re.sub(r"[ \t\xa0]+", " ", h)
    h = re.sub(r"\n\s*\n\s*\n+", "\n\n", h)
    return h.strip()


def links_of(h: str, base_url: str) -> list[tuple[str, str]]:
    out = []
    for href, text in LINKTAG_RE.findall(h):
        href = html_mod.unescape(href.strip())
        if not href or href.startswith(("#", "mailto:", "javascript:")):
            continue
        full = urllib.parse.urljoin(base_url, href)
        txt = re.sub(r"<[^>]+>", " ", text)
        txt = html_mod.unescape(re.sub(r"\s+", " ", txt)).strip()
        out.append((full, txt))
    return out


def signals_of(h: str) -> dict:
    text = html_to_text(h)
    words = len(text.split())
    return {
        "words": words,
        "measure_hits": len(MEASURE_RE.findall(text)),
        "fail_hits": len(FAIL_WORDS.findall(text)),
        "source_file_hits": len(SOURCE_FILE_RE.findall(h)),
        "img_count": len(IMG_RE.findall(h)),
        "video_hits": len(VIDEO_RE.findall(h)),
    }


# --------------------------------------------------------------------------- #
# Stage 0: manifest
# --------------------------------------------------------------------------- #
def build_manifest(year: int, cache: Path) -> list[dict]:
    rows: dict[str, dict] = {}

    status, people = fetch(f"{BASE}/{year}/people.html", cache)
    if status != 200:
        print(f"!! people.html {year} -> HTTP {status}", file=sys.stderr)
    # lab blocks: <h3><a href="/YEAR/labs/<lab>/">Lab name</a></h3> ... <li><a href="...students/<s>/">
    for block in re.split(r"<h3", people)[1:]:
        m = re.search(r'href="([^"]*labs/([^/"]+)/?)"[^>]*>(.*?)</a>', block, re.S)
        if not m:
            continue
        lab_slug = m.group(2)
        lab_name = html_mod.unescape(re.sub(r"<[^>]+>", "", m.group(3))).strip()
        for href, name in re.findall(r'<li>\s*<a href="([^"]+)"[^>]*>(.*?)</a>', block, re.S):
            sm = re.search(r"/labs/([^/]+)/students/([^/]+)/?", href)
            if not sm:
                continue
            url = urllib.parse.urljoin(BASE, href)
            if not url.endswith("/"):
                url += "/"
            rows[url] = {
                "year": year,
                "lab": sm.group(1),
                "lab_name": lab_name,
                "student": sm.group(2),
                "name": html_mod.unescape(re.sub(r"<[^>]+>", "", name)).strip(),
                "url": url,
                "is_highlight": False,
                "highlight_label": None,
                "status": "pending",
                "triage_score": None,
                "triage_reason": None,
            }

    # highlights (may 404 for the running year)
    hl_status, hl = fetch(f"{BASE}/{year}/highlights.html", cache)
    if hl_status == 200:
        for href in re.findall(r'href=["\']?(https?://fabacademy\.org/[^"\'> ]+)', hl):
            u = href.split("?")[0]
            u = re.sub(r"/presentation\.mp4$", "/", u)
            if u in rows:
                rows[u]["is_highlight"] = True
                if not rows[u]["highlight_label"]:
                    rows[u]["highlight_label"] = "highlights-page"
    else:
        print(f".. highlights.html {year} -> HTTP {hl_status} (skipped)", file=sys.stderr)

    out = sorted(rows.values(), key=lambda r: (not r["is_highlight"], r["lab"], r["student"]))
    HARVEST.mkdir(parents=True, exist_ok=True)
    path = HARVEST / f"manifest-{year}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"manifest {year}: {len(out)} students "
          f"({sum(1 for r in out if r['is_highlight'])} highlighted) -> {path}")
    return out


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    # NB: split("\n"), not splitlines() — page text may contain U+2028/U+2029,
    # which splitlines() treats as line breaks and would corrupt the JSONL.
    return [json.loads(l) for l in path.read_text(encoding="utf-8").split("\n") if l.strip()]


def save_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


# --------------------------------------------------------------------------- #
# Stage 1: probe index pages
# --------------------------------------------------------------------------- #
def classify_links(links: list[tuple[str, str]]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for url, text in links:
        probe = (text + " " + url).lower()
        for key, pat in KEY_PAGE_PATTERNS.items():
            if re.search(pat, probe, re.I):
                found.setdefault(key, [])
                if url not in found[key]:
                    found[key].append(url)
    return found


def probe_year(year: int, cache: Path, workers: int, delay: float, limit: int | None) -> None:
    mpath = HARVEST / f"manifest-{year}.jsonl"
    rows = load_jsonl(mpath)
    if not rows:
        print(f"!! no manifest for {year}; run manifest first", file=sys.stderr)
        return
    ppath = HARVEST / f"probe-{year}.jsonl"
    done = {r["url"]: r for r in load_jsonl(ppath)}
    todo = [r for r in rows if r["url"] not in done]
    if limit:
        todo = todo[:limit]
    print(f"probe {year}: {len(todo)} to fetch, {len(done)} cached")

    def work(row: dict) -> dict:
        status, h = fetch(row["url"], cache, delay=delay)
        links = links_of(h, row["url"]) if status == 200 else []
        sig = signals_of(h) if status == 200 else {}
        key = classify_links(links)
        return {
            "year": year,
            "lab": row["lab"],
            "student": row["student"],
            "url": row["url"],
            "is_highlight": row["is_highlight"],
            "http": status,
            "index_signals": sig,
            "key_pages": key,
            "nav_sample": [t for _, t in links][:60],
        }

    results = list(done.values())
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for i, res in enumerate(ex.map(work, todo), 1):
            results.append(res)
            if i % 20 == 0:
                print(f"  .. {i}/{len(todo)}")
    results.sort(key=lambda r: (not r["is_highlight"], r["lab"], r["student"]))
    save_jsonl(ppath, results)
    ok = sum(1 for r in results if r["http"] == 200)
    print(f"probe {year}: {len(results)} rows ({ok} HTTP 200) -> {ppath}")


# --------------------------------------------------------------------------- #
# Stage 2 helper: fetch key pages + dump text
# --------------------------------------------------------------------------- #
def fetch_pages(urls: list[str], cache: Path, workers: int, delay: float) -> list[dict]:
    def work(u: str) -> dict:
        status, h = fetch(u, cache, delay=delay)
        text = html_to_text(h) if status == 200 else ""
        return {
            "url": u,
            "http": status,
            "signals": signals_of(h) if status == 200 else {},
            "text": text,
        }

    with ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(work, urls))


# --------------------------------------------------------------------------- #
# Stage 2 helpers: scan key pages, then pull keyword snippets
# --------------------------------------------------------------------------- #
DEFAULT_SCAN_KEYS = [
    "system-integration",
    "final-project",
    "electronics-design",
    "electronics-production",
    "input-devices",
    "output-devices",
    "mechanical-design",
    "machine-design",
]


def scan_year(year: int, cache: Path, keys: list[str], max_per_key: int,
              require_key: str | None, workers: int, delay: float, out: Path) -> None:
    rows = load_jsonl(HARVEST / f"probe-{year}.jsonl")
    rows = [r for r in rows if r["http"] == 200]
    if require_key:
        rows = [r for r in rows if require_key in r["key_pages"]]
    jobs: list[tuple[dict, str, str]] = []
    for r in rows:
        for k in keys:
            for u in r["key_pages"].get(k, [])[:max_per_key]:
                jobs.append((r, k, u))
    seen, uniq = set(), []
    for r, k, u in jobs:
        if u in seen:
            continue
        seen.add(u)
        uniq.append((r, k, u))
    print(f"scan {year}: {len(rows)} students, {len(uniq)} pages")

    def work(job):
        r, k, u = job
        status, h = fetch(u, cache, delay=delay)
        text = html_to_text(h) if status == 200 else ""
        sig = signals_of(h) if status == 200 else {}
        dom = {d: len(p.findall(text)) for d, p in DOMAINS.items()}
        return {
            "year": year, "lab": r["lab"], "student": r["student"], "key": k,
            "url": u, "http": status, "signals": sig, "domains": dom,
            "is_highlight": r["is_highlight"], "text": text,
        }

    results = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for i, res in enumerate(ex.map(work, uniq), 1):
            results.append(res)
            if i % 50 == 0:
                print(f"  .. {i}/{len(uniq)}")
    out.parent.mkdir(parents=True, exist_ok=True)
    save_jsonl(out, results)
    ok = [r for r in results if r["http"] == 200]
    print(f"scan {year}: {len(ok)}/{len(results)} pages OK -> {out}")
    # per-student rollup
    roll: dict[str, dict] = {}
    for r in ok:
        k = f"{r['lab']}/{r['student']}"
        e = roll.setdefault(k, {"words": 0, "meas": 0, "fail": 0, "src": 0, "pages": 0,
                                "dom": {}, "hl": r["is_highlight"]})
        e["pages"] += 1
        e["words"] += r["signals"].get("words", 0)
        e["meas"] += r["signals"].get("measure_hits", 0)
        e["fail"] += r["signals"].get("fail_hits", 0)
        e["src"] += r["signals"].get("source_file_hits", 0)
        for d, n in r["domains"].items():
            e["dom"][d] = e["dom"].get(d, 0) + n
    ranked = sorted(roll.items(), key=lambda kv: (-kv[1]["meas"], -kv[1]["words"]))
    print(f"\nTop 45 students by measurement density (pages={len(ok)}):")
    for k, e in ranked[:45]:
        dom = " ".join(f"{d.split('-')[0]}={n}" for d, n in sorted(e["dom"].items(), key=lambda x: -x[1])[:4])
        print(f"{'Y' if e['hl'] else '.'} {k:<34} p={e['pages']} w={e['words']:>6} meas={e['meas']:>4} "
              f"fail={e['fail']:>3} src={e['src']:>3} | {dom}")


def snippets(pages_file: Path, domains: list[str], min_words: int, max_per_page: int,
             context: int, out: Path | None, only: str | None,
             students: set[str] | None = None) -> None:
    rows = load_jsonl(pages_file)
    lines: list[str] = []
    for r in rows:
        if r["http"] != 200:
            continue
        text = r.get("text", "")
        if len(text.split()) < min_words:
            continue
        ident = f"{r['lab']}/{r['student']}"
        if only and only not in ident:
            continue
        if students is not None and ident not in students and r["student"] not in students:
            continue
        for d in domains:
            pat = DOMAINS[d]
            hits, last_end = [], -10**9
            for m in pat.finditer(text):
                if m.start() < last_end:
                    continue
                a, b = max(0, m.start() - context), min(len(text), m.end() + context)
                snip = re.sub(r"\s+", " ", text[a:b]).strip()
                hits.append(snip)
                last_end = m.end() + context // 2
                if len(hits) >= max_per_page:
                    break
            for snip in hits:
                lines.append(f"[{d}] {r['key']} {ident} {r['url']}\n    {snip}")
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines), encoding="utf-8")
        print(f"{len(lines)} snippets -> {out}")
    else:
        print("\n".join(lines))


def triage_year(year: int, cache: Path, pages_file: Path) -> None:
    """Stage 1: score every student 0-10 from fetched page signals.

    The five criteria follow docs/harvest-methodology. Scores computed here are
    signal-based estimates; a deep-read override file may replace them with
    human/AI judgement (triage_basis: deep-read).
    """
    rows = [r for r in load_jsonl(pages_file) if r["http"] == 200]
    roll: dict[str, dict] = {}
    for r in rows:
        k = f"{r['lab']}/{r['student']}"
        e = roll.setdefault(k, {"pages": [], "words": 0, "meas": 0, "fail": 0, "src": 0,
                                "img": 0, "video": 0, "dom": {}, "hl": r["is_highlight"]})
        e["pages"].append(r["key"])
        s = r["signals"]
        e["words"] += s.get("words", 0)
        e["meas"] += s.get("measure_hits", 0)
        e["fail"] += s.get("fail_hits", 0)
        e["src"] += s.get("source_file_hits", 0)
        e["img"] += s.get("img_count", 0)
        e["video"] += s.get("video_hits", 0)
        for d, n in r["domains"].items():
            e["dom"][d] = e["dom"].get(d, 0) + n

    def auto(e: dict) -> tuple[int, dict]:
        fp = "final-project" in e["pages"]
        si = "system-integration" in e["pages"]
        c = {
            "closure": 2 if (fp and (e["video"] > 0 or e["img"] >= 8) and e["words"] >= 800)
            else (1 if fp else 0),
            "integration": 2 if (si and e["words"] >= 600) else (1 if si else 0),
            "quantitative": 2 if e["meas"] >= 80 else (1 if e["meas"] >= 25 else 0),
            "failure_log": 2 if e["dom"].get("failure-fix", 0) >= 30
            else (1 if e["dom"].get("failure-fix", 0) >= 8 else 0),
            "source_files": 2 if e["src"] >= 20 else (1 if e["src"] >= 5 else 0),
        }
        return sum(c.values()), c

    ov_path = HARVEST / f"triage-overrides-{year}.json"
    overrides = json.loads(ov_path.read_text()) if ov_path.exists() else {}

    mpath = HARVEST / f"manifest-{year}.jsonl"
    manifest = load_jsonl(mpath)
    out = []
    for m in manifest:
        key = f"{m['lab']}/{m['student']}"
        e = roll.get(key)
        row = dict(m)
        if not e:
            row.update({"status": "skipped", "triage_score": 0,
                        "triage_basis": "auto-signal",
                        "triage_reason": "no key assignment pages linked from index"})
        else:
            sc, br = auto(e)
            basis = "auto-signal"
            reason = "; ".join(f"{k}={v}" for k, v in br.items())
            if key in overrides:
                o = overrides[key]
                sc = o.get("triage_score", sc)
                basis = "deep-read"
                reason = o.get("triage_reason", reason)
            row.update({
                "status": "shortlisted" if sc >= 6 else "skipped",
                "triage_score": sc,
                "triage_breakdown": br,
                "triage_basis": basis,
                "triage_reason": reason,
                "signals": {"pages": len(e["pages"]), "words": e["words"], "measures": e["meas"],
                            "source_files": e["src"], "images": e["img"], "videos": e["video"]},
                "topic_hits": e["dom"],
            })
        out.append(row)
    save_jsonl(mpath, out)

    from collections import Counter
    dist = Counter(r["triage_score"] for r in out)
    print(f"triage {year}: {len(out)} students, score>=6: "
          f"{sum(1 for r in out if r['triage_score'] >= 6)}")
    print("  distribution:", sorted(dist.items()))
    for topic in DOMAINS:
        cand = [r for r in out if r["triage_score"] >= 6]
        cand.sort(key=lambda r: -r.get("topic_hits", {}).get(topic, 0))
        top = ", ".join(f"{r['lab']}/{r['student']}({r['topic_hits'].get(topic, 0)})"
                        for r in cand[:8] if r.get("topic_hits", {}).get(topic, 0))
        print(f"  {topic:<16} {top}")
    print(f"  -> {mpath}")


LAB_KEYS = {
    "group-pcb": r"pcb.*(rule|design|mill|production)|electronics\s*(design|production)",
    "group-cutting": r"computer[- ]controlled\s*cutting|laser|kerf|vinyl",
    "group-3dp": r"3d\s*(scanning|printing)|print",
    "group-cnc": r"computer[- ]controlled\s*machining|cnc|milling",
    "group-mech": r"mechanical\s*design|machine\s*design",
    "group-any": r"group",
}


def scan_labs(year: int, cache: Path, max_per_key: int, workers: int, delay: float,
              out: Path) -> None:
    labs = sorted({r["lab"] for r in load_jsonl(HARVEST / f"manifest-{year}.jsonl")})
    jobs: list[tuple[str, str, str]] = []
    for lab in labs:
        base = f"{BASE}/{year}/labs/{lab}/"
        status, h = fetch(base, cache, delay=delay)
        if status != 200:
            continue
        for url, text in links_of(h, base):
            probe = (text + " " + url).lower()
            if not url.startswith(BASE) or "/students/" in url:
                continue
            for k, pat in LAB_KEYS.items():
                if re.search(pat, probe, re.I):
                    jobs.append((lab, k, url.split("#")[0]))
                    break
    seen, uniq = set(), []
    for lab, k, u in jobs:
        if u in seen:
            continue
        seen.add(u)
        uniq.append((lab, k, u))
    uniq = uniq[: max_per_key * len(labs) * 6]
    print(f"labs {year}: {len(labs)} labs, {len(uniq)} candidate pages")

    def work(job):
        lab, k, u = job
        status, h = fetch(u, cache, delay=delay)
        text = html_to_text(h) if status == 200 else ""
        return {
            "year": year, "lab": lab, "student": f"[lab:{lab}]", "key": k, "url": u,
            "http": status, "signals": signals_of(h) if status == 200 else {},
            "domains": {d: len(p.findall(text)) for d, p in DOMAINS.items()},
            "is_highlight": False, "text": text,
        }

    results = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(work, uniq):
            results.append(res)
    out.parent.mkdir(parents=True, exist_ok=True)
    save_jsonl(out, results)
    ok = [r for r in results if r["http"] == 200]
    print(f"labs {year}: {len(ok)}/{len(results)} OK -> {out}")
    ranked = sorted(ok, key=lambda r: -r["signals"].get("measure_hits", 0))
    for r in ranked[:25]:
        s = r["signals"]
        print(f"{r['lab']:<16}{r['key']:<14} w={s.get('words',0):>5} meas={s.get('measure_hits',0):>4} "
              f"fail={s.get('fail_hits',0):>3} {r['url']}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", default=str(DEFAULT_CACHE))
    sub = ap.add_subparsers(dest="cmd", required=True)

    m = sub.add_parser("manifest")
    m.add_argument("years", nargs="+", type=int)

    p = sub.add_parser("probe")
    p.add_argument("year", type=int)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--delay", type=float, default=1.0)
    p.add_argument("--limit", type=int, default=None)

    f = sub.add_parser("fetch")
    f.add_argument("--urls", nargs="*", default=[])
    f.add_argument("--from-probe", type=int, default=None,
                   help="year: fetch key pages of students listed in --students-file")
    f.add_argument("--students-file", default=None)
    f.add_argument("--keys", nargs="*", default=list(KEY_PAGE_PATTERNS))
    f.add_argument("--workers", type=int, default=3)
    f.add_argument("--delay", type=float, default=1.0)
    f.add_argument("--out", default=None, help="write JSONL with url+signals+text")

    t = sub.add_parser("text")
    t.add_argument("url")
    t.add_argument("--max-chars", type=int, default=20000)

    s = sub.add_parser("scan", help="fetch key pages of a year's students into cache")
    s.add_argument("year", type=int)
    s.add_argument("--keys", nargs="*", default=DEFAULT_SCAN_KEYS)
    s.add_argument("--max-per-key", type=int, default=1)
    s.add_argument("--require-key", default=None,
                   help="only students whose index links this key page (e.g. system-integration)")
    s.add_argument("--workers", type=int, default=3)
    s.add_argument("--delay", type=float, default=1.0)
    s.add_argument("--out", default=None)

    sn = sub.add_parser("snippets", help="keyword context snippets from a scan file")
    sn.add_argument("--pages", required=True)
    sn.add_argument("--domains", nargs="*", default=list(DOMAINS))
    sn.add_argument("--min-words", type=int, default=300)
    sn.add_argument("--max-per-page", type=int, default=3)
    sn.add_argument("--context", type=int, default=160)
    sn.add_argument("--only", default=None, help="substring filter on lab/student")
    sn.add_argument("--students-file", default=None,
                    help="file with one lab/student (or student) per line")
    sn.add_argument("--out", default=None)

    lb = sub.add_parser("labs", help="fetch lab-level group assignment pages")
    lb.add_argument("year", type=int)
    lb.add_argument("--max-per-key", type=int, default=2)
    lb.add_argument("--workers", type=int, default=3)
    lb.add_argument("--delay", type=float, default=1.0)
    lb.add_argument("--out", default=None)

    tr = sub.add_parser("triage", help="Stage 1 scoring from fetched page signals")
    tr.add_argument("year", type=int)
    tr.add_argument("--pages", default=None)

    a = ap.parse_args()
    cache = Path(a.cache).expanduser()

    if a.cmd == "manifest":
        for y in a.years:
            build_manifest(y, cache)
        return 0

    if a.cmd == "probe":
        probe_year(a.year, cache, a.workers, a.delay, a.limit)
        return 0

    if a.cmd == "fetch":
        urls = list(a.urls)
        if a.from_probe and a.students_file:
            wanted = {l.strip() for l in Path(a.students_file).read_text().splitlines() if l.strip()}
            for row in load_jsonl(HARVEST / f"probe-{a.from_probe}.jsonl"):
                ident = f"{row['lab']}/{row['student']}"
                if ident in wanted or row["student"] in wanted:
                    for k in a.keys:
                        urls.extend(row["key_pages"].get(k, [])[:2])
        urls = list(dict.fromkeys(urls))
        print(f"fetching {len(urls)} urls")
        res = fetch_pages(urls, cache, a.workers, a.delay)
        out = Path(a.out) if a.out else cache / "last-fetch.jsonl"
        save_jsonl(out, res)
        for r in res:
            s = r["signals"]
            print(f"{r['http']} words={s.get('words', 0):>6} meas={s.get('measure_hits', 0):>4} "
                  f"fail={s.get('fail_hits', 0):>3} src={s.get('source_file_hits', 0):>3} {r['url']}")
        print(f"-> {out}")
        return 0

    if a.cmd == "text":
        status, h = fetch(a.url, cache)
        if status != 200:
            print(f"HTTP {status} {a.url}", file=sys.stderr)
            return 1
        print(html_to_text(h)[: a.max_chars])
        return 0

    if a.cmd == "scan":
        out = Path(a.out) if a.out else cache / f"pages-{a.year}.jsonl"
        scan_year(a.year, cache, a.keys, a.max_per_key, a.require_key,
                  a.workers, a.delay, out)
        return 0

    if a.cmd == "snippets":
        st = None
        if a.students_file:
            st = {l.strip() for l in Path(a.students_file).read_text().splitlines() if l.strip()}
        snippets(Path(a.pages), a.domains, a.min_words, a.max_per_page,
                 a.context, Path(a.out) if a.out else None, a.only, st)
        return 0

    if a.cmd == "labs":
        out = Path(a.out) if a.out else cache / f"labs-{a.year}.jsonl"
        scan_labs(a.year, cache, a.max_per_key, a.workers, a.delay, out)
        return 0

    if a.cmd == "triage":
        pages = Path(a.pages) if a.pages else cache / f"pages-{a.year}.jsonl"
        triage_year(a.year, cache, pages)
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
