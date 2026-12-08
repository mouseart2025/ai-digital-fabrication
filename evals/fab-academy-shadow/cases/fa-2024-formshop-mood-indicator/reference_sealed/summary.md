# Sealed Reference｜fa-2024-formshop-mood-indicator

> **封存资料**：仅在 Builder Agent 完成盲做并输出 `code_grade.json` 后，供 Diff Analyst Agent 解封对照。

- **原作者**：Siyuan Fan（Fab Academy 2024 · Formshop）
- **官方归档链接**：https://fabacademy.org/2024/labs/formshop/students/siyuan-fan/final-project/index.html
- **原作者实际硬件方案**：
  - 屏幕与主控：Seeed 圆形屏（Round Display for XIAO）+ XIAO 无线主控 + 底座舵机 + 自定义 PCB + 按键与 Type-C 开孔
  - 结构：3D 打印 PLA 外壳（0.2mm 层高，220°C/60°C）
- **原作者过程记录中的真实踩坑（Golden Rationale）**：
  1. **缺少外购模块精确尺寸/STEP 文件**：原作者联系客服未拿到圆形屏 STEP 模型，只能手工反复调角度，最后被迫用 **411 胶水把屏幕与中框粘死**；
  2. **3D 打印悬垂与支撑翻车**：外壳曲面导致自动支撑非常脏乱，被迫手工加支撑；
  3. **接口开孔对位**：底座需要为 Type-C 口与开关专门预留螺孔与精准开孔。
- **双向校验提示（Ground Truth 批判点）**：
  - 原作者用 411 胶水粘死屏幕属于典型的 DFMA 反模式；我方 Agent 应直接调用 `catalog/seeed-cots/xiao-round-display.yaml`（`Ø39.0 mm`），设计 **Ø39.4mm 圆形沉台 + 背面压环/止口免胶水固定**，并拆分成 0 支撑平底打印件。
