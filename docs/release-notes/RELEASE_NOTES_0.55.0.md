# MCP_CREO_MechDog 0.55.0

- 发布日期：2026-12-02
- 类型：MINOR（公开工具 117，内置验证放样种子 12 枚）
- 上一版本：0.54.2
- 基线：`main@b22e50c4fb661e3533fe1dacc6eb066c688f3132`

## 本版交付

### [FEAT-106](../work-items/FEAT-106.md)：草图快捷原语、`creo_new_loft_part` 紧凑回执、B 样条切除采样与回调诊断分层

- 草图新增 `rounded_rectangle`（`min`/`max`/`corner_radius`）与 `slot`（`start`/`end`/`radius`）快捷原语，确定性展开为闭合的原生 `line`+`arc` 实体，全链路零 C++ 改动复用。
- `creo_new_loft_part` 新增 `response_detail="compact"`，精简回包中的 `operations` 与 `seed_preflight`。
- `ExtrudeOp` 新增 `b_spline_cut_approximation_segments`（`mode="cut"` 有效），在准入前派生带 `approximation_segments` 的草图并回传 `b_spline_cut_adaptation`，规避 Creo 10 原生闭合 B 样条拉伸切除零去料回滚。
- `blend_callback.callback_guidance` 在 `reason="service_source_changed"` 时明确返回 `next_action="restart_mcp_service"`，与 Creo UI 手动启动回调区分。

### [FEAT-107](../work-items/FEAT-107.md)：`creo_extrude` / `ExtrudeOp` 原生拔模角（`draft_angle`）

- 基于 Creo TOOLKIT `ProExtrude.h`（`PRO_E_EXT_COMP_DRFT_ANG` / `PRO_E_EXT_DRFT_ANG` / `PRO_E_EXT_DRFT_ANG_VAL`），新增 `-85°..+85°` 原生拔模角（实心 `blind` 拉伸，正值外张、负值内收），并回读 `draft_enabled`、`requested_draft_angle_deg`、`effective_draft_angle_deg`。

### [FEAT-108](../work-items/FEAT-108.md)：计划层对称特征镜像展开（`ExtrudeOp.mirror_plane`）

- 在 `ExtrudeOp` 新增 `mirror_plane: "XY" | "XZ" | "YZ"`，绕过 `ProMirror.h` 不支持 `PRO_FEATURE` 特征子树镜像的 SDK 限制；自动翻转平行镜像面偏移与方向（含 `XZ` 法向 `-Y`）或反射垂直镜像面实体坐标，回传 `mirror_adaptation`。

### [FEAT-109](../work-items/FEAT-109.md)：单零件分色工具 `creo_recolor_part`（公开工具 116 → 117）

- 新增公开工具 `creo_recolor_part` 与计划操作 `recolor_part`，支持对受管单零件/钣金件按 `part`、`body`、`feature`、`surface` 目标写入 RGB 外观（`ProMdlVisibleSideAppearancepropsSet` / `Get`），自动过滤已合并消费的内部面并校验回读误差 `<= 1e-6`。

### [FEAT-110](../work-items/FEAT-110.md)：内置放样种子库扩充至 12 枚

- 在 Creo 10.0.0.0（release 42）实机制种并校验 SHA256，新增 `five_straight`（5 截面直纹）、`seven_smooth`（7 截面光滑）与 `eight_smooth`（8 截面光滑）三枚随包种子，免回调 `creo_new_loft_part` 覆盖直纹 2–6 截面与光滑 2–8 截面。

### [FEAT-086](../work-items/FEAT-086.md) 与 [FEAT-029](../work-items/FEAT-029.md)：放样引用离线预检与放样前就绪诊断

- `creo_surface_loft` 新增 `mode="preflight_references"`，支持按同模型同修订的端点快照离线检查曲线/边/有序曲线链及混合草绘的连续性、反向、闭环、断链与分叉，不连接 Creo。
- 修正放样就绪诊断：多会话或目标身份不明确时返回 `unknown`；已就绪回调遇到更新的断连观察时按观察时间撤销旧 `ready` 并提示先核实连接或选择会话。

## 未测范围与已知限制

- Creo 9、Creo 12.4 本机实机与 WorkBuddy 黑盒验收未执行；`FEAT-086` 原生曲线链拾取/改型实机仍待后续排期。
- [BUG-217](../work-items/BUG-217.md)（远距起切误报）与本轮新登记的 [BUG-220](../work-items/BUG-220.md)（多圆弧草绘触发 `GEOMETRY_DEVIATION_REJECTED` 后挂起）仍处于 `仍需修复` 状态；[FEAT-111](../work-items/FEAT-111.md)（`preflight_references` 草绘标签快照与诊断增强）已登记待规划。

## 验收与校验

- 详见 [发布记录 v0.55.0](../validation/RELEASE-0.55.0.md)。
