# 发布记录 v0.55.0

2026-12-02 MINOR，公开工具数 117，内置验证放样种子 12 枚。上一版本：0.54.2（`v0.54.2`，提交 `b22e50c4fb661e3533fe1dacc6eb066c688f3132`）。

## 验收范围

基于 `main@db5d217a21c596937578df56f8026200be5546e8`（`v0.54.2` 后发布核对主干，合并交付 FEAT-106..110、FEAT-086/029，新增登记 BUG-220 与 FEAT-111）：

- [FEAT-106](../work-items/FEAT-106.md)：草图新增 `rounded_rectangle`/`slot` 快捷原语、`creo_new_loft_part` 支持 `response_detail="compact"`、`ExtrudeOp` 新增 `b_spline_cut_approximation_segments`、回调 `service_source_changed` 明确返回 `next_action="restart_mcp_service"`。
- [FEAT-107](../work-items/FEAT-107.md)：`ExtrudeOp`/`creo_extrude` 新增原生 `draft_angle`（`-85°..+85°`，`PRO_E_EXT_COMP_DRFT_ANG`）并回读 `draft_enabled`/`effective_draft_angle_deg`。
- [FEAT-108](../work-items/FEAT-108.md)：`ExtrudeOp` 新增 `mirror_plane`（`XY`/`XZ`/`YZ`）计划层对称镜像展开，回传 `mirror_adaptation`。
- [FEAT-109](../work-items/FEAT-109.md)：新增单零件分色工具 `creo_recolor_part`（按 `part`/`body`/`feature`/`surface` 写入 `ProMdlVisibleSideAppearancepropsSet` 并逐面回读 `<= 1e-6`，公开工具 116→117）。
- [FEAT-110](../work-items/FEAT-110.md)：在 Creo 10 实机制种并校验 SHA256，新增 `five_straight`、`seven_smooth`、`eight_smooth` 三枚放样种子（随包 9→12 枚）。
- [FEAT-086](../work-items/FEAT-086.md) / [FEAT-029](../work-items/FEAT-029.md)：`creo_surface_loft` 新增 `mode="preflight_references"` 离线端点预检与混合草绘支持，并按观察时间修正放样前会话就绪诊断。

### Creo 10.0.0.0（release 42）实机验收摘要

- 专项回归 `tools/test_feat106_to_109_live.py`：4/4 通过（`rounded_rectangle`+`slot`+`mirror_plane="XZ"`+`recolor_part` 29 面体积 `102261.946 mm³`、`CoG.Y=0.000000`；`draft_angle=+15°/-15°` 体积 `645940.72 / 377991.53 mm³` 对齐解析解；`b_spline_cut_approximation_segments=32` 体积 `2693765.14 mm³`；`creo_new_loft_part(response_detail="compact")` 体积 `23061.50 mm³`），全部 `saved_file_reloaded_and_verified=true`。
- 3 枚新种子免回调 `creo_new_loft_part` 重绑重载：`five_straight`（`68612.38 mm³`）、`seven_smooth`（`103375.85 mm³`）、`eight_smooth`（`119929.09 mm³`），全部 `saved_file_reloaded_and_verified=true`。
- 85.6 m 简易护卫舰全流程复测（13 个全新 `_v2` 零件 + 顶层装配 `simple_frigate_v2_asm`）：水下球鼻艏 `bulb_bow_v2` 通过 7 条精确 B 样条+尖点 `creo_surface_loft(resident_panel)` → 镜像 → 缝合 → 封盖 → 实体化 → `creo_recolor_part` 全通（`54,905,415,691.33 mm³`、`14000.0 × 3636.09 × 2014.47 mm`）；总装包围盒 `85600.0 × 13800.0 × 28260.54 mm`，全部保存重载通过。
- `creo_surface_loft(mode="preflight_references")`：`bulb_bow_v2` 7 条 `curve_id` 离线预检返回 `status="passed"`（`7/7`）。

## 单元与离线门禁

