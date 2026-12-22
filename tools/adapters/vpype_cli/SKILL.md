---
name: vpype-cli
description: Optional FabLab-Full adapter for 2D laser/plotter SVG path optimization (`linemerge` + `linesort`) via vpype CLI, with read-only dry-run defaults and pure-Python SVG audit fallback.
---

# vpype 2D Laser & Plotter Path Optimizer Adapter

Use this optional adapter after generating laser-cutting SVGs (`tools/fab_cad/laser_primitives.py`) to merge overlapping double-cut edges (`linemerge`) and reorder cuts to minimize laser-head travel (`linesort`).

## 1. Probe & Fallback First
Always probe local `vpype` availability first:

```bash
python3 tools/adapters/vpype_cli/bridge.py --probe --json
```

- **Binary & Isolation**: Runs `vpype` (MIT) strictly out-of-process via `subprocess.run`. Custom binary override via `VPYPE_BIN`. Never install GPL-licensed `vpype-gscrib` plugins into this MIT toolchain.
- **Graceful Fallback**: If `vpype` is not installed, `VpypeBridge.optimize_svg()` returns `source: "fallback_svg_audit"` with pure-Python SVG element counts and keeps `tools/fab_cad/laser_primitives.py` SVGs unblocked.

## 2. Read-Only Dry-Run vs. Workspace Write
Preview element reduction in an isolated temp directory (default read-only):

```bash
python3 tools/adapters/vpype_cli/bridge.py --optimize design/laser/enclosure.svg --json
```

Write the optimized SVG to the workspace only with explicit `--allow-write`:

```bash
python3 tools/adapters/vpype_cli/bridge.py --optimize design/laser/enclosure.svg --out design/laser/enclosure-opt.svg --allow-write --json
```

## References
- Adapter contract: `tools/adapters/README.md`
- Laser primitives: `tools/fab_cad/laser_primitives.py`
