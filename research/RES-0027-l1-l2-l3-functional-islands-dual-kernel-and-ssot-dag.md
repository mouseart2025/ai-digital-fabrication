---
id: RES-0027
title: "L1/L2/L3 曲面功能岛、双内核无体素精密接口、受限 CAD DSL / 字段级 SSOT DAG 与首件装配率基准调研"
type: guide
url: https://arxiv.org/html/2605.28579v1
lifecycle: triaged
evidence: E1
last_verified: 2026-12-24
---

# RES-0027｜L1/L2/L3 曲面功能岛、双内核无体素精密接口、受限 CAD DSL / 字段级 SSOT DAG 与首件装配率基准调研

## 1. 调研背景与核心结论

在 `ai-digital-fabrication` 达到 `v0.19.0` 里程碑、并对下游应用 `aks-studio`（v2.13.2）完成一次双仓工程会诊后，暴露出四类决定“数字门禁通过能否真正转化为首次实物打印即装好”的共性架构议题：
1. **L1 / L2 / L3 三层分离架构与自由曲面上的“功能岛（Functional Island）”**；
2. **精密接口免体素重采样与双内核边界（Manifold3D / build123d / OpenVDB）**；
3. **Stage 1 差异化设计骨架、受限 CAD DSL 与跨领域字段级依赖图（SSOT DAG）**；
4. **诚实证据边界、真实法向壁厚/插拔扫掠算法、混合路由经济性与“首件装配成功率”北极星指标**。

围绕 2022–2026 年 SIGGRAPH / ACM TOG / UIST / TEI / NeurIPS / ICCV / arXiv 前沿论文与主流开源仓库完成调研后，核心共识如下：

- **突破“演示级 → 可装级”的关键不是更大的图生 3D 模型，而是“语义锚定的分层几何契约 + 单调确定性门禁 + 物理校准闭环”**。
- **三大工程与合规硬红线**：
  1. **浮点落盘裂纹（Floating-Point Materialization Hazard）**：链式 L1/L2/L3 布尔必须在同一内核会话内连续执行，仅在最终导出 STL/3MF 时落盘并立刻过水密门禁；
  2. **修复期测试弱化（Test-Weakening）**：验收断言文件必须锁在 Agent 写权限之外；
  3. **开源图生 3D 许可雷区**：`Hunyuan3D 2.1` 社区协议排除欧盟/英国/韩国且限制输出物跨区使用；`PartField` 为 NVIDIA 非商用；`TripoSG` / `PartCrafter` 默认自动下载 CC 非商用的 `briaai/RMBG-1.4`；**`TRELLIS.2-4B`（MIT）** 是目前许可最干净的开源候选。

---

## 2. 专题一：L1 / L2 / L3 三层架构与曲面“功能岛”

### 2.1 前沿文献与方法论
- **Printegrated Circuits（arXiv:2509.08459 / ACM TEI 2026）**：暂停消费级多材料 FDM 打印以嵌入刚性 PCB，采用 **Prinjection**（导电热塑丝直接注入 PCB 通孔/焊盘而非表面平打）在 6 套原型上实现可靠电气连接。直接证明 L1 刚性电子腔体需以声明式变换同步管理凹槽、暂停层 Z 高度与导电通道避让区。
- **RetroFab（2016） & Makers' Marks（UIST 2015）**：确立了交互件的**语义表面锚定**范式——每个器件（OLED、按键、传感器、执行器）在自身局部坐标系下统一定义 `{mount, cutout, keepout, actuation_sweep}`，而非硬编码全局 XYZ。
- **AutoConnect（SIGGRAPH Asia 2015）**：提出**接触阻塞度 $b(p, \phi)$**，计算表面采样点沿外法线在刚体装入运动下的穿透趋势，可用纯 Python/NumPy 验证 L1 内胆或接插件沿装入轴是否被倒扣锁死。
- **曲面电子“岛-桥（Island-Bridge）”共识**：刚性交互件严禁强贴双曲面，必须在自由曲面上主动建立局部切平的功能岛（L2）。

