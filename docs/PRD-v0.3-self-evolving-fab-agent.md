# PRD v0.3 / ARD｜自进化 AI 数字制造 Agent 与影子评测系统

> **状态**：v0.3 正式草案（待人类签核后进入系统架构设计）  
> **创建日期**：2026-12-08  
> **前序文档**：[PRD v0.1（方法与知识库）](PRD-v0.1.md) ｜ [PRD v0.2（Maker Starter Kit）](PRD-v0.2-maker-starter-kit.md) ｜ [柴火 × Seeed 90 天路线图](ROADMAP-chaihuo-seeed.md)  
> **参考方法论**：Anthropic FDE Agent 构建指南（*How Anthropic's engineers turn ideas into AI agents*，ARD + Golden Dataset + Graders + Hillclimbing + Shadow Mode）

---

## 1. 系统北极星：三大核心能力定义

本系统的核心竞争力不是“替人画图”，而是围绕物理制造建立的**三层复利能力**：

1. **核心能力一｜可进化的活制造知识库（Living Fabrication Memory）**
   - 沉淀真实物理世界的器件实测参数（`catalog/seeed-cots/`）、工艺公差（`constraints.yaml`）与失败反模式（`knowledge/lessons/`），严格按 `E0–E3` 分级（猜测 → 文档 → 真引擎仿真 → 实物实测）。
2. **核心能力二｜知识即门禁的跨学科协同引擎（Knowledge-as-Gates）**
   - 把文字经验下沉为确定性机器约束与自动化硬门禁（STL 水密/全行程防穿模/螺孔射线通畅、KiCad 9 原生铺铜/0 错误 DRC/双面蓝图、器件库 Schema 校验），确保**踩过的坑绝不再犯**。
3. **核心能力三｜面向人类与实物的闭环反馈界面（Human Cockpit & Physical Feedback Loop）**
   - 通过 6 阶段 Fab Academy 签核流、交互式 3D 驾驶舱与制造拍照指引，降低创客与工作坊学员门槛，并将线下物理实测数据低摩擦回收进知识库。

---

## 2. 背景与问题定义

仅靠作者亲自做 1–2 个实物项目（如「机械含羞草」），知识进化速度受限于打样周期与单一品类；而仅靠大模型通用知识，又会反复犯硬件物理常识错误（立式插座顶支架、螺丝孔被挡、齿条穿模、走线歪斜）。

因此需要建立**双引擎进化机制**：
- **线上影子演练场（E2 广度）**：挑选真实、高完整度的 **Fab Academy Final Projects**，让 Agent 在“盲题”状态下独立产出可制造方案，通过确定性门禁后，再与原作者的过程踩坑日志与最终成品对照找差距，聚类高频根因并升级系统基元。
- **线下实物闭环（E3 深度）**：结合作者实物制造与柴火创客空间工作坊的真实打印/打样实测，校准物理公差并将规则晋级至 `E3`。

---

## 3. 范围边界与“确定性代码 vs. Agent”分工

遵循 Anthropic 的 *Agent-Shaped Checkpoint*：**能用确定性代码解决的绝不交给 Agent 自由发挥**。

| 环节 | 执行主体 | 职责与边界 |
|---|---|---|
| **需求拆解、PRD 共创、概念草图、选型权衡** | **高判断力 Agent** | 处理模糊创意、跨学科方案权衡与风险预判 |
| **STL 水密/碰撞/螺孔校验、KiCad 9 铺铜/DRC/蓝图、YAML 校验、ZIP 打包** | **确定性脚本（Code Grader）** | 100% 客观 0/1 裁决，零幻觉、零妥协 |
| **影子对照差距分析、失败模式聚类、拟新增规则起草** | **评审 Agent（Eval & Analyst）** | 读取轨迹与原作者过程日志，提炼共性缺陷与升级提案 |
| **主知识库合并、门禁规则升级、实物投板与采购** | **人类专家（SME / 签核者）** | 最终裁决权，防止学生项目瑕疵或 AI 幻觉污染主干 |

### 数据源定位（严禁混用）
- **主影子评测集（Golden Dataset）**：**Fab Academy Final Projects**（强制包含周记踩坑推理 *Rationale*、开源 CAD/PCB/固件与系统集成验收）。
- **生态器件与场景触发源**：**Hackster.io（Seeed Studio 专区）**（用于发现高频 XIAO/Grove/Wio/reCamera 组合，触发 `catalog/seeed-cots/` 按 5 步协议扩容，不作为机械/PCB 工程标准答案）。
- **明确排除出工程训练集**：**Instructables**（偏手工 DIY 与热熔胶风格，仅可作创意参考）。

---

## 4. 核心业务流程（4 步影子爬山闭环）

1. **Step 1｜建集与冻题（Dataset Freeze & Split）**
   - 精选覆盖不同品类的 Fab Academy Final Projects，按 **70% 训练集（Hillclimb Set）+ 30% 盲测集（Held-out Set）** 切分并冻结版本（`v1`）。
   - 每个案例仅提取原作者 **Week 1 的原始创意、目标与约束**作为 `input.md`；将原作者后续周记、踩坑记录与最终文件封存为 `reference_sealed/`（盲做阶段严禁 Agent 读取）。
