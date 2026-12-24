#!/usr/bin/env python3
"""MUSE-Style Strict 3-Tier Benchmark Funnel Evaluator (PRD v0.4 Section 4.2 · Gate D).

Implements the strict veto-cascade scoring rule:
  - Funnel A (Syntax & Topology — hard veto):
      Watertight (`open_edges == 0`), 2-Manifold (`non_manifold_edges == 0`),
      Single-Component (`connected_components == 1`), Overlap-Free.
      If Funnel A fails -> Funnel B = 0.0, Funnel C = 0.0, overall_score = 0.0.
  - Funnel B (Deterministic DFM & SSOT — hard veto):
      True normal wall thickness not FAIL, COTS port corridor PASS,
      YAML<->GLB digital-twin parity OK, SCH-PCB drift == 0, L2 island apertures clear.
      If Funnel B fails -> Funnel C = 0.0, overall_score = 0.0.
  - Funnel C (Visual Fidelity, Interaction & Speed — 0..100 score):
      Silhouette IoU >= 0.85, H/D error <= 6%, Z-band error <= 3 mm,
      BOM-to-interaction 100% match, Playwright V1-V6 6/6 PASS, CAD P95 < 10 s.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class FunnelMetrics:
    case_id: str
    category: str = "desktop_terminal"
    # Funnel A: Syntax & Topology
    script_ok: bool = True
    open_edges: int = 0
    non_manifold_edges: int = 0
    connected_components: int = 1
    overlap_free: bool = True
    # Funnel B: Deterministic DFM & SSOT
    min_wall_status: str = "PASS"  # PASS | WARN | FAIL
    cots_port_status: str = "PASS"
    twin_parity_ok: bool = True
    sch_pcb_drift_count: int = 0
    island_aperture_ok: bool = True
    # Funnel C: Visual Fidelity, Interaction & Performance
    silhouette_iou: float = 0.90
    hd_error_pct: float = 3.0
    z_band_error_mm: float = 1.5
    bom_interaction_match_ratio: float = 1.0
    playwright_v1_v6_passed: int = 6
    cad_p95_sec: float = 4.0


def evaluate_muse_funnel(m: FunnelMetrics) -> dict[str, Any]:
    """Evaluate a single benchmark case through the strict 3-tier MUSE veto funnel."""
    a_failures: list[str] = []
    if not m.script_ok:
        a_failures.append("script_export_failed")
    if m.open_edges != 0:
        a_failures.append(f"open_edges={m.open_edges}")
    if m.non_manifold_edges != 0:
        a_failures.append(f"non_manifold_edges={m.non_manifold_edges}")
    if m.connected_components != 1:
        a_failures.append(f"connected_components={m.connected_components}")
    if not m.overlap_free:
        a_failures.append("overlap_detected")

    funnel_a_pass = len(a_failures) == 0

    b_failures: list[str] = []
    if str(m.min_wall_status).upper() == "FAIL":
        b_failures.append("min_wall_fail")
    if str(m.cots_port_status).upper() != "PASS":
        b_failures.append(f"cots_port={m.cots_port_status}")
    if not m.twin_parity_ok:
        b_failures.append("twin_parity_mismatch")
    if m.sch_pcb_drift_count != 0:
        b_failures.append(f"sch_pcb_drift={m.sch_pcb_drift_count}")
    if not m.island_aperture_ok:
        b_failures.append("island_aperture_occluded")

    funnel_b_pass = funnel_a_pass and (len(b_failures) == 0)

    # Strict veto cascade: if A or B fails, downstream score is strictly 0.0
    c_breakdown = {
        "silhouette_iou": 20.0 if m.silhouette_iou >= 0.85 else round(20.0 * max(0.0, m.silhouette_iou / 0.85), 2),
        "hd_error_pct": 15.0 if m.hd_error_pct <= 6.0 else 0.0,
        "z_band_error_mm": 15.0 if m.z_band_error_mm <= 3.0 else 0.0,
        "bom_interaction_match": 20.0 if m.bom_interaction_match_ratio >= 1.0 else 0.0,
        "playwright_v1_v6": round(20.0 * max(0, min(6, m.playwright_v1_v6_passed)) / 6.0, 2),
        "cad_p95_speed": 10.0 if m.cad_p95_sec < 10.0 else 0.0,
    }
    raw_c = round(sum(c_breakdown.values()), 2)
    funnel_c_score = raw_c if funnel_b_pass else 0.0

    return {
        "schema": "fab-muse-funnel/v1",
        "case_id": m.case_id,
        "category": m.category,
        "funnel_a": {"status": "PASS" if funnel_a_pass else "FAIL", "failures": a_failures},
        "funnel_b": {
            "status": "PASS" if funnel_b_pass else ("VETOED_BY_A" if not funnel_a_pass else "FAIL"),
            "failures": b_failures,
        },
        "funnel_c": {
            "score": funnel_c_score,
            "raw_score_before_veto": raw_c,
            "breakdown": c_breakdown,
        },
        "overall_score": funnel_c_score,
    }


def evaluate_benchmark_cohort(cases: list[FunnelMetrics]) -> dict[str, Any]:
    """Aggregate MUSE 3-tier funnel results across a golden benchmark cohort."""
    results = [evaluate_muse_funnel(c) for c in cases]
    n = len(results)
    if n == 0:
        return {"count": 0, "funnel_a_pass_pct": 0.0, "funnel_b_pass_pct": 0.0, "mean_overall_score": 0.0, "cases": []}
    a_pass = sum(1 for r in results if r["funnel_a"]["status"] == "PASS")
    b_pass = sum(1 for r in results if r["funnel_b"]["status"] == "PASS")
    mean_score = round(sum(r["overall_score"] for r in results) / n, 2)
    return {
        "count": n,
        "funnel_a_pass_pct": round((a_pass / n) * 100.0, 2),
        "funnel_b_pass_pct": round((b_pass / n) * 100.0, 2),
        "mean_overall_score": mean_score,
        "cases": results,
    }
