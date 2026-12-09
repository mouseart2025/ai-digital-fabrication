# `tools/fab_cad/`｜参数化机械 CAD 工具集（v0.6）

本目录提供面向 AI Agent 与人类工程师的双轨参数化建模工具：

1. **`primitives.py`（零依赖纯 Python 真圆弧流形原语）**
   - 无需任何第三方依赖，提供 `make_cylinder`、`make_tube`、`make_heatset_boss`、`make_square_flange_with_round_hole` 等保证 `open_edges == 0`、`over2 == 0`、`signed_volume > 0` 的水密网格原语。
   - 适用于无 OpenCASCADE 环境的快速 3D 打印结构生成。

2. **`step_export.py`（v0.6 新增：STL + ISO 10303 STEP 工业双轨导出与审计）**
   - 当本机安装了 `build123d` 或 `cadquery`（`pip install build123d`）时，调用 `export_dual_track(solid, Path("design/exports/upper-shell"))` 即可从同一份 B-Rep 参数化代码同时输出：
     - `upper-shell.stl`（供 3D 切片与离线 WebGL 驾驶舱使用）
     - `upper-shell.step`（ISO-10303-21 AP214，可直接导入 Fusion 360 / SolidWorks / FreeCAD 二次修改圆角与公差）
   - 环境检测与审计命令：
     ```bash
     python3 tools/fab_cad/step_export.py check-env
     python3 tools/fab_cad/step_export.py audit <project>/design/exports
     ```
