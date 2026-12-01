# 发布记录 v0.54.1

2026-12-01 PATCH，公开工具数 116。上一版本：0.54.0（`v0.54.0`，提交 `f6acb0ba801353e1ad84c68cd1f4c94e58183102`）。

## 验收范围

基于 `main@c02ca591ae16ba95aee4367b582369f0e93df4e5`（合入 `codex/bug-216-219-modeling-fixes`，含 BUG-216、BUG-218、BUG-219 修复与 BUG-217 单变量复现登记）：

- [BUG-216](../work-items/BUG-216.md)：`native/geometry_selectors.cpp` 新增 `selector_edge_polyline()` 与 `selector_polyline_distance()`，使 `geometry_selector(point_mm)` 与 `selector_nearest_edges` 支持含 `edge_near_polylines`/`curve_points` 的样条/曲线边。Creo 10（release 42）实机 `test_bug216_218` 使用 `point_mm=[±37.686, 0, ±37.686]` 直接选中 4 条正交纺锤样条交线完成 `R177.8` 圆角（job `3d334d2a14dc47f790f371eb7efa6a5f`，`saved_file_reloaded_and_verified=true`）。
- [BUG-218](../work-items/BUG-218.md)：`native/generic.cpp` 新增 `find_default_datum_plane_surface_id()`，在 `{kind:"datum_feature", label:...}` 未命中 `aliases` 时对 `RIGHT`/`TOP`/`FRONT` 回退解析为内置默认基准面。Creo 10 实机 `test_bug216_218` 直接传入 `RIGHT` 与 `FRONT` 创建 `y_axis`（job `f1db7e76254843d4a36ab7f1a66577c9`，`saved_file_reloaded_and_verified=true`）。
- [BUG-219](../work-items/BUG-219.md)：`src/creo_mechdog/creo_startup.py` 新增 `_callback_advisory_status()`，经 `bridge.callback_admission_status()` 校验实时 `binding` 后再生成 `callback_advisory`。Python 单元回归 `tests/unit/test_bug219_callback_advisory.py` 与 `tests/test_creo_startup.py` 共 42 项通过。

## 单元与离线门禁

- 本机候选工作树全量单测：`$env:PYTHONUTF8="1"; .\.venv\Scripts\python.exe tools\test_unit.py --report build/unit_test_report_0.54.1_v3.json` 全量 **4798 项通过、0 失败、0 错误、6 跳过**，报告 `build/unit_test_report_0.54.1_v3.json`。
- `tools/dev_check.py --skip-unit`：退出码 0（Ruff lint / 格式、clang-format、离线验收见 `build/development_check.json`）。
- `tools/check_backlog_counts.py` 与 `tools/check_doc_links.py`：均已执行并通过。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.54.1.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [BUG-216](../work-items/BUG-216.md) | 已有修复但待验收 | 0.54.1 | v0.54.1 | 已有修复但待验收 | 已有修复但待验收 | 本版交付 `geometry_selector(point_mm)` 样条边匹配；Creo 9/12.4 与 WorkBuddy 黑盒待验。 |
| [BUG-218](../work-items/BUG-218.md) | 已有修复但待验收 | 0.54.1 | v0.54.1 | 已有修复但待验收 | 已有修复但待验收 | 本版交付 `datum_feature` 默认基准面名回退；Creo 9/12.4 与 WorkBuddy 黑盒待验。 |
| [BUG-219](../work-items/BUG-219.md) | 已有修复但待验收 | 0.54.1 | v0.54.1 | 已有修复但待验收 | 已有修复但待验收 | 本版交付 `callback_advisory` 实时绑定校验；WorkBuddy 黑盒待验。 |

本版公开工具数保持 116 个。

## 附件与远端核对

- `MCP_CREO_MechDog-0.54.1-source.zip`
- `MCP_CREO_MechDog-0.54.1-source.zip.sha256`
- `MCP_CREO_MechDog-0.54.1-seed-library.zip`
- `MCP_CREO_MechDog-0.54.1-seed-library.zip.sha256`

种子包 SHA256 为 `1b73dd52f847accc54c44166a1a604b89c82617420d044f200d7ebea17f0d7be`（24 文件 / 9 种子，重建两次稳定）。源码包摘要记录在同名 `.zip.sha256` sidecar，种子包摘要记录在其同名 sidecar；两个 sidecar 分别与对应 ZIP 一致。发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.54.1)

## 相对上一正式包核对（上一版本：0.54.0）

| 项目 | 上一版 | 本版 | 结论 / 注册影响 |
| --- | --- | --- | --- |
| native/third_party 原字节（含 json.hpp、第三方许可） | `json.hpp aaf127c0…`、`LICENSE.nlohmann-json 46a65cff…` | 相同 | 未变 |
| 回调指纹（sha256-repo-lf-v1） | `90033f2f3fdbba79e17da128ef2d43ead3ce0861a2dc4fa9d67b018b6d87611a` | 未变 | callback 源码未改 |
| loader DLL SHA256 | `c523022c8d5e0bfa1732d1fc9cae674d6a7acb002a84ba7b6f868830154f40c2` | 未变 | 无需重新注册 |
| callback DLL SHA256 | `e19a9ad8c8d10ca49529e4a71c9a66b1e2212e3e36ac22d4112f4e61b68a9196` | 未变 | 无需重新注册 |
| worker SHA256 | `f9d68d71ac9261e8869be082f88a21d2f49060640ad790b05e5db7ee6eab7429` | `adc6d67a19b108ebb86de77bbc960609c63678b69660b9815eaefbbe317b4f12`（`bridge.py build` 构建） | 本版原生变更，worker 重建；随下一次作业生效 |
| protk.dat / 注册表路径 | 不变 | 不变 | 无需重新注册 |
