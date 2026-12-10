---
id: DIFF-XXXX
case_id: fa-YYYY-<slug>
run_id: pilot-XX-<slug>
foundation_version: 0.6.x
human_author: 待填写
human_source_url: ""
agent_hard_score: "0/100"
created: YYYY-MM-DD
harvested_to: [] # 如 LSN-XXXX, REVIEW-XXXX
---

# Agent vs. 人类作者对标复盘｜`<case_id>` vs. `<run_id>`

> 本模板由 `python3 scripts/run_diff_audit.py <run_dir>` 解封 `reference_sealed/summary.md` 后配合 `diff_packet.md` 填写。严禁在 `code_grade.json` 生成前解封人类参考答案。

## 1. 基线快照（单源实测）

| 维度 | 人类作者（`reference_sealed/`） | AI Agent（`<run_id>`） | 关键差异 |
|---|---|---|---|
| 主控与传感器 | | | |
| 执行器与供电 | | | |
| 结构与制造工艺 | | | |
| PCB 与接线方式 | | | |
| 固件与验证方式 | | | |
| 交付与文档形态 | | | |

## 2. 四象限差距拆解（4-Quadrant Gap Analysis）

### 象限 A｜人类作者赢了哪里（Human Wins — 最值钱的物理世界经验）

> 人类在实物装配、返工、胶粘/接线/环境干扰/真实手感中踩出来的“物理坑”，而 Agent 在数字世界里没有意识到或简化掉了。

- **差距 1**：
  - 人类实录现象：
  - Agent 当前设计盲区：
  - 拟转化底座资产（门禁 / 模板 / COTS 库 / LSN）：

### 象限 B｜Agent 赢了哪里（Agent Wins — 底座确定性工程优势）

> Agent 依靠参数化 CAD、自动化门禁、COTS 数字孪生库或 C++ SIL 测试直接消除的人类经典返工点。

- **优势 1**：
  - 人类作者痛点：
  - Agent 实际解法与实测证据：

### 象限 C｜双方共同的硬骨头（Shared Hard Problems — 下一阶段研发主战场）

> 人类返工了、Agent 也未彻底解决（或仅靠软约束/人工步骤绕过）的真实工程难点。

- **难点 1**：
  - 双方现状：
  - 拟立项工具或门禁：

### 象限 D｜人类作者的过时/妥协做法（Outdated / Compromised Human Practices）

> 人类因工期、缺工具或当年器件限制采取的临时补救（如 411 胶粘屏幕、手工飞线、硬编码演示），Agent **不应**盲目模仿。

- **条目 1**：
  - 人类做法与原因：
  - 为何不应模仿：

## 3. 知识回流收口清单（Rule 14）

- [ ] 是否已将象限 A/C 的通用物理红线沉淀为 `knowledge/lessons/LSN-XXXX-*.md`？
- [ ] 是否已将跨案例对比结论汇总进 `knowledge/reviews/REVIEW-XXXX-*.md`？
- [ ] 是否需要回写 `catalog/seeed-cots/`、`catalog/tolerances.yaml` 或 `tools/fab_gates/`？
- [ ] 是否已同步刷新 `knowledge/README.md` 并通过 `python3 scripts/validate_repo.py`？