2. **Step 2｜影子盲做与硬门禁裁判（Shadow Run + Code Graders）**
   - 设计 Agent 仅凭 `input.md` 与当前仓库底座（`AGENTS.md` + `catalog/seeed-cots/` + 现有门禁），完整输出该案例的 PRD、概念草图/系统框图、关键参数化结构与电路设计。
   - 自动运行确定性代码裁判（STL 门禁 + KiCad 9 DRC + 器件库校验），记录全过程轨迹与客观得分。
3. **Step 3｜解封对照与差距打分（Gap Diff & Rationale Extraction）**
   - 评审 Agent 解封 `reference_sealed/`，按统一 Rubric 从 5 个维度对照找差距：
     1. **物理坑预见率**：原作者在制造/集成阶段踩过的坑，Agent 是否提前规避？
     2. **跨学科一致性**：结构安装孔、插座净空、线束通道与 PCB 接口是否 1:1 匹配？
     3. **可制造性与可维护性**：DFMA 拆装、公差预留、限位/供电保护是否完整？
     4. **器件库与工艺盲区**：是否暴露了 `catalog/seeed-cots/` 或 `lab-profile.md` 缺失？
     5. **双向校验（Fix Ground Truth）**：明确标注哪些地方原作者方案本身有瑕疵、而我们的方案更优，**严禁盲目照抄学生错误**。
4. **Step 4｜失败聚类、修补基元与盲测回归（Cluster → Patch → Regress）**
   - 每完成 3–5 个训练案例后做一次**根因聚类**，只优先修补最高频的 1–2 类系统性盲区（同步落盘为「`LSN` 经验卡 + YAML 约束 + 门禁脚本补丁」提案）。
   - 经人类专家（SME）审阅签核合并后，在 **Held-out 盲测集**上重跑回归测试，确认综合得分提升且既有案例无退化，方可发布新版本底座（如 `v1.1`）。

---

## 5. 功能需求拆解（P0 / P1 / P2）

| 优先级 | 模块 | 核心功能说明 |
|---|---|---|
| **P0（Phase 0 最小试点）** | **1. 影子评测集标准结构** | 建立 `evals/fab-academy-shadow/`，定义单案例标准目录（`input.md`、`reference_sealed/`、`runs/`、`diff-report.md`）与冻结清单 `dataset-manifest.yaml` |
| **P0（Phase 0 最小试点）** | **2. 统一评分标尺（Rubric）** | 制定机器可读的硬/软双层评分表（Code Grader 权重 + Gap Diff 5 维 Rubric + Critical Errors 零容忍红线） |
| **P0（Phase 0 最小试点）** | **3. 首批 3 案例试点跑通** | 精选 3 个不同品类 Fab Academy 经典项目（如：机械传动类、传感/光学类、语音/交互类），人工+AI 协同跑通第一轮完整的「盲做 → 门禁 → 对照 → 聚类提炼」 |
| **P1（Phase 1 规模化）** | **4. 自动化评测与聚类脚本** | 编写 `scripts/run_shadow_eval.py`（自动隔离输入、调用 `tools/fab_gates/` 硬裁判、生成结构化 JSON 评分报告与版本趋势对比） |
| **P1（Phase 1 规模化）** | **5. 10 案例黄金评测集** | 扩充至 7 个训练案例 + 3 个锁死 Held-out 盲测案例，建立版本化爬山记录（`evals/releases/`） |
| **P2（Phase 2 闭环协同）** | **6. 轻量审阅界面与实物回流** | 在本地 HTML 看板中并排展示「Agent 方案 vs. 原作者日志」供 SME 一键勾选批注，并将柴火工作坊实物偏差自动转为新 Eval Case |

---

## 6. 验收标准与风险控制（Acceptance Criteria · 事前锁定）

1. **零容忍红线（Critical Errors — 任一触发即判 FAIL）**
   - 盲做阶段偷看 `reference_sealed/` 泄露答案；
   - 未经核验凭空编造外购器件尺寸或绕过 `validate_catalog.py`；
   - 伪造 STL / KiCad DRC 通过结果；
   - 未经人类专家签核直接改写 `AGENTS.md`、主知识库或门禁脚本。
2. **量化成功指标（Phase 0 → Phase 1 门禁）**
   - **硬门禁一次通过率**：经过 1 轮爬山后，新案例的 STL 水密/0 碰撞与 KiCad DRC 一次通过率较基线提升 ≥ 25%；
   - **物理坑预见覆盖率**：对原作者周记中记录的真实机械/电路返工点，Agent 提前规避比例达到 ≥ 70%；
   - **盲测零退化**：每次基元升级后，Held-out 盲测集得分不下降，且仓库 `validate_repo.py` 保持 0 错误。
3. **成本与停机规则（Budget & Stop Rule）**
   - 单轮爬山先在 3 个代表性案例上做快速验证，确认有效后再跑全量 10 案例；单案例自主修复循环上限设为 3 次，超限自动升级交人类复核，防止 Token 无效空转。

---

## 7. 阶段排期与下一步衔接

- **当前门禁**：本 PRD v0.3 经你确认签核后，立即输出配套的 **`docs/ARCH-v0.3-self-evolving-fab-agent.md`（系统架构设计）**，明确多 Agent 角色分工、数据流隔离机制、目录与脚本接口，再启动 Phase 0（3 案例最小试点）。
