# 发布记录 v0.58.0

2026-12-04 MINOR（12 月 3 日冻结功能范围），公开工具 118，内置种子 12 枚。上一版本：0.57.0（`v0.57.0`，提交 `1fe17520961bf6ad0ec9ae0fc13b66e0faf343d3`）。

## 验收范围

基于远端主干 `bfad174c`，集成导线网格 `9dd501b2`、G1、G2 与自动配对 `8673b5e5`。首批端点预检已在主干。Windows x64 / Python 3.12.10。30 项曲面专项回归在合入后的树中通过，覆盖漏交、缺测、相切与曲率反例、反向非均匀控制点和两边覆盖验证。发布条件为全量单测通过。使用 `tools/dev_check.py` 生成当轮测试证据，源码包由 `tools/package.py --unit-report` 读取同轮报告与运行状态。解压包使用单独安装的 Python 环境运行 `tools/test_unit.py`，仓库与发布包的计数分别记录到主干发布后核对。

冻结的集成提交 `283e698a00ed260a8eff35aa41f26e31fe5ba1dc` 在干净工作树上运行全量单测通过。共登记 4914 项，其中 15 项跳过，0 失败、0 错误。风格检查和三项离线验收均通过，stdio MCP 实际列出 118 个工具。单测源码指纹为 `238c1eedb8381dbe731baaf8d2659c050f192be53c60fd22caf52255ba2152b2`，统一检查源码 SHA256 为 `17ee9fed68ad687e982ba262941c9d4d8c8f71f58abff19b57034c88ad02f5fb`。另以 CLI 回放 4 份原始接缝回执，并独立核对 384 次三维边界最近点投影，最大距离差为 1.52×10⁻¹² mm。

本版更改 Python 检查与回执投影，Creo 9、10、12.4 实机建面、原生导数采集、G2 约束施加、保存重载以及 WorkBuddy 黑盒均未复测。相切或曲率结论限于提供的双边采样。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.58.0.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [FEAT-099](../work-items/FEAT-099.md) | 已有修复但待验收 | 0.58.0 | v0.58.0 | 已有修复但待验收 | 已有修复但待验收 | 交付双向采样 G1 与回执重放。保留实机跨版本和 WorkBuddy 余项。 |
| [FEAT-101](../work-items/FEAT-101.md) | 部分交付，剩余待规划 | 0.58.0 | v0.58.0 | 部分交付，剩余待规划 | 部分交付，剩余待规划 | 交付离线网格、G2 曲率检查与自动配对。原生树、实机约束及 WorkBuddy 独立验收。 |

## 附件

- `MCP_CREO_MechDog-0.58.0-source.zip`
- `MCP_CREO_MechDog-0.58.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.58.0-seed-library.zip`
- `MCP_CREO_MechDog-0.58.0-seed-library.zip.sha256`

种子包 SHA256 为 `64aa4f29f1571822aa40fa489870cfdbfa67a96f15ea6a4b9211f7cfe06febc3`，12 枚种子共 30 个文件，两次独立构包一致。源码包与种子包的摘要分别位于同名 sidecar。以上为冻结附件的打包记录。2026-12-04 已完成远端核对，四件附件的大小与 SHA256 逐件相符，两个 sidecar 及公开正文验证通过。[发布后核对与解压回归](../development/RELEASE-POSTCHECK-2026-11-07.md#v0580-发布后核对) · [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.58.0)

## 相对上一正式包核对（上一版本：0.57.0）

上一正式源码包实算摘要与发布记录相符。直接比较其中的第三方文件与候选树，两份原始字节均相同。两版之间没有 `native/` 源码、构建规则或注册配置的变更。

| 项目 | 本机核对值 | 对 0.57.0 用户的影响 |
| --- | --- | --- |
| 第三方头与许可 | `json.hpp` 为 `aaf127c0…`，`LICENSE.nlohmann-json` 为 `46a65cff…` | 原文件随包分发 |
| 回调构建指纹 | 主检出在用缓存 `sha256-repo-lf-v1` 为 `e89938dc05f0765b7e81ba2e47d019c75fbe624e3ecffb8145f5290e8b636a88` | 与上一版记录的环境指纹不同；本机 DLL 的实算摘要与上一版一致 |
| loader DLL | `d24cfbac7442efd7cd02c8b3980703d6be34c282d7b1161cb587dba0a23f2b59` | 可复用 |
| callback DLL | `89ac5e9909fe9af137cc3f05e2a498b89d18a23f6131d36a7ea60bde621659f3` | 可复用 |
| worker EXE | `62d45948b2aa9760d2f1d7ced5c57ff0b9314d52bb48c96d83a90170d5930977` | 可复用 |
| `protk.dat` 与注册路径 | 当前加载器在主检出 `build/blend_loader/` 已注册代际内 | 升级需重启 MCP 服务，沿用现有原生注册 |
