# 发布记录 v0.52.0

2026-11-30 MINOR，公开工具数 112。上一版本：0.51.1（`v0.51.1`，提交 `e719e4a8f9490fdaf4faf7ae63d1c1ecd4bf059d`）。

## 验收范围

基于 `main@0d3ca7b377ecb062f16021c06c6c281ee2507ee1`（0.51.1 发布后合入 FEAT-096/097 开发分支）：

- [FEAT-096](../work-items/FEAT-096.md)：`inspect_model(near=…)` 每条候选披露 `distance_source` 与 `nearest_point`，`near_filter` 补 `measured_total`/`skipped_total`，曲面距离标为 `surface_bbox` 粗筛值（`31f4b1d2`）。精确曲线（样条）距离仍需 Toolkit 单通道，未接入。
- [FEAT-097](../work-items/FEAT-097.md)：edge `geometry_selector` 新增 `on_faces`、`length_range_mm` 与 `expected_count`（默认 1，`f0c3b610`），命中数不符或一条 reference 无法唯一解析时拒绝并列出候选；`expected_count` 拒绝文案修正（`0d3ca7b3`）。本机 Creo 10 实机三组脚本 4/4 + 3/3 + 12/12 通过。

代表性实机（Creo 10.0.0.0 release 42）：on_faces 唯一交线 round 6000→5974.2477 mm³；Ø10 通孔顶/底圆边 5214.6018→5185.2247 mm³×2；缺口块顶-前共享 10/16 mm 两段默认与 `expected_count=2` 拒绝（job `0f0b0ed3…`/`7bf4b225…`，体积 5840 mm³ 不变），`length_range_mm=[12,20]` 命中 135 后 5840→5826.2655 mm³；孔壁缝 102/103 分别命中圆边 112/113；两个 Ø10 孔各自圆角 10429.2037→10399.8265 mm³；Ø10→Ø16 改型后旧面组 0 候选被拒且体积 3989.3807 mm³ 不变，新 ids 命中圆边 158 后 3943.8230 mm³。成功件均 `saved_file_reloaded_and_verified=true`。报告：`build/feat097_on_faces/20261130T091125_13020984/report.json`（SHA256 `fef3f88485927450e268c76a803b27adec40bac2a6f4c1f4a8fe5e78c08b65b2`）、`build/feat097_intersection/20261130T105109_e835560c/report.json`（SHA256 `02e73d30b59f01ff80ab4207b4cde385e63c361a541c236cf0cea8a81a4b6a80`）、`build/feat097_selector_scenarios/20261130T111829_7db389f1/report.json`（SHA256 `696334d9d6149d545ff5eb3ba55b7a26a19ae2b03e7c12c6aa215643a58339e3`）。

## 单元与离线门禁

- 本机候选工作树全量单测通过：`tools/test_unit.py` 共 **4,710** 项，0 失败、0 错误、6 跳过（`run_id=5386ae27bde14c6eaacd3c4a426280cc`，`source_fingerprint=622cd7c061a12121f1cee5711c6aa744789351805e1f9a7f28fe176a01ad938f`，`dirty=true`——版本/文档提交前取证，指纹只哈希 `.py/.h/.hpp/.cpp` 与提交后一致）。前两次运行分别因发布记录尚未落盘导致文档链接用例失败、以及安装验证 `setup.ps1` 在 90 s 超时，单测重跑后均不再复现；本次为最后一份证据。
- `tools/dev_check.py --skip-unit`：退出码 0（Ruff 0 lint / 0 unformatted，71 C++ + 632 Python 文件；`test_update_check`、`test_model_reconciliation`、`test_mcp --offline` 3/3 离线验收通过；`checked_source_sha256=8114e41eb0e7734f59c754819e47f02c8214a1d38b3156b92ca6216f136b530a`）。
- 托管 Windows CI：main 推送后触发，结果发布后核对段回填。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.52.0.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [FEAT-096](../work-items/FEAT-096.md) | 已有修复但待验收 | 0.52.0 | v0.52.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付 `near` 回执距离来源/最近点/计距与跳过计数（`31f4b1d2`）；精确曲线距离、Creo 10 实机、Creo 9/12.4 与 WorkBuddy 黑盒仍开放。 |
| [FEAT-097](../work-items/FEAT-097.md) | 已有修复但待验收 | 0.52.0 | v0.52.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付 `on_faces`/`length_range_mm`/`expected_count`（`f0c3b610`）与拒绝文案修正（`0d3ca7b3`）；Creo 10 三组实机 4/4 + 3/3 + 12/12 通过；Creo 9/12.4、WorkBuddy 黑盒与单次多段选择仍开放。 |

本版不新增工具，公开工具数保持 112。

## 附件与远端核对

- `MCP_CREO_MechDog-0.52.0-source.zip`
- `MCP_CREO_MechDog-0.52.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.52.0-seed-library.zip`
- `MCP_CREO_MechDog-0.52.0-seed-library.zip.sha256`

种子包 SHA256 为 `c52e41cd822ea9b9fc71d1a1a48b32c5020f128096de0e33574b4d9c2692836f`（24 文件 / 9 种子，重建两次稳定）。源码包摘要记录在同名 `.zip.sha256` sidecar，种子包摘要记录在其同名 sidecar；两个 sidecar 分别与对应 ZIP 一致。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.52.0)

## 相对上一正式包核对（上一版本：0.51.1）

| 项目 | 上一版 | 本版 | 结论 / 注册影响 |
| --- | --- | --- | --- |
| native/third_party 原字节（含 json.hpp、第三方许可） | `json.hpp aaf127c0…`、`LICENSE.nlohmann-json 46a65cff…` | 相同 | 未变 |
| 回调指纹（sha256-repo-lf-v1） | 未改 | 未改 | loader/callback 源码未触碰，沿用 0.51.1 |
| loader DLL SHA256 | `d24cfbac7442efd7cd02c8b3980703d6be34c282d7b1161cb587dba0a23f2b59` | 相同 | 未变 |
| callback DLL SHA256 | `e5ad81a21e6cb67d4935bffcb713fe5d23ed074a24484537f2177d591d4e3db8` | 相同 | 未变 |
| worker SHA256 | `8f8bda7f…` | `d080774fbd7c2aeeb6de99a4158fa33d6f4f2bcd41cd1ba256a70820ea27a8ee` | 本版 `native/geometry_selectors.cpp` 变更，worker 重建 |
| protk.dat / 注册表路径 | 不变 | 不变 | 无需重新注册；新 worker 随下一次作业生效 |

## 未测模块、失败用例与兼容限制

- Creo 12.4 匹配 SDK 原生回归未执行（本机无 Creo 12.4，native 改动仅 Creo 10 构建/实机）；Creo 9 未测；WorkBuddy 黑盒未测。
- FEAT-096 无 Creo 实机夹具（长曲线/裁剪曲面未验）；样条等曲线边精确距离未实现。
- FEAT-097 单次选择多段未支持（需多条 edge reference 或收窄 `length_range_mm`）。
