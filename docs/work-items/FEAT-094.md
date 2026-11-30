# FEAT-094 向已有零件追加放样与 7 截面/导线放样能力

分类：**部分交付，剩余待规划**。功能，P2，基线为 v0.49.0 发布后回填提交 `949c7f6b`（衔接 `BUG-154` / `BUG-206`）。

来源：[0.48.3 反馈原件](../validation/feedback-0.48.3-2026-11-28/originals/recovery-and-modeling.md)（P3/P4）与 [weld-and-loft.md](../validation/feedback-0.48.3-2026-11-28/originals/weld-and-loft.md)（§3.3）。

## 交付与边界（0.50.0）

- 通过 `BUG-206` 与 `BUG-204` 明确划定 `creo_new_loft_part`（`new_part_only`、不可追加到已有零件）与已有零件 `creo_loft`（需已加载的常驻回调）两类入口边界与前置报错指引。
- 单测验证回调未就绪时 `creo_loft` 在已有零件上的零锁拒绝及提示一致。

## 剩余待验收 / 待规划

- ~~在交互桌面手动启动 Creo 10 回调后，实机补验同一 `model_id` 上 `creo_loft` 追加 Blend（原特征保留、`revision` 推进、保存重载与失败回滚）。~~ 已于 2026-11-28 完成：`model_id=556dc53053cb41a5b3fb69ea4c410dd9` 追加 job `1ff9b0f81742475cbdea47d63333b072`，revision 3→4，原特征 56 与新特征 90 均保留，`saved_file_reloaded_and_verified=true`。证据：`live/summary.json`。
- 免回调向已有零件追加放样，以及 7 截面 / 带导线实心放样能力仍待后续独立规划与 SDK 评估。

## 2026-11-29 补录：各处设计的实际需求（本轮报告）

`creo_new_loft_part` 只建新件，且仅接受按 Z 递增的 XY 截面。机身、臂端、起落架等设计还涉及已有件追加、不同截面形状或端部相切，需沿本卡逐项列出各处实际需求，分别验收截面位置、轮廓对应与要求的相切条件。回调侧先完善冷启动诊断，再独立验证一次部署后重启能否就绪；建模期间动态加载 DLL 因挂起风险已撤出。`smooth` 成功只能证明平滑插值，不能据此登记端部相切已通过。
