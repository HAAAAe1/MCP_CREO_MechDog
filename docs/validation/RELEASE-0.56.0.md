# 发布记录 v0.56.0

2026-12-03 MINOR，公开工具数 118，内置验证放样种子 12 枚。上一版本：0.55.1（`v0.55.1`，提交 `215934187e46fa018fb8fc90c8939c2ca44f8951`）。

## 验收范围

基于 `main@b3486543ebf2dc5ad774a6f3b79e7ea0d888740e`（`v0.55.1` 发布后核对主干，合并交付 `BUG-230`–`BUG-236` 与 `FEAT-115`–`FEAT-116`）：

- [BUG-230](../work-items/BUG-230.md)：`axis_pattern`/`linear_pattern` 纳入 `material_op` 回传体积前后值与 `regen_method`，`identical` 产生 `~count*V` 时输出 `non_merged_overlap_warning`，schema/工具说明明确 `general` 合并语义。
- [BUG-231](../work-items/BUG-231.md)：`generic_round` 新增 `ScopedSelectorInspectionCache` 一次性预解析 `geometry_selector`、`probe_round_references` 补进度心跳、`RoundOp`/`creo_round` 新增 `reference_mode="sequential"`。
- [BUG-232](../work-items/BUG-232.md)：`full_circle: true` 严格校验总包角 `>= 359°` 并拒收截断弧，命中时回显 `length_mm`/`sweep_deg`/`is_closed`/`is_full_circle`。
- [BUG-233](../work-items/BUG-233.md)：`revolve` 缺中心线与显式轴时在 Python 预检与 C++ 原生直接报 `REVOLVE_AXIS_MISSING`。
- [BUG-234](../work-items/BUG-234.md)：提交回执与 compact 投影增加 `operations_received`/`operations_accepted`，`creo_execute_plan` 文档明示 200 硬上限与常用 op 示例。
- [BUG-235](../work-items/BUG-235.md)：`Arc` 常见误写字段直接提示 `start_angle`/`end_angle`/`dir`，字典 `plane.reference` 报错补充 `"XY"|"XZ"|"YZ" + offset` 快捷写法。
- [BUG-236](../work-items/BUG-236.md)：`creo_get_job.sections` 描述推荐 `detail="compact", sections=["inspection_summary"]`。
- [FEAT-115](../work-items/FEAT-115.md)：`assemble_component`/`component_placement` 新增显式 `rotation_input="orthonormalize"`（`1e-3` 护栏 + Gram–Schmidt + `orthonormalized` 回执，默认 `as_given` 严格 `1e-7` 不变）。
- [FEAT-116](../work-items/FEAT-116.md)：新增独立工具 `creo_linear_pattern`（公开工具 117 → 118）。

### Creo 10.0.0.0（release 42）实机验收摘要

- **BUG-230 & BUG-234**：
  - `axis_pattern(general)`（job `f508a13c…`，4-op）：`operations_received=4`、`operations_accepted=4`、`V_before=125663.71 → V_after=208659.93 mm³`（精确吻合 Steinmetz 合并体积 `208660.75 mm³`）、无告警、`saved_file_reloaded_and_verified=true`。
  - `axis_pattern(identical)`（job `f314f3bd…`）：`V_before=125663.71 → V_after=251327.41 mm³`（2×V 未合并），正确触发 `non_merged_overlap_warning`。
  - `creo_new_loft_part` + `axis_pattern(general)`：同样实测合并为 `208659.93 mm³`。
- **BUG-231**：4 条 `geometry_selector` 边 `round(reference_mode="sequential")`（job `82320a96…`）耗时 `9.63 s`，生成 4 个圆角特征 `[78, 116, 154, 192]`，`volume_delta_mm3=-231.770` 与解析值完全吻合，`saved_file_reloaded_and_verified=true`。
- **BUG-232**：带顶面缺口 R30 圆柱上，完整 360° 底缘（job `5d80d0b0…`）倒圆成功并重载通过；被缺口截断的顶缘（job `f389ba78…`）精确拒绝并报告 `ids 125, 56, 126, total_sweep_deg=321.06, total_length_mm=168.105 vs full circumference 188.496 mm`。
- **FEAT-115**：6 位小数旋转矩阵 + `rotation_input="orthonormalize"` 实机装配（job `b454e952…`）：`original_residual=1.17e-6 → final_residual=2.22e-16`、`V=1000.00 mm³`、`saved_file_reloaded_and_verified=true`。
- **FEAT-116**：3 孔 `linear_pattern`（job `f767c182…`）：`V_before=39214.6 → V_after=37643.81 mm³`（`delta=-1570.8` 精确吻合 2×Ø10×10 孔）、`saved_file_reloaded_and_verified=true`。

## 单元与离线门禁

