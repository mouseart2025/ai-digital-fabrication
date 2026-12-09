## Summary

Briefly describe what this PR adds, fixes, or updates.

## Checklist

- [ ] Ran `python3 scripts/validate_repo.py` locally with **0 errors and 0 warnings**.
- [ ] All new/modified hardware parts use verified COTS specs from `catalog/seeed-cots/` (no fabricated footprints or pinouts).
- [ ] If touching CAD/PCB/Firmware gates or blind benchmark runs, verified deterministic scores via `scripts/run_shadow_eval.py grade`.
- [ ] **Rule 14 (Knowledge Loop Closure)**: If this PR concludes a project, blind benchmark wave, or tooling upgrade, distilled key lessons into `knowledge/lessons/` (or `knowledge/reviews/`) and updated `knowledge/README.md`.
- [ ] Kept `evals/fab-academy-shadow/runs/` untracked and avoided committing temporary build caches.
