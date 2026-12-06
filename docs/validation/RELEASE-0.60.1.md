# 发布记录 v0.60.1

2026-12-06 PATCH（12 月 6 日冻结修复范围），公开工具 120，内置种子 12 枚。上一版本：0.60.0（`v0.60.0`，提交 `3d9d8e1ba8f447942d4b95ad467b4700aff45fb9`）。

## 验收范围

基于 `codex/bug-245-hexapod-report-fixes` 工作树（整合 `BUG-244` 提交 `55f148e84fcc2096dde62f85f8ed82778735e204` 与 `BUG-245` 提交 `b0036571`；发布提交见 `v0.60.1` 标签）。Windows x64 / Python 3.12.10 / Creo 10.0.0.0（release 42）。本版覆盖夹爪与六足蜘蛛机器人两轮纯 TXT 黑盒实机建模报告暴露的稳定性和易用性缺陷：[BUG-244](../work-items/BUG-244.md) 与 [BUG-245](../work-items/BUG-245.md)，并登记 [FEAT-123](../work-items/FEAT-123.md)、[FEAT-124](../work-items/FEAT-124.md) 待规划。发布条件为全量单测通过。使用 `tools/test_unit.py` 生成当轮测试证据，源码包由 `tools/package.py --unit-report` 读取同轮报告与运行状态。

## 验证

本轮 `tools/dev_check.py --unit-timeout-seconds 1200 --work-item BUG-245` 在工作树上运行，风格检查与全量单测见下表；单测报告与运行状态同源，源码包阶段按受测源码指纹复核。

| 项目 | 结果 |
| --- | --- |
| Lint / 未格式化 | 0 / 0 |
| 全量单测 | 通过（5138 项 / 跳过 6 / 0 失败 / 0 错误） |
| 单测报告 | `build/release-0.60.1/unit_test_report.json`（同轮 `build/release-0.60.1/unit_test_report.json.run.json`） |

实机验收证据（Creo 10.0.0.0，均含 `saved_file_reloaded_and_verified=true`）：

- BUG-244（`tools/test_bug244_gripper_fixes.py`）：P09 `slot(radius=5.025)` 默认 `auto` 走 `coordinates`（job `36012c7241db4cf3ac82711b1e60506d`），`volume_mm3=820.2988`、`max_deviation_mm=1.37e-31 mm`；P04 12 段弧+短直线闭合槽（job `1c1cc600fc7840f88fb1e79d19633d20`），`volume_mm3=9682.8848`、`max_deviation_mm=4.44e-15 mm`，无挂死或崩溃。
- BUG-245（`tools/test_bug245_hexapod_fixes.py`）：Case 1 混合圆角镜像 + 多特征链式镜像（job `1874f49145054b3fa9b7866fd04bab11`），`volume_mm3=3236.292028`（理论 `3236.292037`）、`cg_mm=[0.0, 2.200926, 0.0]`；Case 2 圆孔接缝点 `[0, 0, -3.5]` 倒角（job `8b2bd1b716a4462db6baef2cad3424df`），`volume_mm3=1804.697636`（理论整圈 360° 倒角 `1804.697657`）；Case 3 装配 `section="component_bounds"` / `section="component_cylindrical_axes"` 分页读取（job `f1937f26fce74ae5bfdeca95516f61b2`），返回 2 条逐件 `bounding_box_mm` 与 4 条世界圆柱轴。

本版修改原生 `native/generic.cpp`、`native/sketch_coordinates.cpp` 与 `native/geometry_selectors.cpp`，升级需重新编译 worker 并重启 MCP 服务。Creo 9、Creo 12.4 实机与 WorkBuddy 黑盒均未覆盖。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.60.1.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [BUG-244](../work-items/BUG-244.md) | 已有修复但待验收 | 0.60.1 | v0.60.1 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机与全量单测通过；待 WorkBuddy 黑盒与 Creo 9/12.4 复测。 |
| [BUG-245](../work-items/BUG-245.md) | 已有修复但待验收 | 0.60.1 | v0.60.1 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 实机与全量单测通过；待 WorkBuddy 黑盒与 Creo 9/12.4 复测。 |

## 附件

- `MCP_CREO_MechDog-0.60.1-source.zip`
- `MCP_CREO_MechDog-0.60.1-source.zip.sha256`
- `MCP_CREO_MechDog-0.60.1-seed-library.zip`
- `MCP_CREO_MechDog-0.60.1-seed-library.zip.sha256`

种子包 SHA256 为 `973c85f851738154f08006d4bb04d31dbca0f6a62c05386c8f16bb2fe057131a`，12 枚种子共 30 个文件，两次独立构包一致。源码包与种子包的摘要分别位于同名 sidecar。发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.60.1)

## 相对上一正式包核对（上一版本：0.60.0）

上一正式源码包已按 v0.60.0 发布后核对记录验证：四附件远端摘要相符、解压全量单测通过。两版之间 `native/generic.cpp`、`native/sketch_coordinates.cpp` 与 `native/geometry_selectors.cpp` 有变更，第三方头与许可未修改。

| 项目 | 本机核对值 | 对 0.60.0 用户的影响 |
| --- | --- | --- |
| 第三方头与许可 | `json.hpp` 与 `LICENSE.nlohmann-json` 相对 `v0.60.0` 无变更 | 原文件随包分发 |
| loader DLL | `d24cfbac7442efd7cd02c8b3980703d6be34c282d7b1161cb587dba0a23f2b59` | 与上一版记录一致，可复用 |
| callback DLL | `89ac5e9909fe9af137cc3f05e2a498b89d18a23f6131d36a7ea60bde621659f3` | 与上一版记录一致，可复用 |
| worker EXE | `e84194f1ade495eb0d925347a4d098b5222876fb812481ed2255c9ea5b603929` | 因原生源码变更已重建；升级需重新编译 worker |
| `protk.dat` 与注册路径 | 当前加载器在主检出 `build/blend_loader/` 已注册代际内 | 升级需重启 MCP 服务，沿用现有原生注册 |
