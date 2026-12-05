---
id: LSN-0010
title: 光感／ToF 视窗与漏光：窗口必须是带定位开孔、紧贴透光片与内侧固定结构的“光学部件”，不能贴片了事
type: lesson
source_experiments: []
source_projects: []
skills: [FA-08, FA-14, FA-01, FA-02]
applies_to_process: [mechanical-design, system-integration, 3d-printing, laser-cutting, cnc-milling]
applies_to_hardware: [vl53l0x, vl53l1x, vl53l7cx, phototransistor, apds-9960, xiao-esp32s3]
applies_to_tools: [build123d, kicad, python3]
lifecycle: draft
evidence: E1
created: 2026-12-05
last_reused: 2026-12-05
supersedes: []
---

# LSN-0010｜光感／ToF 视窗与漏光

## 一句话经验

光敏与 ToF 器件的窗口必须当成**光学部件**来做：壳体上要有定位开孔（沉台）、透光片要紧贴器件正前方、内侧要有挡光隔墙与可重复的固定结构、开口尺寸与壳体材料要按“减少内壁反射”取值——把一块黑片浮贴在曲面上，既定位不准也会让读数漂移。

## 来源与上下文

外部一手实录（Fab Academy 2025/2026 学员，**外部声明 E1，本地未复现**）：

- [RES-0011 系统集成：传感器视窗、限位安装与线束](../../research/RES-0011-fabacademy-system-integration-window-limit-harness.md)（§2 汇总 11 条视窗/漏光证据）
- 原子抽取：[extractions-2024.jsonl](../harvest/extractions-2024.jsonl)（1 条）、[extractions-2025.jsonl](../harvest/extractions-2025.jsonl)（`domain = sensor-window` 6 条）、[extractions-2026.jsonl](../harvest/extractions-2026.jsonl)（5 条）
- 涉及学员（独立来源）：barcelona/michael-tucci（2024）；leon/david-fernandez、bottrop/annasophia-brokuf、charlotte/elle-hahn、charlotte/noah-smith、reykjavik/magnus-petursson、kochi/abin-mathew（2025）；bottrop/nico-freiherr、barcelona/gabriel-staceychartrand（2026）

## 预期与实际（外部学员观察）

- 预期：外壳上开个小孔、贴一片透光材料，传感器就能读数。
- 实际：
  - ToF 开孔**略小就会影响读数**；换成白蜡木并缩小开孔后，壳体**内部反射/光学干扰比原型更严重**，不得不把开孔改大（nico-freiherr）。
  - 第二版把**小玻璃片直接放在 ToF 正前方**并粘在适配器外侧，同时把开口显著加大，才获得更清晰的光路（同上）。
  - 红外对射在户外日光下会误触发，环境光突变会短暂“淹没”传感器（elle-hahn）；VL53L7CX 在日光下很不准（noah-smith）；VL53L1X 实测多数表面误差 5 mm 内（magnus-petursson）。
  - 3D 打印分体壳之间会漏光，需要专门加**接缝/止口**（annasophia-brokuf）。
- 是数字结果还是实物结果：实物结果（读数漂移、误触发）+ 设计参数（FoV 25°、倾角 12°、间距 115 mm、工作距离 500 mm）。

## 原始证据

