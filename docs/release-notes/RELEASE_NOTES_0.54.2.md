# MCP_CREO_MechDog 0.54.2

- 发布日期：2026-12-02
- 类型：PATCH（公开工具 116）
- 上一版本：0.54.1
- 基线：`main@d116a9c9570dee9af8df897cbf56275a9e577dac`（合并 `9b207cac` 后）

## 本版交付

### [FEAT-105](../work-items/FEAT-105.md)：草图圆弧（`Arc`）端点构造与 `execute_plan` 引导完善

- `src/creo_mechdog/schema.py` 中的 `Arc` 在保留 `center + radius + start_angle + (end_angle | sweep_deg) + dir` 向后兼容的前提下，新增 `center + start + end (+ dir)` 端点坐标构造，自动推导并归一化 `radius`、`start_angle`、`end_angle`，并校验两点到圆心等距（容差 `<= 0.05 mm`）；同步修复 `profile_diagnostics` 对 `Arc` 端点与直线闭合的诊断。
- `src/creo_mechdog/server.py` 更新 `creo_create_sketch`、`creo_axis_pattern` 与 `creo_execute_plan` 描述，明确 `reorder_features` 已纳入 `execute_plan` 可在单计划内组合 `datum_axis + reorder_features + axis_pattern`，并明确 `creo_mirror` 不支持特征子树镜像属于 Creo TOOLKIT SDK（`ProMirror.h`）自 Wildfire 2.0 起的原生边界。
- 新增单元测试 `tests/unit/test_feat105_arc_endpoints.py`（4/4 通过），并在 Creo 10（release 42）实机完成 `Arc(center, start, end, dir)` 拉伸与单次 `execute_plan(datum_axis + reorder_features + axis_pattern)` 验收，同时完成四旋翼无人机（P01–P11 + 24 实例总装 `qd2_assem_drone`）全流程复测。

## 未测范围与已知限制

- Creo 9、Creo 12.4 本机实机与 WorkBuddy 黑盒验收未执行。
- [BUG-217](../work-items/BUG-217.md)（远距起切 `extrude(mode="cut")` 误报 `no_material_removed`）仍处于 `仍需修复` 状态，不在本版交付范围内。

## 验收与校验

- 详见 [发布记录 v0.54.2](../validation/RELEASE-0.54.2.md)。
