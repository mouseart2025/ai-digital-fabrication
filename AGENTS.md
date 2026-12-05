# AGENTS.md｜AI 协作操作契约

本文件面向参与 `ai-digital-fabrication` 仓库维护、研究、实验与代码生成的 AI Agent。执行任何修改前，请先遵守本契约。

## 1. 启动阅读顺序

1. [README.md](README.md)：项目定位、四类核心产物与目录总览。
2. [docs/PRD-v0.1.md](docs/PRD-v0.1.md)：范围边界、双轴评价（M0–M4 / E0–E3）与安全原则。
3. [context/lab-profile.md](context/lab-profile.md)：真实设备、材料、库存与板厂工艺约束（涉及具体硬件或制造任务时必读）。
4. [knowledge/reviews/REVIEW-0001-project01-design-complete.md](knowledge/reviews/REVIEW-0001-project01-design-complete.md)、[REVIEW-0002](knowledge/reviews/REVIEW-0002-project01-mechanical-dfma-iteration.md) 与 `knowledge/lessons/`：先读既有实战经验与反模式，避免重复踩坑。
5. 对应任务上下文：
   - 能力映射与研究：[skills/skill-tree-v0.1.md](skills/skill-tree-v0.1.md)、[knowledge/README.md](knowledge/README.md)、[knowledge/research-queue.md](knowledge/research-queue.md)
   - 项目方案与日志：`projects/<project>/experiment-plan.md` 与 `projects/<project>/log/`

## 2. 标准项目执行范式（两步法 + 双界面交付）

经 Project 01 实战沉淀（见 [LSN-0001](knowledge/lessons/LSN-0001-dual-surface-delivery.md)～[LSN-0007](knowledge/lessons/LSN-0007-interactive-3d-inspection-ux.md)），后续新项目统一按以下范式推进：

1. **门禁 1｜创意与边界拍板（人工主导）**：先通过 1 轮轻对话完成难度分级、先例拆解、安全边界与造型拍板（`Log 00`），严禁跳过人类拍板直接生成全套占位工程。
2. **自主迭代｜交付“工程级交互式设计完成态”（AI 主导）**：创意拍板后，AI 自主迭代生成全套同源资产，并标配双界面交付：
   - **给 Git / Agent 看**：`platform.json` + `genome.json` + 零依赖 Python 生成器（2D 激光 SVG 含试片梳与件数断言、3D 流形封闭二进制 STL、2 层 KiCad `.kicad_pcb` 草案与零短路 DRC 检查、C++ 平台无关状态机与主动激励单元测试）+ CI 自动门禁。
   - **给人类检视与制造看**：单页交互式 **`projects/<project>/guide/index.html`**——内含 3D WebGL 实时形态与微动作爆炸装配动画、交互式 CAD 零件目录（Ghost & Glow 幽灵高亮 + 3D 双向拾取）、交互式 2 层 PCB 分层检视器、页内格式化操作手册（**严禁链接裸 `.md` 文件**）、全套可下载制造文件与持久化现场验收勾选表。
3. **门禁 2｜物理制造与实测回写（人工主导）**：人类在浏览器检视完成后，照单执行试片、切割、打印、KiCad ERC/DRC 复核、限流通电与 30 分钟连续运行，将实测误差回写 JSON 并晋级技能卡至 `E3`。

### 2.1 首版工程硬门禁（严禁“概念图充当结构设计”）

在提交 3D 模型、STL 或交互指南给人类检视前，AI 必须先自检通过以下 4 条硬门禁（详见 [REVIEW-0002](knowledge/reviews/REVIEW-0002-project01-mechanical-dfma-iteration.md)）：

