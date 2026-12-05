# Fab Academy 研读与知识蒸馏管线（knowledge/harvest）

本目录是「用 Fab Academy 历届学员的一手实录系统化沉淀工程知识」的**数据层**。方法论来自外部建议，经本仓库实测校正后落地；所有产出遵守 [AGENTS.md](../../AGENTS.md) 的命名、frontmatter 与证据红线。

- 抓取与快筛脚本：[scripts/fa_harvest.py](../../scripts/fa_harvest.py)（8 个子命令）
- 蒸馏产物：[RES-0011](../../research/RES-0011-fabacademy-system-integration-window-limit-harness.md)、[RES-0012](../../research/RES-0012-fabacademy-kicad-2layer-bugs-and-rework.md)、[RES-0013](../../research/RES-0013-fabacademy-wiring-diagram-and-doc-standards.md) 与 [LSN-0009](../../knowledge/lessons/LSN-0009-limit-switch-and-homing-envelope.md)～[LSN-0012](../../knowledge/lessons/LSN-0012-pcb-net-connectivity-and-milling-tolerance.md)
- 证据等级：全部为**外部一手实录**，`evidence: E1`、`lifecycle: draft`；**严禁**据此升级为本地 E2/E3。

## 1. 范围与年代分层

| 优先级 | 年份 | 策略 | 抓取重点 |
|---|---|---|---|
| P0（已执行） | 2024–2026 | 全量 `people.html` + `highlights.html` | System Integration、XIAO + KiCad、外壳与传感器开窗、完整毕业项目 |
| P1（按需） | 2021–2023 | 只扫 highlights 与高产 Lab | 机械传动、限位回零、PCB 排障、外壳卡扣 |
| P2（按需） | 2009–2020 | 仅关键词检索 | 经典机械机构；跳过过时电子周（ATtiny44/45、Eagle、FabModules） |

## 2. 四级漏斗与对应命令

```bash
# Stage 0｜构建可断点续传队列（每行一名学员）
python3 scripts/fa_harvest.py manifest 2024 2025 2026

# Stage 1a｜首页探测（HTTP 状态 + 目录信号 + 关键周页面候选）
python3 scripts/fa_harvest.py probe 2025 --workers 3 --delay 1.0

# Stage 1b｜抓取关键周页面全文到缓存（system-integration / final-project / electronics-* / input / output / mechanical 等）
python3 scripts/fa_harvest.py scan 2025 --require-key system-integration --out ~/.cache/fa-harvest/pages-2025.jsonl

# Stage 1c｜实验室小组实测页（切缝、3D 打印间隙、CNC 铣板线宽）
python3 scripts/fa_harvest.py labs 2025 --out ~/.cache/fa-harvest/labs-2025.jsonl

# Stage 1d｜快筛打分（0–10），回写 manifest
python3 scripts/fa_harvest.py triage 2025 --pages ~/.cache/fa-harvest/pages-2025.jsonl

# Stage 2 辅助｜按主题关键词抽上下文片段（不替代人工精读）
python3 scripts/fa_harvest.py snippets --pages ~/.cache/fa-harvest/pages-2025.jsonl --domains limit-homing sensor-window

# 单页取文本（核对原文引用时用）
python3 scripts/fa_harvest.py text "https://fabacademy.org/2025/labs/.../week16.html"
```

- 并发 ≤ 3、间隔 1–2 秒；缓存默认 `~/.cache/fa-harvest`（HTML 按 `sha256(url)[:16]` 落盘，**不入仓库**）。
- 断点续传：页面已缓存则不重复抓取；`manifest-*.jsonl` 的 `status` 字段（`pending` / `ok` / `skipped`）驱动消费。

## 3. 目录结构

| 文件 | 内容 |
|---|---|
| `manifest-<YEAR>.jsonl` | 每行一名学员：`year/lab/student/url/is_highlight/status/triage_score/triage_breakdown/triage_basis/triage_reason/signals/topic_hits` |
| `probe-<YEAR>.jsonl` | 首页探测结果：`http`、`index_signals`、`key_pages`、`nav_sample` |
| `extractions-<YEAR>.jsonl` | Stage 2 原子抽取：每条含 `extract_id`、`source_url`、`page_key`、`skill_nodes`、`domain`、`kind`、`hardware_context`、`problem`、`root_cause`、`solution_rule`、`quantitative_data`、`quote`（原文引用） |
| `triage-overrides-<YEAR>.json`（可选） | 人工精读后的分数覆盖；命中后 `triage_basis` 记为 `deep-read`。已建 `triage-overrides-2025.json`（5 人）与 `triage-overrides-2026.json`（6 人），即本轮实际精读并抽取证据的学员 |

