# 发布记录 v0.53.0

2026-12-01 MINOR，公开工具数 115（新增 3）。上一版本：0.52.0（`v0.52.0`，提交 `39331eec330b9b485a3492b895404a4ecb4a747c`）。

## 验收范围

基于 `main@76a6b515f52c092876b6c45bcd2edee190b1aa9c`（0.52.0 发布后依次合入 FEAT-099 `65d1e08a`、FEAT-100 `925bfe0d`、FEAT-101/BUG-210 `4bc0b098`、FEAT-102 `76a6b515`）：

- [FEAT-099](../work-items/FEAT-099.md)：`creo_measure_surface_group` 开放边扩展 `midpoint_mm`/`normal`/`inward_direction`；新增 `creo_inspect_surface_quality`（`surface_quality` 回执，`inspect_page` 分页输出 `surface_quality_summary`）。本机 Creo 10 实机 `tools/test_feat099_surface_quality.py --confirm-session-usable` 281.11 s 全过（矩形/带孔板、贴合/0.5 mm 缝隙/30° 折角/局部重合、平面/R20 圆柱/局部波纹），报告 `build/feat099_live_report.json`（SHA256 `e75e5e068e445e397624c53aad654be0a0ccd31db51c4eb873fb33c97f5b4017`）。
- [FEAT-100](../work-items/FEAT-100.md)：新增 `creo_curve_from_points`（IBL 点列建线与误差回读）与 `creo_curve_two_projections`（双投影关联曲线及多分支披露），`curve_from_surface_uv` 原型。离线 16 项与 Creo 10 实机 3 组全过（最大过点误差 `8.7e-15 mm`，建面/改草绘关联更新/投影修剪 `saved_reloaded=true`，135.3 s），报告 `build/feat100_live_report.json`（SHA256 `176ae17fb6b4c210f19109ac99c29596e15fc512306ae82b17b4aae3c29bae5b`）。
- [FEAT-101](../work-items/FEAT-101.md)：3A 建面前网格预检（导线×截面漏交/多交/顺序 mixed 阻断；反向存储只报告不阻断）实机 31/31（`build/feat101_3a/20261130T202925.json`，SHA256 `79cd49f83a34a6a01ac955dd00b340f03e4284a9bc180388d5cf568b91950eea`）；3B 面板方向报告（同朝向 400 点最大偏差 `0.0 mm`，verdict `kernel_aligns_reversed_guide`）实机 51/51（`build/feat101_3b/20261130T202709.json`，SHA256 `f2b9a0d75034533691c9b987c74434e526f15e36136f0c86ac2b8671976bea72`）。3C `guide_tangent` 保持关闭、带 `boundary_conditions` 的面板请求准入拒绝（`refused=true`、`new_jobs=0`）；3D 未排期。
- [BUG-210](../work-items/BUG-210.md)：面板退出括号按命令只注册一次；标记原子替换 rename 重试 12×5 ms、失败文案只含 ASCII、`persist()` 用 `error_handler_t::replace` 输出。`tests/native/test_panel_selection_state.cpp` 新增 `test_marker_atomic_write`；修复后同一会话 11 轮面板运行 5 票 code 0/`command_bracket`/无 `.tmp`。
- [FEAT-102](../work-items/FEAT-102.md)：`creo_surface_trim` 新增 `keep_near_point`（平面刀具步骤 1、曲面刀具步骤 3a）与 `projection_kept` 验证/保留面积回执（步骤 2）；`creo_quilt_merge` 新增 `mode="intersect"` 与两侧保留点（步骤 3b API 准入）。实机：步骤 1+2 13/13（`build/evidence/feat102_1_20261130T165954.json`，SHA256 `ea6a084d1a379132916f66eddf71309111970678247f0c95d16260b4bb9eec31`）、步骤 3a 16/16（`build/evidence/feat102_3a_20261130T170054.json`，SHA256 `c48557aefb79f4a214ad5205aca3887cbb1a2a645abd73aee5087286beab2915`）、步骤 3b 15/15（`build/evidence/feat102_3b_20261130T170219.json`，SHA256 `4141297a8f904a7dbc11cff1470c51701a50e3672aa1e0143a37d7ebfdb3d468`；四组合均按实测原因拒绝——Creo 10 交切特征只含 4 张无归属面组且面积/三角化均失败、顺序两刀第二刀被内核 -1 拒绝，模型不变）。

