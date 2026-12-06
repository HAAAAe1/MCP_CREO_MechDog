# 发布记录 v0.60.0

2026-12-06 MINOR（12 月 6 日冻结功能范围），公开工具 120，内置种子 12 枚。上一版本：0.59.0（`v0.59.0`，提交 `393f8de74c33038921d463efc499267f8458a33a`）。

## 验收范围

基于 `codex/bug-242-spider-bot-plan` 工作树（起始提交 `746efd817678d06be6bf0fc93acb6c9cb4aa7402`；发布提交见 `v0.60.0` 标签）。Windows x64 / Python 3.12.10 / Creo 10.0.0.0（release 42）。本版覆盖 Spider Bot 反馈六项的收口：[BUG-242](../work-items/BUG-242.md) 的含弧坐标轮廓刚体求解、共点弧输入诊断与显式重定圆心、插值样条标注提示与有界自动标注；[FEAT-122](../work-items/FEAT-122.md) 的可恢复模型归档；以及 [FEAT-023](../work-items/FEAT-023.md)/[BUG-236](../work-items/BUG-236.md) 的位姿分页与 `creo_get_job(detail="poll")` 轻量轮询。发布条件为全量单测通过。使用 `tools/test_unit.py` 生成当轮测试证据，源码包由 `tools/package.py --unit-report` 读取同轮报告与运行状态。

## 验证

本轮 `tools/dev_check.py --work-item BUG-242` 在工作树上运行，风格检查与全量单测见下表；单测报告与运行状态同源，源码包阶段按受测源码指纹复核。

| 项目 | 结果 |
| --- | --- |
| Lint / 未格式化 | 0 / 0 |
| 全量单测 | 通过（5129 项 / 跳过 6 / 0 失败 / 0 错误） |
| 单测报告 | `build/unit_test_report.json`（同轮 `build/unit_test_report.json.run.json`，run_id `7b8f49a2064c4a35af51d5b9953367b6`） |

本轮 `tools/test_unit.py` 共登记 5129 项，其中 6 项跳过，失败与错误均为 0；单测源码指纹为 `be7262a7d31edb77bcf9490b68b01f59a59191fa07cde6585541560bdd209b05`（工作树 `dirty=true`，提交 `3fc34618cb6cece92be766228e6005de1e655892`）。

实机验收证据（均含保存重载核验）：

- BUG-242 第一批：P10 等价件 `solver.stages={initial_solve:0, autodimension:0, section_regenerate:0}`、`max_deviation_mm=0.0`；P11 六弧件 `max_deviation_mm=0.0`、`shape_deviation_mm=0.0`，体积 `2809.155921 mm³`（解析值 `2809.155937 mm³`）；反例 `autodim` 加显式 `0.001` 以 `0.352059 mm` 偏差被拒。
- BUG-242 #4：未修整六弧件在提交阶段被拒并命名 `s000`、`0.002000 mm` 半径差与逐缝实际值；同件 `arc_reseat="fit_endpoints"`、`max_arc_reseat_mm=0.01` 建成，`max_center_shift_mm=0.001`、端点位移 0、`max_deviation_mm=0.0`、体积 `5945.124849 mm³`；可焊 `5e-5 mm` 缝以 `snap_endpoints` 通过；真实缺 `0.5 mm` 段拒绝为 `structurally open`。
- BUG-242 #3：含非共线内部点的五点样条加底边闭环以 `autodim`、`0.001` 创建（`max_deviation_mm=8.1e-48`、体积 `5299.075082 mm³`）；相同几何原地更新 `unchanged=true`；改变内部点的原地更新按 Creo 行为失败并回滚。
- FEAT-122：两个近似名称的已保存件，默认列表只含采用件；归档前后模型文件 SHA256、路径与 revision 不变；归档前引用旧件的装配保存重载后源 ID、特征 ID 与 4×4 变换逐项一致；新增指向归档件的引用在提交阶段被拒并给恢复入口；恢复后同 ID 可再次引用。
- FEAT-023/BUG-236：38 实例装配四字段投影一页读回 38/38（10,625 字节、`complete=true`），旋转元素最大差 `2.8e-16`、平移 `0.0 mm`；`detail="poll"` 在运行中/成功/失败/unknown 记录上分别缩小 1,331→903、21,046→20,618、14,137→13,708、4,309→3,879 字节，失败与恢复证据保留。