| 事实 | 数值／要点 | 来源 |
|---|---|---|
| 开孔过小影响读数；改版把玻璃片直接放在传感器正前方并加大开口 | 开口“显著更大” | [bottrop/nico-freiherr week20](https://fabacademy.org/2026/labs/bottrop/students/nico-freiherr/assignments/Week_20/week20/) |
| 木质壳体内部反射更严重 → 扩大开孔改善光学条件 | — | 同上 |
| 适配器：热熔螺母 + 螺丝固定传感器，透光片粘入适配器后对准壳体开孔固定 | — | 同上 |
| 多 ToF 布局：FoV 25°、外侧倾角 12°、间距 115 mm、500 mm 内稳定 | 25° / 12° / 115 mm / 500 mm | [bottrop/nico-freiherr week16](https://fabacademy.org/2026/labs/bottrop/students/nico-freiherr/assignments/Week_16/week16/) |
| 光电管阵列加内部挡板 + 真空成型透明 PVC 罩 | 4 颗光电管 / 4 道挡板 | [leon/david-fernandez week16](https://fabacademy.org/2025/labs/leon/students/david-fernandez/assignments/week16.html) |
| 半透明亚克力盖板让光电管读环境光，电路板保持封闭 | 琥珀色半透明亚克力 | [barcelona/gabriel-staceychartrand week12](https://fabacademy.org/2026/labs/barcelona/students/gabriel-staceychartrand/assignments/week12.html) |
| 分体打印壳加接缝防漏光 | — | [bottrop/annasophia-brokuf week16](https://fabacademy.org/2025/labs/bottrop/students/annasophia-brokuf/assignments/16/) |
| 烟色亚克力是半透材料，不能当遮光件 | — | [kochi/abin-mathew final project](https://fabacademy.org/2025/labs/kochi/students/abin-mathew/projects/final-project/) |
| 壳内用导墙定位 PCB + 在 ToF 正前方开无遮挡窗口 | — | [barcelona/michael-tucci final project](https://fabacademy.org/2024/labs/barcelona/students/michael-tucci/final_project.html) |

## 根因与替代解释

- 已确认根因：①透光片与器件之间存在间隙，且没有挡光隔墙，发射光在窗口内壁反射回接收端；②开孔尺寸与壳体材料决定了内壁反射量，却没被当作光学参数；③分体壳接缝漏光；④环境光（尤其日光中的红外）污染读数。
- 未排除的解释：nico-freiherr 的读数改善同时来自“玻璃片紧贴”和“开口加大”，两者贡献未分离；不同木种的反射率差异也未单独测量。
- **跨届交叉验证结果（2024–2026）**：「壳体必须为光敏/ToF 器件提供定位结构 + 无遮挡窗口」已由三届独立学员验证（2024 michael-tucci 导墙定位 PCB + ToF 窗口；2025 david-fernandez 内部挡板 + 透明罩；2026 nico-freiherr 定位开孔 + 玻璃片紧贴 + 适配器固定）。「开口过小/内壁反射导致读数漂移」目前仅 2026 nico-freiherr 一例给出完整因果链，仍需更多独立复现。

## 修复与复测

- 外部学员的修复：定位开孔 + 透光片紧贴 + 加大开口 + 热熔螺母/螺丝固定适配器 + 内部挡板 + 壳体止口 + 透明罩。
- **本地复测：尚未进行**（本卡为 E1 外部声明）。本项目前端光感/ToF 窗口的返工将按本卡规则执行并回写。

## 可复用规则

1. **窗口三要素**：定位开孔/沉台（给出确定位置）+ 透光片紧贴器件正前方 + 内侧固定结构（热熔螺母 + 螺丝或卡扣）。禁止“贴片式浮贴”。
2. **挡光**：多器件阵列逐器件加内部隔墙限定视场；分体壳做止口防漏光。
3. **开口尺寸**：按“减少内壁反射”取值，而不是“刚好露出传感器”；换材料或改开口后必须重测。
4. **布局先算再摆**：多 ToF 用 FoV 与倾角算最小间距（本例 25°/12°/115 mm）。
5. **环境光写进文档**：明确室内/日光假设、阈值与去抖策略，并记录误判率。
6. **材料属性要选对**：半透材料（烟色/琥珀色亚克力）只能做透光窗，不能当遮光件。

## 适用与不适用条件

- 适用：光电管、光敏电阻、APDS-9960、VL53L0X/L1X/L7CX 等带光学窗口的器件；3D 打印、激光切割与 CNC 铣削壳体。
- 不适用：需要全向受光或刻意做漫射的场合（如环境光采集），此时应反向设计为“无遮挡 + 扩散片”。
- 数值边界：FoV/倾角/间距为 VL53L0X 的单项目计算结果，换器件必须重算。

## 反模式

- **黑片浮贴曲面**：无定位、无固定、无光路控制（本项目当前状态）。
- **把半透亚克力当遮光件**。
- **凭感觉摆多颗 ToF**：不看 FoV 就排布，互相串扰。
- **忽略环境光**：只在实验室灯光下验证就宣称可用。

## 资产更新

- 技能卡：待回写 FA-08（输入设备）与 FA-14（系统集成）——本仓库当前尚无 FA-14 技能卡。
- 模板／检查表：建议在 `templates/` 增加“光学窗口检查表”（开孔/沉台、透光片间隙、挡光、固定、环境光假设）。
- Genome／生成器：窗口应作为可校验字段（开孔尺寸、透光片间隙、固定方式）。
- 研究队列：无。
- 教学或人类最低能力清单：光学窗口的“定位 + 光路 + 固定”三要素应列入系统集成最低能力。

## 复用记录

| 日期 | 实验／项目 | 条件是否相同 | 结果 | 对规则的修改 |
|---|---|---|---|---|
| 2026-12-05 | 首次建卡（外部来源聚合） | — | — | — |

至少一次跨任务复用并记录后，才考虑从 `draft` 晋级为 `validated_pattern`；本卡当前无本地证据，不得升级为 E2/E3。

## 失效与替代

- 何时失效：器件自带出厂光学封装且工作距离远大于窗口厚度时，透光片间隙的影响会减弱；使用带环境光抑制的新一代 ToF 时环境光约束可放宽。
- 替代关系：与 [LSN-0011](LSN-0011-harness-connectors-and-serviceability.md)（传感器线束与可维护性）互补。
