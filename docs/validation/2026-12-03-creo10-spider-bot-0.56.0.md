# 2026-12-03 CREO 10.0.0.0 / MCP_CREO_MechDog 0.56.0 — 坐标模式 1e-5 默认硬拒、闭环多弧圆心漂移 0.126 mm、插值样条不可坐标标注，共 6 项

> 验收对象：`MCP_CREO_MechDog 0.56.0`（`creo_capabilities.version = 0.56.0`，`creo_release_numeric = 42` = Creo Parametric 10.0.0.0）
> 唯一几何源：`四足行走机构Spider_Bot_v1_跨软件三维建模自然语言说明_v2.0.txt`
> `sha256 = f58612b701d30fb7492170b5636b212777a75122745c5ea9f4537ed82ad7896b`
> 建模过程只调用 `MCP_CREO_MechDog`；未导入任何实体，未引用工作空间外的 CREO / SolidWorks / NX / STEP / Parasolid / STL / 原代码
> 本轮 17 个作业、11 件零件 + 1 个总装（38 实例）全部在 0.56.0 下建模；用到 `creo_execute_plan`（plan_file 通道）、`creo_get_job`、`creo_inspect_model`、`creo_export_model`

---

## 0 结论摘要

**0.56.0 的「plan_file + 坐标草图 + 盲孔拉伸」通道整体可用且精度很好**：11 件平板件一次成环率 11/11（其中 122 实体的 P01 一次成型、`contour_count = 29` 与源件顶面环数 29 逐位相同），面数与源件 **11/11 逐件相同**，体积偏差 9 件 ≤0.0085%，P01/P02 为 +0.155%/+0.2207%（与 TXT 附录 G 里 SolidWorks 同源实建的 +0.155%/+0.219% 一致，属样条插值方法固有偏差）。总装用一个 plan 提交 38 个 `assemble_component` 全部成功，`transform` 逐位落位，质心对源件差 **0.0029 mm**、体积 +0.0404%。

**但草图求解这一层在真实 TXT 数据上仍有 3 个会直接卡住交付的问题**，且都是「几何本身没错、错在求解器默认策略」：

| # | 级别 | 问题 | 本轮后果 |
|---|---|---|---|
| 1 | **P1** | `dimensioning="coordinates"` 默认 `1e-5 mm` 硬拒，而 Creo 自身坐标标注把圆弧量化到 1e-4 量级 | P10 首次构建直接失败（偏差 7.3e-5 mm，比头发丝细 1000 倍），必须显式传 `geometry_tolerance_mm` 才能过 |
| 2 | **P1** | 闭环多弧轮廓：坐标模式把**圆心**搬动最多 0.126 mm（真实形状改变），且无「关推断」开关；`autodim` 下同一件放大到 0.329 mm 仍判 `succeeded` | P11 足端 −0.235%（autodim 版 +1.03%），R107/R70 双弧弯钩是最显眼辨识特征，只能带着偏差交付 |
| 3 | **P2** | 插值样条 `spline` 不支持坐标标注（只有 `b_spline` 支持），但工具文档又推荐 `spline` 做「按点序插值」 | P01/P02/P08 三件被迫走 `autodim`，失去 1e-5/1e-3 的容差闸门 |
| 4 | **P2** | 圆弧「端点严格共点、但自身非严格圆」（r1−r2 ≈ 2 µm）被预检判「开口」，而同一条报错建议的 `weld` 在同一条报错里被自己否掉 | P11 首次提交即被拒，用户只能自己在客户端把圆心重投影到弦的垂直平分线上 |
| 5 | **P2** | 被取代的 managed model 无法删除 / 归档 / 重命名 | P11 试错 3 次留下 `p11_foot_tip`（+1.03%，差）与 `p11_foot_tip_b`（−0.235%，采用）两个模型，模型库里无法清理 |
| 6 | **P3** | 组件读回分页过碎（38 组件 = 3 页 × ~30 KB）；`creo_get_job(detail=compact, sections=[...])` 仍固定回传 `budgets`/`runner_identity`/`watch_files` | 38 实例的位姿核对只能抽样 14/38，无法一次拿全 |

