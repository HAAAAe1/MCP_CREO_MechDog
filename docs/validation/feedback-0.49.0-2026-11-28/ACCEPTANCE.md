# 0.49.0 反馈逐项验收（2026-11-28）

- 基线：`main@2670da411ae6c706014334a166d7fce19574c3b7`（DEV-114 合并、v0.50.1 发布后核验回填之后）。
- 原件：三份 Markdown 逐字节归档在 [`originals/`](originals/)，文件名、字节数、SHA256 与章节映射见 [SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)。
- 环境：Windows 11 10.0.26200，session 1，Creo 10.0.0.0（release 42），Python 3.12.10。
- 证据：仓内紧凑摘录 `live/summary.json` 与 `live/concise.md`；原始大文件保留在本机 `build/evidence_0490/phase_a.json`、`phase_b.json`、`phase_c.json`、`phase_c_continue.json`（不随源码包发布）。下表引用 job ID 与关键数值。源码指纹与提交见各报告 `source` 字段；本轮代码提交见下方“提交”。

## 逐项验收表

| 报告及章节 | 工作卡 | 基线表现 | 改动或处置 | 验收结果 | 证据 | 余项 |
| --- | --- | --- | --- | --- | --- | --- |
| R1 §一–§六 Windows 全量单测临时目录清理 1 error | DEV-114 | 0.49.0 连续两轮全测均在 `test_plate_and_generic_submissions_share_one_reservation` 清理阶段报 error | 复用既有修复；逐字节归档；回填两次 run ID 与两条绿色 CI；保留清理断言，拒绝 `ignore_cleanup_errors=True` | PASS | run `a900429906df4727aa90e6ef0506e6e1`、`e31d86e1378a4c4b9d6c8e2ec77cc0ed`；CI [46145094110](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46145094110)、[46149284693](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46149284693) | 杀软/索引器占用为报告推测，未作为根因 |
| R2 §1 装配顶层 counts / merged_counts / body_counts 假 0 | BUG-014 | 装配 `surfaces/edges/bodies=[]` 被 `len([])` 成 0，与 `has_solid=true`、面积 >0、29 组件矛盾 | 装配零件级计数输出 null + `counts_applicability=not_applicable_for_assembly`；`merged_counts`/`body_counts` null；`counts.components`、体积、面积保留；旧摘要读时规范化 | PASS（Creo 10） | 装配 `5e30cfef…`，refresh job `d03b329949b047169d261a0e762bccd8`；两实体、components=2、体积 24000 mm³、面积 7400 mm²；零计数零件 `cfb7e104…` 保持 0 且 `has_solid=false` | 外部 Creo 9 29 实例原案未在本机重放 |
| R2 §2 compact job 丢失 `surface_areas_available` | BUG-196 | P04 compact 缺标志，其他入口有 | 统一三态 `surface_areas_available`/`surface_areas_state`（complete/partial/unknown）；compact job、inspect compact、inspect full surfaces 同一规范化；旧摘要显式 unknown | PASS（Creo 10） | 零件 `a45953fa…`，refresh job `43745ecbb42e4e6b81e4f19e8ec5dcc2`；三入口均 `true/complete`，6 面面积 `[2000,2000,500,400,500,400]` 合计 5800 mm² | Creo 9 P04 历史作业不可重放 |
| R2 §3 只读回填后 snapshot.at 仍旧 | BUG-196 | `at` 只跟 `updated_at`，回填后无法判断实测时间 | `at/saved_at` 保持保存时间；新增 `measured_at` 与 `measured_at_source=save|refresh`；`refreshed_at` 保留 | PASS（Creo 10） | 同 job `4374…`：revision 1→1、part_file 与 SHA256 `4be1af9c…` 不变；`at=2026-11-28T15:34:47Z` 不变，`measured_at=refreshed_at=2026-11-28T15:35:29Z`，来源 refresh | 0.39.0 原模型复验仍在 BUG-196 范围 |
| R2 §4.1 更新提示版本对照 | DEV-102 / BUG-201 | 本地 0.49.0，远端可更新 0.50.1，提示明确 | 不新增代码；本轮发布 0.51.0 后 `creo_capabilities`/更新提示继续以 GitHub Release 为准 | PASS（语义核对） | `live/summary.json` 的 `capabilities` 段（版本 0.50.1、`update_check.status=up_to_date`）；发布 0.51.0 后远端更新提示应在下一轮复核 | WorkBuddy 黑盒未跑 |
| R2 §4.2 隐藏窗口超时提示 | BUG-193 | `hung_window_observed=true` 易被读成会话无响应 | 仅隐藏窗口超时时新增 `hung_window_note`，可见窗口信号仍单独表达 | PASS | `tests/unit/test_window_observations.py`；`creo_session_status` 回执 `live/summary.json` | Creo 9/12.4 未测 |
| R2 §4.3 / R3 §5 enabled 与 runtime_ready 并存 | BUG-201 / BUG-193 / DEV-102 | compact 只能说“已注册”，不能直接说“当前能否提交” | 新增 `runtime_callable`/`runtime_status` 与顶层 `runtime_callable_summary`（blocked_families、enabled_but_not_callable） | PASS | 单测 `test_capability_pages.py`/`test_mcp_contract`；Creo 10 回调 ready 实机 compact：`runtime_callable_summary={status:ready, family_count:41, callable_family_count:39, blocked_families:[]}`，`surface_loft`/`loft` 均 `runtime_callable=true, runtime_status=callable`；冷启动 not_loaded 由预检拒绝与 BUG-204 既有 `runtime_ready=false` 回执覆盖 | Creo 9/12.4 同字段未测 |
| R2 §5 Creo 9 depth2 与七个模型回填 | FEAT-093 / BUG-196 | 外部 0.49.0 报告已通过 | 按外部 0.49.0 历史证据登记，不替代本机 Creo 10 验收 | 已登记 | 原件 R2 §5；[FEAT-093](../../work-items/FEAT-093.md)、[BUG-196](../../work-items/BUG-196.md) | Creo 9 本机未测 |
| R2 §6 P04 面积超差 +1.07% | 无（几何存量） | `20535.512 vs 20317.9 mm²` | 单独保留，不并入本轮修复 | 保留 | 原件 R2 §6 | 几何精度另案 |
| R3 §1 端点焊接空转 | BUG-203 | 默认 weld 无有效接缝处理；显式 pairs 不可用 | 公开 `weld_pairs` 与内部 `weld_plan` 分离；默认 `endpoint_policy=weld + max_endpoint_move_mm=0.01` 提交前给出可执行诊断；显式 pairs 提交前拒绝；`snap_endpoints` 修复 | PASS（等价夹具） | 默认路径：`endpoint policy weld cannot regularise arc-arc seams … Use snap_endpoints=true with max_endpoint_move_mm`（`rejected_before_job=true`）；20 对显式 pairs：`weld_pairs is generated internally…`（无 job）；snap job `c086775f81804920b10917de847401f9`：40 弧 10 轮廓、`snap_applied_pairs=40`、`welded_pairs=0`、体积 `184.9801642 mm³`（基准 184.9803）、saved/reload true | 缺外部 `scripts/gear10.json`，外部原案未验；等价夹具已通过 |
| R3 §2 Creo 10 曲面放样不可用 | BUG-205 / BUG-193 / FEAT-094 | `element_tree` 在 release 42 失败；无开箱 `resident_panel` 路径 | `element_tree`（含 `accept_unverified_completion=true`）创建 job 前拒绝并给可行入口；回调加载后 `resident_panel` 可用 | PASS | 预检拒绝；最小 loft job `57a2d98376bf4bb28c15c0755bde723b`（体积 5131.268 mm³，saved/reload true）；100 mm² 曲面 job `8a8d186a6fe040748060acbb08ba09ba`（`surface_area_mm2=100.0`，`has_solid=false`，saved/reload true）；同 model 追加 loft job `1ff9b0f81742475cbdea47d63333b072`（revision 3→4，两特征均在，saved/reload true） | Creo 9/12.4 |
| R3 §3 放样种子仅 2–6 段 | BUG-206 / FEAT-094 | 默认库 2/straight；缺 5/straight、7/straight | 默认 2/straight 新建；缺组合创建 job 前报告；保留 `new_part_only` 与 2–20 显式入口；7 段内置种子列新功能范围 | PASS（7 段为未交付范围） | `creo_list_seeds`：9 组合、`target_scope=new_part_only`、`explicit_seed_section_range=[2,20]`、缺 `5/straight`；默认 2/straight job `1a53bfc709324d58b48139e0b3a7b75e`，体积 `5131.268 mm³`、saved/reload true；5 与 7 段均在创建 job 前拒绝并列出已安装组合与显式种子入口 | 7 段内置种子与免回调曲面放样需另行开发 |
| R3 §4 回调探测失败连带普通建模 | BUG-204 | 报告称 `connection_failed` 后普通建模失效 | 实机区分两条件：仅 `not_loaded` 不影响普通拉伸；真实断连保留保护并补 `creo_startup_status(retry=true)` 指引 | PASS | `live/summary.json`：冷启动拉伸 `f94f7e89…` 成功；断连拒绝无 job；恢复后 `c13919e7…` 成功 | Creo 9/12.4 与 WorkBuddy 黑盒 |
| R3 §6 回归通过项 | FEAT-093 / BUG-194 | 体积/保存重载/双向深度等通过 | 无改动，按既有回归保留 | PASS | 既有单测与本轮实机保存重载 | Creo 9/12.4 |
| Windows 全量单测清理失败（跨版本） | DEV-114 | 见 R1 | 见 R1 | PASS | 见 R1 | 无 |

