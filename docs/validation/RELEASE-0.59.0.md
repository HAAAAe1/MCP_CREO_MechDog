# 发布记录 v0.59.0

2026-12-05 MINOR（12 月 5 日冻结功能范围），公开工具 119，内置种子 12 枚。上一版本：0.58.0（`v0.58.0`，提交 `9d13d6a70ea714b0454f3be840c52d5f2c571494`）。

## 验收范围

基于 `codex/bug-240-txt-feedback-fixes` 工作树（起始提交 `cca2521f507023d46c22429d044c4a037def4ca8`；发布提交见 `v0.59.0` 标签）。Windows x64 / Python 3.12.10 / Creo 10.0.0.0（release 42）。本版覆盖 2026-12-04 监视器支架 TXT 反馈的 Python 收口与 5.7/5.8 原生安全部分（[BUG-240](../work-items/BUG-240.md)）、草图圆弧与失败诊断（[BUG-241](../work-items/BUG-241.md)）、钣金沿草图线折弯与成形加料（[FEAT-119](../work-items/FEAT-119.md)）、装配级几何审计（[FEAT-120](../work-items/FEAT-120.md)）、mid-plan `save` 拒绝（[FEAT-121](../work-items/FEAT-121.md)）与 `sheetmetal_flange_profile` 实机解锁（[DEV-078](../work-items/DEV-078.md)）。发布条件为全量单测通过。使用 `tools/test_unit.py` 生成当轮测试证据，源码包由 `tools/package.py --unit-report` 读取同轮报告与运行状态。

发布提交（见 `v0.59.0` 标签）在干净工作树上运行全量单测通过。共登记 5101 项，其中 6 项跳过，0 失败、0 错误。单测源码指纹为 `c6ce57df5718a28ff1754b2b274f683f69dfad4a035a1d77b2a980529df16051`。P10 三项直接修复专项 13/13（`build/p10_direct_fixes/20261205T085802_b54b61/report.json`）与 P10 反馈驱动回归 51/51（`build/p10_feedback_fixes/20261205T170009_38e0205e/report.json`）通过，均含保存重载核验。

Creo 10 实机摘要：P10-01 折边在缺口底边自动以 `rip`/`both` 重建，包络保持 `44.65×41×30 mm`、`adjacent_material.status="none"`；P10-02 自由边上的折弯线走 `flange_on_free_edge` 一次调用建耳；P10-03 `sheetmetal_attached_wall` 把 5.5×6.35×2 凸台并入原钣金 body，体积增量 `69.85 mm³`、body 数 1→1、保存重载通过。P08/P09 回归的体积与面积与修复前逐位一致。BUG-241 三点弧 11 项通过（D 形体积 `785.3981633988521 mm³`、镜像体积 `1570.796327000226 mm³`、region 切除后 `14429.2037085784 mm³`、共圆吸附 `max_move_mm=0.000499992`）。FEAT-120 在 46 实例装配上发布 205 条圆柱轴（未截断），极值反查到 `feature_id=76/127/172/175`，原生轮廓与 tessellation `consistent`（delta `0.042894 mm`）。BUG-240 的 `into_material` 实机移除 `785.398163 mm³` 并回执 `[0,10]`，空托管模型擦除与同名重建闭环，材质/密度诊断在钣金件与 46 实例装配上通过。DEV-078 的 `sheetmetal_flange_profile` L 截面实机折后包络 `210×100×11 mm`、展平 `218.14×100×1 mm`，均保存重载通过。

