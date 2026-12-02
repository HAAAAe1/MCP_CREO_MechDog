# FEAT-086 surface_loft 截面与导线接受曲线链

分类：**开发中**。功能，P1，目标版本未排期。首批分支提供端点预检与就绪诊断，曲线链原生放样待实机。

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