本版修改原生 `native/sketch_solver.cpp` 与 `native/generic.cpp`，升级需重新编译 worker 并重启 MCP 服务。Creo 9、Creo 12.4、WorkBuddy 黑盒，以及原始 P11 坐标与其作业、插值样条改变内部点的原地编辑、归档并发压力与物理删除均未覆盖。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.60.0.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [BUG-242](../work-items/BUG-242.md) | 已有修复但待验收 | 0.60.0 | v0.60.0 | 已有修复但待验收 | 已有修复但待验收 | 六项全部交付并有 Creo 10 实机证据；保留 WorkBuddy 黑盒、原始 P11 作业与插值样条内部点原地编辑边界。 |
| [FEAT-122](../work-items/FEAT-122.md) | 已有修复但待验收 | 0.60.0 | v0.60.0 | 已有修复但待验收 | 已有修复但待验收 | 首期归档/恢复交付；并发压力、物理删除与磁盘改名不在本期。 |
| [FEAT-023](../work-items/FEAT-023.md) | 部分交付 0.32.0；0.60.0 子项已交付 | 0.60.0 | v0.60.0 | 部分交付 0.32.0；0.60.0 子项已交付 | 部分交付 0.32.0；0.60.0 子项已交付（精简回执、组件列表分页与 `detail="poll"` 轻量轮询已实施；真实 stdio 字节未验） | 组件位姿分页与轻量轮询交付；jobs 日志、复杂请求体量与真实 stdio 字节仍开放。 |
| [BUG-236](../work-items/BUG-236.md) | 已有修复但待验收 | 0.60.0 | v0.60.0 | 已有修复但待验收 | 已有修复但待验收 | `detail="poll"` 子项随本版交付；待 WorkBuddy 黑盒验收。 |

## 附件

- `MCP_CREO_MechDog-0.60.0-source.zip`
- `MCP_CREO_MechDog-0.60.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.60.0-seed-library.zip`
- `MCP_CREO_MechDog-0.60.0-seed-library.zip.sha256`

种子包 SHA256 为 `43437572cc026b0daac36f8f65c6e0740e3835404d82a8ed86a0590cee8b6eed`，12 枚种子共 30 个文件，两次独立构包一致。源码包与种子包的摘要分别位于同名 sidecar。发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.60.0)

## 相对上一正式包核对（上一版本：0.59.0）

上一正式源码包已按 v0.59.0 发布后核对记录验证：四附件远端摘要相符、解压全量单测通过。两版之间 `native/sketch_solver.cpp` 与 `native/generic.cpp` 有变更，第三方头与许可未修改。

| 项目 | 本机核对值 | 对 0.59.0 用户的影响 |
| --- | --- | --- |
| 第三方头与许可 | `json.hpp` 与 `LICENSE.nlohmann-json` 相对 `v0.59.0` 无变更 | 原文件随包分发 |
| loader DLL | `d24cfbac7442efd7cd02c8b3980703d6be34c282d7b1161cb587dba0a23f2b59` | 与上一版记录一致，可复用 |
| callback DLL | `89ac5e9909fe9af137cc3f05e2a498b89d18a23f6131d36a7ea60bde621659f3` | 与上一版记录一致，可复用 |
| worker EXE | `b0f689f566a2645717320965ce6d102cdb4affd28179e454cf2be08b75ff0806` | 因原生源码变更已重建；旧 worker 不能加载本版新操作 |
| `protk.dat` 与注册路径 | 当前加载器在主检出 `build/blend_loader/` 已注册代际内 | 升级需重启 MCP 服务，沿用现有原生注册 |
