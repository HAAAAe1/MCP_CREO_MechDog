# 0.49.0 实机摘要（Creo 10.0.0.0，2026-11-28）

原始报告：本机 `build/evidence_0490/phase_a.json`、`phase_b.json`、`phase_c.json`、`phase_c_continue.json`（不随源码包发布）；仓内紧凑摘录：`summary.json`。`phase_c.json` 那次运行在写报告时被 OSError 中断，只保留中断前证据；C 的最终结论以 `phase_c_continue.json`（PASS）为准。源码提交 `b4ec56a9635c521a134db541c91f5b0c346b3877`、`dirty=true`；Windows 11 10.0.26200、session 1、Creo release 42、Python 3.12.10。

## 阶段 A（BUG-014 / BUG-196）— PASS

- 装配 `model_id=5e30cfef9c174e4583418ccf028992e3`，refresh job `d03b329949b047169d261a0e762bccd8`（revision 1）：
  - compact job 与 `inspect_model(compact)`：`counts.surfaces/edges/bodies=null`、`counts.components=2`、`counts_applicability=not_applicable_for_assembly`、`merged_counts=null`、`body_counts=null`、`surface_areas_state=not_applicable`；体积 `23999.99999999999 mm³`、面积 `7399.999999999999 mm²`。
  - `inspect_model(full, section="components")`：`['component_a','component_b']`。
- 对照：实体零件 A `a45953fa4aa24387b44c1b1509b02b1a` `surfaces=6`、`bodies=1`、体积 `20000 mm³`；零计数零件 Z `cfb7e104020b44b89fb13c0b66884697` `surfaces=0` 且 `has_solid=false`。
- 逐面面积：零件 A refresh job `43745ecbb42e4e6b81e4f19e8ec5dcc2`，compact job / inspect compact / full surfaces 均 `surface_areas_available=true`、`state=complete`，6 面 `[2000,2000,500,400,500,400]`，合计 `5800 mm²`。
- 快照：回填前后 revision `1→1`、part_file 与 SHA256 `4be1af9c…` 不变；`at=saved_at=2026-11-28T15:34:47Z` 不变，`measured_at=refreshed_at=2026-11-28T15:35:29Z`，`measured_at_source=refresh`。

## 阶段 B（BUG-204）— PASS

- 冷启动 `not_loaded`：`connected=true`、`session_connected=true`、`toolkit_code=0`；普通拉伸 job `f94f7e8956b1483f8c11987c49f2efd7` 成功（saved/reload true）。未出现“回调未加载导致普通建模失效”。
- 真实断连：结束 `xtop.exe`/`nmsd.exe` 后 `readiness=unknown`、`reason=connection_failed`、`connected=false`、`toolkit_code=-4`；普通拉伸预检拒绝，`job_id=null`，回执含 `creo_startup_status(retry=true)`、`force_new_session=true` 与“No modeling job was queued”。
- 恢复：`creo_startup_status(retry=true, force_new_session=true)` → ready；普通拉伸 job `c13919e7bb0c42b4a88b18dbf0d12c34` 成功。

## 阶段 C（BUG-203/205/206、FEAT-094）— PASS

- 冷启动 `element_tree`（含 `accept_unverified_completion=true`）创建 job 前拒绝，说明 Creo 10 release 42 `ProFeatureElemtreeExtract(-18)` 不可用、改用 `resident_panel`。
- 回调加载（临时 `protkdat` + `delay_start false`）后 `readiness=ready`：
  - 最小 `creo_loft` job `57a2d98376bf4bb28c15c0755bde723b`，体积 `5131.268 mm³`，saved/reload true。
  - 两条 10 mm 平行线、相隔 10 mm：`resident_panel` job `8a8d186a6fe040748060acbb08ba09ba`，`surface_area_mm2=100.0`、`has_solid=false`、saved/reload true。
  - 同 `model_id=556dc53053cb41a5b3fb69ea4c410dd9` 追加放样 job `1ff9b0f81742475cbdea47d63333b072`，revision `3→4`，特征 56 与 90 均保留，saved/reload true。
- 种子：9 组合，缺 `5/straight`；`target_scope=new_part_only`、显式范围 `[2,20]`；默认 2/straight job `1a53bfc709324d58b48139e0b3a7b75e`，体积 `5131.268 mm³`、saved/reload true；5/straight 与 7/straight 创建 job 前拒绝并列出已安装组合与显式种子入口。
- 焊接（40 弧 10 轮廓等价夹具，深度 `0.353352 mm`）：
  - 默认 `endpoint_policy=weld + max_endpoint_move_mm=0.01`：创建 job 前拒绝，诊断 `endpoint policy weld cannot regularise arc-arc seams … Use snap_endpoints=true with max_endpoint_move_mm`。
  - 显式 20 对 `weld_pairs`：创建 job 前拒绝，说明内部生成。
  - `snap_endpoints=true + max_endpoint_move_mm=0.01`：job `c086775f81804920b10917de847401f9`，`snap_applied_pairs=40`、`welded_pairs=0`、体积 `184.9801642 mm³`、saved/reload true。
- 能力页（回调 ready，compact）：`runtime_callable_summary={status:ready, family_count:41, callable_family_count:39, blocked_families:[]}`；`surface_loft`/`loft` 均 `runtime_callable=true, runtime_status=callable`。`unavailable_tools` 仍列出 4 个未注册工具；`kernel_completion=unsupported` 仅约束 `element_tree`。

## 未验

- 外部 `scripts/gear10.json` 原案（文件缺失，等价夹具通过）。
- Creo 9 / Creo 12.4 实机、WorkBuddy 黑盒。
- 冷启动 `not_loaded` 状态下的 compact `runtime_callable` 未在同一回执实机采样；由预检拒绝、单测与 BUG-204 既有 `runtime_ready=false` 回执覆盖。
