# FEAT-105：草图圆弧（`Arc`）端点构造与 `execute_plan` 引导完善

**分类：已有修复但待验收**（目标版本：0.54.2）

## 目标与范围

1. **草图 `Arc` 支持端点坐标构造**：
   - 在保留现有 `center + radius + start_angle + (end_angle | sweep_deg) + dir` 契约 100% 向后兼容的前提下，允许通过 `center + start + end`（可选 `dir`，默认 `+1` CCW）构造圆弧，由 schema 自动推导并归一化 `radius`、`start_angle`、`end_angle`（支持主弧/劣弧、无须手算十位小数角度即可精确通过 `0.0001 mm` 闭合预检）。
   - 校验两点到圆心距离之差在合理容差内（如 `<= 0.05 mm`；微小偏差以 `start` 距离为基准半径并做安全校验，过大则显式拒绝）。
   - 同步修复 `profile_diagnostics` 对 `Arc` 端点与直线的闭合诊断，确保无论顺/逆时针及负角输入，端点精度与 `Arc` 一致。
2. **明确文档与工具引导**：
   - 在 `creo_execute_plan` / `creo_axis_pattern` 描述与 `creo_capabilities` 中明确说明：`reorder_features` 已纳入 `creo_execute_plan` 的 `operations`，可在单个计划内完成 `datum_axis` + `reorder_features` + `axis_pattern`；并明确 `creo_mirror` 不支持特征子树镜像属于 Creo TOOLKIT SDK（`ProMirror.h`）自 Wildfire 2.0 起的原生边界及替代方案。

## 验收

1. 新增单元测试覆盖 `Arc(center, start, end, dir=+1/-1)` 归一化、主/劣弧、`end_angle`/`sweep_deg` 互斥校验、不等距拒绝及 `profile_diagnostics` 闭合校验。
2. `tools/dev_check.py` 通过。
3. Creo 10 实机使用 `Arc(center, start, end, dir)` 重建 P06 拱顶罩轮廓并拉伸成功（`saved_file_reloaded_and_verified=true`），且可在单次 `creo_execute_plan` 中完成 `datum_axis + reorder_features + axis_pattern`。

## 实测与验证证据（2026-12-02）

- **分支与环境**：`codex/feat102-bug217-drone-fixes`（基于 `9b207ca`，dirty），Windows + Python 3.12.10 + Creo 10.0.0.0（release 42）。
- **单测与静态检查**：
  - `.\.venv\Scripts\python.exe -m unittest tests.unit.test_feat105_arc_endpoints -v`：4/4 通过。
  - `.\.venv\Scripts\python.exe tools\dev_check.py --skip-unit --work-item FEAT-105`：`lint_findings=0`、`unformatted_files=0`、`test_update_check`/`test_model_reconciliation`/`test_mcp` 全过。
  - `.\.venv\Scripts\python.exe tools\dev_check.py --work-item FEAT-105`：4802 项单测中 4801 项通过，仅 `test_installer_native_failure_leaves_client_config_and_resume_instructions` 因本机 `setup.ps1` pip 阶段超过 90 s 超时（与本条目无关）。
- **Creo 10 实机验收**（`verify_feat105_live.py`）：
  - `Arc(center=[25.4, 0], start=[28.506, -11], end=[28.506, 11], dir=1)` 建立 P06 拱顶罩并拉伸：`status="succeeded"`、`saved_file_reloaded_and_verified=True`、包围盒 `max=[12.700, 36.829, 19.050]`。
  - `creo_new_loft_part` 后单次 `creo_execute_plan(datum_axis + reorder_features + axis_pattern)`：`status="succeeded"`、`saved_file_reloaded_and_verified=True`、包围盒 `[-15..15, -2..2, -20..20]`。
- **未测范围**：Creo 9 / 12.4 实机与 WorkBuddy 黑盒验收待排期。