净结果：**plan_file 通道与装配通道可以放心用；草图求解器在「真实 6 位小数 + 多弧闭环」这个组合上仍不可放心用。**

---

## 1【P1】坐标模式默认 `1e-5 mm` 硬拒，真实 6 位小数 TXT 数据必然触发

### 1.1 现象

`p10_servo_arm` 首次提交（job `4556c3b088a2481eb07b12c7d56a2a69`）在 `execute_sketch` 阶段整单失败：

```text
Coordinate dimensioning changed the supplied geometry; maximum deviation mm=0.000073;
shifted_sample=[{"axis":0,"entity":"s006","moved_mm":1.97e-06,"point":"end"},
                {"axis":1,"entity":"s006","moved_mm":7.279742392540811e-05,"point":"end"},
                {"axis":0,"entity":"s007","moved_mm":1.97e-06,"point":"end"}]
```

注意偏移点在**直线端点** `s006`/`s007`，不在圆弧上：这是 Creo 把圆心/半径/角度按坐标标注量化后，直线端点被带着走 7.3e-5 mm。TXT 的坐标本来就只给到 6 位小数（0.001 mm 量级），这类量化无法避免。

同批 11 件里只有 P10 触发，说明是「该件的圆弧半径与端点不自洽量恰好超过 1e-5」的偶发性，而非个例——**今天不炸不代表明天不炸**。

### 1.2 与上一轮反馈的关系

这个问题在 `0.45.1` 反馈文档（`2026-11-26CREO10.0.0.0-0.45.1-坐标求解器改判致B样条与圆弧草图默认硬拒…`）里已作为 **P1 新增回归** 报过一次，当时给的证据是 `max_deviation_mm = 0.00120867` 与 `9.8745877e-05`。0.56.0 的错误消息已经补上了自助出口（"Pass dimensioning='autodim' … or geometry_tolerance_mm=<cap>"），**但默认阈值仍是 1e-5，回归本身没有修**。

### 1.3 建议

1. 默认验收阈值改为与几何尺度挂钩：`max(1e-5, 1e-3 × 草图包围盒对角线)`，本项目 P10 的包围盒对角线约 52 mm → 阈值 5.2e-2，7.3e-5 一次通过；真正的形状错误（≥0.05 mm）仍会被拦。
2. 或至少：`coordinates` 模式下偏差落在 `[1e-5, 1e-3]` 时，**不失败**而是 `succeeded + exceeds_warning=true + accepted_by_request=false`（与 `autodim` 的现有语义对齐），把「硬拒」留给 >1e-3 的真错。
3. 报错里直接给出建议值（"your bbox diagonal is 52 mm, try geometry_tolerance_mm=0.05"），现在只给方法不给数。

---

## 2【P1】闭环多弧轮廓：圆心被搬动 0.126 mm，且无「关推断」开关

### 2.1 现象（同一份输入，两种参数化，结果逐位相同）

P11 足端只有 6 段圆弧 + 1 条构造线 + 2 个 Ø3 孔，源数据端点**严格共点**（6 位小数完全相等）。我先在客户端把每个圆心重投影到自身弦的垂直平分线上（半径取两端距离均值，圆心位移 ≤1.16 µm，属纯数值自洽化），保证「每段弧严格穿过自身两个端点」，因此 6 段弧的 6 个接缝**精确闭合**（预检 `open_contour_count = 0`）。

随后两轮提交，参数化不同：

| 轮次 | 提交形式 | job | `solver.used` | 结果 |
|---|---|---|---|---|
| A | `center + radius + start + end + dir` | `93675bed780f4948abb3ad1ae3af83f8` | coordinates | 失败（0.125985 mm，>1e-3 上限） |
| B | `center + radius + start_angle + sweep_deg` | 同 A | coordinates | **逐位相同的 0.125985 mm** |
| C | 同上，`geometry_tolerance_mm=0.2` | `39c5120983d545bbb134b4f62519aa54` | coordinates | 成功，但圆心被动过 |
| D | 同一份实体，`dimensioning="autodim"` | `995aaaebfe524658bccecce0959b4ee2` | autodim | 成功，偏差 **0.329 mm**，体积 **+1.03%** |

