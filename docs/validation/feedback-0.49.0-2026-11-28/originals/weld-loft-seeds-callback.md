# MCP_CREO_MechDog 0.49.0 验收问题汇总

## 0. 验收环境与版本口径

- 日期：2026-11-28
- 实际安装并实测版本：**0.49.0**
  - `creo_session_status.server_version = "0.49.0"`
  - `creo_capabilities.version = "0.49.0"` / `server_version = "0.49.0"`
  - `creo_session_status.connected = true`
  - `toolkit_code = 0`
  - `release_numeric = 42`，即 Creo Parametric 10.0.0.0
  - 单位：mm
- 服务公告：`creo_capabilities.update.status = update_available`，`latest_version = 0.50.0`。
  **0.50.0 本轮未安装、未实测，本文所有结论只针对 0.49.0。**
- 验收方式：只通过 MCP 新建临时托管零件做最小算例；没有引用工作空间外模型输入，没有导入实体，没有使用 Creo 原文件 / SolidWorks 原文件 / NX PRT / STEP / Parasolid / STL。
- 能力面：
  - `tool_count = 112`
  - `enabled_tool_count = 112`
  - 新增并实测：`extrude_two_sided_asymmetric = true`
  - 保留：`registered_but_unavailable_operations = ["sheetmetal_flange_profile", "sheetmetal_corner_relief", "sheetmetal_quilt_form", "surface_boundary_fill"]`
- 总体结论：
  - 0.49.0 确实带来了新能力：`depth2` 非对称双侧拉伸可用。
  - 0.45.1 的 `dimensioning:auto` 对圆弧 / B 样条草图硬拒回归，在本轮已修复。
  - 0.48.3 已反馈的 **端点焊接新字段空转、 Creo 10 曲面放样不可用、无回调放样种子只到 6 段** 三类问题，在 0.49.0 仍未修复。
  - 本轮另外观察到：`creo_callback_status` 的失败探测可能使建模通道 readiness 失效，必须 `creo_startup_status(retry=true)` 才能恢复。

---

## 1. P1：`endpoint_policy:"weld"` / `weld_pairs` 仍空转，真正可用的仍只有 `snap_endpoints`

### 1.1 复现

回归件仍为历史文件 `scripts/gear10.json`：40 段圆弧、10 个近闭合轮廓，最大端点簇扩散约 `8.21534266e-07 mm`。

| 调用方式 | 作业 ID | 结果 |
|---|---|---|
| 默认焊接策略 | `b84400ecb5ef4e3788086073c1796dee` | 失败：`ProFeatureWithoptionsCreate=-1`；10 contours / 40 entities / 0 open ends，但端点簇仍扩散 `8.21534266e-07 mm` |
| `endpoint_policy:"weld"`，`snap_endpoints:true`，`max_endpoint_move_mm:0.01` | `8624e49966684abfbcf96007c92f913d` | **成功**；V=`184.98029560513092 mm³`，保存并重载验证通过 |
| 显式传 20 对 `weld_pairs` | `fec4fa9db4b944aa8983c2ff32ff2c5f` | 失败；仍报同类端点焊接失败，显式 pair 没有生效 |

成功作业显示真正起作用的仍是 Python 请求改写，而非内核焊接：

- `endpoint_weld.applied_by = "python_request_rewrite"`
- `native_applied = false`
- `endpoint_weld_native.applied = false`
- `applied_pairs = 0`

### 1.2 问题

1. **`endpoint_policy:"weld"` 没有焊接 `8.2e-07 mm` 级圆弧端点。**它仍把未焊接的截面交给 `extrude`，结果失败；成功路径是 `snap_endpoints:true` 改写请求坐标。
2. **`weld_pairs` 作为公开输入字段仍空转。**显式传入按收据自身 pair 形状构造的 20 对后，作业仍失败。随版本附带的源码 `src/creo_mechdog/endpoint_welding.py` 中仍有：

   ```python
   operation["weld_pairs"] = receipt.get("weld_plan") or []
   ```

   即 `weld_pairs` 是服务端输出字段，但 public schema 暴露为可写输入；调用方传入后被覆盖，且没有“输入被忽略”的诊断。
3. **收据字段口径仍矛盾。**顶层 `endpoint_weld.applied` 与 `endpoint_weld_native.applied=false`、`applied_pairs=0` 并存；不读 `applied_by` 会误判为内核已焊接。

这已经是同一类问题在 0.48.3 → 0.49.0 的连续未修项，只是换新参数名后仍不可用。

### 1.3 影响与建议

- 影响：按字段名直觉选择 `endpoint_policy:"weld"` 的用户会得到失败作业；显式给出 `weld_pairs` 也不会生效，且没有诊断。
- 建议：
  1. 将 `weld_pairs` 从 public 输入 schema 移除，或明确标记 `output_only` / `ignored_on_input`；收到非空输入时直接报错说明会被覆盖。
  2. `endpoint_policy:"weld"` 若无法处理近容差端点，应在提交前明确拒绝，并在错误里直接建议 `snap_endpoints:true`。
  3. 统一 `endpoint_weld.applied` 与 `endpoint_weld_native.applied` 的口径，增加 `effective_method="python_request_rewrite"` / `"native_weld"`。
  4. 在工具说明中写清 `EXACT_TOLERANCE_MM=1e-09` 与诊断聚类阈值 `1e-04` 的差距，否则用户无法理解“诊断可焊、weld 却一对都不接受”。

