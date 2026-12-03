# 发布记录 v0.55.1

2026-12-03 PATCH，公开工具数 117，内置验证放样种子 12 枚。上一版本：0.55.0（`v0.55.0`，提交 `d5b9ad764d07e4ae7cea2a27f43f020e78cceb00`）。

## 验收范围

基于 `main@fd9035d4651a3d757294350020a3bbf5bdb34b34`（`v0.55.0` 发布后核对主干，合并交付 `BUG-221`–`BUG-229` 与 `FEAT-112`，新增登记 `FEAT-113` 与 `FEAT-114`）：

- [BUG-221](../work-items/BUG-221.md)：`ExtrudeOp.depth_type`/`direction`/`depth`/`mode` 描述与 `add + through_all` 改法建议。
- [BUG-222](../work-items/BUG-222.md)：`SketchOp`/`SketchGeometryOp` `endpoint_policy`/`max_endpoint_move_mm` 共用描述与错误文案推荐量级。
- [BUG-223](../work-items/BUG-223.md)：`creo_list_components` 改经 `invoke`，非法 `fields` 返回 `unknown component field(s)` + `available fields are` + `transform` 投影提示，描述补字段词表与 `limit` 语义。
- [BUG-224](../work-items/BUG-224.md)：`creo_get_job(detail="full")` 每页顶层回传 `saved_file_reloaded_and_verified`。
- [FEAT-112](../work-items/FEAT-112.md)：`rotation_matrix` 描述、能力表与装配工具文档补客户端 Gram–Schmidt 三步示例。
- [BUG-225](../work-items/BUG-225.md)：`BLEND_CALLBACK_SETUP_REQUIRED` 更新 12 枚内置种子列表并补无回调多零件装配提示。
- [BUG-226](../work-items/BUG-226.md)：`ExtrudeOp.draft_angle` / `creo_extrude` 精确语义文档与提交前 `DRAFT_COLLAPSES_SECTION` 预检。
- [BUG-227](../work-items/BUG-227.md)：`SketchOp.plane` 与 `creo_create_sketch` 平面支撑 `u_axis`/`v_axis` 确定性推导与显式锁定规则。
- [BUG-228](../work-items/BUG-228.md)：`creo_new_loft_part` 截面预检提前运行 `endpoint_welding.prepare_operations`（`snap_endpoints` 自动按 `2*max_endpoint_move_mm` 搜索配对）与分支顶点合并提示。
- [BUG-229](../work-items/BUG-229.md)：`b_spline_cut_approximation_segments` 描述与 `creo_get_job` 长任务/`sections=[]` 说明。

### Creo 10.0.0.0（release 42）实机验收摘要

- **娃娃机抓取机械爪 100% 原生重建（16 零件 `mc_p01_base_v2`..`mc_p16_pin_24x95` + 49 实例装配 `mc_claw_grabber_asm`，job `3859edd3a6634197a1acc42f1b82c2f3`）**：全部 `saved_file_reloaded_and_verified=true`；装配体积 `4,403,705.119 mm³`（−0.00032%）、面积 `748,226.589 mm²`（−0.00008%）、重心 `(0, 0, 396.5048) mm`（差 0.0002 mm）；`BUG-221`–`BUG-224` 与 `FEAT-112` 正负向全通。
- **护卫舰 9 项反馈专项实机复测**：
  - `BUG-225`：`loft` 无回调同步拒绝返回 12 枚种子矩阵与 `creo_new_assembly + assemble_component` 提示。
  - `BUG-226`：圆锥台实测（`R=20, h=20, -20°`，job `5385130f…`）体积 `17094.9859 mm³` 逐位实证；椭圆 `1500×598, depth=6000, -3.0°` 同步以 `DRAFT_COLLAPSES_SECTION` 拒绝并给 `< 2.28 deg`；改传 `-2.0°`（job `64a183c9…`）建模成功并重载（`12,847,141,865.18 mm³`）。
  - `BUG-227`：15° 斜壁驾驶室（job `160558b9…`）上按双轴锁定规则一次性贴出 3 块 `600×800×50 mm` 窗片（job `48186c84…`，`saved_file_reloaded_and_verified=true`），体积精确增加 `72,000,000.00000 mm³`。
  - `BUG-228`：4 曲线共顶点分支拒绝带外环合并提示；带 `0.005 mm` 缝隙截面 + `snap_endpoints=true, max_endpoint_move_mm=0.05` 的 `creo_new_loft_part`（job `90198a36…`）自动吸附并建成 2 截面放样实体（`18,999.306 mm³`，`saved_file_reloaded_and_verified=true`）。
  - `BUG-229`：3 次 Bezier 封闭轮廓 `b_spline_cut_approximation_segments=24` 切除（job `2f8b38c1…`，`saved_file_reloaded_and_verified=true`）精准去料 `276,095.14 mm³`；`detail="compact", sections=["inspection_summary"]` 校验通过。

