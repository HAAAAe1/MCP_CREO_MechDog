# MCP_CREO_MechDog 0.60.1

2026-12-06 PATCH，公开工具 120，内置种子 12 枚。上一版本：0.60.0。

## 多弧刚体求解崩溃修复与 `auto` 含弧保真

- 修复 `native/generic.cpp` 中含弧坐标轮廓调用 `ProSectionSolveRigid` 后多余追加 `ProSectionAutodim` 的缺陷，并将 `section_target_snapshot` 前置到求解之前（对齐 Creo 10 SDK 示例 `TestSect.c:1872-1892`）。夹爪 P04 12 段弧+短直线闭合槽（含 0.837 mm 连接段）不再触发 45 s 挂死与 Creo 10 进程崩溃，实测体积 `9682.8848 mm³`、`max_deviation_mm=4.44e-15 mm`，保存重载通过。[BUG-244](../work-items/BUG-244.md)
- 修复 `native/sketch_coordinates.cpp` 中 `profile_dimensioning_choice` 在默认 `dimensioning="auto"` 下未将 `arc` 纳入坐标白名单的问题（`spline`/`b_spline`/`ellipse` 保持 `autodim`）。P09 `slot(radius=5.025)` 在默认 `auto` 下直接走 `coordinates`，消除 `5.025 -> 5.030` 两位小数静默舍入，实测体积 `820.2988 mm³`、`max_deviation_mm=1.37e-31 mm`。[BUG-244](../work-items/BUG-244.md)
- 修复 `src/creo_mechdog/creo_startup.py` 中 `force_new_session=true` 在旧 Creo 进程返回 `connection_failed`（如 `-38`）或 `probe_timeout` 时无法拉起新会话的问题（仍保留旧进程不自动关闭）。[BUG-244](../work-items/BUG-244.md)

## 多特征链式镜像、圆孔接缝选边与装配包围盒分段

- 扩展 `src/creo_mechdog/plan_mirror.py` 的 `adapt_feature_mirrors`：记录每个已展开镜像的派生特征组，使后续链式镜像引用多特征镜像标签时自动展开全部成员；支持跨主平面（`XY`/`XZ`/`YZ`）镜像同计划 `geometry_selector` 圆角与倒角（自动反射坐标/轴向并先输出拉伸再输出修饰特征）；混入不可展开实体特征（如 `revolve` 或原始拓扑 ID 圆角）时在提交校验阶段立即点名拒绝，不再静默下发原生 `ProMirror` 误报其他拉伸。原生 `quilt_feature`/曲线镜像保持透传。[BUG-245](../work-items/BUG-245.md)
- 修复 `native/geometry_selectors.cpp` 中 `point_mm` 落在圆孔接缝顶点 `(cx, y, cz - r)` 时同时命中 2 条半圆弧与 1 条柱面接缝直边导致失败的问题：对严格验证属于该圆柱面的内部接缝边自动过滤，以 `seam_point_resolved=true` 解析整圆（回执记录 `filtered_seam_edge_ids`）；其余含同圆多弧的冲突报错补充 `full_circle:true` 用法指引。Creo 10 实测对 `point_mm=[0, 0, -3.5]` 倒角直接完成整圈 360° 倒角，体积 `1804.6976 mm³`（理论 `1804.6977 mm³`）。[BUG-245](../work-items/BUG-245.md)
- `src/creo_mechdog/model_queries.py` 将 `component_bounds` 与 `component_cylindrical_axes` 纳入 `SECTIONS`，支持 `creo_inspect_model(detail="full", section="component_bounds"|"component_cylindrical_axes")` 标准分页读取大装配逐件包围盒与世界圆柱轴，并同步更新 `items_hint`。[BUG-245](../work-items/BUG-245.md)
- 新增待规划工作卡：[FEAT-123](../work-items/FEAT-123.md)（原生螺旋扫描与修饰螺纹）与 [FEAT-124](../work-items/FEAT-124.md)（凸台到面/到下一面终止条件与大装配同源零件冻结快照复用）。

## 升级与适用范围

从 0.60.0 升级后需重新编译原生执行器（本版修改 `native/generic.cpp`、`native/sketch_coordinates.cpp` 与 `native/geometry_selectors.cpp`）并重启 MCP 服务。已有 Python 客户端配置继续可用，公开工具数为 120。

本版在 Windows x64 / Python 3.12.10 / Creo 10.0.0.0 上完成夹爪 P04/P09 草图、混合圆角与多特征链式镜像、圆孔接缝点倒角及装配 `component_bounds` 分段实机验收，均含保存重载核验。Creo 9、Creo 12.4 实机与 WorkBuddy 黑盒未复测。[本版发布记录](../validation/RELEASE-0.60.1.md)