---

## 2. P1：`surface_loft` 在 Creo 10 上仍无开箱可用路径，`accept_unverified_completion` 也救不了

### 2.1 实测

新建零件 `71c8ab98d5a64369acdfd6e127c4bc11`，两个 XY 开直线草图 `sl_a` / `sl_b`（`(0,0)→(10,0)`，z=0 与 z=10）。

调用：

```json
{
  "creation_route": "element_tree",
  "sections": ["sl_a", "sl_b"],
  "interpolation": "straight",
  "accept_unverified_completion": true
}
```

作业 `b724b561de894e9694c0ee0a490760fa` 失败。错误原文关键段：

> `surface_loft created the blend (create_code=0) but this Creo release refused its element tree (code -18), the redefine with the creation tree failed (code -1) and regeneration left feature_incomplete=true (SURFACE_LOFT_ACCEPT_INCOMPLETE); the retained feature owns no geometry and the job was rolled back; use the resident_panel route on this release`

- `rollback_status = succeeded`，没有留下曲面。
- `resident_panel` 路径仍依赖手工注册并启动 `blend_callback_protk.dat`。
- 0.49.0 capability 中：
  ```json
  "surface_loft": {
    "enabled": true,
    "runtime_ready": false,
    "runtime_admission": {
      "status": "not_ready",
      "element_tree_status": "known_release_extract_unsupported",
      "resident_panel_callback_readiness": "unknown"
    }
  }
  ```

### 2.2 问题与建议

0.49.0 保留了 `runtime_admission` / `runtime_ready=false`，比单纯 `enabled=true` 好，但工具本身仍不能在 Creo 10 上创建任何曲面：`element_tree` 被 `ProFeatureElemtreeExtract=-18` 卡死，`resident_panel` 需要手工 GUI 注册，`accept_unverified_completion` 也只留下 `feature_incomplete=true` 后回滚。

建议：

1. 在 `creo_surface_loft` 的 before-job 准入中，检测到 Creo 10 且 callback 未 ready 时直接拒绝，并给出可行路径，而不是占 native job 通道后回滚。
2. 提供类似 `creo_new_loft_part` 的 callback-free seed 路径；否则把 compact capability 页的 `surface_loft.enabled` 改为 `implemented_but_unavailable_on_this_release`。
3. 把 `accept_unverified_completion` 的警告置顶，避免客户端只看 `enabled=true` 就误判可用。

---

## 3. P2：`creo_new_loft_part` 仍只有 2–6 段种子；7–20 段是“接受参数但调用不了”

### 3.1 实测

提交 7 段 straight 的 `creo_new_loft_part`（`label = "seed_loft7_v049"`）被 before-job 直接拒绝：

> `No verified local seed matches 7 sections/straight. Installed choices: two_straight, two_smooth, five_smooth, three_straight, three_smooth, four_straight, four_smooth, six_straight, six_smooth.`

即 0.49.0 仍只提供 2/3/4/5/6 段种子（straight 与 smooth 各一套，共 9 个）。

工具说明/schema 仍写 `sections must contain 2 to 20 sketch ops` / `maxItems:20`。因此 7–20 段属于“参数合法但无可用实现”的区间。

### 3.2 问题与建议

- 建议把 schema 上限收敛到 `maxItems:6`，或在说明首句明示“默认种子只覆盖 2–6 段，7 段以上必须自带兼容 seed”。
- `creo_loft` 仍要求 resident Blend callback：
  ```json
  {
    "error": "BLEND_CALLBACK_SETUP_REQUIRED (before-job preflight)",
    "callback_free_route": "creo_new_loft_part"
  }
  ```
  但 `creo_new_loft_part` 只能新建零件，不能给已有零件追加放样。建议在 `callback_free_route` 里加 `scope: "new_part_only"`，避免用户误以为可以直接替换现有调用。

---

## 4. P2：`creo_callback_status` 探测失败后，建模通道 readiness 被连带失效

### 4.1 观察

本轮两次 `creo_callback_status` 均返回类似：

```json
{
  "readiness": "unknown",
  "reason": "connection_failed",
  "session": {
    "connected": false,
    "connection_state": "connection_failed",
    "toolkit_code": -4,
    "worker_exit_code": 20
  }
}
```

随后首次 `creo_execute_plan` 被拒：

> `Creo is not ready (timeout): Toolkit verification was invalidated by a subsequent failure; inspect channel_health and request explicit retry`

`creo_startup_status` 显示 `state = timeout`；调用 `creo_startup_status(retry=true)` 后恢复为 `state = ready`、`connected = true`，后续作业可正常提交。

### 4.2 问题与建议

