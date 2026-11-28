# MCP_CREO_MechDog 问题反馈（Creo 9.0.0.0 / MCP 0.49.0）

- 反馈日期：2026-11-28
- MCP 版本：**0.49.0**（`creo_server_info.version`，公开工具 112，`server_name=MCP_CREO_MechDog`；本地 `version.py` 亦为 0.49.0）
- 目标 CAD：Creo 9.0.0.0（`release_numeric = 41`）
- 验收对象：2026-11-23 由 MCP 0.39.0 重建的「直列四缸发动机曲柄活塞机构」= 6 零件 + 1 个 29 实例装配体
- 验收方式：**全程黑盒、只读为主**（`creo_inspect_model` + `creo_refresh_model(write_back_snapshot=True)`），另建临时件复现 0.49.0 新能力 `depth2`
- 核心结论：**上轮头号反馈已真正修复且在 Creo 9 生效；成果几何逐位保留。但本轮发现装配体顶层计数输出"假 0"，以及两个回读口径不一致问题。**

---

## 1.（核心问题）装配体顶层 `counts` / `merged_counts` / `body_counts` 输出假 0，与自身其他字段自相矛盾

**严重度：中高。会直接误导自动化验收脚本把"装配体有 29 个实体、90 万 mm² 表面积"判成"0 面 0 边 0 body 的空模型"。**

### 现象（可复现）

对装配体 `assem2`（model_id `7e92ddb4e41142cd89bcc03529bdb2dd`）执行
`creo_inspect_model(model_id, detail="compact")` 或 `creo_refresh_model(...)` 后回读，同一份 `inspection` 里同时出现：

| 字段 | 值 |
|---|---|
| `has_solid` | `true` |
| `volume_mm3` | `5162334.064` |
| `total_surface_area_mm2` | `905372.068` |
| `components` | `29` |
| **`counts.surfaces`** | **`0`** |
| **`counts.edges`** | **`0`** |
| **`counts.bodies`** | **`0`** |
| **`merged_counts`** | `{surfaces:0, edges:0, cylindrical_face_groups:0, circular_edge_groups:0}` |
| **`body_counts`** | `null` |

而 `creo_inspect_model(detail="full", section="components")` 又能正确返回 29 条完整组件记录（含 label、变换矩阵、颜色、约束）。**同一份快照里，"有实体+有面积+29 组件"和"0 面 0 边"并存。**

### 为什么是问题而非设计

作者 0.48.1 的 BUG-196 说明写的是"装配体（`model_type == "assembly"`）**不生成**零件级 `merged_counts`，`model_summary()` 不再将装配缺失 `merged_counts` 误判为 `stale_fields`"。

- "不生成"的正确表达应是字段缺失（`null`）或带明确状态标记，而不是输出一组**看起来像实测结果的 0**。
- 0 是一个合法测量值，与"未测量/不适用"在语义上完全不同。下游脚本若做 `if counts.surfaces==0: fail` 之类的硬闸，会把一个健康装配误杀。
- `total_surface_area_mm2` 是靠 tessellated solid union 实测出来的（有真实 `basis`/`query_code=0`），证明内核确实拿到了面片；同一路径下 surfaces 却记 0，属于**同一 inspection 内部口径不一致**。

### 复现步骤

1. `creo_refresh_model(model_id="7e92ddb4e41142cd89bcc03529bdb2dd", write_back_snapshot=True)` → job `1803d370605e4440863cbd4a5b2d1ddc`
2. `creo_inspect_model(model_id, detail="compact")` → 观察 `inspection.counts` 与 `inspection.total_surface_area_mm2` 矛盾
3. `creo_inspect_model(model_id, detail="full", section="components", limit=5)` → `total_count=29`，证明组件确实存在

### 建议

1. 装配体的 `counts.surfaces/edges/bodies` 与 `merged_counts` 改为 `null`，并新增 `counts_applicability: "not_applicable_for_assembly"` 或 `state: "not_measured"`，与真实的 0 区分。
2. 或者真正测量装配体的面/边总数（各组件累加或装配级 tessellation），给出非 0 值。
3. `body_counts` 为 `null` 时同样给一个 `reason`，避免被解读为"查询失败"。
4. `counts_convention` 的说明里补一句"装配体 counts 为不适用"，并同步到 `creo_capabilities` 文档。

---

## 2.（口径不一致）`get_job(detail="compact", sections=["inspection_summary"])` 丢失 `surface_areas_available` 标记

### 现象

对 P04 连杆盖回填后：

