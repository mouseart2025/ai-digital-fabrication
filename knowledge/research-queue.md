# 研究队列 v0.1

研究队列把外部发现和内部经验转化为可执行问题。它不是愿望清单；进入 P0 的问题必须有明确的下一步产物。

## 优先级口径

- **P0**：阻断 Fab Genome G0～G2 或学习闭环的最小运行。
- **P1**：影响首项目后半程、第二变体与独立复现。
- **P2**：后续项目或长期能力，不在首项目前大规模铺开。

| Question ID | 优先级 | 技能映射 | 要回答的问题 | 最小下一步产物 | 状态 |
|---|---|---|---|---|---|
| Q-0001 | P0 | AI-00、AI-02、AI-04、FA-01 | Genome 如何同时表达叙事、形态、电子接口、行为和验收，并保持字段间一致？ | 已完成 [EXP-0102](../experiments/EXP-0102-genome-schema-and-boundaries.md)（`platform`/`genome` 双层 Schema、双变体 + 非法样例 + 校验脚本）；下一步：`EXP-0101` 叙事自动映射 | testing |
| Q-0002 | P0 | AI-02、AI-04、FA-01、FA-02、FA-04 | 哪些工具链能生成可编辑、可重复构建、可做几何检查的参数化 CAD，而非只输出网格或图片？ | 已完成 [RES-0001](../research/RES-0001-build123d-and-mcp.md)、[RES-0007](../research/RES-0007-benchcad-and-embodied-cad.md)、[RES-0018](../research/RES-0018-sculta-pure-rust-cad-engine-evaluation.md) 与 [EXP-0103](../experiments/EXP-0103-sculta-vs-manifold3d-enclosure-ab.md)，并落地 `tools/fab_cad/`（`profiles.py`/`laser_primitives.py`/`mech_primitives.py`/`organic_shell.py`）+ `dfm_gate.py` 几何硬门禁 | validated |
| Q-0003 | P0 | AI-02、AI-04、FA-05 | AI 在原理图、封装、引脚、电源树、Layout、ERC／DRC 中分别能可靠承担什么？ | 已完成 [RES-0002](../research/RES-0002-kicad10-cli-and-mcp.md)、[RES-0008](../research/RES-0008-schgen-pcbschemagen-embedgym.md)、[RES-0025](../research/RES-0025-single-source-eda-freerouting-and-kicad-ipc-api.md) 与 [LSN-0028](lessons/LSN-0028-declarative-2layer-pcb-compiler-architecture.md)，并落地声明式单源 `compile_electronics.py`、`fab_sch`、`fab_pcb`、`dsn_export.py` 与 `kicad_gate.py` 全闭环 | validated |
| Q-0004 | P0 | AI-01、AI-06、FA-03、FA-08、FA-09 | XIAO + Grove 原型需要哪些真实数据手册、库、引脚和测量，才能避免硬件幻觉并冻结投板接口？ | 已完成 [RES-0004](../research/RES-0004-seeed-opl-kicad-library.md)、[LSN-0018](lessons/LSN-0018-cots-module-dimension-and-cad-acquisition-pipeline.md)，并建成 `catalog/seeed-cots/`（115 张参数卡）、85 款 3D 实模（53 款 451 端口几何标定，`calibrate_ports.py --audit-all` 85/85 PASS）与 `cots_clearance_gate.py` | validated |
| Q-0005 | P1 | AI-02、AI-04、AI-05、FA-07 | 如何把 PCB 制造文件检查、裸板检查、装配、限流通电和板级测试纳入自动证据链？ | 板级测试计划与制造放行检查表 | queued |
| Q-0006 | P1 | AI-05、FA-14 | 实物测量、照片、日志和失败如何结构化回写到 Genome、CAD、PCB 或固件的正确层级？ | 已建 [RES-0006](../research/RES-0006-wokwi-cli-and-pytest-embedded.md)、[RES-0008](../research/RES-0008-schgen-pcbschemagen-embedgym.md)；下一步：物理反馈记录格式 + `EXP-0106` 闭环实验 | queued |
| Q-0007 | P1 | AI-03、AI-08、AI-09 | 如何监测仓库／文档版本、去重、比较变化，并把外部声明与本地证据分开？ | 一个来源变化检测与复核原型 | queued |
| Q-0008 | P1 | AI-06、AI-09 | 什么样的 Lesson 才能在下一任务中被 Agent 正确检索、复用、验证或否定？ | 一条真实实验经验卡 + 一次跨任务复用记录 | blocked：等待首个真实实验 |
| Q-0009 | P2 | AI-06、FA-00 | AI 参与后，哪些基础技能仍需亲手训练，哪些只要求审核能力？ | 人类最低能力清单的实验化评价方案 | queued |
| Q-0010 | P2 | AI-08、AI-09 | 如何表示结论冲突、版本替代、经验失效和资源弃用，而不丢失历史？ | 冲突／替代关系的最小数据示例 | queued |
| Q-0011 | P1 | AI-04、FA-02、FA-03 | 如何将「AI 30 秒 WOW 外观流 + 有机外衣/参数化 COTS 内胆混合管线」与真实 Image-to-3D 网格（自动水密抽壳、锥形免内撑承插口、QEM 减面）整合进主线？ | 已完成 [RES-0020](../research/RES-0020-ai-wow-id-and-hybrid-organic-shell-pipeline.md)、[EXP-0104](../experiments/EXP-0104-star-nightlight-hybrid-shell.md)（E3 实物闭环）、[EXP-0105](../experiments/EXP-0105-cloud-nightlight-hybrid-reuse.md)（云朵跨形态零改模复用）、通用引擎 `tools/fab_cad/organic_shell.py`、可选适配器 `tools/adapters/image_to_3d/`、`dfm_gate.py` 低 Z 内腔悬垂告警与 `build_cockpit.py` 浏览器 CMF/透视内胆升级，[LSN-0033](lessons/LSN-0033-hybrid-organic-shell-and-parametric-cots-chassis-e3.md) 已晋级 `validated_pattern` | validated |
| Q-0012 | P2 | AI-02、AI-04、FA-01 | 能否用 1 MB 零依赖路径追踪引擎 [Bndrwe/bob](https://github.com/bndrwe/bob)（兼容 Sculta-Pipe）作为 `tools/adapters/` 可选离线写实渲染器，补齐 Stage 1 `clay_fallback` 无生图 API 时的工业设计渲染短板？ | 已在独立 Linux x86_64 沙盒完成 `v0.1.8`（1.1 MB）四组实测：XIAO 底座 `38.7 ms` / `shell(2.6)` 方盒 `6.9 ms` / 渐开线齿轮对 `9.2 ms`（内置 `clearance=0.0838 mm`）均全水密且 **100% 通过 `dfm_gate.py`**；但 960×720@64spp 2 核渲染需 `24–46 s`、`units("mm")` 下木纹/灯光尺度需手动调教，且仍缺 `darwin-arm64`/`win64` 二进制与 STEP 导出。结论：**不并入主线**，保留为 `SRC-BOB` 观察项，待跨平台二进制就绪或云端 Linux 服务端需要时再通过 `tools/adapters/` 接入 | watch |
| Q-0013 | P1 | AI-02、AI-04、FA-05 | 如何实现 `fab_sch` ↔ `fab_pcb` 单源网表同源编译、高密/差分/4 层 PCB 外部布线器回环（FreeRouting DSN/SES / EasyEDA Pro），并平滑应对 KiCad 10/11 废弃 SWIG `pcbnew` 向 IPC API 迁移？ | 已完成 [RES-0025](../research/RES-0025-single-source-eda-freerouting-and-kicad-ipc-api.md) 并全部编码验证：`tools/fab_pcb/compile_electronics.py`（`fab-electronics/v1` + `SCH-PCB-01`）、`tools/fab_pcb/dsn_export.py`（`build_pcb.py --export-dsn/--import-ses`）、`tools/adapters/freerouting_cli/`（GPL-3.0 子进程隔离）与 `tools/fab_gates/kicad_gate.py`（三层版本感知无头后端 + `--refill-zones`） | validated |
| Q-0014 | P2 | AI-04、AI-05、FA-01 | 如何构建零脆弱性的驾驶舱无头浏览器视觉回归（WebGL 首帧非白屏、暗/浅色对比度、按钮截断）与 `image_to_3d` / `laser_slicer` 适配器网格清洗闭环？ | 已完成 [RES-0026](../research/RES-0026-cockpit-visual-regression-and-final-adapters.md) 并全部编码验证：`tools/adapters/image_to_3d/bridge.py` + `tools/adapters/laser_slicer/bridge.py`（全部 8/8 适配器具备可执行桥接）与 `tools/fab_gates/cockpit_visual_regression.py`（V1–V6 确定性视觉不变量） | validated |

## v0.18.0 后非实物工程演进排期（按顺序推进）

| 批次 | 事项 | 模式 | 核心目标与验收 |
|---|---|---|---|
| **Batch 1（已完成）** | GitHub CI 与本地发布门禁 100% 对齐 | 直接实施 | `check_release.py --ci` 已接入 `.github/workflows/validate.yml`，PR 级自动跑 603+ 单测、`cockpit_gate --audit-showcases` 与 `calibrate_ports --audit-all` |
| **Batch 2（已完成）** | COTS 器件库（115 张）↔ 3D 实模（85 款）双向打通 | 直接实施 | 批量补齐 10 张高频 COTS YAML 的 `model_3d:` 绑定（7 → 17 张），并实测标定 3 款高频 XIAO 扩展板（53/85 标定模型、451 端口，`calibrate_ports --audit-all` 85/85 PASS） |
| **Batch 3（已完成）** | 原理图 ↔ PCB 单源网表 + 高密回环 + KiCad IPC API 兼容 | **先出 `RES-0025` 再编码** | 对应 `Q-0013`：已完成 [RES-0025](../research/RES-0025-single-source-eda-freerouting-and-kicad-ipc-api.md)、`compile_electronics.py`、`dsn_export.py`、`freerouting_cli` 适配器与 `kicad_gate.py` 三层无头升级（11 项新增单测 + 全仓 9/9 PASS） |
| **Batch 4（已完成）** | 补完最后 2 个适配器（`image_to_3d` / `laser_slicer`）+ 驾驶舱无头视觉回归 | **先出 `RES-0026` 再编码** | 对应 `Q-0014`：已完成 [RES-0026](../research/RES-0026-cockpit-visual-regression-and-final-adapters.md)、`image_to_3d`/`laser_slicer` 子进程桥接（8/8 适配器全可执行）与 `cockpit_visual_regression.py`（V1–V6 确定性不变量，8 项新增单测 + 全仓 9/9 PASS） |
| **Batch 5（已完成）** | 历史研究队列盘点结项 + 多工艺 Starter 脚手架升级 | 直接实施 | 已结项回写 `Q-0002/0003/0004` 为 `validated`，升级 `scripts/init_project.py --track fdm\|laser\|hybrid\|uav`（含单源 `electronics-manifest.json`、轨道专属 spec 与 `bom.csv`）并新增 `scripts/test_init_project.py` |

## 入队规则

1. 映射至少一个技能点、项目阶段门或明确能力缺口。
2. 写清下一步可交付物，而不是只写“关注”“研究一下”。
3. 外部进展先附统一的 Resource Card（`research/RES-XXXX-*.md`）；内部问题先附实验、项目或经验来源。
4. 标出是否涉及代码执行、私有数据、采购、投板或设备安全。
5. 完成、拒绝或延后都记录原因；不从队列中静默消失。

## 出队与复盘

- 已回答：链接结论、证据及更新的技能／规则。
- 不可行：记录阻断条件，转为 `blocked` 或 `rejected`。
- 不再重要：说明范围或优先级变化，转为 `watch`。
- 产生新问题：保留父子关系，避免问题无限扩散而无结果。