本版修改原生 `native/advanced.cpp`、`native/generic.cpp`、`native/planar_wall.cpp` 与 `native/solid_bounds.h`，升级需重新编译 worker 并重启 MCP 服务。Creo 9、Creo 12.4、WorkBuddy 黑盒，以及 P10 完整钣金件的 v5 下游切除/草图求解、FEAT-014 角部让空/斜接/成形与 DEV-078 真实样件（Offset/PunchDie、格栅、非 mm）均未复测。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.59.0.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [BUG-240](../work-items/BUG-240.md) | 已有修复但待验收 | 0.59.0 | v0.59.0 | 已有修复但待验收 | 已有修复但待验收 | 交付七项 Python 收口、5.7/5.8 原生安全能力与 7.5 换算辅助；Creo 10 实机验证材质/密度、`into_material` 与空托管擦除。保留 WorkBuddy 黑盒与 Creo 12.4。 |
| [BUG-241](../work-items/BUG-241.md) | 部分交付，剩余待验收 | 0.59.0 | v0.59.0 | 部分交付，剩余待验收 | 部分交付，剩余待验收 | 交付三点弧、失败偏差摘要、装配 `near` 拒绝、弧归一化与共圆吸附公示，并修复三处适配器 `KeyError`；Creo 10 实机 11 项通过。保留 Creo 12.4 与 WorkBuddy。 |
| [FEAT-119](../work-items/FEAT-119.md) | 部分交付，剩余待验收（P08/P09 实机闭环；P10-01/02/03 已直接修复） | 0.59.0 | v0.59.0 | 部分交付，剩余待验收（P08/P09 钣金实机闭环；P10 的钣金局部折弯与成形加料已解除阻断，MCP-P10-01/02/03 均有实机通过的直接能力，P10-04/05/06 维持前批修复） | 部分交付，剩余待验收（P08/P09 实机闭环；P10-01/02/03 已直接修复） | 交付 `auto_relief`、`bend.height` 自由边直达折边与 `sheetmetal_attached_wall`，Creo 10 实机通过 P08/P09/P10 专项与反馈回归。保留 P10 完整件 v5 下游、FEAT-014 与 Creo 12.4/WorkBuddy。 |
| [FEAT-120](../work-items/FEAT-120.md) | 已有修复但待验收 | 0.59.0 | v0.59.0 | 已有修复但待验收 | 已有修复但待验收 | 交付逐实例包围盒、极值反查、圆柱轴与三口径轮廓对照；Creo 10 三实例与 46 实例实机通过。保留 WorkBuddy 与 Creo 9/12.4 复测。 |
| [FEAT-121](../work-items/FEAT-121.md) | 部分交付，剩余待规划 | 0.59.0 | v0.59.0 | 部分交付，剩余待规划 | 部分交付，剩余待规划 | 交付 mid-plan `save` 创建前拒绝与恢复路线；作业内多 checkpoint 仍按冻结边界待规划。 |
| [DEV-078](../work-items/DEV-078.md) | 部分交付，实机待样件 | 0.59.0 | v0.59.0 | 部分交付，实机待样件 | 部分交付，实机待样件 | `sheetmetal_flange_profile` 以 L 截面 Creo 10 实机通过并解除门禁；Offset/PunchDie、格栅、非 mm 与 WorkBuddy 仍待样件。 |

## 附件

- `MCP_CREO_MechDog-0.59.0-source.zip`
- `MCP_CREO_MechDog-0.59.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.59.0-seed-library.zip`
- `MCP_CREO_MechDog-0.59.0-seed-library.zip.sha256`

种子包 SHA256 为 `a7161c7a5a258e9dcc284da541e7b2a19e23fd3ac7e6783e33beddd23435c6e6`，12 枚种子共 30 个文件，两次独立构包一致。源码包与种子包的摘要分别位于同名 sidecar。以上为冻结附件的打包记录。2026-12-05 已完成远端核对，四件附件的大小与 SHA256 逐件相符，两个 sidecar 及公开正文验证通过；用实际发布源码包在独立 Python 3.12.10 环境解压运行的 5093 项中 17 项跳过，失败与错误均为 0。[发布后核对](../development/RELEASE-POSTCHECK-2026-11-07.md#v0590发布后核对) · [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.59.0)

## 相对上一正式包核对（上一版本：0.58.0）

上一正式源码包已按 v0.58.0 发布后核对记录验证：四附件远端摘要相符、解压全量单测通过。两版之间 `native/advanced.cpp`、`native/generic.cpp`、`native/planar_wall.cpp` 与 `native/solid_bounds.h` 有变更，第三方头与许可未修改。

| 项目 | 本机核对值 | 对 0.58.0 用户的影响 |
| --- | --- | --- |
| 第三方头与许可 | `json.hpp` 与 `LICENSE.nlohmann-json` 相对 `v0.58.0` 无变更 | 原文件随包分发 |
| loader DLL | `d24cfbac7442efd7cd02c8b3980703d6be34c282d7b1161cb587dba0a23f2b59` | 与上一版记录一致，可复用 |
| callback DLL | `89ac5e9909fe9af137cc3f05e2a498b89d18a23f6131d36a7ea60bde621659f3` | 与上一版记录一致，可复用 |
| worker EXE | `464ccdfcc898bc20f3fb1432c4d5709690520df36d9e64e2643b3f91f26d2238` | 因原生源码变更已重建；旧 worker 不能加载本版新操作 |
| `protk.dat` 与注册路径 | 当前加载器在主检出 `build/blend_loader/` 已注册代际内 | 升级需重启 MCP 服务，沿用现有原生注册 |
