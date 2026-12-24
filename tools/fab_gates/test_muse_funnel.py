#!/usr/bin/env python3
"""Unit tests for tools/fab_gates/muse_funnel.py (PRD v0.4 · Gate D)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.fab_gates.muse_funnel import FunnelMetrics, evaluate_benchmark_cohort, evaluate_muse_funnel  # noqa: E402


class TestMuseFunnel(unittest.TestCase):
    def test_clean_case_scores_100(self) -> None:
        res = evaluate_muse_funnel(FunnelMetrics(case_id="desk-break-semaphore"))
        self.assertEqual(res["funnel_a"]["status"], "PASS")
        self.assertEqual(res["funnel_b"]["status"], "PASS")
        self.assertEqual(res["overall_score"], 100.0)

    def test_funnel_a_failure_strictly_zeroes_downstream_score(self) -> None:
        res = evaluate_muse_funnel(FunnelMetrics(case_id="bad-topo", open_edges=4, silhouette_iou=0.98))
        self.assertEqual(res["funnel_a"]["status"], "FAIL")
        self.assertEqual(res["funnel_b"]["status"], "VETOED_BY_A")
        self.assertEqual(res["funnel_c"]["score"], 0.0)
        self.assertEqual(res["overall_score"], 0.0)

    def test_funnel_b_failure_strictly_zeroes_funnel_c(self) -> None:
        res = evaluate_muse_funnel(FunnelMetrics(case_id="bad-dfm", cots_port_status="FAIL"))
        self.assertEqual(res["funnel_a"]["status"], "PASS")
        self.assertEqual(res["funnel_b"]["status"], "FAIL")
        self.assertEqual(res["funnel_c"]["score"], 0.0)
        self.assertEqual(res["overall_score"], 0.0)

    def test_cohort_aggregation(self) -> None:
        cohort = evaluate_benchmark_cohort([
            FunnelMetrics(case_id="c1"),
            FunnelMetrics(case_id="c2", min_wall_status="FAIL"),
        ])
        self.assertEqual(cohort["count"], 2)
        self.assertEqual(cohort["funnel_a_pass_pct"], 100.0)
        self.assertEqual(cohort["funnel_b_pass_pct"], 50.0)
        self.assertEqual(cohort["mean_overall_score"], 50.0)


if __name__ == "__main__":
    unittest.main()
