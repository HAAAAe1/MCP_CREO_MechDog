# MCP_CREO_MechDog 0.54.0

- 发布日期：2026-12-01
- 类型：MINOR（公开工具 116，新增 1 个工具）
- 上一版本：0.53.0
- 基线：`main@926227b4a8f50824f6e5c8ad24cb3c2f881020dc`（0.53.0 发布后合入 `codex/BUG-205-loft-near-feedback`，含 FEAT-096 第二轮、FEAT-030 预检、FEAT-103/104、BUG-205、BUG-212/213/215）

## 本版交付

### [FEAT-096](../work-items/FEAT-096.md)：快照曲线边近点与精确边最近点作业

- 快照 `near` 查询对非解析实体边按已知模型单位采样并保存毫米折线，明确输出 `curve_polyline`；`near` 继续只读，不隐式连接 Creo。
- 新增显式单通道只读作业 `edge_nearest` 与公开工具 `creo_measure_edge_nearest`（`units`、`edge_index`、`chain_length`、`fallback_used`）：用 `ProEdgeXyzdataEval` 采样定位全部局部极小，黄金分割精化并做 Newton 抛光，同时给出 `ProEdgeParamEval` 内核结果作对照。
- 实机（Creo 10.0.0.0 / release 42）：拱形三次 Bézier 五组用例全部通过——同边双局部极小 14.733219 / 16.487424，折线在凹侧低估 0.004946 mm；弯曲处 Newton 抛光 30.003264，直线自检误差 0；保存重载 `saved_file_reloaded_and_verified=true`。报告 `build/feat096_edge_nearest_6b64d0c5.json`（SHA256 `9d21fbe30f69f96669ddf95ab775eba6f97395dea24649e9d8b338408b486bee`）、近邻折线修复报告 `build/feat096_curve_near_repaired_0827f8ed.json`（SHA256 `964b5ef110a1305dfc070af958ce9695497f48b15d8192fc25a276c406858e70`）。

### [FEAT-030](../work-items/FEAT-030.md)：种子预检文件头版本与同哈希历史

- 种子预检读取文件头版本并与服务端兼容区间比对；同一内容哈希出现多个版本时披露历史，不静默取最新。
- 选种到作业快照校验哈希一致，版本不兼容或摘要漂移时在准入阶段拒绝并给出可复核原因。

### [FEAT-103](../work-items/FEAT-103.md)：模型列表按状态过滤

- `creo_list_models` 新增状态过滤，过滤条件与游标绑定；跨状态翻页不再把上一次过滤结果的游标当作全量游标。
- 单元回归覆盖状态切换、游标失效与空结果。

### [FEAT-104](../work-items/FEAT-104.md)：按标签移除组件

- `creo_remove_component` 支持以 `label` 指定组件，移除后校验装配树与标签归属；缺失或重复标签时拒绝并披露候选。
- Creo 10 实机装配验收通过，报告 `build/feat104_remove_label_f818264c.json`（SHA256 `8af0c3128f1c6a05a65db3b4409e95e542ae238c572b039c361af188560fb2cb`）。

### [BUG-205](../work-items/BUG-205.md)：release 41 元素树前置拒绝

- 修正 release 41 元素树在准入阶段的前置判断，避免把可解析元素误判为不可用后等到作业期失败；拒绝原因带元素类型与 release 信息。
- release 41 实机与实际成型验收仍未执行。

### [BUG-212](../work-items/BUG-212.md)：`creo_axis_pattern` 补上 `regen_method`

- 工具签名与文档对齐，新增 `regen_method` 参数；未传入时保持原有行为。
- 新增接口回归用例。

### [BUG-213](../work-items/BUG-213.md)：最近点入口严格校验

- 最近点查询入口对 `edge_index`、`units` 等输入做严格类型与范围校验，不再静默强转；文档同步修正。

### [BUG-215](../work-items/BUG-215.md)：桌面脱离恢复 runner 崩溃

- `reconciliation.apply` 在桌面脱离场景启动 recovery runner 时改用 `getattr(process, "pid", None)`，不再因对象无 `pid` 属性中断恢复流程；新增回归用例。

## 环境与证据

- 本机：Windows x64 / Python 3.12.10 / Creo 10.0.0.0（release 42）/ 匹配 SDK 与 MSVC x64 构建。
- 面板路线全流程（重启 Creo 后复跑）：`build/test_surface_loft_live_panel_restart.json`（run `20261201-173950-f1f568`，`passed=true`，23 项断言；放样 800 mm²、quilt 61 面、open、重载稳定；trim_one 400、加厚 1600 mm³、trim_two 400；5 个作业 `succeeded`，SHA256 `0deb0fa9900bdde17871c02d43365e62ccaeeb7132140c1c35ce91c3e94aaab3`）。
- 种子原样对照（BUG-034 第四轮）：`build/bug034_seed_comparison_ca6311a0.json`（SHA256 `33286a181a4eacf53bec739316f6de12d3a9c5e1e1a6ce5048f702d3253a3370`）；Creo 10 原件可读，Creo 9 与 damaged 件加载仍未验。
- 单元与离线门禁：`tools/test_unit.py` 全量通过与 `tools/dev_check.py` 退出码 0；逐项数字见[发布记录](../validation/RELEASE-0.54.0.md)。

## 未验范围

- **Creo 9**：本机无 Creo 9 环境，未验证（BUG-034 的 Creo 9 加载仍开放）。
- **Creo 12.4 匹配 SDK 原生回归未执行**：本机无 Creo 12.4，原生改动仅在 Creo 10 SDK 构建与实机验证。
- **release 41**：BUG-205 的前置拒绝修正未在 release 41 实机复验。
- **BUG-214**：Creo 会话拒绝连接 `-11` 的根因未定；重启可恢复，故障现场保留在该卡。
- WorkBuddy 黑盒复测未执行。

## 升级提示

- 新增 1 个公开工具 `creo_measure_edge_nearest`，工具数 115→116；`creo_list_models`、`creo_remove_component`、`creo_axis_pattern` 只增可选参数，未使用新参数时行为保持不变。
- callback DLL 因 BUG-205/FEAT-096 原生变更重建，loader 与 worker 同步重建；`protk.dat` 注册路径不变，无需重新注册，新 DLL 随下一次 Creo 启动生效。
