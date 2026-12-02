# FEAT-111：`preflight_references` 草绘标签快照支持与拔模/视图矩阵诊断增强

**分类：待规划**（目标版本：未排期，P2）

## 来源与背景

来源于 2026-12-02 Creo 10 + `MCP_CREO_MechDog` v0.54.2 简易护卫舰全流程复测中观察到的三项易用性改进建议：

1. **`creo_surface_loft(mode="preflight_references")` 支持草绘标签与 `resident_panel` 联动**：
   - 当前 `reference_snapshot.geometry` 只接受 `curve_id`、`edge_id` 或 typed geometry id，直接按草绘标签（如 `"bulb_sec_a23"`）提交预检会被拒绝（`geometry[0] needs exactly one curve_id, edge_id or typed geometry id`）；且传 `curve_id` 时回执 `input_form_routes` 仅标 `["element_tree"]`，未与 Creo 10 实际使用的 `resident_panel`（`{"label": ..., "open_confirmed": true}`）联动。
   - 建议允许在离线快照中按草绘 `label` 声明端点，或在回执中同步说明 `resident_panel` 所需的 `open_confirmed` 转换路径。
2. **`ExtrudeOp.draft_angle` 圆角退化失败诊断提示**：
   - 当带圆角轮廓（如 `rounded_rectangle` `R=250 mm`）配合较大向内拔模（如 `draft_angle=-24°`、`depth=750 mm`，半径缩减 `333.9 mm > 250 mm`）导致圆角退化自交时，目前只返回通用 `Regeneration produced a failed, suppressed or incomplete feature`。建议在提交前或失败诊断中补充“检查拔模角与圆角半径/深度是否导致轮廓退化”的提示。
3. **`creo_export_model(jpeg_options.view_matrix)` 行/列向量示例说明**：
   - 现有描述 `v_screen = v_model * M` 数学准确，但调用方易误按列向量填写导致画面倒置；建议在工具描述中补充一句直立侧视示例（如 `+Z` 向上时第 3 行第 2 列为正）。

## 验收标准

- 对应离线单测与 schema/文档回归通过，不破坏现有 `preflight_references`、`draft_angle` 与 `view_matrix` 契约。
