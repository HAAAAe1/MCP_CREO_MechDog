# v0.51.0 审查 P1 收尾 · WorkBuddy 黑盒单独报告（2026-11-29）

范围与边界：本报告**仅通过已连接的 MCP 工具**取得回执，不读取/修改 `src/` 源码，不执行本地 `tools/test_*.py`、`dev_check.py`、单测或源码探针。开发者侧的离线回归与替身证据见 [ACCEPTANCE.md](ACCEPTANCE.md#v0510-审查-p1-收尾验收表)；两者分开记录，不互相替代。

## 环境与会话

- 已连接 MCP 服务回执 `server_version=0.51.0`（即**旧客户端 / v0.51.0 基线代码**，尚未加载本轮修复）；`creo_session_status(detail=compact)`：`connection_state=connected`、`connected=true`、`mode=explicit_live`、`channel_policy=single_channel_busy_rejects_immediately`、`creo_process_snapshot.process_count=2`。
- `creo_check_environment`：`creo_root=D:\Program Files\PTC\Creo 10.0.0.0`、`ready_to_build=true`，但 `license_usable=unverified_here`（只有成功的原生特征创建才算证明）。
- `creo_callback_status`/`creo_session_status` 的 `callback_advisory.readiness=ready`、`reason=live_identity_verified`、`ready_for_direct_loft=true`。
- 因此**本轮只能观测旧客户端**：本轮修复所在集成分支未发布，已连接 MCP 服务不加载它；不能把旧客户端回执写成“目标版本已验证”。

## 观测记录

| # | MCP 工具与输入 | 真实回执要点 | 判读 |
| --- | --- | --- | --- |
| 1 | `creo_check_update(force=false)` | `status=up_to_date`、`current_version=0.51.0`、`latest_version=0.51.0`、`from_cache=true`、`checked_at=2026-11-29T01:54:17.582934Z`、`last_success_at` 同值、`stale=false`、`network_timeout_seconds=15.0`、`cache_age_seconds≈3147.4` | 旧客户端缓存态更新回执；远端最高公开版本仍为 0.51.0，故无 `update_available` |
| 2 | `creo_check_update(force=true)` | 同上但 `from_cache=false`、`checked_at=2026-11-29T02:46:58.487813Z`、`cache_age_seconds=0.0`、`stale=false`、`error=null` | 强制新鲜检查成功访问公开 GitHub API，确认远端无更新 |
| 3 | `creo_capabilities(detail=compact)` | `version=0.51.0`、`server_version=0.51.0`、`update.status=up_to_date`；`families` 逐项 `callable=2`（`surface_loft`/`loft`）、`unverified=37`、`unknown=2`（`job_reporting`/`planar_constraint_verification`）；顶层 `runtime_callable_summary={status:ready, family_count:41, callable_family_count:39, blocked_families:[], enabled_but_not_callable:[]}` | **黑盒实锤 v0.51.0 审查 P1-4**：`unverified` 被计入“已确认可调用”，且 2 个 unknown 覆盖缺口未披露；与 `build/evidence_0490/phase_c_continue.json` 原始回执一致。修复后的 `callable_family_count=2`/`status=coverage_incomplete` 只能在目标版本客户端核对 |
| 4 | `creo_list_models(detail=compact, limit=50)` | 返回 9 个模型，`complete=false`，均为 `model_type=part`；`creo_check_environment` 与会话工具确认 Creo 10 可用 | 已连接注册表里没有审查所指的“历史内联装配快照（29 组件、空零件级数组、`counts.surfaces=0`）” |
| 5 | `creo_inspect_model(model_id=5e30cfef9c174e4583418ccf028992e3, detail=full)` | 装配 `f0490_asm_ebc4389dd0`：存储快照已是 0.51.0 修复后形态 `counts.surfaces=null`、`counts_applicability=not_applicable_for_assembly`、`merged_counts=null`、`counts.components=2`、体积 `23999.99999999999 mm³`、面积 `7399.999999999999 mm²`；因超出 32 KiB 预算走分页（`complete=false`、`returned_count=26`、`total_count=37`、`next_cursor` 存在），未走整份 `full` 快速路径 | 旧客户端上**无法复现 P1-1**（缺历史假零快照），也**无法核对本轮“整份 full 快速路径”修复**；此项仍需目标版本客户端加对应历史模型 |
| 6 | `creo_get_job(job_id=43745ecbb42e4e6b81e4f19e8ec5dcc2, detail=compact, sections=["inspection_summary"])` | `sections_applied=["inspection_summary"]`，`result.inspection_summary.surface_areas_available=true`、`surface_areas_state=complete`、`counts.surfaces=6`、`total_surface_area_mm2=5800.0`；`omitted_sections` 含 `inspection`/`inspection_ref` | 这是 0.49.0 已修过的“带存储摘要”用例；审查 P1-2 的“只有内联 inspection / 内联+缺标志旧摘要”历史 job 不在已连接注册表，故黑盒**无法复现也无从核对 P1-2 修复** |
| 7 | 冷启动 `not_loaded` 能力页 | 未执行 | **BLOCKED**：当前会话 `callback_advisory.readiness=ready` 且存在 2 个 Creo 进程，无法确认这些进程归属本次测试。按 DEV-115 会话隔离规则，归属不明时不得以 `BLOCKED` 之外的动作收尾，更不得按映像名全局杀进程重启来制造冷启动；且目标版本客户端尚未发布 |

## 结论与未测范围

- 旧客户端侧已取得真实 `update` 回执（缓存态与强制刷新态各一份，含运行版本、远端版本、缓存状态、检查时间）与真实 compact 能力页回执，后者以黑盒方式复现了审查报告中的错误统计。
- **目标版本客户端回执未核对**：本轮修复未发布，已连接 MCP 服务仍是 0.51.0；`v0.51.1`（或下一个发布版本）发布并让已连接服务加载后，需重跑 #3、#5、#6 三项，并补同一 Creo 10 会话的冷启动 `not_loaded` 与回调 `ready` 两组 compact 能力页及 `creo_callback_status` 对照。
- 装配 `full` 整份回读、指定 job 显式摘要、冷启动能力页三项黑盒验收均未达成；依赖见 [ACCEPTANCE.md](ACCEPTANCE.md#v0510-审查-p1-收尾验收表) 的“依赖”段：独占 Creo 10 测试会话、目标版本客户端、历史内联装配快照与历史 job。
- 本报告不引用任何本地单测或脚本输出；离线复现与替身证据单独保存在 `build/evidence_0510_p1/` 并提交至集成分支，二者互不等价。
