#!/usr/bin/env python3
"""E3 7-Step Physical Acceptance Protocol & First-Print Assembly Success Rate (PRD v0.4 · Gate D).

Implements the 7 objective physical acceptance actions required to promote a project from
Tier 2/3 to `Tier 4 · 实物实证 (E3)` and tracks the North Star metric:
  First-Print Assembly Success Rate (FPASR >= 90%).

Never grants Tier 4 if ANY of the 7 checks fails or if `geometry_sha256` does not match
the active SSOT revision (prevents silent stale E3 claims).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class E3AcceptanceInput:
    project_id: str
    ssot_revision: int
    geometry_sha256: str
    printer: str
    material: str
    # 1. Calibration coupon bound
    printer_profile_bound: bool = False
    # 2. Overhang droop <= 0.5 mm & bridge sag <= 2.0% span
    overhang_droop_mm: float = 0.0
    bridge_sag_pct: float = 0.0
    # 3. Fasteners & snap-fits assemble with zero drilling/reaming/filing
    fastener_zero_reaming: bool = False
    # 4. Real molded USB-C & Grove cables survive >= 20 plug/unplug cycles
    connector_cycles_tested: int = 0
    connector_binding_or_cracking: bool = False
    # 5. Functional islands (OLED unobstructed/unstressed, buttons rebound, vents/buzzer clear)
    functional_islands_passed: bool = False
    # 6. Serviceability access (all electronics reachable via specified panel/lid count)
    serviceability_passed: bool = False
    # 7. Caliper measurements recorded
    measurements: list[dict[str, Any]] = field(default_factory=list)
    first_print_success: bool = False
    notes: str = ""


def evaluate_e3_acceptance(
    inp: E3AcceptanceInput,
    *,
    expected_geometry_sha256: str | None = None,
) -> dict[str, Any]:
    """Evaluate all 7 PRD v0.4 Section 4.3 physical acceptance actions."""
    checks: list[dict[str, Any]] = []

    def _add(cid: str, title: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "title": title, "status": "PASS" if ok else "FAIL", "detail": detail})

    # 1. Calibration coupon
    _add(
        "E3-01",
        "ISO/ASTM 52902 校准试片绑定",
        bool(inp.printer_profile_bound),
        "已绑定实测 printer_profile.json" if inp.printer_profile_bound else "未绑定 printer_profile.json 校准档案",
    )

    # 2. Overhang & bridge deformation
    deform_ok = inp.overhang_droop_mm <= 0.5 and inp.bridge_sag_pct <= 2.0
    _add(
        "E3-02",
        "悬垂与桥接形变达标",
        deform_ok,
        f"悬垂塌陷 {inp.overhang_droop_mm:.2f} mm (<=0.50), 桥接下垂 {inp.bridge_sag_pct:.2f}% (<=2.0%)",
    )

    # 3. Fastener zero-reaming
    _add(
        "E3-03",
        "紧固件零扩孔装配",
        bool(inp.fastener_zero_reaming),
        "所有螺钉/热熔螺母/承插口免扩孔免锉修顺畅装入" if inp.fastener_zero_reaming else "需扩孔或修磨，未通过零返工标准",
    )

    # 4. Connector 20x cycle
    conn_ok = inp.connector_cycles_tested >= 20 and not inp.connector_binding_or_cracking
    _add(
        "E3-04",
        "插头 20 次实插拔测试",
        conn_ok,
        f"实测 {inp.connector_cycles_tested} 次插拔（要求 >=20），别劲/开裂={inp.connector_binding_or_cracking}",
    )

    # 5. Functional islands
    _add(
        "E3-05",
        "交互功能岛实测",
        bool(inp.functional_islands_passed),
        "OLED 无遮挡无压屏、按键回弹顺畅、通风/音孔导通" if inp.functional_islands_passed else "功能岛存在遮挡、压屏或卡滞",
    )

    # 6. Serviceability
    _add(
        "E3-06",
        "拆装可维护性",
        bool(inp.serviceability_passed),
        "拆下约定外板/底盖即可接触全部电子件与接插件" if inp.serviceability_passed else "无法按约定步骤无损接触内部电子件",
    )

    # 7. Caliper measurement & geometry revision binding
    has_meas = bool(inp.measurements)
    hash_match = (expected_geometry_sha256 is None) or (inp.geometry_sha256 == expected_geometry_sha256)
    stale = not hash_match
    _add(
        "E3-07",
        "卡尺回写与几何哈希绑定",
        has_meas and hash_match,
        (
            f"已回写 {len(inp.measurements)} 项卡尺实测且几何哈希一致"
            if (has_meas and hash_match)
            else ("几何哈希已变更，历史 E3 记录过期 (stale)" if stale else "缺少卡尺实测记录")
        ),
    )

    all_passed = all(c["status"] == "PASS" for c in checks)
    return {
        "schema": "fab-e3-acceptance/v1",
        "project_id": inp.project_id,
        "ssot_revision": inp.ssot_revision,
        "geometry_sha256": inp.geometry_sha256,
        "printer": inp.printer,
        "material": inp.material,
        "evaluated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "verified": all_passed,
        "stale": stale,
        "evidence_tier": 4 if all_passed else 2,
        "evidence_label": "Tier 4 · 实物实证" if all_passed else "Tier 2 · 几何仿真（未达 E3）",
        "first_print_success": bool(inp.first_print_success and all_passed),
        "passed_count": sum(1 for c in checks if c["status"] == "PASS"),
        "total_checks": len(checks),
        "checks": checks,
        "measurements": inp.measurements,
        "notes": inp.notes,
    }


def compute_fpasr(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute First-Print Assembly Success Rate (North Star metric, target >= 90%)."""
    total = len(records)
    if total == 0:
        return {"total_builds": 0, "first_print_passed": 0, "fpasr_pct": 0.0, "target_pct": 90.0, "meets_target": False}
    passed = sum(1 for r in records if r.get("verified") and not r.get("stale") and r.get("first_print_success"))
    rate = round((passed / total) * 100.0, 2)
    return {
        "total_builds": total,
        "first_print_passed": passed,
        "fpasr_pct": rate,
        "target_pct": 90.0,
        "meets_target": rate >= 90.0,
    }


def write_e3_record_and_sheet(
    record: dict[str, Any],
    *,
    json_path: Path,
    sheet_path: Path | None = None,
) -> None:
    """Persist `design/e3-caliper-record.json` and optional printable Markdown acceptance sheet."""
    json_path = Path(json_path)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    if sheet_path is not None:
        sheet_path = Path(sheet_path)
        sheet_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            f"# E3 实物打印与首件装配验收单 — {record['project_id']}",
            "",
            f"- **证据等级**：`{record['evidence_label']}`（`verified={record['verified']}`, `stale={record['stale']}`）",
            f"- **SSOT Revision**：`r{record['ssot_revision']}` (`geometry_sha256={record['geometry_sha256'][:12]}`)",
            f"- **打印设备与耗材**：{record['printer']} · {record['material']}",
            f"- **验收通过项**：{record['passed_count']} / {record['total_checks']}",
            "",
            "| 编号 | 物理验收动作 | 状态 | 实测说明 |",
            "|---|---|---|---|",
        ]
        for c in record["checks"]:
            lines.append(f"| `{c['id']}` | {c['title']} | **{c['status']}** | {c['detail']} |")
        sheet_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
