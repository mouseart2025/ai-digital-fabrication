#!/usr/bin/env python3
"""Fast (<50ms) pure-Python CLI & library for Stage 0 AI-Ready module discovery (PRD v0.5 · Gate B).

Usage:
    python3 scripts/query_catalog.py --need "fall_detection,epaper,battery" --mode cots-modular --profile general --top 10
    python3 scripts/query_catalog.py --need "老人跌倒,墨水屏" --mode cots-modular --top 8
    python3 scripts/query_catalog.py --need "微型蠕动泵" --record-gaps log/catalog-gaps.yaml

Features:
  - Pure stdlib (< 50 ms typical latency, compact < 3 KB JSON output for --top 10).
  - Bilingual (Chinese + English) synonym expansion.
  - 3-tier hit classification: EXACT_CATALOG | COMPATIBLE_ALT | OUT_OF_CATALOG.
  - Ranks by relevance, evidence_level (E3 > E2 > E1 > E0), mode_fit, and 3D model availability.
  - Supports profile filtering (general / edu-aks-v2 / fusion-badge) and custom allowlist files.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INDEX = REPO_ROOT / "catalog" / "capability_index.json"

# Bilingual scenario synonym map -> canonical capability/keyword expansions
SYNONYMS: dict[str, tuple[str, ...]] = {
    "跌倒": ("fall_detection", "mmwave", "mr60fda2", "radar"),
    "老人": ("fall_detection", "elderly_care", "breathing", "mmwave"),
    "呼吸": ("breathing", "heartbeat", "vital_signs", "mr60bha2"),
    "心率": ("heartbeat", "breathing", "vital_signs", "mr60bha2"),
    "睡眠": ("sleep_monitor", "breathing", "mr60bha2"),
    "存在": ("presence", "human_detection", "mmwave", "mr24hpc1"),
    "墨水屏": ("epaper", "eink", "low_power_display"),
    "电子纸": ("epaper", "eink"),
    "屏幕": ("display", "oled", "screen"),
    "圆屏": ("round_screen", "round-display-xiao", "touchscreen"),
    "浇花": ("water_pump", "soil_moisture", "irrigation", "cjwp12"),
    "水泵": ("water_pump", "pump", "cjwp12"),
    "土壤": ("soil_moisture", "soil", "moisture"),
    "花盆": ("soil_moisture", "water_pump", "plant_care"),
    "温湿度": ("temp_humidity", "dht20", "temperature", "humidity"),
    "二氧化碳": ("co2", "scd41", "air_quality"),
    "空气质量": ("air_quality", "co2", "scd41", "voc"),
    "舵机": ("servo", "actuator", "bus_servo"),
    "总线舵机": ("bus_servo", "scs0009", "servo_driver"),
    "继电器": ("relay", "high_power_switch"),
    "灯环": ("ring_light", "rgb_led", "grove-rgb-led-ring"),
    "氛围灯": ("ambient_light", "rgb_led", "led"),
    "语音": ("voice_assistant", "respeaker", "mic_array", "voice"),
    "麦克风": ("mic", "mic_array", "respeaker", "sound"),
    "视觉": ("ai_vision", "camera", "vision-ai"),
    "摄像头": ("camera", "ai_vision", "ov5640"),
    "测距": ("distance", "tof", "vl53l0x", "ultrasonic"),
    "电池": ("battery", "battery_charger", "ultra_low_power", "xiao-nrf52840-sense", "grove-shield-xiao"),
    "低功耗": ("ultra_low_power", "epaper", "battery", "nrf52840"),
    "免焊": ("solderless", "grove_shield", "grove-shield-xiao"),
    "教学": ("edu_kit", "beginner-kit", "lotus", "solderless"),
    "主控": ("mcu", "xiao", "wifi", "ble"),
    "fall_detection": ("fall_detection", "mr60fda2", "mmwave"),
    "epaper": ("epaper", "eink"),
    "battery": ("battery", "battery_charger", "ultra_low_power", "lipo"),
    "water_pump": ("water_pump", "cjwp12", "pump"),
    "soil_moisture": ("soil_moisture", "moisture"),
    "temp_humidity": ("temp_humidity", "dht20", "sht"),
}

# Explicit out-of-catalog hardware patterns that must never be faked with a mismatched SKU
STRICT_OOC_PATTERNS: tuple[tuple[str, str], ...] = (
    ("蠕动泵", "库内仅有 5V 隔膜水泵 (cjwp12-pump-kit)，无精密定量蠕动泵，请按库外器件外购并实测尺寸建档"),
    ("peristaltic", "Catalog only has 5V diaphragm pump (cjwp12-pump-kit), no peristaltic dosing pump"),
    ("激光雷达", "库内无 2D/3D 旋转激光雷达，仅有单点 ToF 测距 (grove-vl53l0x-tof) 与毫米波雷达"),
    ("rplidar", "No scanning 2D LiDAR in catalog"),
    ("步进电机", "库内暂无 NEMA17 等标准步进电机实模，仅含舵机与直流/总线舵机驱动"),
    ("nema17", "No NEMA17 stepper motor in catalog"),
    ("热成像", "库内暂无红外热成像传感器 (如 MLX90640)，需走库外研究协议补录"),
    ("mlx90640", "MLX90640 thermal camera is not in catalog"),
    ("指纹", "库内暂无光学/电容指纹识别模组，需走库外研究协议补录"),
    ("fingerprint", "Fingerprint sensor is not in catalog"),
)


def _split_needs(need_expr: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"[,，;；/+]+", need_expr) if p.strip()]
    return parts or ([need_expr.strip()] if need_expr.strip() else [])


def _expand_terms(need: str) -> list[str]:
    low = need.lower().strip()
    terms: list[str] = []
    # Base tokens
    for tok in re.findall(r"[a-z0-9_\-]+|[\u4e00-\u9fff]{2,}", low):
        if tok not in terms:
            terms.append(tok)
    # Synonym expansion (both exact and substring for Chinese phrases)
    for k, exps in SYNONYMS.items():
        if k == low or k in low:
            for e in exps:
                if e not in terms:
                    terms.append(e)
    return terms


def _load_allowlist(path: str | None) -> set[str] | None:
    if not path:
        return None
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Allowlist file not found: {path}")
    text = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".json":
        data = json.loads(text)
        if isinstance(data, list):
            return {str(x).strip() for x in data}
        if isinstance(data, dict):
            return {str(x).strip() for x in (data.get("allowlist") or data.get("ids") or [])}
    return {line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")}


def _resolve_profile(profiles: dict[str, Any], profile: str) -> dict[str, Any]:
    if isinstance(profiles, dict) and profile in profiles and isinstance(profiles[profile], dict):
        return profiles[profile]
    p = Path(profile)
    if p.is_file():
        raw = p.read_text(encoding="utf-8")
        if p.suffix.lower() == ".json":
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        import yaml
        data = yaml.safe_load(raw)
        return data if isinstance(data, dict) else {}
    return {}


def _filter_modules(
    modules: list[dict[str, Any]],
    prof: dict[str, Any],
    allowlist: set[str] | None,
) -> list[dict[str, Any]]:
    allow_cats = set(prof.get("allow_categories") or []) if isinstance(prof, dict) else set()
    allow_slugs = set(prof.get("allow_slugs") or []) if isinstance(prof, dict) else set()
    exclude_slugs = set(prof.get("exclude_slugs") or []) if isinstance(prof, dict) else set()
    require_solderless = bool(prof.get("require_solderless", False)) if isinstance(prof, dict) else False
    out: list[dict[str, Any]] = []
    for m in modules:
        mid = m["id"]
        if allowlist is not None and mid not in allowlist:
            continue
        if allow_slugs and mid not in allow_slugs:
            continue
        if mid in exclude_slugs:
            continue
        if allow_cats and m.get("category") not in allow_cats:
            continue
        if require_solderless:
            mfit = m.get("mode_fit") or []
            if mfit and "cots-modular" not in mfit:
                continue
        out.append(m)
    return out


def _score_module(mod: dict[str, Any], terms: list[str], mode: str) -> tuple[float, list[str]]:
    cid = mod["id"].lower()
    name = mod["name"].lower()
    domain = str(mod.get("domain") or "").lower()
    caps = {str(c).lower() for c in (mod.get("capabilities") or [])}
    kws = {str(k).lower() for k in (mod.get("keywords") or [])}

    score = 0.0
    matched: list[str] = []
    for t in terms:
        if t == cid or t in caps:
            score += 12.0
            matched.append(t)
        elif t in kws:
            score += 8.0
            matched.append(t)
        elif t in cid or t in domain:
            score += 6.0
            matched.append(t)
        elif t in name:
            score += 4.0
            matched.append(t)

    if score <= 0.0:
        return 0.0, []

    # Evidence bonus (E3 > E2 > E1 > E0)
    score += float(mod.get("evidence_rank", 1)) * 2.2
    # 3D model availability bonus
    if mod.get("has_3d_model"):
        score += 2.5
    # Curated flagship slight boost
    if mod.get("curated"):
        score += 1.5
    # Mode fit bonus
    if mode and mode in (mod.get("mode_fit") or []):
        score += 3.0
    elif mode:
        score -= 2.0

    return round(score, 2), matched


def query_catalog(
    need: str,
    mode: str | None = None,
    profile: str = "general",
    top: int = 10,
    index_path: Path = DEFAULT_INDEX,
    allowlist_path: str | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    idx = json.loads(index_path.read_text(encoding="utf-8"))
    prof = _resolve_profile(idx.get("profiles", {}), profile)
    eff_mode = mode or str(prof.get("default_hardware_mode") or "cots-modular")
    modules = _filter_modules(
        idx.get("modules", []),
        prof,
        _load_allowlist(allowlist_path),
    )
    mode = eff_mode

    needs = _split_needs(need)
    per_need: list[dict[str, Any]] = []
    global_best: dict[str, dict[str, Any]] = {}
    out_of_catalog: list[dict[str, Any]] = []

    for n in needs:
        low_n = n.lower()
        ooc_reason = None
        for pat, reason in STRICT_OOC_PATTERNS:
            if pat in low_n:
                ooc_reason = reason
                break

        terms = _expand_terms(n)
        scored: list[tuple[float, dict[str, Any], list[str]]] = []
        for m in modules:
            sc, mt = _score_module(m, terms, mode)
            if sc > 0:
                scored.append((sc, m, mt))
        scored.sort(key=lambda x: (-x[0], -x[1].get("evidence_rank", 0), x[1]["id"]))

        if ooc_reason is not None or not scored:
            match_tier = "OUT_OF_CATALOG"
            out_of_catalog.append({
                "need": n,
                "reason": ooc_reason or f"库内未检索到与 '{n}' 匹配的已验证器件，请按 RESEARCH-PROTOCOL.md 外购建档",
            })
            best_ids = []
        else:
            top_sc = scored[0][0]
            match_tier = "EXACT_CATALOG" if top_sc >= 14.0 else "COMPATIBLE_ALT"
            best_ids = [m["id"] for _, m, _ in scored[:3]]
            per_need_cap = max(2, math.ceil(top / max(1, len(needs))))
            for sc, m, mt in scored[:per_need_cap]:
                prev = global_best.get(m["id"])
                if prev is None or sc > prev["score"]:
                    ev_short = str(m["evidence_level"]).split("_")[0] if m.get("evidence_level") else "E1"
                    item: dict[str, Any] = {
                        "id": m["id"],
                        "sku": m["sku"],
                        "ev": ev_short,
                        "3d": m["has_3d_model"],
                        "bbox": m["bbox_zup_mm"],
                        "bus": m["bus"],
                        "tier": match_tier,
                        "for": n,
                        "score": sc,
                    }
                    if m.get("reason"):
                        item["note"] = m["reason"][:36]
                    global_best[m["id"]] = item

        per_need.append({
            "need": n,
            "match_tier": match_tier,
            "top_ids": best_ids,
        })

    ranked = sorted(global_best.values(), key=lambda x: (-x["score"], x["id"]))[:top]
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    res_payload: dict[str, Any] = {
        "query": need,
        "mode": mode,
        "profile": profile,
        "latency_ms": elapsed_ms,
        "needs": per_need,
        "results": ranked,
        "out_of_catalog": out_of_catalog,
    }
    if prof and profile != "general":
        res_payload["profile_meta"] = {
            "downstream_consumer": prof.get("downstream_consumer", ""),
            "default_hardware_mode": prof.get("default_hardware_mode", "cots-modular"),
            "allowed_hardware_modes": prof.get("allowed_hardware_modes", ["cots-modular", "hybrid-carrier", "custom-pcb"]),
            "require_solderless": bool(prof.get("require_solderless", False)),
        }
    return res_payload


def record_catalog_gaps(gaps: list[dict[str, Any]], gap_file: Path, context: str = "") -> None:
    if not gaps:
        return
    gap_file.parent.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    existing = gap_file.read_text(encoding="utf-8") if gap_file.exists() else "schema: fab-catalog-gaps/v1\ngaps:\n"
    additions: list[str] = []
    for g in gaps:
        need = str(g["need"]).replace('"', "'")
        reason = str(g["reason"]).replace('"', "'")
        if f'need: "{need}"' in existing:
            continue
        additions.append(
            f'  - need: "{need}"\n'
            f'    status: OUT_OF_CATALOG\n'
            f'    date: "{today}"\n'
            f'    context: "{context}"\n'
            f'    reason: "{reason}"\n'
        )
    if additions:
        gap_file.write_text(existing + "".join(additions), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Stage 0 fast hardware catalog query (<50ms, <3KB JSON)")
    parser.add_argument("--need", required=True, help="Comma-separated or natural language capability needs")
    parser.add_argument("--mode", default=None, choices=["cots-modular", "hybrid-carrier", "custom-pcb"], help="Hardware mode (defaults to profile's default_hardware_mode)")
    parser.add_argument("--profile", default="general", help="Catalog profile name (general, edu-aks-v2, fusion-badge) or path to a profile YAML/JSON")
    parser.add_argument("--allowlist", default=None, help="Optional newline/JSON allowlist file of module IDs")
    parser.add_argument("--top", type=int, default=10, help="Max results to return (default 10)")
    parser.add_argument("--index", default=str(DEFAULT_INDEX))
    parser.add_argument("--record-gaps", default=None, help="Optional path to log/catalog-gaps.yaml for OUT_OF_CATALOG needs")
    args = parser.parse_args()

    res = query_catalog(
        need=args.need,
        mode=args.mode,
        profile=args.profile,
        top=args.top,
        index_path=Path(args.index),
        allowlist_path=args.allowlist,
    )
    if args.record_gaps and res["out_of_catalog"]:
        record_catalog_gaps(res["out_of_catalog"], Path(args.record_gaps), context=args.need)
    print(json.dumps(res, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
