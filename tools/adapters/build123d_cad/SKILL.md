# build123d_cad — Optional OpenCASCADE B-Rep CAD Adapter

- **Domain**: Parametric 3D B-Rep CAD (`cad.brep_shell`, `cad.step_export`, `cad.fillet_chamfer`)
- **License / Isolation**: `Apache-2.0` / `in-process`
- **Workshop Profile**: `fablab-full`
- **Automatic Fallback**: `tools/fab_cad/massing_shell_engine.py` (`manifold3d` exact CSG → zero-dep pure-Python SDF)

## When to Use
Use via `tools/fab_cad/massing_shell_engine.py` (`backend="auto"`):
- When `build123d` (OCCT) is installed, Stage 1 `design/massing-spec.json` compiles into real B-Rep shells with smooth edge fillets/chamfers, lightweight `.stl` (~5–15k triangles), and industrial `.step` files ready for Fusion 360 / SolidWorks / CNC.
- When `build123d` is not installed, the engine transparently degrades to `manifold3d` (exact mesh CSG) or pure-Python NumPy SDF with zero workflow interruption.

## Install (Optional)
```bash
pip install build123d
```