## 单元与离线门禁

- 本机候选工作树全量单测：`tools/test_unit.py` 共 **4,745** 项，0 失败、0 错误、6 跳过（`run_id=f3c8e9076f644e90bb9d1dc67e41f871`，`commit=76a6b515f52c092876b6c45bcd2edee190b1aa9c`，`dirty=true`——版本/文档/种子记录提交前取证，`source_fingerprint=4b7dcffc2b79f60e6297d013a37e491a97eac872a2ae1034ca7b44c43a6fd272` 只哈希 `.py/.h/.hpp/.cpp`，提交后保持一致）。首次运行因 `docs/seed_package.json` 尚未回填 0.53.0 种子摘要导致 11 项种子记录门禁用例失败（4,745 项 / 9 失败 2 错误）；按流程构建种子包、回填摘要后重跑即全部通过，本次为最后一份证据。
- `tools/dev_check.py --skip-unit`：退出码 0（Ruff 0.17.0 lint 0 / unformatted 0，clang-format 23.1.3，78 C++ + 641 Python 文件；`test_update_check`、`test_model_reconciliation`、`test_mcp --offline` 3/3 离线验收通过；`native_validation=not_run`，实机证据见验收范围；`checked_source_sha256=8fc4262595c39aefbe7d30e0436aa3d5c03286cfbd20663087e707434c9956ee`）。
- DEV-075 独立门禁（源码包解压，与工作树结论分开记录）：对正式附件 `MCP_CREO_MechDog-0.53.0-source.zip`（SHA256 `ba722d69778d91907a8505ac52b9709aab851720b2768b5aa7a57049d4adce91`）重新解压至独立目录（2,618 文件，无 `.git/`，`git_status="unavailable"`、`source_scope="distributed_source"`），新建隔离 venv 并在解压目录内按 `requirements-dev.txt` 安装锁定依赖与解压根目录 editable 安装（已核对 `creo_mechdog.__file__` 位于解压目录），运行 `tools/test_unit.py`：**4,737** 项，0 失败、0 错误、17 跳过（`run_id=cc48316ab1434a91acf16ff6b48caf9a`，`source_fingerprint=c08aa1984b260779f9c936feb0962474407e1e05803c433f22aaa1f5f572d809`）。较工作树少的 8 项来自 `test_bug142_result_delivery` 整类因本机编译器配置缺失在 `setUpClass` 跳过；较工作树多出的 11 个跳过均为环境跳过（无 `config.json`/本机编译器配置 8 项、无 `.git` 2 项、源码包不含 `.pro` 录制原件 1 项）。前两次尝试——用仓库 venv 运行、以及在仓库根目录执行 `pip install -r requirements-dev.txt`（`-e .` 按当前目录解析）——都使 editable 指向主检出，被 `require_entry_checkout` 同检出守卫按设计拒绝（3,448 项 / 12 失败 102 错误；日志 `build/release_0.53.0/xcheck_unit_repo_venv_failed.log`、`xcheck_unit_cwd_editable_failed.log`），属于运行方式错误而非源码包缺陷。
- 托管 Windows CI：`main` 提交 `d9b6e5d13048b1c847b136c9cb6792c98abd9bbe` 的 [运行 46549416572](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46549416572) 通过。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.53.0.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [FEAT-099](../work-items/FEAT-099.md) | 已有修复但待验收 | 0.53.0 | v0.53.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付面质量体检与开放边方向字段；WorkBuddy 黑盒与 Creo 9/12.4 仍开放。 |
| [FEAT-100](../work-items/FEAT-100.md) | 已有修复但待验收 | 0.53.0 | v0.53.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付两个空间曲线工具与 `curve_from_surface_uv` 原型；多分支实机、WorkBuddy 黑盒仍开放。 |
| [FEAT-101](../work-items/FEAT-101.md) | 部分交付，剩余待规划 | 0.53.0 | v0.53.0 | 部分交付，剩余待规划 | 部分交付，剩余待规划（3A/3B 已交付；3C 原型未通过、能力保持关闭；3D 独立排期） | 本版交付 3A/3B；3C 能力关闭、3D 原生树扩展与 G2 未排期。 |
| [BUG-210](../work-items/BUG-210.md) | 已有修复但待验收 | 0.53.0 | v0.53.0 | 已有修复但待验收 | 已有修复但待验收 | 本版交付括号单次注册与标记替换修复；修复后刻意重现双回调、Creo 9/12.4 与 WorkBuddy 黑盒仍开放。 |
| [FEAT-102](../work-items/FEAT-102.md) | 部分交付，剩余待规划 | 0.53.0 | v0.53.0 | 部分交付，剩余待规划 | 部分交付，剩余待规划（步骤 1、2、3a 已交付并实机验收；步骤 3b API 已交付、交切结果被内核阻断） | 本版交付步骤 1、2、3a 与 3b API；交切结果实机受 Creo 10 内核阻断，仍开放。 |