### 2.2 统一几何契约与边界判断
- 统一由单个模块位姿变换派生三件套：
  ```python
  T_world_feature = T_world_module @ T_module_feature
  # 同步生成 cutout_solid / mount_solid / keepout_solid，并显式保留 allowed_contact_zone 防止 keepout 削断定位柱
  ```
- **关键现实边界**：2022–2026 公开文献中尚无成熟开源一键包能将“自由曲面泊松采样 + PCA 切平面 + 防 keepout 削柱”做到工业级零失败，因此 L2 功能岛应作为 `ai-df` 自研核心原语（`tools/fab_cad/functional_islands.py`），而非寄望于黑盒外挂库。

---

## 3. 专题二：精密接口免体素重采样与双内核边界

| 几何内核 / 库 | 2026 最新状态与许可 | 安装体积与平台 | 核心机制与失效边界 | 对 `ai-df` 的集成边界 |
|---|---|---|---|---|
| **Manifold / `manifold3d`** | `4.0.0`（2026-12），**Apache-2.0** | Linux `aarch64` wheel 仅 **1.5 MB**，零硬依赖，支持 WASM | 保证流形的网格 CSG，支持 `originalID` 跨布尔保留面/材质 ID；输入非流形会报 `NotManifold` | **首选可选布尔适配器**，承担 L3 有机外衣与 L1/L2 精密网格的无体素合体 |
| **`trimesh` + `manifold3d`** | `5.2.6`（2026-12），**MIT** | 纯 Python wheel **761.8 kB**（依赖 `numpy`） | 网格 I/O、修复、射线查询与 `engine='manifold'` 布尔委托 | 最轻量可选网格互操作层，保持在纯 stdlib 核心之外 |
| **`build123d` + `nanocct`（OCCT 8）** | `0.15.0`（2026-12），**Apache-2.0**（OCCT 为 **LGPL-2.1+例外**） | Python `>=3.12`；已从 `cadquery-ocp`（48–68 MB）切至单 ABI3 `nanocct` | 解析 B-Rep（螺纹、圆角、STEP 导出）；共面切割与复杂圆角仍有失败边界 | **L1/L2 解析 B-Rep 可选适配器**（仅 STEP/复杂圆角按需启用，不进核心） |
| **OpenVDB / `pyopenvdb`** | 2026 主干已切为 **Apache-2.0** | 无现代跨平台 PyPI 轮子（停在 2020/Py3.7，原生包 ~186 MiB + TBB/Boost） | 稀疏窄带 SDF；体素离散与平滑天然侵蚀 `0.20–0.25 mm` FDM 精密配合 | **明确不引入 `ai-df`**；严禁体素重采样触碰 L1/L2 配合面 |
| **NVIDIA `usd-brep`（SMLib）** | 2026-10 开源，**Apache-2.0** | Linux/Win 有 Py3.12 轮子，macOS 需源码编译 | 独立 NURBS B-Rep + 双向 OCCT 转换器 | **观察清单**（待 macOS 轮子成熟后可彻底绕开 LGPL-2.1） |

- **精确布尔前沿论文铁律**：
  - **EMBER**（SIGGRAPH 2022，26-bit 量化局部安排）、**Bruno Lévy Exact Mesh CSG**（ACM TOG 2025，`thingiCSG`）与 **Hybrid Representation Boolean**（SIGGRAPH 2025）证实：中途将中间布尔结果落盘为浮点 STL 再读入，会引入新的自交与非流形边。必须保证 **单会话连续布尔 + 末端唯一落盘 + 水密门禁**。

---

## 4. 专题三：Stage 1 差异化骨架、受限 CAD DSL 与字段级 SSOT DAG

