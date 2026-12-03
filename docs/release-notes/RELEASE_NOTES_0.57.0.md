# MCP_CREO_MechDog 0.57.0

- 发布日期：2026-12-03
- 类型：MINOR（公开工具 118，内置验证放样种子 12 枚）
- 上一版本：0.56.0
- 基线：`main@c414d67e74c36a1507362ee016041ebb9c54dba5`

## 本版交付

### 简易护卫舰与机械爪（0.56.0）实建反馈修复与增强

- [BUG-237](../work-items/BUG-237.md)：实体 `loft` 放开任意平行截面（XY / YZ / XZ / 自定义平行基准面）且沿法向严格单调有序；原生打开 Blend 面板前运行 `section_profile_summary` 拦截未闭合/分支/零面积截面并新增 `cancel_active_blend_dashboard()` 主动退出面板与弹窗；创建后回读特征包围盒与侧边顶点对应关系（`loft_geometry`），直纹放样检测到侧边 2D 投影交叉时抛 `LOFT_TWIST_DETECTED` 并回滚。
- [BUG-238](../work-items/BUG-238.md)：`plan_file` 顶层传 `{"operations":[...]}` 对象包装时显式报 `PLAN_FILE_NOT_ARRAY`，`creo_execute_plan` 入口校验异常统一转为 `ToolError` 避免空白工具错误并补 3 行裸数组示例；原生再生失败异常拼接具体失败特征名称、ID、类型与状态原因；`feature_state` 默认 `include_dependencies=true`；`creo_inspect_model(section="features", label=...)` 支持精确标签过滤；亚微米圆弧缝自动焊接与 resident_panel 多曲线前置拒绝。
- [BUG-239](../work-items/BUG-239.md)：原生质量属性在 `ProSolidMassPropertyWithDensityGet(PRO_MP_DENS_DEFAULT, 0.0)` 失败时回退 `ProSolidMassPropertyGet`，并直接从原生 `ProMassProperty` 导出完整 `inertia` 惯性张量（`about_cg` / `about_csys` 含 `ixx/iyy/izz/ixy/ixz/iyz` 与 3×3 `tensor`、`principal_moments`、`principal_axes`）；`sweep` 截面坐标系文档化并回读真实 `section_frame` 与求解顶点偏差校验（`SWEEP_PROFILE_DEVIATION`）。
- [FEAT-117](../work-items/FEAT-117.md)：切除作用域 `scope.body_ids` 放开至最多 100 个实体（原生多实体走 `ProElementReferencesSet`/`ProElementReferencesGet` 并校验非目标实体未变）；新增同计划特征级镜像自动展开（含链式二次镜像）及原生 `quilt_feature` 安全解析（绝不向 Creo 传裸 `PRO_FEATURE`）；`inspect quilts` 暴露 `id` 与 `name`/`feature_names`。
- [FEAT-118](../work-items/FEAT-118.md)：`direction="symmetric"` 带拔模的盲深拉伸自动拆分为正/负两段 `depth/2` 拉伸，`_check_draft_collapse` 新增圆角矩形/腰孔/凸圆弧 `DRAFT_FILLET_SELF_INTERSECTION` 预检；新增 `contour_union.py` 对同草图相接/重叠闭合多边形自动求 2D 精确并集；为 `creo_inspect_model`/`creo_get_job` 增加 `section="status"`、为 `creo_list_models` 增加 `detail="status"` 轻量标量视图（<1 KB）；`round` 回执新增 `solving_mode`（`single_set_chain` / `single_edge`）并文档化圆角集合链求解语义与装配每实例物理副本磁盘口径。

## 未测范围与已知限制

- Creo 9、Creo 12.4 本机实机与 WorkBuddy 黑盒验收未执行。
- 本版修改了 `native/generic.cpp`、`native/advanced.cpp`、`native/blend_create.cpp`、`native/feature_state.cpp` 与 `native/quilt_query.h`，升级后需重新执行 `bridge.py build`（或 `setup.ps1`）重编译 `creo_worker.exe` 并重启 MCP 服务；回调 DLL 与 `protk.dat` 无需重新注册。

## 验收与校验

- 详见 [发布记录 v0.57.0](../validation/RELEASE-0.57.0.md)。
