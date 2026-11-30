# FEAT-099：查边与接缝体检（开放边方向 + 双边接缝 + 面光顺）

类型：功能

优先级：P2

状态：已有修复但待验收（离线版本完成；实机 Creo 验收待跑）

目标版本：未排期

来源与关联：用户任务 1（查边与接缝体检），复用 `native/surface_group.cpp`（[FEAT-039](FEAT-039.md) / [FEAT-065](FEAT-065.md)）与 `native/surface_curvature.cpp`（DEV-074/H08）。

## 问题或目标

1. 扩展 `creo_measure_surface_group` 的 `group.open_edge_records`：沿用已有 `edge_id`、`surface_id`、`quilt_id`，补充边中点 `midpoint_mm`、该点面法向 `normal` 及“从边往面里走”的单位向量 `inward_direction`。
2. 新增只读 MCP 工具 `creo_inspect_surface_quality`（`op="surface_quality_inspect"`）：
   - 第一版接收两条明确指定的开放边 `{kind:"edge",id:N}`，沿两条边双向采样，返回 `max_gap_mm`、`max_normal_angle_deg`、最坏位置（`worst_gap_mm` / `worst_angle`）、有效采样数与实际覆盖范围（`coverage[].ranges` / `covered_length_mm`）。
   - 支持单张面光顺检查（`faces: [{kind:"surface",id:N}]`）：在面上分布 UV 采样点并检查相邻采样点主曲率跳变，同时用绝对阈值与中位跳变倍数过滤正常弯曲（平面、均匀圆柱面、缓变抛物柱面），只标出曲率突变热点（`hotspots`）。

## 范围

- `native/surface_quality_core.h`：无 Toolkit 依赖的几何算法核（`edge_frame`、`inspect_edge_pair`、`inspect_smoothness`）。
- `native/surface_quality_toolkit.h`：Creo TOOLKIT `ProEdge` / `ProSurface` 适配器。
- `native/surface_group.cpp`：开放边记录追加 `midpoint_mm`、`normal`、`inward_direction`（仅 `with_open_edge_records=true` 路径）。
- `native/surface_quality.cpp` + `native/generic.cpp`：接入 `surface_quality_inspect` 只读操作。
- `src/creo_mechdog/`：`surface_ops.py`、`schema.py`、`operation_results.py`、`job_projection.py`、`capabilities.py`、`generic_bridge.py`、`server.py`。
- 离线单测：`tests/native/test_surface_quality_core.cpp`、`tests/unit/test_surface_quality_inspect.py`、`tests/unit/test_surface_group_open_edges.py`。

## 验收标准

| 环境 / 用例 | 命令或操作 | 可判断的预期结果 |
| --- | --- | --- |
| Windows / C++17 离线核 | `tests/native/test_surface_quality_core.cpp` | 矩形板/带孔板（含顺逆时针孔边）、贴合/渐变缝隙/渐变折角/局部重合/远离双边、平面/圆柱/缓变曲面/局部高斯波纹全部通过 |
| Windows / Python | `tools/dev_check.py` 与 `tests/unit/test_surface_quality_inspect.py` | 校验、投影、预算裁剪、能力登记与 MCP 工具列表全部通过 |
| 本机 Creo 实机（待跑） | 矩形板与带孔板、贴合/已知缝隙/已知折角三组样件、局部波纹面 | 实测 `inward_direction` 指向板材、缝隙与折角数值与位置准确、波纹面仅标出波纹区域 |

## 实现与证据

- 分支：`codex/feat-099-surface-quality`（基于 `main` `702cef03`，独立工作树 `D:\my\wt-surface-quality`，未改动主工作树 `D:\my\MCP_CREO_MechDog`）。
- 离线验证（2026-11-30）：
  - `tests/native/test_surface_quality_core.cpp`：`cl /nologo /std:c++17 /EHsc /utf-8` 编译并运行通过（`surface quality core: all checks passed`）。
  - `unittest tests.unit.test_surface_quality_inspect tests.unit.test_surface_group_open_edges tests.unit.test_t01_capability_contracts`：41 项全过（含 `test_surface_group_open_edges.cpp` 独立编译运行与 `test_surface_quality_core.cpp` 编译运行）。
  - `ruff check`：修改及新增 Python 文件全部通过。
  - `tools/check_doc_links.py`（328 文件、3325 链接 `consistent: true`）与 `tools/check_backlog_counts.py`（294 条目 `consistent: true`）全部通过。
  - `bridge.py build`：匹配本地 Creo SDK 编译 `build\creo_worker.exe` 通过。
- 未测范围：Creo 实机运行（矩形板/带孔板、贴合/已知缝隙/已知折角三组样件、局部波纹面），留待与主分支合流后执行实机验收。
