# MCP_CREO_MechDog 0.51.0

- 发布日期：2026-11-28
- 类型：MINOR（公开工具 112，无工具增删）
- 上一版本：0.50.1
- 基线：`main@2670da411ae6c706014334a166d7fce19574c3b7`（DEV-114 合并、v0.50.1 发布后核验回填之后）

## 本版交付

### BUG-014 装配计数不再输出假零

装配 inspection 的 `surfaces/edges/bodies` 为空数组时，`inspection_summary` 不再取 `len([])==0`。装配的零件级计数现在输出 `null` 并标记 `counts_applicability="not_applicable_for_assembly"`，`merged_counts`/`body_counts` 为 `null`；`counts.components`、体积、面积与普通零件计数保持真实，普通零件的实测零仍为 `0`。旧装配摘要读时同样规范化。

### BUG-196 逐面面积与快照时间口径统一

- `surface_areas_available` 现在在 compact job、`creo_inspect_model(compact)` 与 `(full, section="surfaces")` 三条入口一致输出；新增 `surface_areas_state=complete|partial|unknown`（装配为 `not_applicable`）。旧摘要缺键时显式标 `unknown`，不再静默省略。
- `snapshot.at`/`saved_at` 保持原保存时间；新增 `snapshot.measured_at` 与 `measured_at_source=save|refresh`，只读 `write_back_snapshot=True` 后 `measured_at=refreshed_at`，`revision`、`part_file`、SHA256 与文件字节不变。

### BUG-204 回调探测与普通建模准入

只读 `creo_callback_status` 返回 `not_loaded` 但 `connected=true` 时不再被视为断连；真实连接失败仍保留保护。启动预检拒绝文案补充 `creo_startup_status(retry=true)`（必要时 `force_new_session=true`）与“未创建/未排队作业”，让恢复路径可直接执行。

### BUG-201 / BUG-193 能力页与隐藏窗口提示

`creo_capabilities(detail="compact")` 的家族索引新增 `runtime_callable` 与 `runtime_status`，并新增顶层 `runtime_callable_summary`（`blocked_families`、`enabled_but_not_callable`）。`enabled=true` 只表示已注册；当前能否提交以 `runtime_callable` 为准。仅隐藏窗口消息超时时新增 `hung_window_note`，不再被读成会话无响应。

## Creo 10 实机验收

- 装配计数（两实体零件 + 真实零计数零件）：refresh job `d03b3299…`、`counts.components=2`、体积 24000 mm³、面积 7400 mm²；零件 A 体积 20000 mm³、`surfaces=6`；零计数零件 `surfaces=0`、`has_solid=false`。
- 只读回填：job `43745ecb…`，revision/SHA256/文件字节不变，`measured_at_source=refresh`，三入口 `surface_areas_available=true/complete`，6 面合计 5800 mm²。
- 回调：`not_loaded` 时普通拉伸成功；真实断连时预检拒绝且无 job，恢复后拉伸成功。
- 放样：`element_tree` 在 Creo 10 创建 job 前拒绝；回调 ready 后最小 loft（体积 5131.268 mm³）、两条 10 mm 线生成 100.0 mm² 开放曲面、同 model 追加 loft（revision 3→4）均保存重载通过。
- 种子：默认 2/straight 新建通过；5/straight、7/straight 创建 job 前报告缺失组合。
- 焊接：40 弧/10 轮廓等价夹具 `snap_endpoints` 作业 `c086775f…`，`snap_applied_pairs=40`、体积 `184.9801642 mm³`、保存重载通过；默认 weld 与显式 pairs 均在创建 job 前给出可执行诊断/拒绝。

## 归档与工程

- 0.49.0 三份外部反馈逐字节归档，文件名、字节数、SHA256 与章节映射见 [SOURCE_MANIFEST.json](../validation/feedback-0.49.0-2026-11-28/SOURCE_MANIFEST.json)。
- DEV-114 外部两次全测 run ID 与 `2779c367`/`2670da41` 绿色托管 CI 已回填；保留临时目录清理断言，未采用 `ignore_cleanup_errors=True`。

## 未验范围

- Creo 9 / Creo 12.4 本机实机与 WorkBuddy 黑盒。
- 外部 `scripts/gear10.json` 原案（文件缺失；等价夹具通过，不可宣称原案 `184.9803 mm³`）。
- 7 段内置种子与免回调向已有零件追加放样属后续功能范围。
- 外部 0.49.0 报告 Creo 9 `depth2` 与七模型回填按历史证据登记；P04 面积超差单独保留。

## 升级提示

新增字段均为向后兼容的增量；`counts.surfaces/edges/bodies` 在装配上从 `0` 变为 `null`，客户端应结合 `counts_applicability` 区分“不适用”与“实测零”。完整逐项结论见 [ACCEPTANCE.md](../validation/feedback-0.49.0-2026-11-28/ACCEPTANCE.md)。