C 轮的 `geometry_deviation.sample`（真实证据，非我推算）：

```text
s003 (R107)  center requested (7.740695, -101.892013)  actual (7.693632, -101.892013)  delta (-0.047063, 0)   偏差 0.047063 mm
s004 (R70)   center requested (-2.232842, -49.218998)  actual (-2.211824, -49.218998)  delta (+0.021018, 0)   偏差 0.046060 mm
s005 (R10)   center requested (-41.760237, 3.892988)   actual (-41.802305, 3.774235)   delta (-0.042068, -0.118754) 偏差 0.125985 mm
s006 (R2)    center requested (-49.954008, -0.107522)  actual (-49.975674, -0.127907)  delta (-0.021667, -0.020385) 偏差 0.029745 mm
s001/s002/s007/h01/h02                                                    偏差 0.000（逐位）
```

要点三条：

1. **不是输入的锅**。A 与 B 只换了圆弧的参数化写法（端点 vs 角度+扫掠），`max_deviation_mm` 与四个 `delta` **逐位相同**（0.125985…、0.04706254234216534…），说明 Creo 收到的几何一致，位移发生在草图求解阶段。
2. **不是量化的锅**。量化是 1e-4 量级，这里是 1.26e-1，差三个数量级。
3. **是真实形状改变**。两段大弧（R107、R70）的圆心同时沿 u 平移 ~0.047 mm、小弧 R10 平移 0.126 mm，体积因此 −0.235%（体积/板厚 = 面积，换算下来平均线宽变化 0.03 mm）。对一个「R107/R70 半径与圆心必须保留、不得近似」的辨识特征，这个位移是必须报出来的，0.56.0 也确实**诚实报出来了**（`exceeds_warning`、`max_deviation_mm` 都在），这点值得肯定——问题是没有**处置手段**。

### 2.2 为什么会被搬动

6 段弧两两共点构成闭环，Creo 草图默认会推断「重合/相切」约束；再叠加坐标标注把圆心 (u,v) 与半径都写成驱动尺寸，系统就成了超定，求解器只能最小二乘地挪圆心。求解器里有 `retry_without_inference` 阶段，但它在本次两轮里都是 `null`（没有触发）——因为特征**成功了**（静默形变），没有失败可触发重试。

### 2.3 建议

1. **加显式开关**：`inference: false`（或 `constraint_inference: "off"` / `allow_inference: false`），让「坐标标注 + 无推断」这条纯参数化路径可用。这是最小改动、收益最大的一条。
2. **坐标模式下对圆弧走解析构造**：已知两端点 + 半径时圆心只有 2 个解，取离给定圆心近的那个直接落位，不进入约束求解；圆→弧的接缝再单独求交。这类「完全由坐标确定」的实体本来不需要求解器。
3. **`autodim` 也要有闸门**：D 轮偏差 0.329 mm、体积 +1.03% 却是 `succeeded`、`exceeds_warning=true` 但不阻断。建议 `exceeds_warning=true` 且偏差 > 用户给的上限时（或 >1e-2 的默认上限时）判失败，或至少在 `result.success` 旁给出 `geometry_rejected_recommended=true`，让上层能自动判废。
4. 若短期无法关推断：至少在 `geometry_deviation` 里给出 `recommendation`（例如「圆心位移 >0.05 mm，建议改用 conic 精确构造或拆弧」），现在只有数字。

---

## 3【P2】插值样条 `spline` 不支持坐标标注，被迫降到 `autodim`

### 3.1 现象

`p01_top_body_plate` 第一次提交（`dimensioning="coordinates"`）在**提交前**就被拒：

```text
operations[0]: Coordinate dimensioning supports line/centerline/rectangle/rounded_rectangle/
slot/polyline/circle/arc/ellipse/b_spline entities
```

即坐标模式只认 `b_spline`（精确 NURBS 控制多边形），不认 `spline`（`creo_create_sketch` 文档原文：`spline fits an interpolating curve through points`）。

但 TXT 附录 B 对 P01/P02 的 8 条样条给的恰恰是「控制多边形 + 按点序插值」的重建法，且 TXT 附录 G 第 5 轮用这个方法在 SolidWorks 下得到 +0.155%/+0.219%。也就是**文档推荐的实体类型，恰好是坐标模式不支持的那一个**。