| 入口 | `surface_areas_available` |
|---|---|
| `creo_get_job(job_id="725612a0…", detail="compact", sections=["inspection_summary"])` 的 `result.inspection_summary` | **缺失** |
| `creo_inspect_model(model_id, detail="full", section="surfaces")` 的 `inspection` | `true`，且每条 `surfaces[].area_mm2` 齐全 |

P01/P02/P03/P05/P06 的 live job 结果里都有该标记，唯独 P04 的 compact 回执缺；但 P04 的面面积实测是成功的（`total_surface_area_mm2=20535.512`）。

### 影响

0.48.1 专门新增 `surface_areas_available` 用于判定分拆快照是否过期。compact 回执偶发缺失它，会让"从 job 结果判断是否可读逐面面积"的自动化逻辑失效——这正是上轮反馈建议的绕行路径（`refresh → get_job(full)`）。

### 建议

让 `compact_job` 的 `inspection_summary` 与 `inspect_model.inspection` 共用同一序列化函数，保证字段集合一致；至少把 `surface_areas_available` 列入受保护键（与 `snapshot_write_back` 同样处理）。

---

## 3.（口径不一致）`snapshot.at` 在只读回填后仍是旧时间戳

### 现象

P01 回填前后对比：

| 字段 | 回填前 | 回填后 |
|---|---|---|
| `snapshot.source` | `saved_verified` | `refresh_verified` |
| `snapshot.at` | `2026-11-23T15:29:07` | **`2026-11-23T15:29:07`（未变）** |
| `snapshot.refreshed_at` | 无 | `2026-11-28T10:49:46` |
| `updated_at` | `2026-11-23T15:29:07` | 未变 |

`.prt` 文件哈希 `d61c4767…` 前后一致，未产生 `.prt.7`——**保持 revision 和文件字节不变的承诺兑现了，这点值得肯定**。但 `snapshot.at` 仍指向 3 天前，若下游按 `snapshot.at` 判断数据新鲜度，会误认为这份快照仍是旧的。

### 建议

回填后把 `snapshot.at` 更新为 `refreshed_at`（或明确区分 `at=原始保存时间`、`measured_at=实测时间`、`refreshed_at=回填时间` 三个字段并在文档中说明，不要只加一个隐藏的 `refreshed_at`）。

---

## 4.（小问题集合）

| # | 问题 | 复现 | 建议 |
|---|---|---|---|
| 4.1 | 能力回执 `update.latest_version=0.50.0` 但本地 `version.py=0.49.0`、无 `RELEASE_NOTES_0.50.0.md` | `creo_capabilities(detail="compact")` 的 `update` 块；`from_cache=true` | advisory 属预期，但 `is_prerelease=false` 且无本地发布说明时，建议标明"远端存在、本地未安装"，避免与"已更新"混淆 |
| 4.2 | `creo_session_status` 显示 `parametric.exe` `hung_window_observed=true`（但 `visible_hung_window_observed=false`、`hung_implies_modal=false`），本次全部 8 个作业均成功 | session_status 的 `creo_process_snapshot` | 该信号含义不够直观，建议在 `hung_window_observed` 旁补一句"隐藏窗口的消息超时不代表会话无响应" |
| 4.3 | `creo_capabilities` 中 `surface_loft.kernel_completion="unknown"` 但 `families.surface_loft.runtime_ready=true`、`loft` 却 `runtime_ready=false`（callback 未加载） | capabilities compact + session_status 对照 | 0.49.0 BUG-201 声称统一 `direct_blend_callback.readiness` 与 `families.loft` 口径；`surface_loft` 的 `unknown` 与 `runtime_ready=true` 仍存在观感冲突，建议统一为明确枚举 |

---

## 5. 上轮（0.47.0）反馈的修复核对 —— 已在 Creo 9 实测

