# ARCH v0.3｜自进化 AI 数字制造 Agent 系统架构设计

> **状态**：v0.3 架构设计稿（2026-12-08）  
> **上游需求**：[PRD v0.3 / ARD｜自进化 AI 数字制造 Agent 与影子评测系统](PRD-v0.3-self-evolving-fab-agent.md)  
> **设计原则**：Git-Native · Local-First · 确定性代码与高判断力 Agent 严格解耦 · 物理隔离防答案泄露 · 人类专家（SME）守门合入

---

## 1. 总体四层架构

系统完全运行在本地 Git 仓库 + Python 3 + KiCad 9 CLI 之上（零云端数据库依赖，兼容 Cursor / Claude Code / Gemini CLI / Windsurf 任意 Agent 宿主），分为 4 层：

```mermaid
flowchart TB
  subgraph L4["Layer 4｜人类签核与物理反馈（HITL & E3）"]
    SME["人类专家 SME 签核（Gate 0/1 & 规则合入）"]
    COCKPIT["交互式 3D 驾驶舱 & 制造拍照回写"]
  end

  subgraph L3["Layer 3｜多角色 Agent 编排层（职责隔离）"]
    BUILDER["Builder Agent（盲做设计者 · 隔离沙盒）"]
    DIFF["Diff Analyst Agent（解封对照 · 5维打分）"]
    PROPOSER["Evolution Proposer（根因聚类 · 升级提案）"]
  end

  subgraph L2["Layer 2｜确定性门禁与工具层（tools/fab_gates/）"]
    STL["stl_gate.py（水密 / 碰撞 / 射线通孔）"]
    KICAD["kicad_gate.py（ZONE_FILLER / 0错误 DRC / 蓝图）"]
    CAT["validate_catalog.py（E0-E3 证据门禁）"]
    PKG["package_gate.py（6目录 ZIP / 链接检查）"]
  end

  subgraph L1["Layer 1｜活知识与真值底座（Git 仓库）"]
    AGENTS["AGENTS.md（6阶段流程契约）"]
    COTS["catalog/seeed-cots/（基元 + 实测器件 YAML）"]
    LESSONS["knowledge/lessons/（LSN 经验与反模式）"]
    EVALS["evals/fab-academy-shadow/（70% 训 + 30% 盲测）"]
  end

  L1 --> BUILDER
  EVALS -. "仅注入 input.md" .-> BUILDER
  BUILDER --> L2
  L2 --> |"code_grade.json"| DIFF
  EVALS -. "解封 reference_sealed/" .-> DIFF
  DIFF --> |"gap_signals.json"| PROPOSER
  PROPOSER --> |"LSN / YAML / Gate 补丁提案"| SME
  SME --> |"签核合并 + Held-out 回归"| L1
  SME --> |"签核合并"| L2
  COCKPIT --> |"实物卡尺偏差 E2→E3"| L1
```

---

## 2. 四大核心子系统设计

### 2.1 Layer 1｜活知识与真值底座（Anti-Bloat 分层存储）
为防止规则越攒越多导致 `AGENTS.md` 臃肿、上下文稀释，采用**四分槽下沉原则**：
- **流程与红线** → `AGENTS.md`（保持精干，只放 6 阶段契约与索引指针）；
- **硬件几何与电气真值** → `catalog/seeed-cots/bases/`（标准基元）+ `catalog/seeed-cots/*.yaml`（单品增量，带 `evidence_level: E0–E3`）；
- **设备与板厂工艺窗口** → `context/lab-profile.md` 与项目级 `constraints.yaml`；
- **踩坑机理与复用记录** → `knowledge/lessons/LSN-XXXX-*.md`（由具体项目和影子聚类提炼）。

### 2.2 Layer 2｜确定性门禁工具箱（`tools/fab_gates/`）
从 `projects/01-fab-genome/generators/` 中抽离出与具体项目解耦的通用模块，同时服务**真实用户项目**与**影子评测裁判**：