### 3.2 后果

P01/P02/P08 三件只能改用 `autodim`，而 `autodim` 的容差语义是「默认 1e-3 只告警不阻断；显式给 `geometry_tolerance_mm` 才enforce」。这三件等于在**没有硬闸门**的情况下建成——P01/P02 结果很好（+0.155%/+0.2207%，`contour_count` 29/18 与源件环数逐位相同，面数 106/62 逐位相同），但这是运气与几何简单，不是机制保证。

### 3.3 建议

1. 坐标模式支持 `spline`：对插值点逐个做坐标标注（与 `polyline` 同类处理），这样「按点序插值」的零件也能吃 1e-5/1e-3 的硬闸门。
2. 若短期不支持：把报错改成可执行的建议（"this sketch contains an interpolating spline; use dimensioning='autodim' or replace it with b_spline"），并在 `creo_create_sketch` / `creo_execute_plan` 文档的 `dimensioning` 段落列出这张「实体 × 标注模式」支持矩阵——现在这张矩阵只藏在运行期报错里。

---

## 4【P2】圆弧「端点共点、自身微不圆」被预检判开口，报错自带的 `weld` 建议又被自己否掉

### 4.1 现象

P11 原始数据（未做任何客户端处理）第一次提交，被**提交前**预检拒掉：

```text
operations[1]: Solid extrude profile rejected: detected 2 closed contour(s), 4 open contour(s)
and 8 curve entities; [open] an open contour (endpoints are not closed within 0.0001 mm) (s001) near (-1.5, 51.39) mm.
… Remediation: set closure_tolerance_mm or merge the arcs into one polyline; snap_endpoints /
endpoint_policy=weld only helps when the joins named below are actually weldable …
For this profile: No candidate join exists inside the 1e-04 mm diagnostic scale,
so welding cannot close this profile: the contour is structurally open (missing edge) or
the seam is wider than the diagnostic scale.
```

根因是源数据自带的矛盾：6 段弧的**接点**严格共点（同一组 6 位小数），但每段弧自身不严格是圆——圆心到两端点的距离相差约 2 µm（例：s004 的 r1 = 70.478 vs r2 = 70.480）。于是「以起点定半径」再反算终点，就会与邻段端点差 2 µm > 1e-4，被判开口。

判定本身是**对的**（2 µm 确实超过 1e-4）；问题在两处体验：

1. 同一段报错先说「用 `snap_endpoints` / `weld`」，紧接着又说「本轮廓 weld 不可行」——用户拿不到任何可执行动作，只能自己回去改数据；
2. `closure_tolerance_mm` 默认 1e-4 对「100 mm 级零件 + 6 位小数数据」偏严：6 位小数的坐标本身就意味着 ±0.5 µm 的书写误差，2 µm 的弧不自洽完全在这个量级之上一点。

### 4.2 本轮处置（供作者参考是否产品化）

我在客户端把每段弧的圆心重投影到自身弦的垂直平分线上（半径取两端距离均值，取离原圆心近的那个解），圆心最大位移 1.16 µm，**接缝随即精确闭合**，后续 3 轮都能进到求解阶段。这就是一条「圆弧规范化（arc re-seating）」预处理。

### 4.3 建议

1. 提供一个可选的预处理开关：`normalize_arcs: true`（或 `arc_seat: "fit_endpoints"`），把「端点共点但弧不自洽」的圆弧自动重投影，并在回执里报 `arc_reseat.max_center_shift_mm`。这类数据在 TXT/IR 转出来的模型里非常普遍（本项目 11 件里就有 4 件命中）。
2. `closure_tolerance_mm` 默认值按草图尺度给（例如 `max(1e-4, 1e-5 × 对角线)`），或在预检失败时给出「检测到 2 µm 级弧不自洽，建议 normalize 或 closure_tolerance_mm=0.01」这种带数字的建议。
3. 报错文本里把「weld 不可行」与「可执行替代」分开写，不要在同一条里既推荐又否定。

---

## 5【P2】被取代的 managed model 无法删除 / 归档 / 重命名

### 5.1 现象