| 上轮问题 | 作者修复版本 | 本次 Creo 9 实测 |
|---|---|---|
| ①（核心）新验收字段对历史模型不可见 | 0.48.0 `write_back_snapshot`（BUG-196） | **通过**：7 个模型全部回填成功，`inspect_model` 直接读到 `total_surface_area_mm2`/`bounding_box_mm`/`merged_counts`/逐面 `area_mm2`；revision 与文件哈希未变。另 `stale_fields`+`refresh_hint` 提示正确显示 |
| ②慢速绕行路径不在文档里 | 0.47.0+ `get_job(compact, sections=["inspection_summary"])` | **通过**：本次 P02–P06 均用该路径拿到面积（见问题 2 的字段缺失例外） |
| ③装配包围盒口径差 11mm | 0.48.0 `basis="tessellated_solid_union"`（BUG-197） | **通过**：`bounding_box_status.basis` 明确给出，可解释与"紧包络"的口径差 |
| ④`query_code` 恒 null | 0.48.0 真实整型 `query_code`（BUG-197） | **通过**：7 个模型 `volume_query_code=0`、`bounding_box_status.query_code=0`、`units_query_code=0` |
| ⑤`tolerance_mm` 示例缺失 | 0.48.0 补 `full_circle`/`tolerance_mm` 示例 | **通过**：工具说明已含可复制示例；本次未再触发漏参 |
| ⑥`compact` 省略 `inspection_summary` | 0.48.0 `compact_job` 自动填充 | **基本通过**，但有字段缺失例外（见问题 2） |
| ⑦健康状态未拆分 | 0.48.0 `connection_health`/`save_verification_health`（BUG-197） | **通过**：`session_health` 三个字段独立给出，不再误读为连接不可靠 |
| ⑧`full_circle` 整圆边选择 | 0.41.0（上轮已验） | 本轮未重复；上轮 Creo 9 已通过 |
| ⑨面积闸检出 P04 超差 | 属既有几何问题，非 MCP | 本次仍为 **20535.512 vs 20317.9（+1.07%）超闸**，未修 |

### 0.49.0 本版新能力（Creo 9 实测）

| 能力 | 说明 | 本次实测 |
|---|---|---|
| `depth2` 双向不等深拉伸（FEAT-093） | 作者标注 Creo 10 验、Creo 9 未测 | **通过**：20×20 矩形，正向 20 + 反向 5，`effective_depth2_mm=5`、`effective_total_depth_mm=25`、V=10000、Z 包围盒 −5→20，回读与特征树一致 |

> 值得肯定：`write_back_snapshot` 这个上轮的核心诉求，作者修得干净——只读、不升 revision、不改文件字节，且在作者明确标注"Creo 9 未验"的情况下，本机实测全部成功。本轮的三个问题是"回读口径"层面的收尾，不是修复本身失败。

---

## 6. 成果验收结论（0.49.0 复核，几何全部保留）

| 零件 | V 实测 | ΔV | A 实测 (mm²) | ΔA | merged 面/边 | rev | 文件未改 |
|---|---|---|---|---|---|---|---|
| P01 活塞 | 155836.183 | +0.0296% | 58171.597 | +0.0009% ✓ | 29/94 | 5 | ✓ |
| P02 曲轴 | 3221838.491 | +0.0040% | 352028.184 | +0.0052% | 105/218 | 8 | ✓ |
| P03 活塞环 | 3323.177 | −0.0001% | 3761.115 | n/a | 4/8 | 5 | ✓ |
| P04 连杆盖 | 120952.351 | −0.0542% | **20535.512 超闸** | **+1.07%** | 16/46 | 2 | ✓ |
| P05 活塞销 | 73168.175 | −0.00003% | 10242.560 | n/a | 7/10 | 3 | ✓ |
| P06 连杆 | 125197.655 | −2.83%※ | 38102.959 | n/a | 35/109 | 6 | ✓ |
| 装配 29 实例 | 5162334.064 | ≈0 | 905372.068 | — | **假 0（问题 1）** | 4 | ✓ |

> ※ P06 的 −2.83% 含 TXT 自身登记的 D056 不闭合，以及早期"10 处 R3 只做出 4 处"的既有缺口；与本次 0.49.0 升级无关。

- 7 个模型（6 件 + 装配）在 0.49.0 下全部 `status=ready`、`healthy=true`、`has_solid=true`，刷新作业全部 `succeeded`，无恢复需要。
- 6 类零件的彩色外观（银白/钢蓝/近黑/橙铜/金黄/灰绿）在多次 refresh 后仍保留，装配 `components` 段 RGB 回读正确。
- 只读回填（`write_back_snapshot=True`）对 7 个模型全部 `applied=true`，revision 与 `.prt`/`.asm` 文件字节均未变。

---

## 7. 给作者的一句话总结

> `write_back_snapshot` 修得干净，Creo 9 实测全通过；`depth2` 也可用。但装配体的 `counts`/`merged_counts` 在"不生成零件级计数"时输出了**假 0**而非 `null`/`not_applicable`，与 `has_solid=true`、90 万 mm² 表面积自相矛盾——请把"未测量"和"测量为 0"在回执里区分开；另外 compact job 回执与 inspect 回执的字段集合（如 `surface_areas_available`）需要对齐。