| 模块 | 核心职责 | 无外部依赖 / 降级策略 |
|---|---|---|
| `tools/fab_gates/stl_gate.py` | 通用二进制 STL 解析：水密性（`open_boundary_edges == 0`）、包围盒尺寸、零件两两碰撞检测、安装螺孔射线通畅校验 | 100% 纯 Python 零依赖 |
| `tools/fab_gates/kicad_gate.py` | 调用本机 KiCad 9 C++ `pcbnew.ZONE_FILLER` 填铜、原生 DRC（`errors==0, unconnected==0`）、导出 10 文件 Gerber ZIP 与并排双面覆铜工程蓝图 | 检测不到 `kicad-cli` 时返回 `SKIPPED_NO_KICAD` + 安装指引，不崩溃、不伪造通过 |
| `tools/fab_gates/package_gate.py` | 通用 6 目录制造 ZIP 打包器 + `guide/index.html` 相对路径断链检查 | 100% 纯 Python 零依赖 |
| `scripts/validate_catalog.py` | 已落地：校验 `catalog/seeed-cots/*.yaml` 必填字段、官方来源 URL 与 `E0–E3` 证据等级 | 已挂载进 `scripts/validate_repo.py` |

### 2.3 Layer 3｜多角色 Agent 职责隔离与防泄露机制

影子训练最大的工程风险是**“答案泄露”**和**“自己给自己打高分”**。架构层面强制拆分 3 个逻辑角色并做文件系统级隔离：

1. **Builder Agent（盲做设计者）**
   - **可见范围**：仓库底座（`AGENTS.md`、`catalog/`、`tools/fab_gates/`、`knowledge/`）+ 当前隔离工作区 `evals/fab-academy-shadow/runs/<run_id>/workspace/`（仅含 `input.md`）。
   - **禁止范围**：严禁读取 `evals/fab-academy-shadow/cases/<case_id>/reference_sealed/`。
   - **停机规则**：调用 `tools/fab_gates/` 自修复最多 **3 轮**；3 轮后仍未全绿则记录失败轨迹并停止，防止 Token 空转。
2. **Code Grader（确定性硬裁判）**
   - 纯脚本执行，不调用 LLM，输出结构化 `code_grade.json`（含 STL 水密/碰撞结果、KiCad DRC 结果、器件库合规性、Critical Error 布尔值）。
3. **Diff Analyst Agent（解封对照评审者）**
   - 在 Builder 结束并生成 `code_grade.json` 后，才解封 `reference_sealed/`（原作者周记、踩坑记录与最终设计）。
   - 按 5 维 Rubric 逐项输出 `diff-report.md` 与机器可读 `gap_signals.json`，强制包含 `ground_truth_issues` 字段（记录原作者本身的设计瑕疵，避免学歪）。
4. **Evolution Proposer（聚类升级提案者）**
   - 读取最近 3–5 份 `gap_signals.json`，按故障类别（如 `connector_keepout`、`motor_mounting`、`power_protection`、`cable_routing`、`drc_width`）做频次聚类。
   - 仅针对 Top 1–2 高频根因生成 **Patch Proposal**（拟新增 `LSN` 草稿 + 拟增补 YAML 器件/公差 + 拟新增门禁断言），输出至 `evals/fab-academy-shadow/proposals/`，**等待人类 SME 签核后合入主干**。

### 2.4 Layer 4｜版本化爬山与 Held-out 回归门禁

- **评测集切分**：`dataset-manifest.yaml` 将案例永久标记为 `split: train`（70%）或 `split: held_out`（30%）。
- **回归铁律**：每次 SME 签核合入新规则/新门禁后，必须对 `held_out` 集重跑评测，产出 `evals/fab-academy-shadow/releases/vX.Y-scorecard.json`；若盲测集得分出现退化，回滚或收窄补丁。

---

## 3. 仓库目录演进蓝图

