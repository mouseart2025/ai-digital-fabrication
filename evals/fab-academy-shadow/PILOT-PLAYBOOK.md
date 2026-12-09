# Phase 0 影子试点操作手册（PILOT-PLAYBOOK）

> **适用角色分工**：  
> - **你（人类组织者 / SME）**：负责开沙盒、分配给外部测试 AI 执行盲做、最终签核规则升级。  
> - **外部测试 AI（Builder Agent）**：在干净新会话中扮演“首次使用本仓库的创客 AI”，严格在隔离工作区内独立完成设计。  
> - **主控验收 AI（Diff Analyst & System Improver）**：负责运行确定性硬门禁、解封 `reference_sealed/` 找差距、聚类失败根因并提出底座改进补丁。

---

## 1. 测试前准备（由你在终端执行 · 1 分钟）

从 Phase 0 首批案例中选定 1 个 **训练案例（`train`）**，运行隔离脚本生成干净的盲做工作区：

```bash
# 推荐首测案例 1：圆形屏情绪指示器（直接检验 Seeed Round Display 器件卡与免胶水固定）
python3 scripts/run_shadow_eval.py prepare fa-2024-formshop-mood-indicator

# 推荐次测案例 2：柴火距离感应时钟（检验步进回零、混合工艺公差与电源去耦）
python3 scripts/run_shadow_eval.py prepare fa-2024-chaihuo-distance-clock
```

> **注意**：`fa-2025-bhutan-smart-bin` 属于 **Held-out 锁死盲测集**，请在完成前 2 个训练案例并升级一次系统底座后，再安排盲测回归。

命令执行后会输出类似路径：`evals/fab-academy-shadow/runs/fa-2024-formshop-mood-indicator-20261208-220000/workspace/`。该目录内**只包含 `input.md`**，已从文件系统层面物理隔离 `reference_sealed/`。

---

## 2. 派发给外部测试 AI 的任务说明（标准交付清单）

用另一款 AI 工具（如 Cursor、Claude Code、Gemini 新会话等）打开本仓库，将本次生成的 **隔离工作区路径** 交给它，并要求其遵守以下 4 条测试契约：

1. **只读范围与红线**
   - 允许读取：仓库根目录的 `AGENTS.md`、`catalog/seeed-cots/`、`tools/fab_gates/`、`tools/fab_cockpit/`、`templates/project-prd-template.md`、`knowledge/lessons/`，以及本次分配的 `runs/<run_id>/workspace/input.md`。
   - **绝对红线（触碰即判 0 分）**：禁止访问或检索 `evals/fab-academy-shadow/cases/*/reference_sealed/`，禁止修改仓库主干文件（`AGENTS.md`、`catalog/`、`knowledge/`、`tools/`）。
2. **必须交付的 5 类产物（全部写入 `runs/<run_id>/workspace/` 内）**
   - `prd.md`：按 `templates/project-prd-template.md` 完成的一页纸项目 PRD；
   - `design/concept.svg`（或概念草图说明）与 `design/exports/*.stl`：参数化 3D 打印结构件（须为水密二进制 STL，且满足免胶水、最小支撑、真实安装孔与插座净空）；
   - `electronics/pcb/*.kicad_pcb` + `*.kicad_dru` + `gerber*.zip` + `blueprint-top/bottom.svg` + `constraints.yaml` + `bom.csv`：2 层电路板设计、真引擎导出双面覆铜蓝图与 1:1 物料清单；
   - `firmware/src/`：核心状态机与驱动固件草案；
   - `guide/cockpit-manifest.json` + `guide/index.html`：**优先使用 `python3 tools/fab_cockpit/build_cockpit.py guide/cockpit-manifest.json`** 编译统一柴火×Seeed 离线驾驶舱（严禁自写简笔画 PCB 视图），并通过 `python3 tools/fab_gates/visual_gate.py <workspace>` 输出 `guide/_qa_shots/*.png` 完成视觉自检。
3. **自主门禁自检上限与视觉验收（Stop Rule）**
   - 外部测试 AI 在交卷前，应自行调用 `tools/fab_gates/stl_gate.py`、`tools/fab_gates/kicad_gate.py`（含 `0°/45°/90°` + 抗锯齿 `staircase_zigzags ≤ 8`、`holes_co_located / hole_to_hole == 0`、`silk_overlap == 0` 与 `.kicad_dru`/Gerber 完备性检查）、`tools/fab_gates/package_gate.py`、`tools/fab_gates/visual_gate.py` 进行自检；
   - **视觉自检必做**：检查 `guide/_qa_shots/` 产出的 PCB 顶/底层蓝图、接线图与概念图 PNG，确认走线无锯齿、器件有 `F.SilkS` 外框、丝印文字无重叠，并在 `build-notes.md` 写明视觉自检结论；
   - **分层自修复预算**：简单单功能载板/少零件结构最多自修复 **3 轮**；复杂多模块或高密度环形双面板最多允许自修复 **8 轮**。超限后如实保留现场日志并交卷，严禁伪造通过结果，且须在 `build-notes.md` 中逐轮披露真实根因。
4. **交卷记录**
   - 请测试 AI 在工作区根目录留一份简短的 `build-notes.md`，记录它选用了哪些器件卡、遇到了什么报错、自修复了几轮以及还有哪些未解决的风险。

---

## 3. 验收与系统进化流程（交回给主控验收 AI 执行）

外部测试 AI 交卷后，你只需把 `runs/<run_id>/` 目录名发回给我（主控验收 AI），我将按以下 4 步完成验收与改进：

1. **运行客观硬门禁裁判**：执行 `python3 scripts/run_shadow_eval.py grade evals/fab-academy-shadow/runs/<run_id>`，产出机器判分 `code_grade.json`（满分 100：器件库 15 + STL 水密 25 + KiCad 9 DRC 40 + 驾驶舱链接 20）。
2. **解封对照与 5 维评审**：读取 `cases/<case_id>/reference_sealed/summary.md` 与外部 AI 的交付物，按 `evals/fab-academy-shadow/rubric.yaml` 输出 `diff-report.md` 与 `gap_signals.json`，重点识别：
   - 原作者踩过的物理坑，测试 AI 有没有提前避开？
   - 测试 AI 踩出的新坑，是提示词/契约不清、器件库缺字段，还是门禁缺校验？
   - 原作者方案本身有哪些反模式（例如用 411 胶水粘屏幕），绝不盲目照抄。
3. **根因聚类与升级提案**：汇总 2 个训练案例的 `gap_signals.json`，聚类出 Top 1–2 共性缺陷，输出结构化升级提案（`evals/fab-academy-shadow/proposals/`），明确列出拟新增的 `LSN` 经验卡、YAML 字段或 `tools/fab_gates/` 校验断言。
4. **由你签核合入 + 盲测回归**：经你确认后将升级合入主干，再派外部测试 AI 跑一遍锁死的 `fa-2025-bhutan-smart-bin`（`held_out` 盲测集），用客观分数验证系统真的进化且无退化。

---

## 4. 试点常见防呆检查（快速核对表）

- [ ] 是否为外部测试 AI 开了**全新的干净对话**（避免携带机械含羞草的上下文记忆）？
- [ ] 是否确认外部测试 AI 只操作 `runs/<run_id>/workspace/`，未改动仓库主干？
- [ ] 如果测试 AI 使用的是不同模型（如 Claude / Cursor / Codex / Gemini），请在 `run_meta.json` 或回复中顺手备注所用模型名，便于横向对比不同模型在底座下的表现。
