# FEAT-116：新增独立工具 `creo_linear_pattern`

**分类：已有修复但待验收**（2026-12-03 开发分支 `codex/bug-230-234-feat-115-116-drone-feedback-fixes`；目标版本：0.56.0）

## 问题与范围

- **来源**：2026-12-02 Creo 10.0.0.0 + `0.54.2` 四旋翼无人机实建反馈（问题 9-1）。
- **方案**：在 `server.py` 暴露与 `creo_axis_pattern` 对称的独立工具 `creo_linear_pattern`（包装 `op="linear_pattern"`，公开工具数 117→118），并同步更新工具计数单测契约。

## 验收

- 单测与 Creo 10 实机 3 孔线性阵列（job `f767c182`：`delta=-1570.8 mm³`，`saved_file_reloaded_and_verified=true`）通过。
- 剩：WorkBuddy 黑盒验收。
