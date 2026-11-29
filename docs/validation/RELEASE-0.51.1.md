# 发布记录 v0.51.1

2026-11-29 PATCH，公开工具数 112。上一版本：0.51.0（`v0.51.0`，提交 `e60aaa9c619dd6304e2923b1d24d42547049628f`）。

## 验收范围

基于 `main@59394e980f1a008b7cb40281cd1d753465d2d36f` 处理 0.51.0 审查 P1 与 0.50 系列五份反馈（派工 A–G）：

- [BUG-014](../work-items/BUG-014.md)/[BUG-196](../work-items/BUG-196.md)/[BUG-201](../work-items/BUG-201.md)/[DEV-115](../work-items/DEV-115.md)：审查 P1 收尾——全量回读 `counts_applicability`、显式作业摘要、能力统计修正、实机验收驱动加固。
- [BUG-204](../work-items/BUG-204.md)/[BUG-193](../work-items/BUG-193.md)/[BUG-201](../work-items/BUG-201.md)（派工 A）：只读回调探针不再失效建模准入；冷启动/断连三情况实机通过。
- [BUG-207](../work-items/BUG-207.md)/[BUG-101](../work-items/BUG-101.md)/[BUG-203](../work-items/BUG-203.md)（派工 C）：autodim→coordinates 回退可达、缝隙诊断措辞、gear10 原案正对照回填。
- [BUG-187](../work-items/BUG-187.md)/[BUG-150](../work-items/BUG-150.md)/[BUG-183](../work-items/BUG-183.md)（派工 B）：对称拉伸 total-span 语义修复与回执分解、XZ 偏移方向对照、中面对称双轴去料实测；Creo 9 原案待原环境复现。
- [BUG-153](../work-items/BUG-153.md)/[BUG-183](../work-items/BUG-183.md)（派工 E）：through_all 切除体积证据保留，精确 B 样条去料 1049.9832 mm³。
- [BUG-205](../work-items/BUG-205.md)/[BUG-193](../work-items/BUG-193.md)/[BUG-201](../work-items/BUG-201.md)（派工 F）：panel 拒绝点名 `callback_free_route` 缺口；`creo_new_loft_part` 免回调新件放样 V=7000 mm³；开放曲面定档「人工加载后可用」。
- [FEAT-072](../work-items/FEAT-072.md)/[BUG-141](../work-items/BUG-141.md)/[FEAT-001](../work-items/FEAT-001.md)（派工 G）：force_new_session 具名与 connect -4 重提交指引。
- [BUG-208](../work-items/BUG-208.md)/[FEAT-014](../work-items/FEAT-014.md)/[DEV-078](../work-items/DEV-078.md)（派工 D）：空钣金体清理跳过+披露；钣金 union 双版本安全回滚拒绝，一体成形门禁保持。[BUG-046](../work-items/BUG-046.md) 维持其它 agent 范围。

代表性实机（Creo 10.0.0.0 release 42）：A① job `c28718d6` V=500；A② 拦截后增料 job `d6cc9cfe` V=556.5487；A③ 恢复后 job `9ec1d189` V=300；对称切除 per_side=37、去料 5811.946409；中面对称 job `150303b1` V=789042.80；空钣金 job `67c19380` V=2500（`empty_body_cleanup` 跳过 `-5778`）；union 拒绝 job `8dd611c8`；免回调放样 job `2db9ee3a` V=7000；gear10 正对照 job `f34b8788` V=184.9802956。成功件均 `saved_file_reloaded_and_verified=true`。

## 单元与离线门禁

- 本机候选工作树全量单测通过：`tools/test_unit.py` 共 **4,705** 项，0 失败、0 错误、6 跳过（`run_id=f1e175337d424bdeb8f220c7fb366cc2`，`source_fingerprint=e2dfd07df2a626972bd3d0ce286f8c95af57823612adce15532c7b45c4ad286b`，`dirty=true`——版本/文档提交前取证，指纹只哈希 `.py/.h/.hpp/.cpp` 与提交后一致）。6 项跳过为环境限制（符号链接权限 2、MSVC 独立 helper 2、归档 STL 证据 2），无失败无错误。
- `tools/dev_check.py --skip-unit`：退出码 0（Ruff 0 lint / 0 unformatted，71 C++ + 629 Python 文件；`test_update_check`、`test_model_reconciliation`、`test_mcp --offline` 3/3 离线验收通过）。
- 托管 Windows CI：main 推送后触发，结果发布后核对段回填。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.51.1.md)