P11 在试错过程中产生过 3 个 managed model：

| model_name | 来源 job | 状态 | 体积 |
|---|---|---|---|
| `p11_foot_tip` | 预检失败 / 1e-5 硬拒两次均被清理 | 不存在 | — |
| `p11_foot_tip` | `995aaaeb…`（autodim） | **留在模型库** | 4409.221（+1.03%，差） |
| `p11_foot_tip_b` | `39c51209…`（coordinates） | 采用 | 4354.029（−0.235%） |

`creo_list_models` 里两个都在；`creo_erase_session_models` 明确只清会话、不删磁盘、且对 MCP-managed 模型要求走 `creo_reconcile_model`；`creo_reconcile_model` 只有 inspect/refresh 语义，没有 delete。于是模型库里永久留着一个同名近似的坏件，后续装配若按名字取件极易拿错（本次是靠 `source_model_id` 才没拿错）。

### 5.2 建议

提供 `creo_delete_model(model_id, confirm=true)`（或 `creo_reconcile_model(action="archive"/"delete")`），至少允许把 superseded 模型标记 `archived` 并从 `creo_list_models` 默认列表里隐藏。删除前照现有风格做证据校验（未保存修改、未被会话内其他模型引用、非当前装配 component 源）即可。

---

## 6【P3】组件读回分页过碎；compact 轮询仍固定回传大字段

### 6.1 现象

- 38 个实例的位姿核对：`creo_inspect_model(detail="full", section="components", limit=40)` 实际返回 `returned_count = 14`、`page_count = 14`（32 KiB 预算切页），每个组件对象约 2 KB（含 `appearance` 查询噪声、`initial_transform` 与 `transform` 两份完全相同的 4×4、`bindings`、`identity`…）。想逐实例核对 38 个变换要翻 3 页、每页 ~30 KB。
- 轮询：`creo_get_job(detail="compact", sections=["inspection_summary"])` 仍固定带回 `budgets`（含 `watch_files`、`timeout_source`）、`runner_identity`、`full_detail_hint`、`omitted_sections` 等；单个 part 作业约 3 KB，装配作业 8 KB。17 个作业串行轮询时这些字段占比过半。

### 6.2 建议

1. `components` 段提供精简字段集（只 `label`/`source_model_id`/`feature_id`/`transform`），或 `sections=["components.transforms"]` 之类的子块过滤；`initial_transform` 与 `transform` 相同时省略前者。
2. `creo_get_job(detail="compact")` 的 `budgets`/`runner_identity`/`watch_files` 改为仅在 `detail="full"` 或 `include=["budgets"]` 时返回；`omitted_sections` 在 `sections` 显式给出时可省。

---

## 7 正向证据（建议保留的既有能力）

1. **plan_file 通道对 122 实体草图一次成功**：P01 的 sketch 含 4 直边 + 8 样条 + 8 段 R2.45 端弧的长圆槽 + 8 个矩形开口 + 8 个四边形开口 + 4 个 8 段箭头形开口 + 12 个 Ø3.1/Ø3.2 孔 + 18 条构造线，`contour_count = 29`、`closed_contour_count = 29`、`open_contour_count = 0`，与源件顶面环数 29 逐位相同；`merged_counts.surfaces = 106` 与源件 106 面逐位相同。
2. **`geometry_deviation` 的诚实度**：P11 的 4 个圆心位移、P10 的 7.3e-5 端点位移都被逐一列出具名实体与分量，`sample` 可追溯。这是本轮能把问题定位到「求解器」而不是「我的输入」的唯一依据，很有价值。
3. **装配通道一次 38 个实例全部落位**：一个 plan 提交 38 个 `assemble_component`（`placement="fixed"` + 显式 `rotation_matrix`），`component_changes.total = 38`，`transform_source = component_to_assembly`，抽读 14 个组件的 9 项矩阵与输入差 ≤1e-12、平移差 ≤1e-6 mm；装配质心对源件差 0.0029 mm、体积 +0.0404%、表面积 +0.030%。另用「零件自身轮廓采样点 × 38 个实例矩阵求并集」独立复算包络，与 Creo 实测包络每轴差 ≤0.038 mm，说明 38 个位姿无一错位。
4. **`creo_export_model(format="jpeg")` 只读渲染**：不改 revision、`view_matrix_matches=true`、`window_matches_model=true`、`file_verified=true`，可直接当交付截图用。
5. **`mode="add"` 盲孔拉伸的 `add_volume_check`**：11 件全部 `status=passed`，`extrude_depth.effective_depth_mm` 与请求值逐位相同（2.4/2.7/2.75/2.8/2.9/3.0/3.2 七种板厚），没有出现「默认 1 mm」的静默兜底。
6. **提交前预检的价值**：P11 的开口轮廓、P01 的 `spline`+coordinates 组合，都在**创建模型之前**被拒（`terminal_effect = no_effect / new_model_cleanup_confirmed`），没有产生垃圾模型。这一层设计是对的，只是判据与建议需要按第 4 节调整。

