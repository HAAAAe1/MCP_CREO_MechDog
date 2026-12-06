# 发布记录 v0.61.0

2026-12-06 MINOR，公开工具 120，内置种子 12 枚。上一版本：0.60.1（`v0.60.1`，提交 `fee1c4f01fb6ce882f91c0b044e682f6392236a6`）。

## 验收范围

基于 `codex/release-0610` 分支合入 `main` 的工作树（发布提交见 `v0.61.0` 标签）。Windows x64 / Python 3.12.10 / Creo 10.0.0.0（release 42）。本版交付 2026-12-06 0.59.0 监视器支架 20 零件 + 46 实例实建反馈涉及的 [FEAT-125](../work-items/FEAT-125.md) 与 [BUG-246](../work-items/BUG-246.md)，以及 [DEV-116](../work-items/DEV-116.md) 主干历史文档瘦身与汇报规范更新。发布条件为全量单测通过。使用 `tools/test_unit.py` 生成当轮测试证据，源码包由 `tools/package.py --unit-report` 读取同轮报告与运行状态。

## 验证

在冻结源码后运行 `tools/dev_check.py` 与 `tools/test_unit.py --report build/release-0.61.0/unit_test_report.json`，风格检查与全量单测见下表；单测报告与运行状态同源，源码包阶段按受测源码指纹复核。

| 项目 | 结果 |
| --- | --- |
| Lint / 未格式化 | 0 / 0 |
| 全量单测 | 通过（5142 项 / 跳过 14 / 0 失败 / 0 错误） |
| 单测报告 | `build/release-0.61.0/unit_test_report.json`（同轮 `build/release-0.61.0/unit_test_report.json.run.json`） |

实机验收证据（Creo 10.0.0.0 / release 42，`tools/test_bug246_feat125_live.py`，4/4 全部 `saved_file_reloaded_and_verified=true`）：

- `flange_bend_outside`（模型 `ca1045182825458cb183b30f5156295b`）：41×151×2 mm 原始毛坯直接 `bend_position="bend_outside"`、R1.905、`height=6.0`，实测 `xmin_mm=-24.405001`、`bend_allowance_mm=4.563163`。
- `bend_dry_run`（模型 `e5ef88ddaef440208b968fdda4603c44`）：100×40×2 mm 平板 90° 探测，`bend_effect.fold_direction_world=[0, 0, -1]`、`grown_axes=["-z"]`、`shrunk_axes=["+x"]`、`bend_allowance_mm=3.141593`，临时特征自动删除，保存重载后平板包围盒 `[0..100, 0..40, -2..0]` 未变化。
- `attached_wall_polygon`（模型 `216fc6a093404c9daf44af900c9e0832`）：梯形闭合多边形 `profile` 补料，`form="polygon"`、`volume_status="verified"`、`volume_added_mm3=1000.000`。
- `round_edge_filter_circle`（模型 `0a206ae8215e49d7ba33918c0421ff5a`）：`edge_filter(curve_type="circle", circle_radius_mm=10.0, z_range_mm=[9,11], expected_count=1)` 命中 `[64]` 并完成 R1 整圆倒角，体积 `32858.41 → 32844.622 mm³`。

本版修改原生 `native/advanced.cpp`、`native/planar_wall.cpp`、`native/geometry_selectors.cpp` 与 `native/generic.cpp`，升级需重新编译 worker 并重启 MCP 服务。Creo 9、Creo 12.4 实机与 WorkBuddy 黑盒均未覆盖。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.61.0.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [BUG-246](../work-items/BUG-246.md) | 已有修复但待验收 | 0.61.0 | v0.61.0 | 已有修复但待验收 | 已有修复但待验收 | 全量单测与离线门禁通过；待 WorkBuddy 黑盒复测。 |
| [FEAT-125](../work-items/FEAT-125.md) | 已有修复但待验收 | 0.61.0 | v0.61.0 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机 4/4 与全量单测通过；待 WorkBuddy 黑盒与 Creo 9/12.4 复测。 |
| [DEV-116](../work-items/DEV-116.md) | 部分交付，剩余待规划 | 0.61.0 | v0.61.0 | 部分交付，剩余待规划 | 部分交付，剩余待规划 | 主干历史文档瘦身、规则更新与本地缓存清理已交付；可选 `models/`/`tools/` 清理未排期。 |

## 附件

- `MCP_CREO_MechDog-0.61.0-source.zip`
- `MCP_CREO_MechDog-0.61.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.61.0-seed-library.zip`
- `MCP_CREO_MechDog-0.61.0-seed-library.zip.sha256`

种子包 SHA256 为 `7a55c825afc56d12a4597d3cfa9a0333f56c1b75daf0c23ef79c24e082049135`，12 枚种子共 30 个文件，两次独立构包一致。源码包与种子包的摘要分别位于同名 sidecar。发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.61.0)

## 相对上一正式包核对（上一版本：0.60.1）

上一正式源码包已按 v0.60.1 发布后核对记录验证。两版之间 `native/advanced.cpp`、`native/planar_wall.cpp`、`native/geometry_selectors.cpp` 与 `native/generic.cpp` 有变更，第三方头与许可未修改。

| 项目 | 本机核对值 | 对 0.60.1 用户的影响 |
| --- | --- | --- |
| 第三方头与许可 | `json.hpp` 与 `LICENSE.nlohmann-json` 相对 `v0.60.1` 无变更 | 原文件随包分发 |
| loader DLL | `d24cfbac7442efd7cd02c8b3980703d6be34c282d7b1161cb587dba0a23f2b59` | 与上一版记录一致，可复用 |
| callback DLL | `89ac5e9909fe9af137cc3f05e2a498b89d18a23f6131d36a7ea60bde621659f3` | 与上一版记录一致，可复用 |
| worker EXE | `301983521bbee3479f52024bddc5d979cb42b8fa5a4e4f5854c46eff6e78147b` | 因原生源码变更已重建；升级需重新编译 worker |
| `protk.dat` 与注册路径 | 当前加载器在主检出 `build/blend_loader/` 已注册代际内 | 升级需重启 MCP 服务，沿用现有原生注册 |
