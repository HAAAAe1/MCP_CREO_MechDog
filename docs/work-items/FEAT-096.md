# FEAT-096：近邻查询的距离来源披露与曲线边精确距离

类型：功能

优先级：P1

状态：已有修复但待验收

目标版本：0.52.0

分类：**已有修复但待验收**。0.52.0 交付 `near` 回执的距离来源、最近点与计距/跳过计数（`31f4b1d2`）；精确曲线距离仍待接入 Toolkit 单通道。 [发布记录](../validation/RELEASE-0.52.0.md)

来源与关联：本轮报告（`inspect_model(near=…)` 对有限直线段/圆弧计距，缺这两类几何数据的边被跳过；曲面距离算到包围盒，查询点落在盒内返回 0，故“四张面距离都是 0”无法证明四张面都经过该点，30.2 mm 不足以证明无更近交线）。关联 [FEAT-076](FEAT-076.md)、[FEAT-085](FEAT-085.md)。

## 问题或目标

`_record_distance`（[model_queries.py](../../src/creo_mechdog/model_queries.py)）对边只计算有限直线段（`start`/`end`）或圆弧（`arc`）距离，缺这两类几何数据的边（长样条等）被跳过；曲面的距离算到包围盒，查询点落在盒内即返回 0。调用方无法区分“真实距离为 0”与“未计距 / 粗筛值”。

## 范围

- `near` 查询回执补充：可计距边数、跳过边数、每条最近候选的 `distance_source`（`segment` / `arc` / `curve` / `surface_bbox`）与最近点坐标。
- 曲面距离明确标为粗筛值（`surface_bbox`），不当作精确面距。
- 保留现有只读快照查询路径；精确曲线（样条）距离若需 Toolkit 测量，显式走原有单通道，不隐式建立连接。

## 验收标准

| 环境 / 用例 | 命令或操作 | 可判断的预期结果 |
| --- | --- | --- |
| Windows / Python | `tools/dev_check.py` 与 `tests/unit/test_*.py` 回归 | 无新增问题；新增距离来源/跳过计数契约回归通过 |
| 本机 Creo 10 / 匹配 SDK | 直线、半圆弧、长样条、裁剪曲面夹具 | 已知点落在长曲线上能找到该边，最近点坐标与独立参考相符；几何数据缺失时回执显示排序覆盖了多少条边 |

## 实现与证据

- 2026-11-29（Python 披露，未提交）：`src/creo_mechdog/model_queries.py` 的 `_record_distance` 改为返回距离、`distance_source`（`segment` / `arc` / `surface_bbox` / `surface_origin`）与最近点；`inspect_page` 的 `near` 回执补 `near_filter.skipped_total` / `measured_total`，每条候选附 `distance_source` 与 `nearest_point`，曲面距离经 `surface_bbox` 标为粗筛值。
- 单元测试：`tests/unit/test_feedback0360_fixes.py::Feat076EdgeSelectorAndNearQueryTests` 新增 2 例（距离来源/最近点/跳过计数、曲面粗筛标注），专项 14/14 通过；Ruff check/format 通过。
- 未实现：精确曲线（样条）距离需 Toolkit 测量，仍待接入原有单通道；本机 Creo 10 实机与 Creo 9/12.4、WorkBuddy 黑盒未验。