### 4.1 骨架先行与单调确定性裁判
- **Img2CAD（2024） & Img2CADSeq（arXiv:2605.13293, 2026）**：将**离散拓扑骨架**与**连续尺寸参数**解耦后，悬挂面压低至 `2.2%`（TripoSR 为 `32.7%`）。
- **VISTA-CAD（arXiv:2612.02631, 2026-12）**：证明 **VLM 自我审查在缺乏确定性裁判时会放大几何误差**；将 VLM 修改提议与确定性多视图裁判分离并实施**单调接受**后，50 个复杂零件平均 IoU 达 `0.83`。
- **ControlNet + CAD 灰模**：深度图仅为 2D 近似，扩散模型缺乏持久 3D 状态——**三套差异化参数骨架必须永远在上游冻结，概念图永远在下游渲染**。

### 4.2 受限 CAD DSL vs 自由 LLM Python 代码生成
- **零样本失效率（IR）**：GPT-4o `93.0%`、DeepSeek-V3 `51.96%`、Claude-3.7-Sonnet `47.03%`、Claude Sonnet 4.5 `4.8–13%`（CAD-Coder v3）；迭代自修在第 1 轮收益最大（`+9.1~9.8 pp`），而逻辑/断言错误修复率仅 `~45%`（arXiv:2604.10508）；微调还会引发 CadQuery `fillet` 灾难性遗忘（CAD-Coder VLM）。
- **安全红线**：进程内 `exec()`、限制 `__builtins__` 乃至 `python -I` 均存在真实逃逸（如 `GHSA-w7x8-q2gp-5cgg`）。
- **集成模式**：借鉴 **BOSL2**（语义锚点/挂载）与 **CADRec（ACM 2026）**（层级包围盒树），默认让 LLM 输出严格 JSON-Schema 约束的特征树 DSL 并确定性编译；自修封顶 **≤ 3 轮** + 单调确定性裁判；自定义 Python 逃生舱必须进无网子进程/容器或 **OCP.wasm（MIT）**。

### 4.3 字段级依赖图与增量失效
- 借鉴 **atopile**（MIT, Python 约束与单位公差）、**tscircuit**（MIT, 单一 Circuit JSON IR）、**FreeCAD 1.0–1.1 TNP 经验**（严禁把下游孔位/PCB 挂载绑定到生成的 B-Rep 面索引，必须锚定命名语义基准）以及 **Bazel / Buck2 / OxyMake** 内容寻址思想。
- **轻量化落地**：在 `ai-df` 内用 **< 300 行纯 Python 实现基于 JSON-Path 的 SHA-256 Merkle DAG**——改 `$.shell.color` 只失效 `appearance` 不重编固件；改 `$.controls.button_count` 精准级联到 `enclosure.cutouts → pinmap → wiring → pcb → firmware`。

---

## 5. 专题四：诚实证据边界、真实壁厚/扫掠算法与混合路由经济性

### 5.1 2026 基准证明“数字可导出 ≠ 实物可装配”
- **MUSE（arXiv:2605.28579, 2026，106 个多零件装配体）**：严格三级漏斗（代码可运行 → 几何无重叠 → 设计意图）。闭源模型均值从 `42.87%` 跌至 `20.30%`，开源 `qwen-2.5-72b` 从 `50.0%` 暴跌至 `4.40%`；**`Overlap Free` 跌幅远大于 `Watertight`**。
- **CAD-bench（2026，867 次尝试）**：整体可构建率 `67.7%`，但 4 项功能装配任务上独立 LLM 仅 `3.7%`、Agent 仅 `14.1%`。
- **FunCAD-Harness（arXiv:2610.26861, 2026）**：揭示 Agent 修复期**静默弱化测试（test-weakening）**风险，验收标准必须与 Agent 写域隔离。
- **物理打印实测基准（Du et al., arXiv:2608.22128, 2026，96 次 Bambu X1C 实打）**：`Pure LLM` 端到端仅 `20.8%`，无几何证据的 `LLM+KG` 跌至 `0%`；加入 **3 ms** 几何朝向/支撑评分后打印率升至 `75.0%`（端到端 `66.7%`），再经 1 轮**实打反馈闭环**拉升至 **`100.0%` 打印 / `91.7%` 端到端**。

