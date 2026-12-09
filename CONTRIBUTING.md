# 邀请创客教师与开源硬件伙伴一起共创

欢迎加入 **AI Digital Fabrication（AI 数字制造）** 开源共创计划！

这是一个由**柴火创客空间 × Seeed Studio**发起的开源工程底座项目：我们希望把 Fab Academy 经过十余年验证的数字制造工程方法，转化为**人类创客与 AI Agent 共同遵守的公开规则、实测器件库、真引擎硬门禁与可复现项目库**。

## 为什么邀请一线创客教师一起共创？

今天的通用大模型已经很会“写代码、画概念图”，但一落到创客教室和 Fab Lab 里，依然高频踩坑：

- 不知道手头传感器的真实安装孔距，把外壳孔位猜偏 2 mm；
- 画出的 3D 零件在屏幕里好看，一上打印机就悬空炸面、热熔螺母塞不进去；
- 生成的 PCB 缺少铺铜或走线压焊盘，不敢直接发给板厂；
- 缺乏真实课堂里的约束（安全限流、静音、学生可拆装维修、预算与课时）。

**这些只有真正在实验室带过课、打过样的人才知道的工程常识，正是让 AI 从玩具变成可靠助教最关键的拼图。**  
你贡献的一张实测器件尺寸、一条课堂踩坑经验，或一道真实教学项目题，都会直接进入仓库的机器校验管线与 `AGENTS.md` 契约——**让全网接入本仓库的 AI Agent 永久记住，不再重复犯错。**

## 5 种 15 分钟即可上手的共创方式（零代码也可参与）

你不需要熟悉 Python，也不必一定要提 Git Pull Request。**最简单的方式是直接在 GitHub 仓库的 Issues 页面点击“New issue”，选择对应的中文表单填写提交**，由维护者帮你整理合入并署上你的名字；如果你熟悉 Git，也非常欢迎直接提 PR。

| 共创方向 | 适合谁 | 耗时 | 你做什么 | 对应模板 / 目录 |
|---|---|---|---|---|
| **1. 补录一张实测器件卡** | 有游标卡尺和常用模块的老师 | ~15 分钟 | 测量手头常用模块（舵机、屏、传感器、开关）的长宽高、安装孔距、插座朝向与供电电压 | Issue 表单 `01-cots-card` / `catalog/seeed-cots/` |
| **2. 投稿一道真实课堂题目** | 带创客课、STEM 课、竞赛的老师 | ~15 分钟 | 用 1 页纸描述一个真实教学项目（使用场景、必备模块、尺寸与安全红线），作为 AI Agent 的新盲测考题 | Issue 表单 `02-classroom-case` / `evals/fab-academy-shadow/cases/` |
| **3. 校准实验室工艺公差** | 管理 3D 打印机/激光切割机的老师 | ~10 分钟 | 分享实验室机器的实测滑配/紧配间隙、热熔螺母孔径、激光割缝补偿（kerf） | Issue 表单 `03-lesson-or-fabrication-feedback` / `catalog/tolerances.yaml` |
| **4. 沉淀一条防踩坑经验** | 带学生踩过无数坑的老师 | ~15 分钟 | 总结一条“学生和 AI 都容易犯的机电/电路/装配错误”和检查办法，升级为 `LSN-XXXX` | Issue 表单 `03-lesson-or-fabrication-feedback` / `knowledge/lessons/` |
| **5. 认领一次实物打样验收** | 想直接打印/打板试试效果的老师 | 1 次课 | 从 [成果陈列馆（在线版）](https://mouseart2025.github.io/ai-digital-fabrication/showcase/) 选一个项目打印或打板，按 G1–G5 清单拍照反馈实测装配体验 | Issue 表单 `03-lesson-or-fabrication-feedback` |

## 给熟悉 Git / Python 的开发者与极客

1. Fork 本仓库并创建功能分支（如 `feat/cots-oled-1306` 或 `docs/lsn-0021-...`）。
2. 参考对应模板编写文件：
   - 器件卡：参考 `catalog/seeed-cots/` 现有 YAML，必须注明证据等级（`E1_wiki_only` / `E2_official_cad` / `E3_caliper_verified`）。
   - 经验卡片：参考 `templates/lesson-template.md`，放进 `knowledge/lessons/LSN-XXXX-*.md`。
   - 新工具/门禁：核心脚本保持 **Python 3.9+ 零第三方依赖**（外部引擎如 KiCad 9 / `manifold3d` 作为可选增强）。
3. 提交前在根目录运行一次仓库校验，确保 **0 errors**：
   ```bash
   python3 scripts/validate_repo.py
   ```
4. 发起 Pull Request，简要说明你的改动和验证结果。

## 共创准则与署名致谢

- **真实优先于完美**：宁可标明 `E1_wiki_only`（来自官网资料、待卡尺实测），也绝不编造未核验的尺寸或通过率。
- **失败记录同样珍贵**：一次打印翘边、一次舵机掉电重启、一次丝印压焊盘，只要写清原因与修法，就是高价值公共资产。
- **明确署名致谢**：每一位通过 Issue 或 PR 贡献器件卡、课堂题目、经验卡或实物验收照片的老师，都会在对应文件元数据、Git Commit Co-author 与仓库共创致谢名单中明确署名。
