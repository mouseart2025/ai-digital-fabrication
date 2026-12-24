# Adversarial Negative-Case Regression Fixtures (PRD v0.4 · Gate B)

This directory defines the **read-only adversarial benchmark contract** for `tools/fab_gates/` (see `docs/PRD-v0.4-l1-l2-l3-ssot-and-verification.md` Section 4.1).

## Core Policy (FunCAD-Harness Anti-Weakening Rule)
- **Never weaken assertions** in `tools/fab_gates/test_adversarial_gates.py` to make a gate pass.
- Every physical failure recorded in `log/pitfalls.yaml` should add a corresponding negative case here so known bad geometries maintain a **0% false-negative (leak) rate** while valid sharp-corner/chamfer geometries maintain a **0% false-positive rate**.

## Gate B Coverage
- `NEG-PORT-01`: USB-C center 5 rays clear, `14.0 × 8.2 mm` overmold corners at `0.2 mm` inset hit shell → `COTS-PORT-01` **FAIL**.
- `NEG-PORT-02`: Grove Shield `+Z` port hits top plate at `11.8 mm < 16.0 mm` → `COTS-PORT-01` **FAIL**.
- `NEG-WALL-01`: Sloped shell with nominal `2.4 mm` XY parameter but true normal wall `< 0.8 mm` (FAIL) / `1.05 mm` (WARN) → `MIN_WALL_THICKNESS` **FAIL / WARN**.
- `POS-WALL-01`: Valid `2.6 mm` hollow box with `90°` sharp corners and `1.5 mm` outer chamfers → `MIN_WALL_THICKNESS` **PASS** (0 false positives).
- `NEG-TWIN-01`: SKU `104020208` (`40 × 20 × 11.5 mm`) YAML bound to generic `27.3 × 27.8 × 4.0 mm` `.glb` → `validate_catalog` **FAIL** (`TWIN-SKU-01` / `TWIN-BBOX-01`).
- `LIC-IMG3D-01`: `image_to_3d` open-weights license compliance guard (`TRELLIS.2` MIT clean vs `Hunyuan3D` / `PartField` / `RMBG-1.4` warnings).

## Gate C Coverage
- `NEG-ISLAND-01`: Unknown island kind flagged `unverified_island`; un-cut sloped wall fails viewing-frustum aperture probe (`occluded_rays > 0`).
- `NEG-DAG-01`: Appearance-only edit (`appearance.color`) cache-hits `pcb`/`firmware` and recomputes only `concept_render` + `cockpit`.
- `NEG-DAG-02`: Geometry parameter edit (`corner_radius_mm`) automatically marks verified `e3_record` as `stale`; raw B-Rep `face_*` reference rejected by `DATUM-02`.
- `NEG-BOOL-01`: `SingleSessionBooleanCompiler` cutout produces watertight 1-component STL (`open_edges == 0`, `non_manifold_edges == 0`) and passes aperture probe.

## Gate D Coverage
- `NEG-CAL-01`: ISO/ASTM 52902 calibration coupon STL is watertight, 2-manifold, 1-component, `~4 g`; out-of-spec bridge sag (`> 2%`) or overhang droop (`> 0.5 mm`) triggers `CAL-BRIDGE-01` / `CAL-OVERHANG-01` WARN.
- `NEG-E3-01`: Incomplete 7-step E3 physical record (`< 20` connector cycles) or mismatched `geometry_sha256` (`stale`) strictly blocks `Tier 4 · 实物实证`.
- `NEG-FUNNEL-01`: MUSE 3-tier funnel strictly zeroes Funnel C score (`0.0`) whenever Funnel A (topology) or Funnel B (DFM/SSOT) fails.