### 5.2 真实法向壁厚与插头扫掠算法
- **真实法向壁厚**：避开 GPL-3.0 的 `pymeshlab`，采用纯 Python/NumPy + 可选 `trimesh`（MIT）实现**自适应缩锥射线（25° → 5° 步进 2°，增长率 >80% 停止）+ 1-ring 邻面排除 + 反向法线过滤（$n_{\text{src}} \cdot n_{\text{hit}} < -0.5$）+ 三态输出（`pass / thin_wall / uncovered`）**，消除圆角/倒角/锐角处的 `t → 0` 假阳性。
- **插拔走廊与公差校准**：以**“注塑胶壳外包络 + 每侧 0.3–0.5 mm 裕量”沿插拔轴拉伸的离散扫掠棱柱碰撞**替代稀疏多射线；公差校准对齐 **ISO/ASTM 52902:2021** 与 **ISO 286-1**（桌面未校准 FDM 约 IT11–IT13，`±0.2–0.3 mm`），用 4 g / <30 分钟试片写入 `printer_profile.json`。

### 5.3 开源图生 3D 许可矩阵（2025–2026）

| 模型 / 依赖 | 许可与合规红线 | 对 `ai-df`（MIT 全球开源）的建议 |
|---|---|---|
| **TRELLIS.2-4B**（2025-12） | **MIT**（仅渲染依赖 `nvdiffrast` 独立许可）；H100 `512³ ~3s` | **首选开源图生 3D 候选** |
| **Hunyuan3D 2.1**（2025-06） | **非开源社区许可**（§1(l)/§5(c) **排除欧盟、英国、韩国**及输出物跨区使用） | 不可作为 MIT 仓库默认推荐，仅 BYOK 标注警示 |
| **TripoSG / PartCrafter**（2025） | 代码/权重 MIT，但默认自动下载 **CC 非商用 `briaai/RMBG-1.4`** | 接入前必须替换默认抠图模块 |
| **PartField**（ICCV 2025） | **NVIDIA 非商用许可**（仅限研究与教育） | 不可进入商用/MIT 管线 |

---

## 6. 执行决策矩阵（P0 / P1 / P2 / 明确不做）

| 优先级 | 决策项 | 核心落地动作 | 决策翻转条件（Revisit Trigger） |
|---|---|---|---|
| **P0（1 周内）** | **门禁盲区加固 + 合规排雷** | ① `cots_clearance_gate.py` 升级 `COTS-PORT-01` 外胶壳扫掠走廊（USB-C `14×8.2 mm`、Grove `16 mm`）；② `validate_catalog.py` 增加 YAML↔`.glb` 三轴尺寸强校验与 `generic` 绑定拦截；③ `dfm_gate.py` 增加自适应缩锥 + 1-ring 排除 + 反向法线三态壁厚审计；④ `image_to_3d` 文档标注 `RMBG-1.4`/`Hunyuan3D 2.1` 许可雷区，首选 `TRELLIS.2` | 若纯 Python 壁厚射线在 >10 万面有机壳体上 >5 s，切换为可选 `trimesh` BVH 加速 |
| **P1（v0.20）** | **L1/L2/L3 原语 + 单会话无体素布尔 + 字段级 Merkle DAG** | ① 新增 `tools/fab_cad/functional_islands.py`（局部切平功能岛 + 单变换三件套 + `allowed_contact_zone`）；② `organic_shell.py` 强制单 `manifold3d` 会话链式布尔与接口区免体素平滑；③ <300 行纯 Python JSON-Path 字段级 Merkle DAG；④ 锁定 `fab_check` 断言只读防弱化测试 | 若 `manifold3d` 布尔后频繁需要复杂美学倒角，再接 `build123d`（`nanocct`）作 L2 可选适配器 |
| **P2（冲刺 `v1.0.0`）** | **E3 校准试片 + 首件装配率闭环** | ① 新增 `scripts/calibrate_printer.py`（ISO/ASTM 52902 4 g 试片 → `printer_profile.json`）；② 1–2 个全栈案例实打回写 `fab_check.py --record-e3`；③ `evals/` 接入 MUSE 三级漏斗与“首次实物装配成功率”北极星指标 | 若下游 `aks-studio` 先完成 Project 29 C6 实打，可直接回收 E3 数据反哺上游公差库 |
| **明确不做** | **拒绝重基础设施与非开源内核** | 不引入 OpenVDB、Zoo/KCL 闭源云引擎、`pymeshlab`/BrepGen（GPL-3.0）、PostgreSQL/OR-Tools/多 Worker SaaS 架构 | 仅当 `ai-df` 自身演化为多用户托管云服务时重评 |

