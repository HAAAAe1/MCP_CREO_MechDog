# 发布记录 v0.54.0

2026-12-01 MINOR，公开工具数 116（新增 1）。上一版本：0.53.0（`v0.53.0`，提交 `d9b6e5d13048b1c847b136c9cb6792c98abd9bbe`）。

## 验收范围

基于 `main@926227b4a8f50824f6e5c8ad24cb3c2f881020dc`（0.53.0 发布后合入 `codex/BUG-205-loft-near-feedback`，含 FEAT-096 第二轮、FEAT-030 预检、FEAT-103/104、BUG-205、BUG-212/213/215）：

- [FEAT-096](../work-items/FEAT-096.md)：快照 `near` 对非解析实体边保存毫米折线并输出 `curve_polyline`；新增显式只读作业 `edge_nearest` 与公开工具 `creo_measure_edge_nearest`（`units`/`edge_index`/`chain_length`/`fallback_used`）。Creo 10 实机五组用例全过（同边双极小 14.733219 / 16.487424，折线凹侧低估 0.004946 mm，弯曲处 Newton 抛光 30.003264，直线自检误差 0，保存重载 `saved_file_reloaded_and_verified=true`），报告 `build/feat096_edge_nearest_6b64d0c5.json`（SHA256 `9d21fbe30f69f96669ddf95ab775eba6f97395dea24649e9d8b338408b486bee`）与近邻折线修复报告 `build/feat096_curve_near_repaired_0827f8ed.json`（SHA256 `964b5ef110a1305dfc070af958ce9695497f48b15d8192fc25a276c406858e70`）。
- [FEAT-030](../work-items/FEAT-030.md)：种子预检读取文件头版本并与兼容区间比对，同一内容哈希多版本时披露历史；选种至作业快照校验哈希一致，版本不兼容或摘要漂移在准入阶段拒绝。Python 单元回归覆盖。
- [FEAT-103](../work-items/FEAT-103.md)：`creo_list_models` 新增状态过滤并与游标绑定；跨状态翻页不再复用旧过滤游标。单元回归覆盖状态切换、游标失效与空结果。
- [FEAT-104](../work-items/FEAT-104.md)：`creo_remove_component` 支持 `label` 指定组件，移除后校验装配树与标签归属，缺失/重复标签拒绝并披露候选。Creo 10 实机装配验收通过，报告 `build/feat104_remove_label_f818264c.json`（SHA256 `8af0c3128f1c6a05a65db3b4409e95e542ae238c572b039c361af188560fb2cb`）。
- [BUG-205](../work-items/BUG-205.md)：修正 release 41 元素树在准入阶段的前置判断，避免把可解析元素误判为不可用后等到作业期失败；拒绝原因带元素类型与 release 信息。release 41 实机与 WorkBuddy 复验仍开放。
- [BUG-212](../work-items/BUG-212.md)：`creo_axis_pattern` 新增 `regen_method` 参数，工具签名与文档对齐；新增接口回归用例，未传入时保持原有行为。
- [BUG-213](../work-items/BUG-213.md)：最近点查询入口对 `edge_index`、`units` 等输入做严格类型与范围校验，不再静默强转；文档同步修正。
- [BUG-215](../work-items/BUG-215.md)：`reconciliation.apply` 桌面脱离恢复 runner 时改用 `getattr(process, "pid", None)`；新增回归用例。
- 补充现场（不计交付）：重启 Creo 后面板路线全流程 `build/test_surface_loft_live_panel_restart.json`（run `20261201-173950-f1f568`，`passed=true`，23 项断言，5 个作业 `succeeded`，SHA256 `0deb0fa9900bdde17871c02d43365e62ccaeeb7132140c1c35ce91c3e94aaab3`）；BUG-034 第四轮种子原样对照 `build/bug034_seed_comparison_ca6311a0.json`（SHA256 `33286a181a4eacf53bec739316f6de12d3a9c5e1e1a6ce5048f702d3253a3370`）。

## 单元与离线门禁