- 本机候选工作树全量单测：通过 `tools/test_unit.py --report build/unit_test_report_0.56.0.json` 运行并经 `tools/check_release_records.py` / `tools/package.py` 核验（0 失败、0 错误）。
- `tools/dev_check.py --skip-unit`：退出码 0（Ruff lint / 格式、clang-format、离线验收通过）。
- `tools/check_backlog_counts.py` 与 `tools/check_doc_links.py`：均已执行并通过。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.56.0.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [BUG-230](../work-items/BUG-230.md) | 已有修复但待验收 | 0.56.0 | v0.56.0 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机与全量单测通过；待 WorkBuddy 黑盒与 Creo 9/12.4 验收。 |
| [BUG-231](../work-items/BUG-231.md) | 已有修复但待验收 | 0.56.0 | v0.56.0 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机（4 边串行圆角 9.63 s）与全量单测通过；待 WorkBuddy 黑盒与 Creo 9/12.4 验收。 |
| [BUG-232](../work-items/BUG-232.md) | 已有修复但待验收 | 0.56.0 | v0.56.0 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机（整圆通过 / 321.06° 截断弧拒绝）通过；待 WorkBuddy 黑盒与 Creo 9/12.4 验收。 |
| [BUG-233](../work-items/BUG-233.md) | 已有修复但待验收 | 0.56.0 | v0.56.0 | 已有修复但待验收 | 已有修复但待验收 | 全量单测通过；待 WorkBuddy 黑盒验收。 |
| [BUG-234](../work-items/BUG-234.md) | 已有修复但待验收 | 0.56.0 | v0.56.0 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 4-op 实机与全量单测通过；待 WorkBuddy 黑盒验收。 |
| [BUG-235](../work-items/BUG-235.md) | 已有修复但待验收 | 0.56.0 | v0.56.0 | 已有修复但待验收 | 已有修复但待验收 | 全量单测通过；待 WorkBuddy 黑盒验收。 |
| [BUG-236](../work-items/BUG-236.md) | 已有修复但待验收 | 0.56.0 | v0.56.0 | 已有修复但待验收 | 已有修复但待验收 | 全量单测通过；待 WorkBuddy 黑盒验收。 |
| [FEAT-115](../work-items/FEAT-115.md) | 已有修复但待验收 | 0.56.0 | v0.56.0 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机装配与全量单测通过；待 WorkBuddy 黑盒与 Creo 9/12.4 验收。 |
| [FEAT-116](../work-items/FEAT-116.md) | 已有修复但待验收 | 0.56.0 | v0.56.0 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机线性阵列与全量单测通过；待 WorkBuddy 黑盒验收。 |

本版公开工具数增至 118 个，内置种子数维持 12 枚。

## 附件与远端核对

- `MCP_CREO_MechDog-0.56.0-source.zip`
- `MCP_CREO_MechDog-0.56.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.56.0-seed-library.zip`
- `MCP_CREO_MechDog-0.56.0-seed-library.zip.sha256`

种子包 SHA256 为 `051135915686b1952cb3f02248fa7f36db51e0245996c4ae1223d038fb253841`（30 文件 / 12 种子，重建两次稳定）。源码包摘要记录在同名 `.zip.sha256` sidecar，种子包摘要记录在其同名 sidecar；两个 sidecar 分别与对应 ZIP 一致。发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.56.0)

## 相对上一正式包核对（上一版本：0.55.1）

| 项目 | 上一版 | 本版 | 结论 / 注册影响 |
| --- | --- | --- | --- |
| native/third_party 原字节（含 json.hpp、第三方许可） | `json.hpp aaf127c0…`、`LICENSE.nlohmann-json 46a65cff…` | 相同 | 未变 |
| 回调指纹（sha256-repo-lf-v1） | `90033f2f3fdbba79e17da128ef2d43ead3ce0861a2dc4fa9d67b018b6d87611a` | 未变 | 回调 DLL 源码零改动 |
| loader DLL SHA256 | `d24cfbac7442efd7cd02c8b3980703d6be34c282d7b1161cb587dba0a23f2b59` | 未变 | 无需重新注册 |
| callback DLL SHA256 | `89ac5e9909fe9af137cc3f05e2a498b89d18a23f6131d36a7ea60bde621659f3` | 未变 | 无需重新注册 |
| worker SHA256 | `918d726f969e34bb6c31e91575e08b0046a85672695f654c625fb3c1e7d88158` | `7b284247517c7c6b8979218c6a37640fdaac23d0104f4aac826b52e1e31d1c17` | 改动 `generic.cpp`/`geometry_selectors.cpp`/`placement.cpp`，需重编译执行器 |
| protk.dat / 注册表路径 | 不变 | 不变 | 无需重新注册；升级需重编译 worker 并重启 MCP 服务 |
