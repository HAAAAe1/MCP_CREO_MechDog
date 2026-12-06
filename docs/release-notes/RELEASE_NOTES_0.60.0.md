# MCP_CREO_MechDog 0.60.0

2026-12-06 MINOR，公开工具 120，内置种子 12 枚。上一版本：0.59.0。

## 含弧坐标轮廓的刚体求解与重定圆心

- 含圆弧的坐标轮廓在加驱动尺寸前先调用 `ProSectionSolveRigid` 固定作者坐标，再由 `ProSectionAutodim` 在已解几何上建立尺寸；`solve_profile` 复用该解，不再二次求解。P10 等价件（直线、两弧、两孔）与 P11 等价件（六段不同半径圆弧加两孔）的 `max_deviation_mm` 均为 `0.0`，弧心与半径逐项等于输入；P11 体积实测 `2809.155921 mm³`，独立解析值 `2809.155937 mm³`。[BUG-242](../work-items/BUG-242.md)
- 纯直线轮廓保持原有具名 `coord_*` 尺寸与求解路径；默认容差仍为 `1e-5 mm`，显式 `geometry_tolerance_mm` 继续优先，非刚体大形变仍会被拒收。
- 新增 `profile_diagnostics.arc_input_audit`：逐弧记录请求端点到自身圆心的距离、两端半径差、投影后的实际端点，以及每对共点接缝的请求间隙与实际间隙；只有半径差超过内核重合容差时才随操作发布。预检拒绝时追加 `[arc_reseat]` 明细，区分半径矛盾、可焊接窄缝与真实缺边。
- `creo_create_sketch`、`creo_update_sketch_geometry` 与计划草图新增 `arc_reseat="off"|"fit_endpoints"` 和必填 `max_arc_reseat_mm`。`fit_endpoints` 固定请求起止点，在弦的垂直平分线上重定圆心并导出半径，逐弧回执圆心/半径前后值、位移、方向角与扫角；超过上限或重定后退化时在提交前拒绝。实测六弧件重定后 `max_center_shift_mm=0.001`、端点位移 0、`max_deviation_mm=0.0`，保存重载通过。
- 已知限制：弧轮廓走刚体求解加自动标注后，操作回执的具名 `dimension_ids` 为空；可用 `set_sketch_dimensions` 以检查返回的数值 ID 编辑。纯直线轮廓不受影响。

## 插值样条标注提示

- 工具说明与拒绝信息现在明确区分两种样条：坐标模式支持精确 `b_spline`（控制点、次数、可选钳制节点）；插值 `spline` 不支持坐标，因为 Creo 标准点引用没有内部插值点序号，无法逐点驱动。
- 拒绝信息保留实体名，并给出可执行替代 `dimensioning="autodim"` 加显式 `geometry_tolerance_mm`（示例 `0.001`），提示逐点仍会被测量、超限仍会拒收；同时警告不要把同一串插值点改当 `b_spline` 控制点。
- 实测含非共线内部点的五点样条加底边闭环：`autodim` 创建、保存重载与相同几何的原地更新通过；改变内部点的原地更新按 Creo 现有行为失败并回滚，随后可在同一 revision 上重交相同几何。该边界已写入工具提示。[BUG-242](../work-items/BUG-242.md)

## 可恢复的模型归档

- 新增 `creo_set_model_archived(model_id, archived=True, expected_revision=None, reason=None)`：归档只写 `archived`、`archived_at`、`archive_reason`、`restored_at` 和至多 10 条 `archive_history`，不改 `status`、`revision`、`part_file`、`part_sha256`。
- `creo_list_models` 默认排除归档项；`status="archived"` 只列归档项；`include_archived=true` 混排。`inspect_model` 仍按稳定 `model_id` 读取归档项。归档/恢复用共享 `toolkit.lock` 串行，有活跃作业、恢复保护或未验证状态时拒绝；相同状态重复请求返回 `changed=false`，真正变更先校验 `expected_revision`。
- 分页游标身份包含归档过滤与列表指纹，归档/恢复会使旧游标要求重开。新增装配选择归档件时在提交前拒绝并给出恢复入口；同一装配中已绑定同源组件的标签继续放行。
- Creo 10 实机：归档前后模型文件 SHA256、路径与 revision 不变；归档前已引用旧件的装配保存重载后源 ID、特征 ID 与 4×4 变换逐项一致；恢复后同 ID 重新出现并可新增引用。[FEAT-122](../work-items/FEAT-122.md)

## 位姿分页与轻量作业轮询

- `creo_inspect_model` 的组件说明指向 `creo_list_components(model_id, fields=["label","source_model_id","feature_id","transform"], limit=40)`，并提示沿 `next_cursor` 读全。38 实例装配一次读回 38/38（10,625 字节、`complete=true`），逐实例旋转元素最大差 `2.8e-16`、平移最大差 `0.0 mm`。
- `creo_get_job(detail="poll")` 在 compact 投影上只去掉 `runner_identity`、`budgets.watch_files`、`full_detail_hint` 与显式 sections 时的 `omitted_sections`；保留 revision、失败坐标、recovery、rollback、saved-reload 证据及 timeout/stall 预算。同一运行中/成功/失败/unknown 记录实测响应分别为 1,331→903、21,046→20,618、14,137→13,708、4,309→3,879 字节；默认 compact/full 形状不变。[FEAT-023](../work-items/FEAT-023.md) · [BUG-236](../work-items/BUG-236.md)

## 升级与适用范围

从 0.59.0 升级后需重新编译原生执行器（本版修改 `native/sketch_solver.cpp` 与 `native/generic.cpp`）并重启 MCP 服务。已有 Python 客户端配置继续可用，公开工具数为 120。

本版在 Windows x64 / Python 3.12.10 / Creo 10.0.0.0 上完成草图弧、插值样条、模型归档与位姿/轮询实机验收，均含保存重载核验。Creo 9、Creo 12.4 实机与 WorkBuddy 黑盒未复测；原始 P11 坐标与其作业、插值样条改变内部点的原地编辑、归档并发压力与物理删除按工作卡跟踪。[本版发布记录](../validation/RELEASE-0.60.0.md)