---

## 8 复现清单

| 用途 | job_id | 结果 |
|---|---|---|
| P03 上枢轴板 | `00d44888dfcf4cefa51802f8024104d6` | 2366.184（+0.0002%） |
| P04 下枢轴板 | `91b1297700944ef7af6a326788fb97e7` | 2455.736（−0.0002%） |
| P07 腿部连接板 | `d302261c5a53493195d0166977df948a` | 833.669（+0.0020%） |
| P10 首次（失败） | `4556c3b088a2481eb07b12c7d56a2a69` | **1e-5 硬拒，dev 7.3e-5** |
| P10 通过 | `4a0bd8d68b764f1399dee65941122e43` | 1253.561（+0.0009%） |
| P11 预检拒 | （提交前拒绝，无 job） | **开口 + weld 不可行** |
| P11 1e-5 硬拒 | `d4a5e99352ed4c73a09c8b24f00b1d24` | **dev 0.126，>1e-3** |
| P11 换参数化 | `93675bed780f4948abb3ad1ae3af83f8` | **逐位相同 0.126** |
| P11 autodim | `995aaaebfe524658bccecce0959b4ee2` | 4409.221（**+1.03%**，dev 0.329） |
| P11 coordinates+0.2 | `39c5120983d545bbb134b4f62519aa54` | 4354.029（−0.235%，dev 0.126，采用） |
| P05 中间连杆 | `8ff5fa53c4fe4b8b81f2fbb7ff442eb8` | 2433.152（+0.0001%，46 面/132 边逐位同源） |
| P06 小腿足板 | `775fece7a09f433cacff38428a4a317c` | 1530.311（+0.0001%） |
| P09 舵机安装板 | `d5d123be7d044925a745b7988ddfeb3a` | 2111.351（+0.0001%） |
| P01 上机身板 | `62e20603060049b799f870d84760c501` | 29400.529（+0.155%，106 面同源） |
| P02 下机身板 | `b292307a65c642faaea354c22456d376` | 20802.837（+0.2207%，62 面同源） |
| P08 舵机固定板 | `66199a58b35f46058eb672ee4c3866ed` | 1070.049（−0.0085%，20 面同源） |
| 总装 38 实例 | `14be5ecb5d3746d2ab41ff24cc942cb5` | 123835.535（+0.0404%），质心 Δ0.0029 mm |
| 等轴测渲染 | `ef2bb86dec0a4075b708c42afde39301` | 1600×1200，`file_verified=true` |

模型 id：P01 `43da634aa616410c976ba2a8e45a7ae2`、P02 `c1207bcf61894ccdbe946461b98dc9dc`、P03 `b05e2f4bf7c94619ae8ddbb0c267be11`、P04 `46d37db2685c4bfb8442328ce1b8cc34`、P05 `648e1de7edf14efba197011233f8df98`、P06 `8b9900a3230146458dfa9221cd520415`、P07 `78cfcd3525d041789ba06818840ccd78`、P08 `cd26406b06c04d2292304556e1a037bc`、P09 `06d6689f414c4d1db02041926959a7c9`、P10 `28fb7f5d93d74de681eee37e597a02f5`、P11 `de1704b7b08442f6a5c36e351f8803ea`、总装 `e4e5ee048ce34ae7977921705f97c9bb`、P11 弃件 `e95498aa681845b19e21ba6822868fff`。
