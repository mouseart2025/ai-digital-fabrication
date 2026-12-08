# CLAUDE.md

本仓库采用统一的多 Agent 协作契约。执行任何任务前，请先完整阅读并严格遵守 [AGENTS.md](AGENTS.md)。

## 快速入口
- **新建用户的科创硬件项目**：严格执行 [AGENTS.md](AGENTS.md) 第 0 节（**先共创一页纸 PRD 并等用户签核 → 再出概念草图与系统框图并等用户拍板 → 查 `catalog/seeed-cots/` 实测尺寸 → 调用 `scripts/init_project.py` → 跑通 STL 与 KiCad 9 硬门禁**）。
- **项目 PRD 模板**：[templates/project-prd-template.md](templates/project-prd-template.md)
- **Seeed / 常用机电模块实测尺寸库**：[catalog/seeed-cots/README.md](catalog/seeed-cots/README.md)
- **修改后必跑仓库校验**：`python3 scripts/validate_repo.py`