`domain` 取值：`limit-homing`、`sensor-window`、`wiring-harness`、`pcb-layout`、`process-data`、`docs-bom`、`actuator-mechanics`。

## 4. Stage 1 快筛口径（5 项各 0–2 分，总分 ≥ 6 才进入精读）

1. 闭环完工度（是否有实物运行照片/视频）
2. 系统集成深度（是否讲清外壳、PCB 固定、开孔与理线）
3. 量化实测数据（卡尺公差、示波器、电流/噪声、Group 实测表）
4. 失败与排障记录（“撞了/烧了/断了 → 根因 → 修复”）
5. 工程文件完整度（原理图、PCB、CAD 剖视、标准接线图、BOM）

脚本只提供**信号**（词频、测量密度、失败词、源文件链接），打分与理由仍需人工判断；`triage_basis` 区分 `auto-signal` 与 `deep-read`。

## 5. 已证伪的捷径（重要）

外部建议中「优先读 GitLab 原始源码」的路径**不可用**：

- `gitlab.fabcloud.org/academany/fabacademy/<YEAR>` 年份组（2018–2027）公开 API 下几乎无项目（2025/2026/2024/2018 返回 0 个，2021 仅 1 个 `academany/fabacademy/2021/students/madhurya_fab21`）；
- `academany/fabacademy/2025/labs/chaihuo/site`、`.../students/lei-feng` 等路径为 404（私有）。

因此**以 fabacademy.org 静态学员站点为主数据源**（2024–2026 三届 597 个学员首页全部 HTTP 200）。

## 6. 已知坑

- **JSONL 读写必须用 `split("\n")`**，不能用 `splitlines()`——页面文本含 U+2028/U+2029 会撕裂行（已修）。
- `hashlib` 没有 `sha12`（已修为 `sha256()[:16]`）。
- **2026 届没有 `highlights.html`**（404）；2025/2024 有，`is_highlight` 依此标注。
- 部分 2026 届学员的 2026 版页面**托管在 2025 路径下**（如 `.../2025/labs/bottrop/students/annasophia-brokuf/assignments/13-2026/`），引用时保留真实 URL 并在 `url_note` 说明。
- 2026 版官方评估页 `https://fabacademy.org/2026/nueval/...` 为 404，官方口径引用 2025 版。
- 实验室小组页的数值受设备、刀具磨损与材料批次影响，跨实验室不可直接相加。

## 7. 当前进度（2026-12-05）

| 阶段 | 2024 | 2025 | 2026 |
|---|---|---|---|
| Stage 0 manifest | 221 人 | 190 人（19 highlight） | 186 人 |
| Stage 1 probe | 全部 200 | 全部 200 | 全部 200 |
| Stage 1 scan（关键周全文） | 897/964 页 | 895/910 页 | 777/788 页 |
| Stage 1 triage（≥ 6 分） | 71 人 | 101 人（含 5 人 deep-read） | 89 人（含 6 人 deep-read） |
| Stage 2 extractions | 9 条 / 7 URL（交叉验证定向补抽） | 47 条 / 39 URL | 23 条 / 14 URL |
| Stage 3 蒸馏 | RES-0011～0013 + LSN-0009～0012 已入库（2025/2026 为主体，2024 已回写交叉验证） | | |

三届合计 **79 条抽取 / 38 位独立学员**；2024 届只做**定向交叉验证抽取**（限位安装、视窗、线束、PCB 连通性四类），不做全量精读。

## 8. 下一步

1. ~~2024 届 scan 完成后跑 triage，并按同样口径补 `extractions-2024.jsonl`~~ **已完成**（2024 triage 71 人 ≥ 6；`extractions-2024.jsonl` 9 条已落盘，LSN-0009～0012 与 RES-0011/0012 已回写跨届交叉验证结论）。
2. ~~为 FA-11（机械/机器设计）与 FA-14（系统集成）建立 draft 技能卡（`evidence: E1`）~~ **已完成**（[FA-11](../../skills/nodes/FA-11-mechanical-machine-design.md)、[FA-14](../../skills/nodes/FA-14-system-integration.md)，`maturity: M1` / `status: draft`）。
3. （待用户指令）把 LSN-0009～0012 的规则落到 `projects/01-fab-genome` 的返工：限位立柱包络断言、ToF/光感窗口沉台与挡光环、`generate_pcb.py` 网络连通图断言、指南首页简介与使用说明、电子工程接线图。
4. 4 张 LSN 卡保持 `evidence: E1` / `lifecycle: draft`，不升级；待本地实验或返工产生实测数据后再考虑晋级。
5. 每次新增或修改卡片后运行 `python3 scripts/validate_repo.py`，要求 0 errors / 0 warnings。
