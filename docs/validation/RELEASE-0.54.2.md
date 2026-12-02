# 发布记录 v0.54.2

2026-12-02 PATCH，公开工具数 116。上一版本：0.54.1（`v0.54.1`，提交 `d116a9c9570dee9af8df897cbf56275a9e577dac`）。

## 验收范围

基于 `main@9b207cacead4597b57999266c80ec0984b660b09`（交付 FEAT-105，保留 BUG-217 待修复）：

- [FEAT-105](../work-items/FEAT-105.md)：`src/creo_mechdog/schema.py` 新增 `Arc(center, start, end, dir)` 端点坐标构造与 `profile_diagnostics` 闭合校验；`src/creo_mechdog/server.py` 完善 `creo_create_sketch`、`creo_axis_pattern`、`creo_execute_plan` 引导。
  - 单元回归 `tests/unit/test_feat105_arc_endpoints.py`：4/4 通过。
  - Creo 10（release 42）实机 `verify_feat105_live.py`：`Arc(center=[25.4, 0], start=[28.506, -11], end=[28.506, 11], dir=1)` 拉伸 P06 拱顶罩与 `creo_new_loft_part` 后单次 `creo_execute_plan(datum_axis + reorder_features + axis_pattern)` 均 `status="succeeded"`、`saved_file_reloaded_and_verified=true`。
  - 四旋翼无人机全流程（`qd2_p01`–`qd2_p11` + 24 实例总装 `qd2_assem_drone`）：全部零件与总装重载校验通过（总装体积 `5,869,655.73 mm³`、Y 包围盒 `280.521..577.768 mm`）。

## 单元与离线门禁

- 本机候选工作树全量单测：`$env:PYTHONUTF8="1"; .\.venv\Scripts\python.exe tools\test_unit.py --report build/unit_test_report_0.54.2_v2.json` 全量 **4802 项通过、0 失败、0 错误、6 跳过**，报告 `build/unit_test_report.json`。
- `tools/dev_check.py --skip-unit --work-item FEAT-105`：退出码 0（Ruff lint / 格式、clang-format、离线验收通过）。
- `tools/check_backlog_counts.py` 与 `tools/check_doc_links.py`：均已执行并通过。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.54.2.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [FEAT-105](../work-items/FEAT-105.md) | 已有修复但待验收 | 0.54.2 | v0.54.2 | 已有修复但待验收 | 已有修复但待验收 | 本版交付 `Arc` 端点坐标构造与 `execute_plan` 引导完善；Creo 9/12.4 与 WorkBuddy 黑盒待验。 |

本版公开工具数保持 116 个。

## 附件与远端核对

- `MCP_CREO_MechDog-0.54.2-source.zip`
- `MCP_CREO_MechDog-0.54.2-source.zip.sha256`
- `MCP_CREO_MechDog-0.54.2-seed-library.zip`
- `MCP_CREO_MechDog-0.54.2-seed-library.zip.sha256`

种子包 SHA256 为 `1bd411e35dd28b558a7d959e229a218b74792d197e9c8e45b178536933e4e30e`（24 文件 / 9 种子，重建两次稳定）。源码包摘要记录在同名 `.zip.sha256` sidecar，种子包摘要记录在其同名 sidecar；两个 sidecar 分别与对应 ZIP 一致。发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.54.2)

## 相对上一正式包核对（上一版本：0.54.1）

| 项目 | 上一版 | 本版 | 结论 / 注册影响 |
| --- | --- | --- | --- |
| native/third_party 原字节（含 json.hpp、第三方许可） | `json.hpp aaf127c0…`、`LICENSE.nlohmann-json 46a65cff…` | 相同 | 未变 |
| 回调指纹（sha256-repo-lf-v1） | `90033f2f3fdbba79e17da128ef2d43ead3ce0861a2dc4fa9d67b018b6d87611a` | 未变 | callback 源码未改 |
| loader DLL SHA256 | `c523022c8d5e0bfa1732d1fc9cae674d6a7acb002a84ba7b6f868830154f40c2` | 未变 | 无需重新注册 |
| callback DLL SHA256 | `e19a9ad8c8d10ca49529e4a71c9a66b1e2212e3e36ac22d4112f4e61b68a9196` | 未变 | 无需重新注册 |
| worker SHA256 | `adc6d67a19b108ebb86de77bbc960609c63678b69660b9815eaefbbe317b4f12` | 未变 | 原生代码未改，无需重建 |
| protk.dat / 注册表路径 | 不变 | 不变 | 无需重新注册 |
