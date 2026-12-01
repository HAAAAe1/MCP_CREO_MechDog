# FEAT-103：受管模型列表按状态过滤

类型：功能

优先级：P2

分类：**已有修复但待验收**。0.54.0 交付受管模型列表按状态过滤与游标绑定；WorkBuddy 黑盒待验。

状态：已有修复但待验收

目标版本：0.54.0（已交付）；WorkBuddy 黑盒待验

来源：0.52.0 外部反馈 §3.1，见 [反馈修复计划](BUG-205.md)。

`creo_list_models` 支持可选 `status` 精确匹配，保留原排序及 compact/full 语义。分页游标绑定过滤条件，状态变化导致匹配集合变化时要求重新查询。兼容旧记录和默认查询。验收覆盖混合状态、空匹配、游标换过滤条件、不可读占位与完整分页。失败空壳的受管清理先核对既有 reconcile 和名称预留逻辑，需要独立证据。

专项使用 `tests.unit.test_model_queries.FeedbackNearAndModelFilterTests`。Creo 10 的 MCP stdio 验收也调用 `creo_list_models(status="ready")`，确认仅返回就绪记录并列出本次新装配。见 [FEAT-104](FEAT-104.md)。

若要处理 rev0 无保存文件的失败记录，先通过 `creo_reconcile_model` 的 inspect 读取可用动作。`abandon_new` 仅在既有保护允许时归档并保留作业历史。状态过滤本身只读。