- `creo_callback_status` 文档定位是只读探测，但其失败结果会让后续建模准入失效，且首次拒绝信息没有直接给出 `retry=true` 这个明确恢复动作。
- 建议：
  1. 让 callback 探测失败与 startup readiness 解耦；只读探测不应污染建模通道。
  2. 若必须失效，应在 `creo_execute_plan` 的拒绝信息中直接给出 `creo_startup_status(retry=true)` 恢复步骤。
  3. 在 `creo_callback_status` 输出中说明“本探测失败会使当前 verified startup 失效”，避免用户连续探测后作业被拒。

---

## 5. P3：能力页仍容易误导：`enabled=true` 与 `runtime_ready=false` 并存

- `surface_loft`、`loft` 在 compact capability 中都显示：
  - `enabled = true`
  - `runtime_ready = false`
- `registered_operations` 仍包含 4 个不可调用 operation；虽然有 `registered_but_unavailable_operations` 与 `operations_note`，但 `unavailable_tools`、`unavailable_operations`、`registered_but_unavailable_operations` 三套字段并存。
- 建议：
  1. compact 页增加顶层 `callable_now` 或 `runtime_callable` 汇总字段。
  2. 对 `surface_loft` / `loft` 这类“已注册但当前 release 不可用”的工具，使用独立状态枚举，而不是简单 `enabled=true`。
  3. 后续版本统一三套 unavailable 字段，减少客户端解析歧义。

---

## 6. 本轮回归通过 / 新增可用项

| 项目 | 证据 | 实测结论 |
|---|---|---|
| 新增 `depth2` 非对称双侧拉伸 | 作业 `26fe619f10e345519fb70fb7c3744748` | 10×10 矩形，`depth=3`、`depth2=2`、`mode=add`、`depth_type=blind`；V=`499.99999999999994 mm³`，bbox z=`[-2, 3]`；`extrude_depth.effective_total_depth_mm=5.0`。**真实可用。** |
| 0.45.1 `auto` 对圆弧草图硬拒 | 作业 `6e873f28626848f1b0c680b87a129319` | `solver.used="autodim"`、`tolerance_source="default_autodim"`、`enforced=false`；V=`78.53981633974482 mm³`，保存重载通过。**已修复。** |
| 0.45.1 `auto` 对 B 样条草图硬拒 | 作业 `5943adb7ddf14bff861a802bd9dece20` | `solver.used="autodim"`、`tolerance_source="default_autodim"`、`enforced=false`；V=`14.998842682678564 mm³`，保存重载通过。**已修复。** |
| `snap_endpoints:true` | 作业 `8624e49966684abfbcf96007c92f913d` | gear10 成功，V=`184.98029560513092 mm³`，保存重载通过。仍是近容差端点唯一可靠路径。 |
| `add_volume_check` | 0.48.3 最小回归，0.49.0 capability 保留 | 重复 add 10×10×5 实体，V 500→500、`material_delta=0`、`add_volume_check.status=passed`；0.49.0 未见倒退。 |
| `dimensioning:auto` 小圆圆心 | 0.48.3 最小回归，0.49.0 未见倒退 | 圆 `(0,-0.092)` R3 拉伸 2 mm，重心 y=`-0.09200000000000001`，圆心未被挪动。 |
| bbox 不含刀具/草图包络 | 本轮多个保存作业 | `bounding_box_source=solid_face_tessellation`，v0.44.0 的 bbox 失真未复现。 |

---

## 7. 建议优先级

1. **高**：修正 `endpoint_policy:"weld"` / `weld_pairs` 的输入输出口径；当前新增字段可用但无效，最易误导自动化脚本。
2. **高**：让 `surface_loft` 在 Creo 10 上至少有一条不依赖手工 callback 的可用路径；否则 compact 页不要显示 `enabled=true`。
3. **中**：把 `creo_new_loft_part` 的 `maxItems` 从 20 收敛到实际种子能力 6，并在 `callback_free_route` 标注 `new_part_only`。
4. **中**：让 callback 只读探测失败不再污染 startup readiness，或至少在拒绝信息中直接给出恢复动作。
5. **低**：统一 unavailable 字段口径，并在 compact 页增加 `runtime_callable` 汇总。

---

## 8. 附：本轮主要作业 ID

- `b84400ecb5ef4e3788086073c1796dee` — gear10 默认端点焊接策略，失败
- `8624e49966684abfbcf96007c92f913d` — gear10 `snap_endpoints:true`，成功
- `fec4fa9db4b944aa8983c2ff32ff2c5f` — gear10 显式 `weld_pairs`，失败
- `26fe619f10e345519fb70fb7c3744748` — `depth2` 非对称双侧拉伸，成功
- `b724b561de894e9694c0ee0a490760fa` — `surface_loft` element_tree，失败
- `6e873f28626848f1b0c680b87a129319` — 圆弧草图 `dimensioning:auto`，成功
- `5943adb7ddf14bff861a802bd9dece20` — B 样条草图 `dimensioning:auto`，成功

> 再次说明：0.49.0 服务公告 0.50.0 可用，但本轮没有安装或实测 0.50.0；不要把本文结论直接套用到 0.50.0。