```text
ai-digital-fabrication/
├── tools/
│   └── fab_gates/                    # [P1] 项目无关通用门禁工具箱
│       ├── __init__.py
│       ├── stl_gate.py               # 水密 / 包围盒 / 碰撞 / 螺孔射线通畅
│       ├── kicad_gate.py             # KiCad 9 ZONE_FILLER + DRC + Gerber + 双面蓝图
│       └── package_gate.py           # 6 目录 ZIP + 驾驶舱链接校验
├── evals/
│   └── fab-academy-shadow/           # [P0] Fab Academy 影子评测与爬山系统
│       ├── dataset-manifest.yaml     # 冻结案例清单（train / held_out 切分 + 物理坑标签）
│       ├── rubric.yaml               # 硬/软双层评分权重与 Critical Errors 红线
│       ├── cases/
│       │   └── <case-id>/
│       │       ├── input.md          # 仅含原作者 Week 1 原始创意与约束（盲题输入）
│       │       └── reference_sealed/ # 封存的原作者过程踩坑摘要、架构与最终设计链接
│       ├── runs/                     # 每次影子运行产物（workspace/ + code_grade.json + diff-report.md + gap_signals.json）
│       ├── proposals/                # 聚类生成的 LSN / YAML / Gate 补丁提案（待 SME 签核）
│       └── releases/                 # 版本化爬山成绩单（v0.1-scorecard.json ...）
└── scripts/
    ├── init_project.py               # 已落地：新项目一键脚手架
    ├── validate_catalog.py           # 已落地：COTS 器件库门禁
    ├── validate_repo.py              # 已落地：全仓文档 + 器件库门禁
    └── run_shadow_eval.py            # [P1] 影子评测编排器（隔离工作区 + 调硬裁判 + 汇总得分）
```

---

## 4. 核心数据接口契约

### 4.1 `dataset-manifest.yaml`（评测集元数据）
```yaml
dataset_version: "v1.0"
cases:
  - id: "fa-2024-smart-planter"
    title: "示例：桌面感应自动浇花器"
    year: 2024
    category: "mechatronics-fluid"
    split: "train" # train | held_out
    source_url: "https://fabacademy.org/..."
    known_failure_tags: ["waterproofing", "pump_back_emf", "connector_keepout"]
```

### 4.2 `code_grade.json`（确定性硬裁判输出）
```json
{
  "case_id": "fa-2024-smart-planter",
  "run_id": "20261209-01",
  "base_commit": "3856dd2",
  "critical_errors": [],
  "gates": {
    "catalog_valid": { "status": "PASS", "checked_cards": 4 },
    "stl_watertight": { "status": "PASS", "open_edges": 0 },
    "stl_collision": { "status": "PASS", "collisions": 0 },
    "kicad_drc": { "status": "PASS", "errors": 0, "unconnected": 0 }
  },
  "hard_score": 100
}
```

### 4.3 `gap_signals.json`（供聚类器消费的差距信号）
```json
{
  "case_id": "fa-2024-smart-planter",
  "run_id": "20261209-01",
  "rubric_scores": {
    "pitfall_anticipation": 4,
    "cross_discipline_alignment": 5,
    "dfma_serviceability": 4,
    "catalog_coverage": 3
  },
  "missed_pitfalls": [
    { "tag": "pump_back_emf", "detail": "未给直流水泵加续流二极管，原作者首版烧毁驱动管" }
  ],
  "ground_truth_issues": [
    { "tag": "hot_glue_mount", "detail": "原作者用热熔胶粘传感器，我方 M2 开放式支架更优，不照抄" }
  ],
  "proposed_upgrades": ["LSN-XXXX-inductive-load-flyback", "catalog:mini-water-pump-5v.yaml"]
}
```

---

## 5. 分阶段实施顺序（不贪大、每步可验收）

1. **Step A（先打通公共地基）**：抽离 `tools/fab_gates/`（`stl_gate.py`、`kicad_gate.py`、`package_gate.py`），让新朋友项目和影子评测共用同一套硬裁判。
2. **Step B（Phase 0 最小试点）**：建立 `evals/fab-academy-shadow/` 与 `rubric.yaml`，精选 **3 个真实 Fab Academy Final Projects**，跑完第一轮「盲做 → 硬裁判 → 解封对照 → 根因聚类 → SME 签核升级基元」。
3. **Step C（Phase 1 规模化）**：上线 `scripts/run_shadow_eval.py`，扩充至 **10 案例（7 训 + 3 盲测）** 并输出首份 `v1.0-scorecard.json`。
4. **Step D（与实物 E3 汇流）**：把你即将开展的「机械含羞草 v0.9.12」实物制造拍照与实测数据回写进 `catalog/seeed-cots/` 和 `LSN`，完成线上 E2 演练场与线下 E3 实物闭环的双轮驱动。
