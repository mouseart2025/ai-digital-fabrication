# AGENTS.md｜AI 协作操作契约

本文件面向参与 `ai-digital-fabrication` 仓库维护、研究、实验与代码生成的 AI Agent。执行任何修改前，请先遵守本契约。

## 1. 启动阅读顺序

1. [README.md](README.md)：项目定位、四类核心产物与目录总览。
2. [docs/PRD-v0.1.md](docs/PRD-v0.1.md)：范围边界、双轴评价（M0–M4 / E0–E3）与安全原则。
3. [context/lab-profile.md](context/lab-profile.md)：真实设备、材料、库存与板厂工艺约束（涉及具体硬件或制造任务时必读）。
4. 对应任务上下文：
   - 能力映射与研究：[skills/skill-tree-v0.1.md](skills/skill-tree-v0.1.md)、[knowledge/README.md](knowledge/README.md)、[knowledge/research-queue.md](knowledge/research-queue.md)
   - 首项目开发：[projects/01-fab-genome/experiment-plan.md](projects/01-fab-genome/experiment-plan.md)

## 2. 目录与文件命名约定

所有新建文件必须使用小写英文/数字短横线命名（`kebab-case`），并带标准 ID 前缀，便于脚本校验与跨文件引用：

| 对象类型 | 存放目录 | 命名格式 | 模板 |
|---|---|---|---|
| 技能点卡片 | `skills/nodes/` | `FA-XX-<slug>.md` 或 `AI-XX-<slug>.md` | [templates/skill-card.md](templates/skill-card.md) |
| 资源/研究卡 | `research/` | `RES-XXXX-<slug>.md` | [templates/resource-card.md](templates/resource-card.md) |
| 实验报告 | `experiments/` | `EXP-XXXX-<slug>.md` | [templates/experiment-report.md](templates/experiment-report.md) |
| 经验/模式卡 | `knowledge/lessons/` | `LSN-XXXX-<slug>.md` | [templates/lesson-card.md](templates/lesson-card.md) |
| 阶段知识复盘 | `knowledge/reviews/` | `REVIEW-XXXX-<period>.md` | [templates/knowledge-review.md](templates/knowledge-review.md) |
| 公开过程日志 | `projects/<project>/log/` | `log-XX-<slug>.md` | [templates/build-log.md](templates/build-log.md) |

## 3. Frontmatter 与证据红线

- **严禁无证据升级**：任何技能卡、资源卡或实验报告标记为 `evidence: E2` 或 `E3` 时，必须在正文或 frontmatter 中包含指向真实本地实验/项目证据的相对路径链接。
- **区分外部声明与本地观察**：从外部网页、论文、仓库摘录的能力只能写入“外部声明”并保持 `E0`/`E1`，不得直接写入“本地观察与证据”。
- **单次实验不直接晋级模式**：经验卡初始 `lifecycle` 必须为 `draft`，至少经过一次跨任务复用并记录在复用表中，才可升级为 `validated_pattern`。
- **不静默删除历史**：过时、冲突或失败记录应标记为 `deprecated` / `rejected` 并注明替代项，不得直接删除失败历史。
- **零幻觉硬件参数**：涉及引脚、电压、电流、封装、材料厚度与加工参数时，必须引用 [context/lab-profile.md](context/lab-profile.md) 或已验证数据手册；缺失信息显式标记为待确认，严禁编造。

## 4. 权限与安全红线

- **可自动执行**：读取公开来源、整理卡片、更新索引与研究队列、运行本仓库校验脚本、在沙盒中运行已审查的参数化脚本或数字验证测试。
- **必须人工批准**：执行未审查的外部代码或安装脚本、PCB 投板与采购、直接控制物理制造设备、修改安全边界参数、将未经验证的结论升级为 E2/E3。

## 5. 修改后自检

每次新增或修改文档、模板或卡片后，运行仓库校验脚本确认零报错：

```bash
python3 scripts/validate_repo.py
```