1. **选型先于建模（[LSN-0006](knowledge/lessons/LSN-0006-dfma-assemblability-and-quiet-actuators.md)）**：先查数据手册核定执行器噪声、堵转电流、供电预算与机械自锁需求，再定传动结构；桌面静音场景禁用存在死区蜂鸣且堵转超限的玩具舵机。
2. **DFMA 可装配性、贴壳接口与轻量化桁架前置（[LSN-0006](knowledge/lessons/LSN-0006-dfma-assemblability-and-quiet-actuators.md)）**：核对 `壳体开口内径 > 内部最大刚性件对角线 + 4 mm`；严禁悬空螺柱与壳内盲操；USB-C 等外插电源/烧录接口必须通过 T 型异形伸出舌或面板插座紧贴外壳真实开孔（严禁留出无法插拔的内部空隙）；中层隔板优先采用“外环 + 中枢环 + 受力轮辐 + 立柱根部加强台”轻量化桁架（替代实心圆盘挖方孔），兼顾减材、柱体刚度、大开放过线扇区与 PCB 散热。
3. **流形封闭、真实轴孔与代码级全行程刚体零干涉（[LSN-0005](knowledge/lessons/LSN-0005-mechanical-cad-and-gear-mesh-engineering.md)）**：所有导出 STL 必须通过 `open_boundary_edges == 0` 断言；所有铰链/紧固处必须挖真实贯通孔并配实体销/螺栓；**禁止依赖肉眼目测查重**——必须在 STL 生成前运行自动化 3D 刚体扫掠干涉校验脚本（如 `verify_assembly_collisions.py`），对静态壳体内壁包络与全行程多帧运动件做两两精确几何穿透断言（`penetration <= 0.05 mm`，仅放行显式声明的齿轮啮合/限位触碰白名单），未通过 0 干涉门禁禁止导出 STL。
4. **机电线束与过线通道显性化（[LSN-0006](knowledge/lessons/LSN-0006-dfma-assemblability-and-quiet-actuators.md)）**：凡包含板外电机、开关、传感器或灯珠的项目，必须同时交付**电子器件直接接线示意图（含接插件规格与逐针线色）**，并在 3D 结构与 STL 中为每束线预留**能让接插件整头穿过的物理过线槽/空心穿线管**，同时在 3D 视图中渲染真实彩色线束，严禁出现“隔板无孔、导线穿墙”。
5. **3D 交互诊断标配与材质状态解耦（[LSN-0007](knowledge/lessons/LSN-0007-interactive-3d-inspection-ux.md)）**：独立零件超过 8 个时标配零件目录（含线束/过线通道）+ Ghost & Glow（`13%` 幽灵透视）+ 3D 双向点击拾取；透视（X-Ray）、高亮与变体切换必须操作实时网格材质，交付前交叉回归“高亮 → 透视 → 取消高亮 → 切变体”。
6. **圆形/结构化 PCB 与五项布局硬 DRC（[LSN-0008](knowledge/lessons/LSN-0008-circular-structural-pcb-and-layout-drc.md)）**：圆柱壳体优先用圆形 FR-4 结构板与壳体螺栓共轴承重；PCB 生成器必须通过 **5 项硬断言**——0 同层短路、0 悬空焊盘、0 器件/安装孔 Courtyard 重叠、0 90° 直角折线（全板 45° 倒角）、全铜皮距板边 `≥ 0.8 mm`；2 层板默认底层整面 GND 铺铜并按 3D 方位四象限就近布设板外接插件。

## 3. 目录与文件命名约定

所有新建文件必须使用小写英文/数字短横线命名（`kebab-case`），并带标准 ID 前缀，便于脚本校验与跨文件引用：

| 对象类型 | 存放目录 | 命名格式 | 模板 |
|---|---|---|---|
| 技能点卡片 | `skills/nodes/` | `FA-XX-<slug>.md` 或 `AI-XX-<slug>.md` | [templates/skill-card.md](templates/skill-card.md) |
| 资源/研究卡 | `research/` | `RES-XXXX-<slug>.md` | [templates/resource-card.md](templates/resource-card.md) |
| 实验报告 | `experiments/` | `EXP-XXXX-<slug>.md` | [templates/experiment-report.md](templates/experiment-report.md) |
| 经验/模式卡 | `knowledge/lessons/` | `LSN-XXXX-<slug>.md` | [templates/lesson-card.md](templates/lesson-card.md) |
| 阶段知识复盘 | `knowledge/reviews/` | `REVIEW-XXXX-<period>.md` | [templates/knowledge-review.md](templates/knowledge-review.md) |
| 公开过程日志 | `projects/<project>/log/` | `log-XX-<slug>.md` | [templates/build-log.md](templates/build-log.md) |
| 人类交互指南 | `projects/<project>/guide/` | `index.html` | 参照 `01-fab-genome/guide/index.html` |

## 4. Frontmatter 与证据红线

- **严禁无证据升级**：任何技能卡、资源卡或实验报告标记为 `evidence: E2` 或 `E3` 时，必须在正文或 frontmatter 中包含指向真实本地实验/项目证据的相对路径链接。
- **区分外部声明与本地观察**：从外部网页、论文、仓库摘录的能力只能写入“外部声明”并保持 `E0`/`E1`，不得直接写入“本地观察与证据”。
- **单次实验不直接晋级模式**：经验卡初始 `lifecycle` 必须为 `draft`，至少经过一次跨任务复用并记录在复用表中，才可升级为 `validated_pattern`。
- **不静默删除历史**：过时、冲突或失败记录应标记为 `deprecated` / `rejected` 并注明替代项，不得直接删除失败历史。
- **零幻觉硬件参数**：涉及引脚、电压、电流、封装、材料厚度与加工参数时，必须引用 [context/lab-profile.md](context/lab-profile.md) 或已验证数据手册；缺失信息显式标记为待确认，严禁编造。

## 5. 权限与安全红线

- **可自动执行**：读取公开来源、整理卡片、更新索引与研究队列、运行本仓库校验脚本、在沙盒中运行已审查的参数化脚本、C++ 宿主测试或数字验证。
- **必须人工批准**：执行未审查的外部代码或安装脚本、PCB 投板与采购、直接控制物理制造设备、修改安全边界参数、将未经验证的结论升级为 E2/E3。

## 6. 修改后自检

每次新增或修改文档、模板、生成器或卡片后，运行仓库校验脚本确认零报错：

```bash
python3 scripts/validate_repo.py
```