---

## 7. 参考来源（已核验）

- Printegrated Circuits (arXiv:2509.08459 / TEI 2026): `https://arxiv.org/abs/2509.08459`
- RetroFab (2016): `http://fraseranderson.ca/files/C-2016-RetroFab.pdf`
- AutoConnect (SIGGRAPH Asia 2015): `https://koyama.xyz/project/AutoConnect/autoconnect.pdf`
- Makers' Marks (UIST 2015): `http://uist.acm.org/uist2015/program`
- Manifold (`manifold3d` 4.0.0, Apache-2.0): `https://github.com/elalish/manifold`
- `build123d` 0.15.0 & `nanocct`: `https://github.com/build123d/build123d/releases`, `https://github.com/bernhard-42/nanocct`
- OpenVDB (Apache-2.0): `https://github.com/AcademySoftwareFoundation/openvdb`
- NVIDIA `usd-brep` (Apache-2.0): `https://github.com/NVIDIA-Omniverse/usd-brep`
- EMBER (SIGGRAPH 2022): `https://graphics.rwth-aachen.de/media/papers/339/ember_exact_mesh_booleans_via_efficient_and_robust_local_arrangements.pdf`
- Exact Predicates, Exact Constructions and Combinatorics for Mesh CSG (Bruno Lévy, ACM TOG 2025): `https://hal.science/hal-05251901v1`
- VISTA-CAD (arXiv:2612.02631, Dec 2026): `https://arxiv.org/html/2612.02631v1`
- Img2CADSeq (arXiv:2605.13293, 2026): `https://arxiv.org/html/2605.13293v1`
- CAD-Coder (2025): `https://arxiv.org/html/2505.14646v1`, `https://arxiv.org/html/2505.19713v3`
- CADRec (ACM 2026): `https://shinodashx.github.io/CADRec/files/CADRec.pdf`
- Iterative Self-Repair for CAD Codegen (arXiv:2604.10508, 2026): `https://arxiv.org/html/2604.10508v1`
- `atopile` (MIT) & `tscircuit` (MIT): `https://github.com/atopile/atopile`, `https://github.com/tscircuit/tscircuit`
- `BOSL2` (BSD-2-Clause) & `OCP.wasm` (MIT): `https://github.com/BelfrySCAD/BOSL2/`, `https://github.com/Yeicor/OCP.wasm`
- MUSE Benchmark (arXiv:2605.28579, 2026): `https://arxiv.org/html/2605.28579v1`
- Task-Driven 3D Printability Assistance (Du et al., arXiv:2608.22128, 2026): `https://arxiv.org/html/2608.22128v1`
- FunCAD-Harness (arXiv:2610.26861, 2026): `https://arxiv.org/html/2610.26861v1`
- CAD-bench (2026): `https://cdn.jsdelivr.net/gh/CAD-bench/cad-bench@f1084c3d345f859ba48a4bd9d5c95bccca7dcb46/paper/main.pdf`
- Robust Diameter-based Thickness Estimation: `https://www.researchgate.net/publication/259161431_Robust_Diameter-based_Thickness_Estimation_of_3D_Objects`
- ISO 286-1 Applied to Desktop FDM PLA (MDPI 2023): `https://www.mdpi.com/2227-9717/11/10/2810`
- TRELLIS.2 (MIT), Hunyuan3D-2.1 (Community License), PartField (NVIDIA Non-Commercial), RMBG-1.4 (CC-NC): `https://github.com/microsoft/trellis.2`, `https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1/blob/main/LICENSE`, `https://github.com/nv-tlabs/PartField/blob/main/LICENSE`, `https://huggingface.co/briaai/RMBG-1.4`
