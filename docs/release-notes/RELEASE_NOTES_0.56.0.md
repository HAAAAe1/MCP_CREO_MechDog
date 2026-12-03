# MCP_CREO_MechDog 0.56.0

- 发布日期：2026-12-03
- 类型：MINOR（公开工具 118，内置验证放样种子 12 枚）
- 上一版本：0.55.1
- 基线：`main@215934187e46fa018fb8fc90c8939c2ca44f8951`

## 本版交付

### 四旋翼无人机（0.54.2）实建反馈修复与增强

- [BUG-230](../work-items/BUG-230.md)：`axis_pattern` 与 `linear_pattern` 纳入 `material_op` 回传 `volume_before_mm3`/`volume_after_mm3`/`volume_delta_mm3`/`regen_method`；当 `regen_method="identical"` 产生 `volume_after ≈ count * volume_before` 时输出 `non_merged_overlap_warning`，schema 与 `creo_axis_pattern` 说明明确 `general`（默认）对相交实例做布尔合并、`identical` 跳过求交。
- [BUG-231](../work-items/BUG-231.md)：`generic_round` 新增 `ScopedSelectorInspectionCache` 一次性预解析全部 `geometry_selector`（消除多组圆角 48× 重复全量巡检致长时挂起），`probe_round_references` 补充每步 `generic_substage` 进度心跳，`RoundOp`/`creo_round` 新增 `reference_mode: "single_feature" | "sequential"` 串行圆角模式（原子回滚、输出 `sequential_feature_ids` 与 `per_reference_results`）。
- [BUG-232](../work-items/BUG-232.md)：`full_circle: true` 圆边选择器严格校验命中同圆弧总包角 `>= 359°`，被邻接几何截断的残缺弧直接拒收并列实测包角、弧长与完整周长；命中时回显 `length_mm`/`sweep_deg`/`is_closed`/`is_full_circle`。
- [BUG-233](../work-items/BUG-233.md)：`revolve` 缺显式轴且草图无构造中心线时，在 Python 提交前预检与 C++ 原生均直接报 `REVOLVE_AXIS_MISSING` 并给添加 `centerline` 或显式 `axis` 指引，不再报泛化的 `cause is not determined`。
- [BUG-234](../work-items/BUG-234.md)：提交回执与 compact 投影增加 `operations_received`/`operations_accepted`，`creo_execute_plan` 文档明示 200 操作硬上限（超限报错不截断）并补齐 `feature_state`/`linear_pattern`/`axis_pattern`/`mirror` 单行示例。
- [FEAT-115](../work-items/FEAT-115.md)：`assemble_component` 与 `component_placement` 新增显式 `rotation_input="orthonormalize"`（仅接受正交残差与 `|det-1| <= 1e-3` 的右手近正交矩阵，执行 Gram–Schmidt 并回传 `orthonormalized` 指标；默认 `as_given` 严格 `1e-7` 准入不变）。
- [FEAT-116](../work-items/FEAT-116.md)：新增独立工具 `creo_linear_pattern`（公开工具 117 → 118），与 `creo_axis_pattern` 对称暴露方向驱动线性阵列。

### 娃娃机抓取机械爪（0.55.0）实建反馈可发现性修复

- [BUG-235](../work-items/BUG-235.md)：`Arc` 校验器对 `start_deg`/`end_deg`/`direction`/`clockwise`/`ccw` 直接建议正确字段 `start_angle`/`end_angle`/`dir`；字典 `plane.reference` 报错补充 `plane="XY"|"XZ"|"YZ" + offset` 快捷写法提示。
- [BUG-236](../work-items/BUG-236.md)：`creo_get_job.sections` 字段描述明确推荐 `detail="compact", sections=["inspection_summary"]` 精简轮询组合。

## 未测范围与已知限制

- Creo 9、Creo 12.4 本机实机与 WorkBuddy 黑盒验收未执行。
- 本版修改了 `native/generic.cpp`、`native/geometry_selectors.cpp` 与 `native/placement.cpp`，升级后需重新执行 `bridge.py build`（或 `setup.ps1`）重编译 `creo_worker.exe` 并重启 MCP 服务；回调 DLL 与 `protk.dat` 无需重新注册。

## 验收与校验

- 详见 [发布记录 v0.56.0](../validation/RELEASE-0.56.0.md)。
