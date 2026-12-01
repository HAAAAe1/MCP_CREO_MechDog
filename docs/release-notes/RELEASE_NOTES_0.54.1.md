# MCP_CREO_MechDog 0.54.1

- 发布日期：2026-12-01
- 类型：PATCH（公开工具 116）
- 上一版本：0.54.0
- 基线：`main@c02ca591ae16ba95aee4367b582369f0e93df4e5`（合入 `codex/bug-216-219-modeling-fixes`）

## 本版交付

### [BUG-216](../work-items/BUG-216.md)：`geometry_selector(point_mm)` 支持样条边匹配

- 修复 `native/geometry_selectors.cpp` 中 `point_mm` 选边与 `selector_nearest_edges` 诊断仅检查 `start`/`end` 导致样条边（`edge_near_polylines`/`curve_points`）被全部跳过的问题。
- Creo 10 实机验证：在正交纺锤交线（样条边）上通过 `geometry_selector(target="edge", point_mm=...)` 直接选中 4 条交线并完成 `R177.8` 圆角（`saved_file_reloaded_and_verified=true`）。

### [BUG-218](../work-items/BUG-218.md)：`datum_feature` 支持系统默认基准面名 `RIGHT`/`TOP`/`FRONT`

- 修复 `native/generic.cpp` 中 `{kind:"datum_feature", label:...}` 解析仅查 `aliases` 表而拒绝系统默认基准面名的问题，新增不区分大小写的 `RIGHT`/`TOP`/`FRONT` 回退解析。
- Creo 10 实机验证：在 `creo_datum_axis` 中直接传入 `RIGHT` 与 `FRONT` 创建基准轴成功（`saved_file_reloaded_and_verified=true`）。

### [BUG-219](../work-items/BUG-219.md)：统一 `creo_session_status` 与 `creo_callback_status` 的回调就绪状态口径

- 修复 `src/creo_mechdog/creo_startup.py` 直接读取重启后陈旧的 `channel_health().get("callback_runtime")` 缓存导致 `callback_advisory.readiness` 误报 `"ready"` 的问题，改为经 `bridge.callback_admission_status()` 校验实时 `binding`。
- 新增回归用例 `tests/unit/test_bug219_callback_advisory.py`。

## 未测范围与已知限制

- Creo 9、Creo 12.4 本机实机与 WorkBuddy 黑盒验收未执行。
- 本轮同时在 [BACKLOG.md](../BACKLOG.md) 登记并单变量复现了 [BUG-217](../work-items/BUG-217.md)（远距起切 `extrude(mode="cut")` 误报 `no_material_removed`），该条目仍处于 `仍需修复` 状态，不在本版交付范围内。

## 验收与校验

- 详见 [发布记录 v0.54.1](../validation/RELEASE-0.54.1.md)。
