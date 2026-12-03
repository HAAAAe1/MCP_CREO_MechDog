# MCP_CREO_MechDog 0.55.1

- 发布日期：2026-12-03
- 类型：PATCH（公开工具 117，内置验证放样种子 12 枚）
- 上一版本：0.55.0
- 基线：`main@d5b9ad764d07e4ae7cea2a27f43f020e78cceb00`

## 本版交付

### 娃娃机抓取机械爪（16 零件 + 49 实例装配）反馈改进

- [BUG-221](../work-items/BUG-221.md)：`ExtrudeOp.depth_type`/`direction`/`depth`/`mode` 描述明确写明 `through_all` 仅限 `mode="cut"`、`direction="symmetric"` 时 `depth` 为总深度；`add + through_all` 校验错误保留原前缀并附 `depth_type='blind'` + `direction='symmetric'` 改法。
- [BUG-222](../work-items/BUG-222.md)：`SketchOp`/`SketchGeometryOp` 共用 `endpoint_policy`/`max_endpoint_move_mm` 描述，写明 `weld` 依赖与 `0.01–0.05 mm` 推荐量级，错误文案同步。
- [BUG-223](../work-items/BUG-223.md)：`creo_list_components` 分页改经 `invoke`，非法 `fields` 不再被 SDK 掩码为通用错误，回传 `unknown component field(s)` 与完整 `available fields are`，对 `translation`/`rotation_matrix` 附 `transform[3][0:3]`/`transform[0:3][0:3]` 提示；描述补字段词表与 `limit` 上限/32 KiB 预算截断语义。
- [BUG-224](../work-items/BUG-224.md)：`creo_get_job(detail="full")` 分页摘要在每页顶层回传 `saved_file_reloaded_and_verified`，与服务 `instructions` 成功判据一致。
- [FEAT-112](../work-items/FEAT-112.md)：`AssemblyPose.rotation_matrix`、能力表 `orientation_input` 与装配工具文档补充客户端 Gram–Schmidt 三步正交化示例，保持 `1e-7` 严格准入不变。

### 简易护卫舰（320 特征）反馈修复与预检增强

- [BUG-225](../work-items/BUG-225.md)：`BLEND_CALLBACK_SETUP_REQUIRED` 更新 12 枚内置种子列表（`2/3/4/5/6 straight & 2/3/4/5/6/7/8 smooth`）并补充无回调多零件装配路径提示（`creo_new_loft_part` + `creo_new_assembly + assemble_component`）。
- [BUG-226](../work-items/BUG-226.md)：`ExtrudeOp.draft_angle` / `creo_extrude` 补全中性面（草图面）、正外扩/负内缩、`2*delta` 宽度变化与椭圆端曲率半径 `min(a,b)^2 / max(a,b)` 语义；新增提交前 `_check_draft_collapse` 预检，对会收没或椭圆内偏置自交的负拔模角同步以 `DRAFT_COLLAPSES_SECTION` 拒绝并给出最大安全角。
- [BUG-227](../work-items/BUG-227.md)：`SketchOp.plane` 与 `creo_create_sketch` 补全平面面支撑的 `u_axis`/`v_axis` 确定性推导及双轴显式锁定规则（支持倾斜壁面贴片精确定位）。
- [BUG-228](../work-items/BUG-228.md)：修复 `creo_new_loft_part` 截面预检漏过 `snap_endpoints`/`endpoint_policy="weld"` 导致弧—弧微缝仍按 `1e-4 mm` 被拒的缺陷；`endpoint_welding.prepare_operations` 在 `snap_endpoints=True` 且省略 `closure_tolerance_mm` 时自动按 `2 * max_endpoint_move_mm` 搜索候选配对；`profile_checks` 分支顶点补充合并外轮廓提示。
- [BUG-229](../work-items/BUG-229.md)：补齐 `b_spline_cut_approximation_segments`（`24–64` 分段建议）与 `creo_get_job` 长任务 `>=200` 特征二次轮询及 `sections=[]` 裁掉 `inspection_summary` 说明。

## 未测范围与已知限制

- Creo 9、Creo 12.4 本机实机与 WorkBuddy 黑盒验收未执行。
- 性能分解优化（[FEAT-113](../work-items/FEAT-113.md)）与同草图 2D 布尔外环合并 / 伴随基准删除策略 / 独立 `creo_linear_pattern`（[FEAT-114](../work-items/FEAT-114.md)）已登记待规划；免回调向既有零件追加放样仍在 [FEAT-094](../work-items/FEAT-094.md)、换版组件仍在 [BUG-167](../work-items/BUG-167.md) 跟踪。

## 验收与校验

- 详见 [发布记录 v0.55.1](../validation/RELEASE-0.55.1.md)。
