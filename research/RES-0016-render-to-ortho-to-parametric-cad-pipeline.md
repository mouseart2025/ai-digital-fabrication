---
id: RES-0016
title: 效果图 → 正交三视图 → 参数化 CAD 模型的 2026 成熟管线与确定性裁判调研
type: paper
url: https://arxiv.org/html/2612.02631v1
lifecycle: distilled
evidence: E1
last_verified: 2026-12-10
---

# RES-0016｜效果图 → 正交三视图 → 参数化 CAD 模型的 2026 成熟管线与确定性裁判调研

## 核心问题

1. 为什么 AI Agent 直接看单张 3/4 产品效果图写 3D CAD 代码（或靠 VLM 自查渲染图迭代）时，经常反复跑偏、越改越歪？
2. 2024–2026 学术界与工业界在「单图 → 正交三视图 → 可编辑参数化 CAD」链路上有哪些经过验证的成熟方法？
3. 如何将前沿范式落地为本仓库零依赖、可执行的工程工具与提示词模板？

## 外部声明与权威依据

### 1. 关键发现：为什么「VLM 自己看图自修」往往越修越差

- **VISTA-CAD（arXiv:2612.02631v1，2026-12）**：明确指出 LLM 从图像生成参数化 CAD 时，**由 VLM 既提修改建议又当裁判（VLM self-correction loop）反而会把几何误差放大**——在 OpenSCAD（NopSCADlib / ABC）与 CadQuery（BenchCAD Vision2Code）基准上，使用 **VLM 裁判（VLM verdict）的最终体素 IoU 最低**；而将职责拆分为 **「VLM 提修改方案 + 确定性裁判按多视角轮廓/边缘一致度打分（均值提升且单视角不回退才接收）」** 后，IoU 达到最高（[arXiv:2612.02631v1](https://arxiv.org/html/2612.02631v1)）。
- **Img2CAD（SIGGRAPH Asia 2025）**：提出两阶段解耦——先预测离散结构拓扑（Structured Visual Geometry），再在结构条件下回归连续尺寸参数，避免端到端直接猜坐标导致几何崩塌（[ResearchGate](https://www.researchgate.net/publication/384680308_Img2CAD_Conditioned_3D_CAD_Model_Generation_from_Single_Image_with_Structured_Visual_Geometry)）。
- **Ortho2CAD（arXiv:2607.08891v1，2026-07）** 与 **IterCAD（arXiv:2608.24020v1，2026-08）**：面向正交多视图工程图转可执行 CAD 代码，证明正交三视图比单张透视图能显著消除深度与厚度歧义，且结合「渲染对应正交视角 → 对比修复」的迭代程序修复可大幅提升几何还原度（[Ortho2CAD](https://arxiv.org/html/2607.08891v1)、[IterCAD](https://arxiv.org/html/2608.24020v1)）。
- **CADeau（arXiv:2612.10754v1，2026-12）**：通过多视角 RGB 图像 + 文本直接生成可执行 CadQuery 程序（136,132 件机械零件数据集），在真实感渲染图上将中位 Chamfer 距离降低 8.8 倍、F-score@0.05 提升至 0.8164，再次验证**多视角正交/固定相机输入 + 可执行程序化 CAD**是工程制造的正确目标表示（[arXiv:2612.10754v1](https://arxiv.org/html/2612.10754v1)）。
- **Mesh 直出工具边界（如 Tripo 2.5 / P2）**：多视角输入确实能锁定外部轮廓，但官方指南同样明确其产物为网格模型，不适用于需要精确孔位、公差、壁厚与装配配合的工程零件（[Tripo 指南](https://fuser.studio/models/tripo-3d)、[Vi3W 指南](https://vi3w.in/guides)）。

## 转化为本仓库的四段确定性管线（v0.8.4 落地）

综合上述研究与本项目 `02-pomodoro-knob` 实测（5 轮 VLM 自修仍出现 `H/D` 漂移、斜筒变形与 0 mm 轴啮合），将「效果图 → 3D 制造模型」拆解为严格分工的 4 步：

| 阶段 | 执行主体 | 核心输入 → 输出 | 确定性门禁 |
| :--- | :--- | :--- | :--- |
| **1. 外观探索（Stage 1A）** | 文生图 + 人类 | 2–3 套单张 3/4 氛围图 → 人类拍板 1 套 | Gate 1 人工选定 |
| **2. 正交三视图冻结（Stage 1B）** | 图生图（严格模板） | 中选主图 + [ortho-3view-prompt-template.md](../templates/ortho-3view-prompt-template.md) → 白底 `FRONT\|SIDE\|TOP` 定妆板 | `ortho_measure.py analyze` 跨视图一致性（高/宽误差 ≤ 12%） |
| **3. 像素测量 + 1:1 代码剖面（Stage 2）** | `ortho_measure.py` + `profiles.py` | 定妆板 → 精确 `H/D`、收底率、顶面倾角、`(r,z)` 外轮廓 + `design/section-xz.svg` | `assert_shaft_engagement()` + `assert_proportion_budget()` |
| **4. 旋转建模 + 确定性轮廓裁判（Stage 3–4）** | `profiles.py` + `dfm_gate.py` + `ortho_measure.py compare` | `revolve_profile_manifold()` → STL + 四视图 PNG → Silhouette IoU & Boundary F1 | **仅当确定性 `silhouette_iou` 提升（目标 ≥ 0.85）才接受改动** |

## 适用边界与红线

1. **文生图只管外轮廓，不管内部结构**：正交三视图解决的是“外部比例、倾角、收底弧线与材质接缝”，严禁把文生图画出的内部透视/剖面当毫米级施工蓝图。
2. **禁止 VLM 自夸自判**：每次 CAD 修改必须跑 `ortho_measure.py compare` 拿到客观 `silhouette_iou` 与 `hd_error`，避免模型用文字自圆其说却越改越偏。
3. **非旋转体扩展**：对于非旋转体（方盒、不对称支架），`ortho_measure.py analyze` 仍可精确提取三视图 `W×D×H` 与 `H/D` 比例，并用 `compare` 对齐正视/侧视/俯视三向轮廓。