| ID | 交付版本 | 实际 Release | 技术状态 | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [BUG-014](../work-items/BUG-014.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 0.51.1 交付审查 P1 全量回读 `counts_applicability` 修复（`def6953d`）；0.51.0 两实体装配验收不变。剩 Creo 9/12.4、WorkBuddy 黑盒。 |
| [BUG-101](../work-items/BUG-101.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 本版登记派工 C 交叉引用：焊接候选诊断措辞随 BUG-207 交付（`cbae7d97`）；焊接本体交付版本仍 0.13.0/0.46.0。 |
| [BUG-141](../work-items/BUG-141.md) | 0.51.1 | v0.51.1 | 已交付 0.51.1 子项；剩余待验收 | 部分交付 0.35.0，剩余待验收 | 已交付 0.51.1 子项（force_new_session 具名，随 FEAT-072）；剩余待验收 | 0.51.1 交付 force_new_session 具名子项（随 FEAT-072，`17daf53e`）；真实双会话 -36 与僵尸进程现场仍待验。 |
| [BUG-150](../work-items/BUG-150.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 本版交付 Creo 10 对照诊断（B2 预登记探针逐项吻合，job `16a887ce`）；Creo 9 原案待原环境复现。 |
| [BUG-153](../work-items/BUG-153.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 0.51.1 交付 through_all/through_next 切除体积证据保留（`d149193d`）；精确 B 样条切除内核边界仍在。 |
| [BUG-183](../work-items/BUG-183.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 0.51.1 交付 through_all `cut_volume_check` 与中面对称双轴去料实测（`d149193d`/`f7342507`）；Creo 9 原案待验。 |
| [BUG-187](../work-items/BUG-187.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 0.51.1 交付 `direction=symmetric` total-span 语义修复与回执分解（`f7342507`）；Creo 9 原案待验。 |
| [BUG-193](../work-items/BUG-193.md) | 0.51.1 | v0.51.1 | 部分交付 | 部分交付 | 部分交付 | 0.51.1 交付只读探针不再失效准入（`251e4fab`）与 `callback_free_route` 文案（`67ef1baf`）；Creo 9/12.4 未测。 |
| [BUG-196](../work-items/BUG-196.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 0.51.1 交付审查 P1 显式作业摘要与 compact 形态保持（`86b2c2e1`/`0910a11f`）；Creo 9/12.4 未测。 |
| [BUG-201](../work-items/BUG-201.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 0.51.1 交付审查 P1 能力统计修正（`6e5aaab2`）与 F 能力披露；Creo 9/12.4 未测。 |
| [BUG-203](../work-items/BUG-203.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 本版登记派工 C 正对照：gear10 原案 job `f34b8788` V=184.98029560513092 回填；焊接本体交付版本仍 0.46.0。 |
| [BUG-204](../work-items/BUG-204.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 0.51.1 交付只读探针修复（`251e4fab`）与探针时间戳根修（`64529122`）；冷启动/断连实机 A①②③ 已过；Creo 9/12.4 未测。 |
| [BUG-205](../work-items/BUG-205.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 0.51.1 交付 panel 拒绝点名 `callback_free_route` 缺口（`67ef1baf`）；开放曲面定档「人工加载后可用」；Creo 9/12.4 未测。 |
| [BUG-207](../work-items/BUG-207.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 0.51.1 交付 autodim→coordinates 回退可达与缝隙诊断措辞（`cbae7d97`）；原案根因为 85.6 m 尺度 R0.1 艉圆角；Creo 9/12.4 未测。 |
| [BUG-208](../work-items/BUG-208.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 0.51.1 交付空体清理跳过+披露（`44f44b36`）；钣金 union 双版本安全回滚拒绝，一体成形门禁保持；Creo 9/12.4 未测。 |
| [DEV-078](../work-items/DEV-078.md) | 0.51.1 | v0.51.1 | 离线完成；实机待样件 | 离线完成；实机待样件 | 离线完成；实机待样件 | 技术描述类：0.51.1 完成一体成形可行性实机评估（Creo 10/12.4 union 均安全回滚拒绝），门禁保持；真实样件/实机余项未排期。 |
| [DEV-115](../work-items/DEV-115.md) | 0.51.1 | v0.51.1 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 0.51.1 交付审查 P1-3 实机验收加固（`17cc72f1`，11 项回归）；剩 Creo 10 独占会话实跑、Creo 9/12.4、WorkBuddy 黑盒。 |
| [FEAT-001](../work-items/FEAT-001.md) | 0.51.1 | v0.51.1 | 已交付 0.51.1 子项；剩余待规划 | 部分交付 0.15.0 | 已交付 0.51.1 子项（connect -4 重提交指引与 force_new_session 具名，随 FEAT-072）；剩余待规划 | 0.51.1 交付 connect -4 重提交指引子项（随 FEAT-072，`17daf53e`）；真实断连/多会话完整验收仍开放。 |
| [FEAT-014](../work-items/FEAT-014.md) | 0.51.1 | v0.51.1 | 已交付 0.18.4/0.19.0 反证子项；其余未排期 | 已交付 0.18.4/0.19.0 反证子项；其余未排期 | 已交付 0.18.4/0.19.0 反证子项（附着增料与成形类均不可用，门禁保持）；其余未排期 | 0.51.1 补 H05 融合限制 Creo 10 实测（job `8dd611c8`），反证结论与门禁不变；其余成形类未排期。 |
| [FEAT-072](../work-items/FEAT-072.md) | 0.51.1 | v0.51.1 | 已交付 0.51.1 子项；真实 ID A→A 与 Creo 9/12 未排期 | 部分交付 0.35.6 | 已交付 0.51.1 子项（force_new_session 具名与 connect -4 重提交指引）；真实 ID A→A 与 Creo 9/12 未排期 | 0.51.1 交付 force_new_session 具名与 connect -4 重提交指引（`17daf53e`）；真实 ID A→A、-36 点名 pid 实机仍开放。 |


本版不新增工具。验证性/交叉引用条目 [BUG-101](../work-items/BUG-101.md)、[BUG-150](../work-items/BUG-150.md)、[BUG-141](../work-items/BUG-141.md)、[FEAT-001](../work-items/FEAT-001.md) 的焊接本体、方向原案、会话生命周期主体交付版本仍为 0.13.0/0.46.0/0.35.8/0.35.0/0.15.0；[BUG-203](../work-items/BUG-203.md)、[BUG-206](../work-items/BUG-206.md)、[FEAT-093](../work-items/FEAT-093.md) 的 0.51.0 通过项回填按历史证据登记，不改变其代码交付版本。

## 附件与远端核对

- `MCP_CREO_MechDog-0.51.1-source.zip`
- `MCP_CREO_MechDog-0.51.1-source.zip.sha256`
- `MCP_CREO_MechDog-0.51.1-seed-library.zip`
- `MCP_CREO_MechDog-0.51.1-seed-library.zip.sha256`

种子包 SHA256 为 `2ad8990581aadada08267c4fc2d2ac2be1a0cbf485b89fcc83ac0e9064e27bda`（24 文件 / 9 种子，重建两次稳定）。源码包摘要记录在同名 `.zip.sha256` sidecar，种子包摘要同样记录在其同名 sidecar；两个 sidecar 分别与对应 ZIP 一致。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.51.1)

## 未测模块、失败用例与兼容限制

- Creo 12.4 匹配 SDK 原生回归未执行（native 改动仅 Creo 10 构建/实机）；Creo 9 原案（B 卡方向/中面对称）待原环境复现；WorkBuddy 黑盒未测。
- 已有零件开放曲面需手动加载回调（`delay_start=true` 注册为未激活）；钣金真实样件（Offset/PunchDie/格栅）与真实双会话 -36 现场未验。
- 发布门槛 3 的完整原生回归套件未在 Creo 12.4 执行，按上述缺口如实标注，不把 Creo 10 通过数改标为 12.4 通过数。