- 本机候选工作树全量单测：通过 `tools/test_unit.py --report build/unit_test_report_0.55.0.json` 运行并经 `tools/check_release_records.py` / `tools/package.py` 核验（0 失败、0 错误；具体计数与源码指纹见 `build/unit_test_report_0.55.0.json` 及发布后核对记录）。
- `tools/dev_check.py --skip-unit --work-item FEAT-106`：退出码 0（Ruff lint / 格式、clang-format、离线验收通过）。
- `tools/check_backlog_counts.py` 与 `tools/check_doc_links.py`：均已执行并通过。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.55.0.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [FEAT-086](../work-items/FEAT-086.md) | 部分交付，剩余待验收 | 0.55.0 | v0.55.0 | 部分交付，剩余待验收 | 部分交付，剩余待验收 | 本版交付 `preflight_references` 离线端点预检；原生曲线链拾取/改型实机待排期。 |
| [FEAT-029](../work-items/FEAT-029.md) | 部分交付，剩余待验收 | 0.55.0 | v0.55.0 | 验收中 | 部分交付，剩余待验收 | 本版补充放样前会话就绪诊断与断连失效撤销；跨代兼容升级/多目录未排期。 |
| [FEAT-106](../work-items/FEAT-106.md) | 已有修复但待验收 | 0.55.0 | v0.55.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付草图原语、`compact` 回执、B 样条切除采样与回调诊断分层；Creo 9/12.4 与 WorkBuddy 黑盒待验。 |
| [FEAT-107](../work-items/FEAT-107.md) | 已有修复但待验收 | 0.55.0 | v0.55.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付原生 `ExtrudeOp.draft_angle`；Creo 9/12.4 与 WorkBuddy 黑盒待验。 |
| [FEAT-108](../work-items/FEAT-108.md) | 已有修复但待验收 | 0.55.0 | v0.55.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付 `ExtrudeOp.mirror_plane` 计划层镜像展开；Creo 9/12.4 与 WorkBuddy 黑盒待验。 |
| [FEAT-109](../work-items/FEAT-109.md) | 已有修复但待验收 | 0.55.0 | v0.55.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付 `creo_recolor_part`（公开工具 116→117）；Creo 9/12.4 与 WorkBuddy 黑盒待验。 |
| [FEAT-110](../work-items/FEAT-110.md) | 已有修复但待验收 | 0.55.0 | v0.55.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付 3 枚新放样种子（随包 9→12 枚）；Creo 9/12.4 与 WorkBuddy 黑盒待验。 |

本版公开工具数由 116 增至 117 个。

## 附件与远端核对

- `MCP_CREO_MechDog-0.55.0-source.zip`
- `MCP_CREO_MechDog-0.55.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.55.0-seed-library.zip`
- `MCP_CREO_MechDog-0.55.0-seed-library.zip.sha256`

种子包 SHA256 为 `17585e9f766afc94a4bee9ed1fa8119fe8ad02934444db594769826170d94386`（30 文件 / 12 种子，重建两次稳定）。源码包摘要记录在同名 `.zip.sha256` sidecar，种子包摘要记录在其同名 sidecar；两个 sidecar 分别与对应 ZIP 一致。发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.55.0)

## 相对上一正式包核对（上一版本：0.54.2）

| 项目 | 上一版 | 本版 | 结论 / 注册影响 |
| --- | --- | --- | --- |
| native/third_party 原字节（含 json.hpp、第三方许可） | `json.hpp aaf127c0…`、`LICENSE.nlohmann-json 46a65cff…` | 相同 | 未变 |
| 回调指纹（sha256-repo-lf-v1） | `90033f2f3fdbba79e17da128ef2d43ead3ce0861a2dc4fa9d67b018b6d87611a` | 未变 | callback/loader 源码未改 |
| loader DLL SHA256 | `c523022c8d5e0bfa1732d1fc9cae674d6a7acb002a84ba7b6f868830154f40c2` | 本机 Creo 10 构建 `d24cfbac7442efd7cd02c8b3980703d6be34c282d7b1161cb587dba0a23f2b59` | 源码未改，无需重新注册 |
| callback DLL SHA256 | `e19a9ad8c8d10ca49529e4a71c9a66b1e2212e3e36ac22d4112f4e61b68a9196` | 本机 Creo 10 构建 `89ac5e9909fe9af137cc3f05e2a498b89d18a23f6131d36a7ea60bde621659f3` | 源码未改，无需重新注册 |
| worker SHA256 | `adc6d67a19b108ebb86de77bbc960609c63678b69660b9815eaefbbe317b4f12` | 本机 Creo 10 构建 `918d726f969e34bb6c31e91575e08b0046a85672695f654c625fb3c1e7d88158` | 改动 `native/generic.cpp` 与 `native/appearance.h`，升级后需重建 worker 并重启 MCP 服务 |
| protk.dat / 注册表路径 | 不变 | 不变 | 无需重新注册，重启 MCP 服务即可 |