本版新增公开工具 3 个（`creo_inspect_surface_quality`、`creo_curve_from_points`、`creo_curve_two_projections`），公开工具数 112→115。

## 附件与远端核对

- `MCP_CREO_MechDog-0.53.0-source.zip`
- `MCP_CREO_MechDog-0.53.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.53.0-seed-library.zip`
- `MCP_CREO_MechDog-0.53.0-seed-library.zip.sha256`

种子包 SHA256 为 `d47ac3e695167ef7dd0c761e4a8f6cec574a65308d8f8931405ecc70ce156a8c`（24 文件 / 9 种子，重建两次稳定）。源码包摘要记录在同名 `.zip.sha256` sidecar，种子包摘要记录在其同名 sidecar；两个 sidecar 分别与对应 ZIP 一致。远端校验已通过（`tools/check_release_assets.py --tag v0.53.0` 退出码 0：四附件下载重算与 sidecar 一致、body 自证通过；详见 POSTCHECK「v0.53.0 发布后核对」）。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.53.0)

## 相对上一正式包核对（上一版本：0.52.0）

| 项目 | 上一版 | 本版 | 结论 / 注册影响 |
| --- | --- | --- | --- |
| native/third_party 原字节（含 json.hpp、第三方许可） | `json.hpp aaf127c0…`、`LICENSE.nlohmann-json 46a65cff…` | 相同 | 未变 |
| 回调指纹（sha256-repo-lf-v1） | 沿用 0.51.1 | `3e2d88f04944bda2d5773ea51e35de1eaaccdf1b6d84cd73ec4874acc54fd84a`（BUG-210 修改面板选择状态与协议头） | callback 源码变更，DLL 重建 |
| loader DLL SHA256 | `d24cfbac7442efd7cd02c8b3980703d6be34c282d7b1161cb587dba0a23f2b59` | 相同 | 未变 |
| callback DLL SHA256 | `e5ad81a21e6cb67d4935bffcb713fe5d23ed074a24484537f2177d591d4e3db8` | `85cb7208e8626e0b1687919d4e719f000d31a3c72924ddf4bd99013e1a6e0037` | BUG-210 重建；随下一次 Creo 启动生效，无需重新注册 |
| worker SHA256 | `d080774fbd7c2aeeb6de99a4158fa33d6f4f2bcd41cd1ba256a70820ea27a8ee` | `91dcc8c3ec2b2a719b6a636cc5b629d7189e9f77d574636d4e13fd1c31a6d3b0`（源码指纹 `4e9ae727…`，`bridge.py build` 复用确认） | 本版 FEAT-099/100/101/102 原生变更，worker 重建；随下一次作业生效 |
| protk.dat / 注册表路径 | 不变 | 不变 | 无需重新注册 |

## 未测模块、失败用例与兼容限制

- Creo 12.4 匹配 SDK 原生回归未执行（本机无 Creo 12.4，native 改动仅 Creo 10 构建/实机）；Creo 9 未测；WorkBuddy 黑盒未测。
- FEAT-101 3C 面板导线边 G1 未实现（`guide_tangent=false`）；3D 原生树扩展与 G2 未排期（待 Creo 12.4 宿主）。
- FEAT-102 步骤 3b `mode="intersect"` 交切结果被 Creo 10 内核阻断，当前只拒绝；交切树待内核升级后复测或引入面-面交线曲线刀具。
- FEAT-100 多分支曲线实机未验；BUG-210 修复后刻意重现双回调未执行。
