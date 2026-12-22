---
name: sculta-cli
description: Optional FabLab-Full adapter for analytic B-Rep STEP/3MF CAD generation via external Sculta CLI (`--unit mm --strict`), delegating to `tools/fab_cad/sculta_bridge.py` with GPL-3.0 subprocess isolation.
---

# Sculta CLI (Analytic B-Rep STEP / 3MF) Adapter

Use this optional adapter when a project needs **analytic B-Rep STEP files** (exact cylinders, cones, fillets for CNC machining or downstream SolidWorks/Fusion360 exchange) in addition to watertight FDM STLs.

## 1. Probe & Fallback First
Always probe local `sculta` availability first:

```bash
python3 tools/adapters/sculta_cli/bridge.py --probe --json
```

- **License & Isolation**: `sculta` is GPL-3.0-or-later and MUST run strictly out-of-process via `subprocess.run`. Zero Sculta source code or WASM binaries are vendored in this repository.
- **Graceful Fallback**: If `sculta` is not installed, `ScultaAdapterBridge.eval_file()` returns `source: "fallback_manifold_csg"` and directs the workflow to `tools/fab_cad/primitives.py + manifold3d`.

## 2. Hard Guardrails (from EXP-0103)
- Always locks `units("mm")` + `--unit mm` (prevents default-metre 1000× scaling errors).
- Defaults to `--strict` so approximate booleans fail fast instead of silently shifting parts.
- Exporting files via `--out` requires explicit `--allow-write` (`allow_write=True`).
- Every exported print STL MUST still pass `tools/fab_gates/dfm_gate.py` and `tools/fab_gates/assembly_gate.py`.

## References
- Core subprocess bridge: `tools/fab_cad/sculta_bridge.py`
- Empirical benchmark: `research/RES-0018-sculta-rust-cad-evaluation.md`
