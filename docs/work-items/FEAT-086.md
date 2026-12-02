# FEAT-086 surface_loft 截面与导线接受曲线链

分类：**部分交付，剩余待验收**。功能，P1，目标版本：0.55.0（离线预检与就绪诊断子项）；原生曲线链实机未排期。0.55.0 交付端点预检与就绪诊断，曲线链原生放样待实机。

来源为 [0.43.0 反馈](../validation/feedback-0.43.1-2026-11-24/originals/chamfer-propagate-and-surface-loft-creo10.md) N4。`surface_loft` 的截面契约只接受“一条曲线，或两条合成一个闭合轮廓”；4 条 `line` 组成的闭合矩形与 4 点闭合 `polyline` 都被拒绝（Creo 会把它拆成 4 条 line）。球鼻艏 B030 的 3 条纵向导线各由 line + spline 两条组成，按现有 `guides`“one curve each”契约无法表达。

## 范围

- `sections` 与 `guides` 接受 `{kind:'curve_chain', ids:[...]}`，由原生侧把多条曲线合成复合曲线后交给内核。
- 先查匹配 SDK 是否有可用的 composite/chain 创建接口；若没有，卡片记录“当前 SDK 不可实现”，并交付明确、可定位的拒绝文案，不静默失败。

## 原生接入依据

Creo 10 的 `ProCrvcollection.h` 声明了 `PRO_CURVCOLL_ADD_ONE_INSTR`、`ProCrvcollinstrReferenceAdd` 与 `ProCrvcollectionInstructionAdd`。现有 [curve_collection](../../native/generic.cpp) 可将多个已解析引用逐个加入同一集合，[放样实现](../../native/surface_loft.cpp) 将该集合写入一个截面或导线的位置。下一阶段需用原生参照件验证成员方向、闭环起点和面板拾取后的实际对象。

## 验收

2026-12-02 首批离线范围（基线 `9b207cac`，关联 FEAT-029、BUG-205）：从离线输入识别独立曲线、边和有序曲线链，验证反向成员、开闭、断链、分叉与容差；从现有就绪接口区分目标会话、回调与面板配置。正负用例通过统一离线检查。Creo 10 实际拾取、改型关联、建面及保存重载单列实机验收。

同一预检可混用原有草绘标签、草绘特征 ID 和首末收敛点。回执按实际端点覆盖区分通过、资料不全和失败，并列出每个位置的结果。就绪判断按观察时间比较回调验证和连接失败，支持带不同时区偏移的时间戳。调用方法见[引用与查询语法](../REFERENCE_SYNTAX.md)。

用报告中的 4 条 line 闭合矩形、4 点闭合 polyline 与“line + spline”导线在独立探针件上验证；成功时核对截面数、几何、体积与保存重载，失败时核对原始错误码与回滚。Creo 10 `release_numeric=42` 上另需区分 −18 与截面契约失败。

### 2026-12-02 离线结果

- 受测提交 `6e18976174b70feba629305d31411e4a9ec655fc`，分支 `codex/FEAT-086-surface-offline`，`dirty=false`，源码指纹 `b23c27d151e5517a45d0fabfed3602b7d8c9b31899e468676e5e465344672bae`。Windows、Python 3.12.10，独立工作树虚拟环境从本机 wheel 缓存安装。
- `.venv/Scripts/python.exe tools/dev_check.py --work-item FEAT-086` 通过。Ruff 与格式检查无新增诊断。更新检查、模型恢复和 stdio MCP 三个离线驱动均返回 0。单测 4812 项，失败 0、错误 0、跳过 15。跳过原因包括本机编译器配置、历史作业样本、符号链接权限和 Git 环境条件。原始报告位于本工作树的 `build/development_check.json`、`build/unit_test_report.json`。
- 通过 stdio 调用 `creo_surface_loft` 的四个场景分别返回连续链 `passed`（2/2 个位置有证据，第二条曲线反向）、断开 2 mm 的链 `failed`（指出两个成员和距离）、混合草绘的 `incomplete`（1/2 个位置有证据）、修订不符的 MCP 错误。四次均无作业 ID。回执摘要位于 `build/feat086_protocol_cases.json`。
- 首次全量检查时有两项报告源码在运行期间变化，另有一项 Windows 重命名回退测试记录到两次调用。后者独立运行通过；冻结提交后的全量重跑三项均通过。首轮日志位于 `build/feat086_dev_check.log`。
- 本轮未连接 Creo。真实对象拾取、原生曲线链创建、上游改型后的关联关系、曲面误差及保存重载仍待目标版本实机验收。
