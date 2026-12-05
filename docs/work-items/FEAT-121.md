# FEAT-121：作业内局部 checkpoint 与逐轮廓试建

**分类：部分交付，剩余待规划**（目标版本：0.59.0）

## 问题与范围

- **来源**：[2026-12-04 监视器支架 TXT 建模缺口](../validation/2026-12-04_CREO_0.58.0_复杂钣金特征与草图求解及装配验收缺口.md) 5.3、6.1。`creo_execute_plan` 目前单作业单 checkpoint：P08 41 操作大事务失败即整体回滚，改用逐特征独立事务后才推进（revision 6→10），且第 6 个三角切口触发 `unknown_outcome`，恢复成本高。
- **范围**：
  1. 评估原生多 checkpoint/保存点与回滚语义，明确失败后保留到哪一步。
  2. 复杂轮廓的逐轮廓试建（先验证草图可解，再提交实体特征）。
  3. 保持单通道非阻塞、`expected_revision` 版本保护与失败事务整体回滚到上一已保存 checkpoint 的既有契约不变。

## 验收

- 一个含多特征的作业在中间失败后，已提交部分可保留且 revision/身份一致；`unknown_outcome` 恢复路径与现有 `creo_reconcile_model` 兼容；单测覆盖 checkpoint 边界与回滚状态，实机在 Creo 10 复核。

## 已交付（2026-12-04）：mid-plan `save` 显式拒绝

`generic_bridge.validate_save_position()` 在作业创建前检查 `save` 的位置：执行器只在最后一个操作之后保存一次，`save` 后面还有操作时它不产生任何中间落盘，等于静默 no-op。现在这种计划直接报错并给出路线：

- 错误信息包含 `save is terminal`、`no checkpoint`、`expected_revision` 与 `creo_reconcile_model`/`restore_baseline`，并声明 `No job was created`；
- 终止位置的 `save`（含 `creo_save_model` 的 save-only 计划）保持原行为；
- 回归：`tests/unit/test_feat121_in_job_checkpoint.py`（4 项）。

这是安全收口，不是作业内多 checkpoint：真正的多 checkpoint 仍按下方边界冻结。

## 评估结论与当前可交付边界（2026-12-04）

本轮不实施，只冻结边界，避免把"局部 checkpoint"误当成已有能力：

- **现状**：`creo_execute_plan` 单作业单 checkpoint；作业内任一操作失败即整体回滚到作业开始时的已保存基线。P08 的 41 操作大事务失败后改用逐特征独立作业才推进 revision 6→10，第 6 个三角切口再触发 `unknown_outcome`，恢复成本主要来自"失败后整批丢失"和结果未送达，而不是 checkpoint 数量本身。
- **可用的替代路线（已交付）**：把长计划拆成多个小作业，每个作业用 `expected_revision` 串接；失败作业用 `native_outcome` + `creo_reconcile_model`/`restore_baseline` 恢复，已验证有效（缺口 5.4）。单草图试建可先单独提交 `creo_sketch`（含 `snap_endpoints`、三点弧与共圆吸附），再提交实体特征。
- **不实施的原因**：真正的作业内多 checkpoint 需要原生保存/回滚语义、revision/身份一致性和失败中途的模型保护共同设计；它会扩展单通道契约的失败面，并与现有"整个作业原子回滚"的版本保护冲突。在该语义未冻结前，不在 Python 侧伪造局部提交。
- **重开条件**：需要原生层能证明"失败保留到第 N 步 + 保存点身份/依赖一致 + 单通道下不阻塞后续作业"，并有 Creo 10/12.4 的对照证据。届时再拆为独立实现项。