## 提交与门禁

- 归档与台账：`8e085831`（三份原件逐字节归档）、`cb05af2b`（实机验收与证据归档）。
- `BUG-014/BUG-196`：`2a7bdf36`，装配计数与回读口径修复 + `tests/unit/test_feedback0490_readback.py`。
- `BUG-204`：`b45cac26`，恢复提示 + `test_not_loaded_probe_records_a_connected_channel`。
- `BUG-201/BUG-193`：`752640d1`、`b4ec56a9`，`runtime_callable`/`runtime_status`、`hung_window_note` + 契约白名单。
- 本机候选工作树（`dirty=true`，HEAD=`cb05af2b`）：`tools/test_unit.py` 全量通过（4,626 项，6 跳过，0 失败，0 错误，`run_id=97d51c269afa48adb769c0d284bc122f`、`source_fingerprint=aff9e0cd1aa6c24a22c16d9f18499f7cab3fe1ec32f2a9d4bbeb5090c5581520`）；`tools/dev_check.py --skip-unit` 退出码 0（0 lint / 0 unformatted、71 个 C++ 与 619 个 Python 文件、3/3 离线验收、`checked_source_sha256=880fac8ecc35b3a3dc25301ecd3333803791dc2b2992595ec003bce5e234a98e`）。
- 发布与远端：Release `461711257`（`v0.51.0`，主干提交 `e60aaa9c619dd6304e2923b1d24d42547049628f`，标签对象 `15efeff78a06d28aaa0a428979d81a2f19c300a3`），四附件 `state=uploaded`，`tools/check_release_assets.py --tag v0.51.0` 退出码 0（sidecar 与 ZIP 一致、Release body 自证通过）；托管 Windows CI 运行 `46166950303` 通过。
- 发布流程、源码包与远端核对见 [RELEASE-0.51.0.md](RELEASE-0.51.0.md)。

## 未验与保留

- Creo 9 / Creo 12.4 实机、WorkBuddy 黑盒：未在本轮执行，保留在对应工作卡。
- 外部 `scripts/gear10.json` 原案：文件缺失，焊接以 40 弧等价夹具验收，外部原案未验。
- P04 面积超差：几何存量，单独保留。
