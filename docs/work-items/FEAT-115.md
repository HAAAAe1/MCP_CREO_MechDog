# FEAT-115：`assemble_component`/`component_placement` 新增显式 `rotation_input="orthonormalize"`

**分类：已有修复但待验收**（2026-12-03 开发分支 `codex/bug-230-234-feat-115-116-drone-feedback-fixes`；目标版本：0.56.0）

## 问题与范围

- **来源**：2026-12-02 Creo 10.0.0.0 + `0.54.2` 四旋翼无人机实建反馈（问题 8）。
- **方案**：保留默认 `rotation_input="as_given"` 严格 `1e-7` 准入与不静默修改契约；新增显式 `rotation_input="orthonormalize"`，仅对正交残差与 `|det-1| <= 1e-3` 的右手近正交矩阵执行 Gram-Schmidt 正交归一并回传 `orthonormalized{applied, original_residual, final_residual, max_angle_deg, max_scale_error}`，超限或左手矩阵仍拒绝。

## 验收

- 单测与 Creo 10 实机装配（job `b454e952`：使用反馈原 6 位小数姿态矩阵，`original_residual=1.17e-6 → final_residual=2.22e-16`，`V=1000.00 mm³`，`saved_file_reloaded_and_verified=true`）通过。
- 剩：WorkBuddy 黑盒验收与 Creo 9/12.4 对照。
