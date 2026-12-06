# MCP_CREO_MechDog 0.61.0

2026-12-06 MINOR，公开工具 120，内置种子 12 枚。上一版本：0.60.1。

## 钣金原生折弯位置、试探与异形附着壁

- 为 `sheetmetal_flange` 接入原生 `ProBendPosition`（`PRO_E_SMT_WALL_HEIGHT_TYPE` / `PRO_E_SMT_WALL_HEIGHT_VALUE`）：新增 `bend_position`（`profile_on_edge` / `bend_outside` / `offset_bend_apex` / `offset_bend_start`）与 `bend_position_offset_mm`。Creo 10 实测在未放宽的 41×151×2 mm 原始毛坯上使用 `bend_position="bend_outside"`、R1.905、`height=6.0`，折后精确达到 `X min = -24.405001 mm`，保存重载通过；法兰回执同步输出 `flange_depth_semantics="total_depth_from_outer_face"`、`envelope` 与 `bend_allowance_mm` / `bend_deduction_mm` / `k_factor`。[FEAT-125](../work-items/FEAT-125.md)
- 为 `sheetmetal_bend` 新增 `dry_run=True` 试探模式（原生创建并量测 `bend_effect` 后立即删除临时特征并再生，零副作用确认折弯方向），回执补充 `bend_effect`（`fold_direction_world`、`grown_axes`、`shrunk_axes`、前后包围盒）与 `bend_allowance_mm` / `bend_deduction_mm` / `k_factor`。[FEAT-125](../work-items/FEAT-125.md)
- 扩展 `sheetmetal_attached_wall` 支持闭合多边形 `profile=[[u, v], ...]`（3~200 顶点），可在成形态直接在选定钣金体上补建异形壁板；Creo 10 实测梯形补料增重精确匹配 1000.0 mm³ 并保存重载通过。[FEAT-125](../work-items/FEAT-125.md)

## 圆角/倒角批量几何选边 `edge_filter`

- `round` / `chamfer` 的 `references` 新增 `{kind: "edge_filter", ...}`，支持按 `curve_type`（`arc` / `circle` / `line` / `any`）、`circle_radius_mm` / `radius_range_mm`、`length_range_mm`、`x_range_mm` / `y_range_mm` / `z_range_mm`、`on_face`、`adjacent_surface_ids` 与 `expected_count` 一次批量选中并展开全部匹配边（`curve_type="circle"` 自动对拆分半圆去重）。Creo 10 实测一次命中 Ø20 通孔顶面整圆并完成 R1 倒圆角。[FEAT-125](../work-items/FEAT-125.md)

## 草图诊断、契约可读性与仓库瘦身

- `Arc` 新增 `fallback_to_line=True` 与近共线 `three_points` 退化检测（`R > 1e4 × chord` 或矢高 `< 1e-3 mm`）：默认输出 `arc_degenerate` 警告，开启降级时转为同端点直线并写入 `arc_degenerate_fallback`；同时补齐 `three_points` 的 `arc_endpoint_normalization` 与 `arc_direction_resolved` 审计记录。[BUG-246](../work-items/BUG-246.md)
- `profile_diagnostics.py` 在开放轮廓报错中直接列出未闭合端点差值（`Open endpoints: ... delta_mm=...`），并对默认 `dir=+1` 扫过 >180° 的圆弧提示 `dir=-1`；`validation_errors.py` 在未知 `op` 时给出最相近合法 `op` 建议；`rotation_matrix` 正交性拒绝补充 `rotation_input='orthonormalize'` 提示；`creo_new_sheetmetal` 与 `capabilities` 补充模板↔首壁操作矩阵；`creo_capabilities` 新增本会话已验证族计数 `verified_in_session_count` / `verified_in_session_families`；`-36 ambiguous` 将关闭多余 Creo 的最快恢复路径置顶。[BUG-246](../work-items/BUG-246.md)
- 完成主干历史文档瘦身（工作区保留当前次版本线，更早版本完整保留在 Git 标签 `archive/pre-docs-cleanup-v0.60.1` 与各版本 GitHub Release），`source.zip` 未压缩输入体积减少约 43%；在 `AGENTS.md` 固化“先白话、后追溯、明边界”汇报规范。[DEV-116](../work-items/DEV-116.md)

## 升级与适用范围

从 0.60.1 升级后需重新编译原生执行器（本版修改 `native/advanced.cpp`、`native/planar_wall.cpp`、`native/geometry_selectors.cpp` 与 `native/generic.cpp`）并重启 MCP 服务。已有 Python 客户端配置继续可用，公开工具数为 120。

本版在 Windows x64 / Python 3.12.10 / Creo 10.0.0.0 上完成 `bend_outside` 法兰、`dry_run` 折弯、多边形附着壁与 `edge_filter` 圆边倒角四项实机保存重载验收。Creo 9、Creo 12.4 实机与 WorkBuddy 黑盒未复测。[本版发布记录](../validation/RELEASE-0.61.0.md)
