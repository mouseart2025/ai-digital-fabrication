# Evolution Proposal 001｜Wave 1 跨案例根因聚类与系统升级提案

- **状态**：`APPROVED_AND_MERGED`（已获 SME 全批签核，合入主干并进入 Wave 2 盲测回归）
- **依据样本**：`pilot-01-mood-indicator`（96.0/100）+ `pilot-02-distance-clock`（96.8/100）
- **目标**：修复 Wave 1 暴露的底座事实冲突与硬门禁盲区，再以 `fa-2025-bhutan-smart-bin`（Held-out）做 Wave 2 盲测回归验证。

---

## 1. 为什么必须升级？（核心诊断）

两份外部测试 AI 的盲做表现非常亮眼，但**两份都拿了 `hard_score = 100/100` 本身就是一个重要警报**：
- 我们的硬门禁目前**过于宽松**，没拦住 `pilot-01` 缺失 Gerber / `.kicad_dru` / 交互式 3D 驾驶舱，也没拦住 `pilot-02` 的 **119 条非 `0°/45°/90°` 任意角折线走线**；
- 更有价值的是，`pilot-01` 反向帮我们抓出了 `catalog/seeed-cots/xiao-round-display.yaml` 的**真实尺寸冲突（Ø39.0 vs 官方壳沉台 Ø43.0）与致命引脚陷阱（D6 = 背光 BG_LIGHT）**！这正是 Anthropic 影子评测飞轮「用真实任务反向进化底座」的典型收益。

---

## 2. 跨案例根因聚类与 Top 3 升级动作（待 SME 签核）

### 升级项 A（P0 · 器件库纠错与补强）：修正 `xiao-round-display.yaml` 并补全封装说明
- **对应信号**：`GAP-P01-01`、`GAP-P01-02`
- **拟改动文件**：
  1. `catalog/seeed-cots/xiao-round-display.yaml`：
     - 明确区分「显示屏视窗/PCB 标称 Ø39.0mm」与「官方 3D 外壳 STL 实测沉台 Ø43.0mm（含外框）」，并在 `evidence_level` / `notes` 中要求首件卡尺实测并参数化 `--module-dia`；
     - 在 `electrical` 中以高危警示标注 **`D6 = BG_LIGHT`（屏幕背光）**，明确禁止将 D6 当作普通外设 PWM 引脚释放，USB 供电场景优先释放 `A0/D0`（电池 ADC）；
  2. `catalog/seeed-cots/*.yaml`：
     - 统一补充 `kicad_standard_footprint` 回退字段（例如 `Connector_PinHeader_2.54mm:PinHeader_1x07_P2.54mm_Vertical`、`Connector_JST:JST_PH_B3B-PH-K_1x03_P2.00mm_Vertical`），避免外部 AI 每次全盘搜索不存在的 `Mimosa.pretty`。

### 升级项 B（P0 · 硬门禁升级）：堵住 `kicad_gate.py` 与 `package_gate.py` 的 4 个盲区
- **对应信号**：`GAP-P01-03`、`GAP-P02-01`、`GAP-P02-02`、`GAP-P02-03`
- **拟改动文件**：
  1. `tools/fab_gates/kicad_gate.py`：
     - 新增 **走线角度门禁（`LSN-0016`）**：扫描 `.kicad_pcb` 所有 `(segment ...)`，凡非 `0°/45°/90°`（容差 ±0.5°）直接报错，环形走线必须使用 KiCad 原生 `(gr_arc ...)` / `(pcb_arc ...)`；
     - 新增 **临时目录隔离**：强制使用 `tempfile.TemporaryDirectory()` 存放 DRC JSON，彻底杜绝读取残留 `/tmp/drc.json` 假 PASS；
     - 新增 **制造完备性检查（warning/score 扣分项）**：检查同目录是否产出 `.kicad_dru` 与 `gerber*.zip`（或 `gerber/`）；
  2. `tools/fab_gates/package_gate.py`：
     - 新增 **驾驶舱交互能力分级检测**：区分“静态链接页”与“含 3D/PCB 视图的交互式驾驶舱”（避免 8 KB 纯静态页与 1.5 MB 交互驾驶舱同拿满分）。

### 升级项 C（P1 · 经验沉淀与手册校准）：新增 `LSN-0017` 并微调 `PILOT-PLAYBOOK.md`
- **对应信号**：`GAP-P02-04`、`GAP-P01-01`
- **拟改动文件**：
  1. `knowledge/lessons/LSN-0017-circular-pcb-and-round-display-pitfalls.md`（新增）：
     - 沉淀本次两份试跑验证出的 3 条高复用规律：① 圆形屏 `D6=BG_LIGHT` 避坑与 Ø39/Ø43 实测裁决；② 高密度环形双面板（如 12×WS2812B + 中心大孔）的「内环电源走廊 + 外环数据走廊 + `pcb_arc` 真圆弧」布线范式；③ 3D STL 统一在装配坐标系导出（打印摆放交由切片软件一键自动贴床），以便下游自动干涉校验。
  2. `evals/fab-academy-shadow/PILOT-PLAYBOOK.md`：
     - 将“自修复 ≤ 3 轮”校准为分层预算（简单载板 ≤ 3 轮，复杂多模块/环形板 ≤ 8 轮，但必须全量如实记录每轮根因）。

---

## 3. 回归验证计划（Wave 2 · Held-out）

获 SME 签核并合入升级项 A/B/C 后：
1. 先对 `pilot-01` 和 `pilot-02` 原卷重跑新版 `run_shadow_eval.py grade`，确认新版硬门禁能精准抓出上述盲区（预期分数下降而非虚高 100/100）；
2. 启动 Wave 2 Held-out 盲测：`fa-2025-bhutan-smart-bin`（不丹智能垃圾桶，全新未见案例），检验升级后的底座是否能一次避开上述坑点且无过拟合。

---

## 4. SME 签核区

- [ ] 批准 **升级项 A**（修正 `xiao-round-display.yaml` + 补全 KiCad 标准封装回退）
- [ ] 批准 **升级项 B**（升级 `kicad_gate.py` 与 `package_gate.py` 硬门禁）
- [ ] 批准 **升级项 C**（新增 `LSN-0017` + 校准 `PILOT-PLAYBOOK.md` 迭代预算）
