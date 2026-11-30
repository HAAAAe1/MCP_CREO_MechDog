# MCP_CREO_MechDog 0.52.0

- 发布日期：2026-11-30
- 类型：MINOR（公开工具 112，无工具增删）
- 上一版本：0.51.1
- 基线：`main@0d3ca7b377ecb062f16021c06c6c281ee2507ee1`（0.51.1 发布后合入 FEAT-096/097 开发分支）

## 本版交付

### [FEAT-096](../work-items/FEAT-096.md)：近邻查询的距离来源披露

- `inspect_model(near=…)` 的每条候选新增 `distance_source`（`segment` / `arc` / `surface_bbox` / `surface_origin`）与 `nearest_point`；`near_filter` 新增 `measured_total` / `skipped_total`，调用方可区分“真实距离为 0”“未计距”与“粗筛值”。
- 曲面距离统一标为 `surface_bbox` 粗筛值，不再被当作精确面距；缺少直线段/圆弧参数的边仍被跳过并在计数中体现。
- 未实现：样条等曲线边的精确距离需要 Toolkit 测量，未接入原有单通道。

### [FEAT-097](../work-items/FEAT-097.md)：按两侧邻面取交线选边

- `geometry_selector` 的 edge selector 新增 `on_faces:[{kind:'surface',id:N},{kind:'surface',id:N}]`、`length_range_mm:[min,max]` 与 `expected_count`（默认 1）；`on_faces` 与几何锚/单面过滤互斥，长度范围与预期数仅伴随 `on_faces`。
- 命中数不等于声明值、或同一声明值下仍需按 id 逐条选择时拒绝建模，并在诊断列出候选边 id、长度与邻面；`round` / `chamfer` 用同一规则在当前模型版本重新解析。
- Creo 10.0.0.0（release 42）实机：`on_faces` 基础 4/4（唯一交线 round 体积 6000→5974.2477 mm³）；相交曲面样件 3/3（Ø10 通孔顶/底圆边均唯一命中并 round，5214.6018→5185.2247 mm³）；四场景 12/12——①顶-前共享 10/16 mm 两段的缺口块，默认与 `expected_count=2` 均拒绝且体积不变，`length_range_mm=[12,20]` 唯一命中 16 mm 边后成功（5840→5826.2655 mm³）；②孔壁被缝分 102/103，两对面组分别命中圆边 112/113（各 180°）并各自 round；③两个 Ø10 同半径孔各自圆角互不影响（10429.2037→10399.8265 mm³）；④Ø10→Ø16 改型后旧孔壁 102/旧圆边 112 消失，旧面组 0 候选被拒且体积不变，按新 ids 命中新圆边 158 后成功（3989.3807→3943.8230 mm³）。成功件均 `saved_file_reloaded_and_verified=true`。

## 环境与证据

- 本机：Windows x64 / Python 3.12.10 / Creo 10.0.0.0（release 42）/ 匹配 SDK 与 MSVC x64 构建（`bridge.py build`）。
- 实机报告：`build/feat097_on_faces/20261130T091125_13020984/report.json`、`build/feat097_intersection/20261130T105109_e835560c/report.json`、`build/feat097_selector_scenarios/20261130T111829_7db389f1/report.json`（SHA256 `696334d9d6149d545ff5eb3ba55b7a26a19ae2b03e7c12c6aa215643a58339e3`）。
- 单元与离线门禁：`tools/test_unit.py` 全量通过、`tools/dev_check.py --skip-unit` 退出码 0；逐项数字见[发布记录](../validation/RELEASE-0.52.0.md)。

## 未验范围

- **Creo 12.4 匹配 SDK 原生回归未执行**：本机无 Creo 12.4，`native/geometry_selectors.cpp` 仅在 Creo 10 SDK 构建与实机验证。
- **Creo 9**：本机无 Creo 9 环境，未验证。
- **FEAT-096 无 Creo 实机**：仅 Python 回执契约与专项单测；样条等曲线边的精确距离未实现，长曲线夹具未验。
- **FEAT-097 单次选择多段**：同一 `round`/`chamfer` 一次选择多段仍不支持，需多条 edge reference 或收窄 `length_range_mm`。
- WorkBuddy 黑盒复测未执行。

## 升级提示

新增回执字段均为向后兼容增量：`distance_source` / `nearest_point` / `near_filter.measured_total` / `near_filter.skipped_total`（近邻查询），以及 edge selector 的 `on_faces` / `length_range_mm` / `expected_count`。未使用这些参数的行为保持不变；`on_faces` 拒绝时体积不变、不产生新特征。
