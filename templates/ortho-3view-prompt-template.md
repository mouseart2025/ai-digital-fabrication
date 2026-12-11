# 工业设计正交三视图定妆板提示词模板（Stage 1B · 外观冻结）

> **适用时机**：人类在 Stage 1 从 2–3 套单张 3/4 氛围效果图中**拍板选定 1 套方案之后**，写第一行 3D CAD 代码之前。  
> **核心分工（见 [RES-0016](../research/RES-0016-render-to-ortho-to-parametric-cad-pipeline.md)）**：  
> - 本模板生成的正交三视图用于**锁定外部轮廓、高径比 `H/D`、收底弧线、倾角、上下材质分界与控制件位置**；  
> - **严禁**把文生图生成的“内部透视/剖面图”当作毫米级内部施工蓝图（内部 PCB/轴长/壁厚一律交由 `tools/fab_cad/profiles.py` 输出 1:1 `design/section-xz.svg` 工程剖面图锁定）。

---

## 1. 标准英文提示词（推荐直接用于支持图生图 / 参考图编辑的模型）

> 将中选的主效果图作为唯一参考图传入，画幅设为 **`16:9`**，替换 `{方括号}` 中的项目信息：

```text
Create a clean industrial design orthographic technical 3-view sheet of the exact {PRODUCT_DESCRIPTION_AND_MATERIALS} shown in the reference image, arranged horizontally in 3 equally spaced panels on a pure solid #FFFFFF white background with zero shadows, zero table, and zero perspective distortion (strict parallel orthographic projection):

- Left panel = FRONT ELEVATION view (straight-on horizontal eye level, exact horizontal baseline, showing {FRONT_KEY_FEATURES}).
- Middle panel = RIGHT SIDE ELEVATION view (strictly 90 degrees profile view, exact same vertical scale and baseline height as the front view, clearly showing {SIDE_KEY_FEATURES_TILT_TAPER_SEAM}).
- Right panel = TOP PLAN view (strictly 90 degrees straight down, showing {TOP_KEY_FEATURES_SYMMETRY_CONTROLS}).

Flat even studio lighting, crisp clean silhouettes, minimal thin gray panel labels FRONT / SIDE / TOP below each view, no dimension numbers, no callout arrows, no watermarks, no background props.
```

## 2. 中文提示词（适用于国产文生图/图生图工具）

```text
严格基于参考图中的{产品名称与材质特征}，生成一张工业设计标准正交三视图定妆板（16:9 横幅），水平等距排列 3 个视图，纯白背景（#FFFFFF），无桌面、无投影、无透视畸变（严格平行正交投影）：

- 左图 = 正视图 FRONT（水平平视，底边水平对齐，清晰呈现{正面关键特征与材质分界}）；
- 中图 = 右侧视图 SIDE（严格 90° 侧视，与正视图保持完全一致的缩放比例与底边高度，清晰呈现{侧面倾角、收底弧线、上下接缝与旋钮/按键凸出高度}）；
- 右图 = 俯视图 TOP（严格 90° 垂直俯视，清晰呈现{顶面轮廓对称性、发散环/面板与中心交互件直径比例}）。

柔和均匀的棚拍平光，边缘轮廓锐利干净，每张视图正下方仅保留极简浅灰英文标签 FRONT / SIDE / TOP，严禁添加任何尺寸数字、标注箭头、水印或背景杂物。
```

---

## 3. 生成后强制一致性门禁（写 CAD 代码前必须跑）

将生成的定妆板保存为 `design/concept-ortho-3view.png`，运行零依赖确定性测量脚本（替代 VLM 肉眼估比例）：

```bash
python3 tools/fab_cad/ortho_measure.py analyze design/concept-ortho-3view.png --outer-d <目标外径mm>
```

通过标准：
1. **`status == "PASS"`**：`front_vs_side_height_err_pct <= 12%` 且 `front_vs_side_width_err_pct <= 12%`（若超标说明三视图自相矛盾，重生成一次，切忌硬抄坏图）。
2. 将脚本输出的 **`hd_ratio`**、**`bottom_taper_ratio`**、**`top_slope_deg`** 与 **`outer_profile_rz_mm`** 写入 `constraints.yaml`。
3. 3D 建模完成后，导出 `dfm_gate.py --render guide/_qa_shots/dfm-multiview.png`，运行 **VISTA-CAD 确定性轮廓裁判**（而非让 VLM 自夸自判）：

```bash
python3 tools/fab_cad/ortho_measure.py compare \
  design/concept-ortho-3view.png guide/_qa_shots/dfm-multiview.png \
  --ref-grid 3x1 --ref-cell 1 --cad-grid 2x2 --cad-cell 2
```

> 仅当确定性 `silhouette_iou` 提升（目标 `>= 0.85`）且 `hd_error <= 0.06` 时接受本次 CAD 修订。