## 单元与离线门禁

- 本机候选工作树全量单测：通过 `tools/test_unit.py --report build/unit_test_report_0.55.1.json` 运行并经 `tools/check_release_records.py` / `tools/package.py` 核验（0 失败、0 错误）。
- `tools/dev_check.py --skip-unit`：退出码 0（Ruff lint / 格式、clang-format、离线验收通过）。
- `tools/check_backlog_counts.py` 与 `tools/check_doc_links.py`：均已执行并通过。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.55.1.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [BUG-221](../work-items/BUG-221.md) | 已有修复但待验收 | 0.55.1 | v0.55.1 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机与全量单测通过；待 WorkBuddy 黑盒核对。 |
| [BUG-222](../work-items/BUG-222.md) | 已有修复但待验收 | 0.55.1 | v0.55.1 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机与全量单测通过；待 WorkBuddy 黑盒核对。 |
| [BUG-223](../work-items/BUG-223.md) | 已有修复但待验收 | 0.55.1 | v0.55.1 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机与全量单测通过；待 WorkBuddy 黑盒核对。 |
| [BUG-224](../work-items/BUG-224.md) | 已有修复但待验收 | 0.55.1 | v0.55.1 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机与全量单测通过；待 WorkBuddy 黑盒核对。 |
| [FEAT-112](../work-items/FEAT-112.md) | 已有修复但待验收 | 0.55.1 | v0.55.1 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机与全量单测通过；待 WorkBuddy 黑盒核对。 |
| [BUG-225](../work-items/BUG-225.md) | 已有修复但待验收 | 0.55.1 | v0.55.1 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机与全量单测通过；待 WorkBuddy 黑盒核对。 |
| [BUG-226](../work-items/BUG-226.md) | 已有修复但待验收 | 0.55.1 | v0.55.1 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机与全量单测通过；待 WorkBuddy 黑盒核对。 |
| [BUG-227](../work-items/BUG-227.md) | 已有修复但待验收 | 0.55.1 | v0.55.1 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机（15° 斜壁贴窗）与全量单测通过；待 WorkBuddy 黑盒核对。 |
| [BUG-228](../work-items/BUG-228.md) | 已有修复但待验收 | 0.55.1 | v0.55.1 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机（0.005 mm 缝隙放样吸附）与全量单测通过；待 WorkBuddy 黑盒核对。 |
| [BUG-229](../work-items/BUG-229.md) | 已有修复但待验收 | 0.55.1 | v0.55.1 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机与全量单测通过；待 WorkBuddy 黑盒核对。 |

本版公开工具数维持 117 个，内置种子数维持 12 枚。

## 附件与远端核对

- `MCP_CREO_MechDog-0.55.1-source.zip`
- `MCP_CREO_MechDog-0.55.1-source.zip.sha256`
- `MCP_CREO_MechDog-0.55.1-seed-library.zip`
- `MCP_CREO_MechDog-0.55.1-seed-library.zip.sha256`

种子包 SHA256 为 `cfbb7c8ae89e3f97efbf0aa26173d63cbc9b677a7f0762ccdaac2f7b7a2a718f`（30 文件 / 12 种子，重建两次稳定）。源码包摘要记录在同名 `.zip.sha256` sidecar，种子包摘要记录在其同名 sidecar；两个 sidecar 分别与对应 ZIP 一致。发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.55.1)

## 相对上一正式包核对（上一版本：0.55.0）

| 项目 | 上一版 | 本版 | 结论 / 注册影响 |
| --- | --- | --- | --- |
| native/third_party 原字节（含 json.hpp、第三方许可） | `json.hpp aaf127c0…`、`LICENSE.nlohmann-json 46a65cff…` | 相同 | 未变 |
| 回调指纹（sha256-repo-lf-v1） | `90033f2f3fdbba79e17da128ef2d43ead3ce0861a2dc4fa9d67b018b6d87611a` | 未变 | 原生 C++ 源码零改动 |
| loader DLL SHA256 | `d24cfbac7442efd7cd02c8b3980703d6be34c282d7b1161cb587dba0a23f2b59` | 未变 | 源码未改，无需重新注册 |
| callback DLL SHA256 | `89ac5e9909fe9af137cc3f05e2a498b89d18a23f6131d36a7ea60bde621659f3` | 未变 | 源码未改，无需重新注册 |
| worker SHA256 | `918d726f969e34bb6c31e91575e08b0046a85672695f654c625fb3c1e7d88158` | 未变 | 纯 Python 侧改进，无需重编译原生执行器 |
| protk.dat / 注册表路径 | 不变 | 不变 | 无需重新注册，重启 MCP 服务即可 |