- 本机候选工作树全量单测：`$env:PYTHONUTF8="1"; .\.venv\Scripts\python.exe tools\test_unit.py` 全量 **4797 项通过、0 失败、0 错误、6 跳过**（跳过项为宿主环境不可用：目录软链/文件软链、MSVC 独立 helper、缺失的历史作业），`run_id=847557784a514a109be4030c900159e8`，`commit=926227b4a8f50824f6e5c8ad24cb3c2f881020dc`，`dirty=true`，`source_fingerprint=5e6db1705c3c7037754650d3bd68bd824b02931ca12d59090e7a67d09de41692`（743 个受测源文件），报告 `build/unit_test_report.json`。
- `tools/dev_check.py --skip-unit`：退出码 0（Ruff lint / 格式、clang-format、离线验收与源码指纹见 `build/development_check.json`）。
- DEV-075 独立源码包门禁：把官方 `MCP_CREO_MechDog-0.54.0-source.zip` 解压到仓库外目录（`D:\my\_release_check_0.54.0`），新建独立 venv 后**在解压根内**执行 `pip install -r requirements-dev.txt`，核对 `import creo_mechdog` 指向解压树（`...\_release_check_0.54.0\MCP_CREO_MechDog\src\creo_mechdog\__init__.py`），再运行 `tools/test_unit.py`：**4789 项通过、0 失败、0 错误、17 跳过**，`run_id=0365e47568af4d129c621630c9876644`，`git_status=unavailable`、`source_scope=distributed_source`、`source_status=complete`、`source_file_count=726`、`source_fingerprint=1f33c7c4e802635ed25b1bee0bceb29e8bdde9dfd8df2debd5c6de29811185db`。跳过项为源码包不含 `.git`、`.agents/`、`.pro` 原件与历史作业、编译器夹具与软链权限等分发边界；与工作树 4797 项的差异由这些缺件导致，结论单独记录，不以工作树通过数替代。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.54.0.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [FEAT-096](../work-items/FEAT-096.md) | 已有修复但待验收 | 0.54.0 | v0.54.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付第二轮折线近点与 `creo_measure_edge_nearest`；R177.8 交线、真实英寸模型、Creo 9/12.4 与 WorkBuddy 黑盒仍开放。 |
| [FEAT-030](../work-items/FEAT-030.md) | 部分交付，剩余待验收 | 0.54.0 | v0.54.0 | 部分交付，剩余待验收 | 部分交付，剩余待验收 | 本版交付预检文件头版本与同哈希历史；Creo 9 加载与原样/损坏件剩余范围仍开放。 |
| [FEAT-103](../work-items/FEAT-103.md) | 已有修复但待验收 | 0.54.0 | v0.54.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付状态过滤与游标绑定；WorkBuddy 黑盒待验。 |
| [FEAT-104](../work-items/FEAT-104.md) | 已有修复但待验收 | 0.54.0 | v0.54.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付按 `label` 移除组件；WorkBuddy 黑盒待验。 |
| [BUG-205](../work-items/BUG-205.md) | 已有修复但待验收 | 0.54.0 | v0.54.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付 release 41 准入前置拒绝；release 41 实机、实际成型与 WorkBuddy 复验仍开放。 |
| [BUG-212](../work-items/BUG-212.md) | 已有修复但待验收 | 0.54.0 | v0.54.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付 `regen_method`；实机组合与 WorkBuddy 黑盒待验。 |
| [BUG-213](../work-items/BUG-213.md) | 已有修复但待验收 | 0.54.0 | v0.54.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付入口严格校验与文档修正；WorkBuddy 黑盒待验。 |
| [BUG-215](../work-items/BUG-215.md) | 已有修复但待验收 | 0.54.0 | v0.54.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付桌面脱离恢复 runner 修复；合入后验收。 |

本版新增公开工具 1 个（`creo_measure_edge_nearest`），公开工具数 115→116。

## 附件与远端核对

- `MCP_CREO_MechDog-0.54.0-source.zip`
- `MCP_CREO_MechDog-0.54.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.54.0-seed-library.zip`
- `MCP_CREO_MechDog-0.54.0-seed-library.zip.sha256`

种子包 SHA256 为 `f69b7048e686b39d91e4c628215d0f6970cce8b10c971374741ca6849669910a`（24 文件 / 9 种子，重建两次稳定）。源码包摘要记录在同名 `.zip.sha256` sidecar，种子包摘要记录在其同名 sidecar；两个 sidecar 分别与对应 ZIP 一致。发布后核对（2026-12-01）：`tools/check_release_assets.py --tag v0.54.0` 退出码 0，四个附件下载校验、两个 sidecar 与远端摘要一致、Release body 自证均通过。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.54.0)

## 相对上一正式包核对（上一版本：0.53.0）

| 项目 | 上一版 | 本版 | 结论 / 注册影响 |
| --- | --- | --- | --- |
| native/third_party 原字节（含 json.hpp、第三方许可） | `json.hpp aaf127c0…`、`LICENSE.nlohmann-json 46a65cff…` | 相同 | 未变 |
| 回调指纹（sha256-repo-lf-v1） | 沿用 0.53.0 | `90033f2f3fdbba79e17da128ef2d43ead3ce0861a2dc4fa9d67b018b6d87611a`（BUG-205 元素树准入与 FEAT-096 原生接口变更） | callback 源码变更，DLL 重建 |
| loader DLL SHA256 | `d24cfbac7442efd7cd02c8b3980703d6be34c282d7b1161cb587dba0a23f2b59` | `c523022c8d5e0bfa1732d1fc9cae674d6a7acb002a84ba7b6f868830154f40c2`（源码指纹 `d272b5d45d991fc227a32680dbeb5585761ac88e41cb10144c53f9488c4ac0d6`） | 重建；替换后随下一次 Creo 启动生效，注册路径不变 |
| callback DLL SHA256 | `85cb7208e8626e0b1687919d4e719f000d31a3c72924ddf4bd99013e1a6e0037` | `e19a9ad8c8d10ca49529e4a71c9a66b1e2212e3e36ac22d4112f4e61b68a9196` | 重建；随下一次 Creo 启动生效，无需重新注册 |
| worker SHA256 | `91dcc8c3ec2b2a719b6a636cc5b629d7189e9f77d574636d4e13fd1c31a6d3b0` | `f9d68d71ac9261e8869be082f88a21d2f49060640ad790b05e5db7ee6eab7429`（`bridge.py build` 构建） | 本版原生变更，worker 重建；随下一次作业生效 |
| protk.dat / 注册表路径 | 不变 | 不变 | 无需重新注册 |

## 未测模块、失败用例与兼容限制

- Creo 12.4 匹配 SDK 原生回归未执行（本机无 Creo 12.4，原生改动仅 Creo 10 构建/实机）；Creo 9 未测；WorkBuddy 黑盒未测。
- BUG-205 的 release 41 实机复验未执行；BUG-034 的 Creo 9 与损坏种子件加载未验。
- BUG-214（Creo 会话拒绝连接 `-11`）根因未定，重启可恢复；本机故障现场保留在该卡。
- BUG-211 圆孔阵列 `regen_method` 对照仍待复现，不在本版交付范围。
