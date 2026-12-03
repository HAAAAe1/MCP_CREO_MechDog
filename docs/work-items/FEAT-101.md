# FEAT-101：放样防扭与光顺（网格预检 / 面板方向控制 / 导线边 G1 / 原生树 G2）

类型：功能

优先级：P1

分类：**部分交付，剩余待规划**。0.53.0 交付 3A 网格预检与 3B 面板方向报告（合并提交 `4bc0b098`，实机 31/31 + 51/51）。3C 面板导线边 G1 原型未通过。0.58.0 交付离线网格预检、采样 G2 和接缝点自动配对。3D 原生树 G2 独立排期。

目标版本：0.53.0（3A/3B 已交付）；0.58.0（离线网格、G2 与接缝配对）；3D 未排期

来源与关联：用户任务 3。关联 [BUG-120](BUG-120.md)（`curve_fit_check` 仅报告）、[FEAT-065](FEAT-065.md)（元素树路线 `TAN_COND_TYPE`/`STRETCH` 写入，Creo 12.4 测得）、[FEAT-099](FEAT-099.md)（`creo_inspect_surface_quality` 接缝角度）、[FEAT-100](FEAT-100.md)（`creo_curve_from_points` 造不对称样条与点序反转导线）。实施计划：`.trae/documents/feat-101-loft-smoothness.md`。

分类依据：修改范围已明确，按用户确认拆为四个可分别交付的步骤，3A 直接开发；3B/3C 需先证明面板路线可行再开放能力；3D 需待支持元素树补全的宿主。

## 问题或目标

2026-12-03 在 G2 离线分支上登记 Bézier 接缝自动配对。验收覆盖等几何不同参数速度、无提示反向、真实间隙、局部覆盖、多解与原测量回执兼容，并通过 CLI、stdio MCP 和统一离线门禁。

2026-12-03 在已验收的 FEAT-099 G1 分支上补充双边采样 G2 离线检查。按共同切平面比较同站有向曲率，记录最差位置，验证平面/圆柱、等曲率、反向法向、混合方向及缺测。历史实机回执单列重放，宿主采集和建面单列验收。

2026-12-02 第二批从 `main@fd9035d4` 开发。在 FEAT-086 离线入口中按需检查快照里显式给出的截面和导线采样折线。用已知坐标核对唯一交点、漏交、多交、混序、反向、无法判定和缺少采样，使用真实 stdio 和统一离线门禁验收。结果仅描述提供的折线。相切施加及 CAD 曲面再生仍按目标宿主实测。

- **已证实现象**：`creo_surface_loft` 双向放样在导线漏交、多交、方向倒放时会扭转或失败，回执只有内核失败，AI 拿不到“该改哪条线”的信息。现有 `curve_fit_check`（BUG-120）只报告最小距离与方向，不阻断也不给出可操作建议。
- **已证实现象**：Creo 10（release 42）可用的 `resident_panel` 路线对 `boundary_conditions` 不做任何处理——用户请求 G1 时会悄悄得到自由边界曲面（现有 Creo 10 样件在放样、JOIN、重载都成功后测出接缝 22.4332°，见 `docs/validation/CREO10-PANEL-LOFT-JOIN-0.45.2-2026-11-26.md`）。
- **预期行为**：建面前按各路线允许的输入解析真实几何并做网格预检，每条导线是否与每个截面唯一相交、交点顺序是否一致，拒绝时返回具体导线、截面、建议反向的链；路线做不到的条件在提交前以 `capability_missing` 明确拒绝；已证实可行的面板功能按原型门控逐步开放。

## 范围

四个可分别交付的步骤，对外只保留 `creo_surface_loft` 一个工具：

1. **3A · 两条路线共用的建面前网格预检（本机交付）**
   - `native/loft_precheck.h`（Toolkit-free，`mechdog_loft_precheck`）：输入各曲线采样折线与容差；`count_crossings` 折线段–段最短距 ≤ tol 计相交；每对 (导线, 截面) 判 `missed`/`multi_crossing`/`ok`；每条导线按交点 `guide_t` 沿截面顺序的单调性判 `forward`/`reverse`/`mixed`；跨导线比较给出 `suggested_reverse`。第一版只处理开曲线，闭合曲线记 `closed_unchecked` 只报告不判定。
   - `panel_run.h` 在 `fit_diagnostics` 复用同一套采样，“漏过”结论用 `analyse_pair` golden 精修复核（≤ tol 记 `grazing=true` 计 1 次），阻断时在打开对话框前抛 `SURFACE_LOFT_PRECHECK_REJECTED`；`surface_loft.cpp` `generic_surface_loft` 解析完成后调用同一适配。
   - 阻断规则：`missed`/`multi_crossing`/`mixed` 阻断；`reversed` 经 3B 证实内核会自动对齐，只报告（`blocking=false`）并给出 `suggested_reverse` 供参考。
   - Python：`surface_ops.py` 透传 `failed_precheck`；`job_projection.py` 加 `precheck` 键（`findings[]`、`blocking`、`closed_unchecked[]`）；`operation_results.py` 读出；`server.py` 工具说明；`REFERENCE_SYNTAX.md` 新增“建面前网格预检”。不新增工具。
2. **3B · Creo 10 面板方向控制（原型门控）**：原型三步——稳定选中、读取方向（`ProCurveXyzdataEval` 与预检 forward/reverse 对照）、可复现反向。**已证实内核按截面顺序自行对齐反向导线（400 点 UV 栅格最大偏差 0.0 mm），按计划降为报告**：`reversed` 只报告不阻断，不开放 `auto_reverse`；样条存储方向随几何而非点序。找不到可回放的反向操作或无需纠正时停在原型（本次即后者）。
3. **3C · Creo 10 面板导线边 G1（最小原型门控）**：一张现有面的一条边作唯一导线边、2 截面、Constraints 页设“相切”，验证稳定选中与条件写入生效（接缝角度明显变化），再扩到两条导线边与首末截面边。实现 `constraints_tangent_macro`，回执 `boundary_conditions_applied[]` 与 `tan_cond_source="panel"`；`capabilities.py` 在 `surface_loft.routes.resident_panel` 下声明 `capabilities`（`precheck`/`auto_reverse`/`guide_tangent`）与 `unsupported`，请求路线做不到的条件在提交前被拒。**本次原型结论：本机无法录制 Constraints 页，`guide_tangent` 保持 `false`**（详见下方 3C 记录）。
4. **3D · 原生树扩展与 G2（独立排期）**：在 Creo 12.4 等宿主上验证链反向写入元素树、导线边 `TAN_COND`（条目 2/3）、`surface_curvature.cpp` 新增 `curvature_g2_block`（负例 = 平面 K=0 相切接圆柱 K=1/R，须判 G2 不通过）。本机不做实机，元素树路线能力在登记表中保持 `pending`。

不包含：新增队列（BUG-009）、WorkBuddy 黑盒、发版、闭合曲线与 `mixed` 顺序的自动翻转、新增 dry-run 工具、3B/3C 原型未通过前的能力开放。

## 验收标准

| 环境 / 用例 | 命令或操作 | 可判断的预期结果 |
| --- | --- | --- |
| Windows / 原生核心 | `tests/native/test_loft_precheck_core.cpp` | 干净/漏过/双交/mixed/反向/闭合各一，断言 `kind`、序号文案、`suggested_reverse` |
| Windows / Python | `tests/unit/test_loft_precheck_projection.py`、`tools/test_mcp.py --offline`、`tools/dev_check.py` | `precheck` 键投影、`failed_precheck` 透传、文档与台账计数全过，无新增诊断 |
| 本机 Creo 10 / 3A 正常组 | `tools/test_feat101_loft_smoothness.py --confirm-session-usable --step 3A` | 3 截面 + 2 导线不对称样条，面板建面成功，`precheck.findings` 为空，`saved_file_reloaded_and_verified=true` |
| 本机 Creo 10 / 3A 反向组 | 同上 | 一条导线点序反转 → 预检报 `reversed`（`blocking=false`）并指出该导线与 `suggested_reverse`；作业照常建面、`saved_file_reloaded_and_verified=true`，回执 `orders[]` 记该导线 `direction=reverse`、`section_order=[3,2,1]` |
| 本机 Creo 10 / 3A 漏交组 | 同上 | 指出导线/截面/最近距离，`isError=true`，模型不变 |
| 本机 Creo 10 / 3A 多交组 | 同上 | 指出相交次数与导线参数，`isError=true`，模型不变 |
| 本机 Creo 10 / 3B | 同上 `--step 3B` | 直线组：同一 40×40 矩形，导线 2 正向存储与反向存储各建一次，面在 400 点 UV 栅格、8 种朝向下最大偏差 ≤ 容差（`kernel_aligns_reversed_guide`）；样条组：基准 A 重复 5 次均 5 票 code 0 且面一致，点序反转的 B 存储方向与 A 相同、面偏差 ≤ 容差；两个 verdict 记录完整。判定不以宏成功或面积相同为依据 |
| 本机 Creo 10 / 3C | 原型：`build/probe_3c_refusal.py`（`creo_surface_loft` + `resident_panel` + `boundary_conditions`） | **本机不能做相切原型（Constraints 页无法录制/点击）**：面板请求带 `boundary_conditions` 在提交前被拒（`does not accept boundary_conditions …`），`refused=true`、`new_jobs=0`，面板未打开；`creo_capabilities` 声明 `guide_tangent=false` 并说明原因。接缝角度验收未做（该宿主元素树放样不可用，BUG-135） |
| Creo 12.4 / 3D | 对应实机测试 | 链反向与 `TAN_COND` 写入后几何正确、`curvature_g2_block` 负例判不通过、写后 G2 ≈ 0；保存重载通过。**本机无该宿主，独立排期，不在本卡当前验收内** |

原生 Creo 10 样件验收不以“宏执行成功/面积相同”作通过依据，须几何对照；证据标明实际环境。

## 实现与证据

### 2026-12-03 G2 接缝点自动配对

在 `codex/FEAT-101-seam-pairing` 上，调用者给出两张非有理双三次 Bézier 曲面片及相接的开放边。两条边分别按弧长取站，双向查找最近点，并核对两端覆盖、方向与点序。用每个配对点在两侧各自的参数求曲率；回执给出最大采样间隙和最差曲率站的模型坐标。[输入与回执示例](../REFERENCE_SYNTAX.md#双边接缝的采样-g2)

- 复现旧版误判时，将同一直边的 X 控制坐标从 `[0,1,2,3]` 改成 `[0,0.3,2.7,3]`，原有等参数检查仅测得 3/17 站，再反向仅测得 1/17 站。修复后，CLI 三组均测得 17/17 站，平面对平面均通过。平面对抛物柱面的三组均检出 0.05/mm 曲率跳变，在 0.001/mm 容差下均失败。变曲率样件调整间距或反向后的峰值都在模型 X = 1.5 mm。
- 端点重合但中段张开 0.375 mm、对侧多出 1 mm 的样件均失败。折返回走导致一处可配多个参数时返回 `incomplete`。独立核对用固定种子 31013 生成 192 条三维三次边，正反方向共 384 次投影；以 2048 段扫描和局部黄金分割求最短距离，和配对实现的最大差异为 1.52×10⁻¹² mm。数字与九组 CLI 回执保存在本机 `build/feat101_pairing_oracle.json`。
- Windows / Python 3.12.10 在干净提交 `3e403c8092ecb774f5aaf0cb0a4253597c44e844` 运行 `.venv/Scripts/python.exe tools/dev_check.py --work-item FEAT-101`。4867 项单测含 15 项跳过，0 失败、0 错误，三项离线验收通过。stdio MCP 入口直接核对反向非均匀控制点样件的配对方向、站数及曲率差。源码 SHA256 为 `afb91c06ac25489771dfb7956a2aad29c6f7258e833303edf727ee3f315ca667`，单测源码指纹为 `b74f3527374fe91e6ef6a91d4a0db81643fd1cb28603efdd2ebe056902d8ea75`。本机报告为 `build/feat101_pairing_development_check.json`、`build/feat101_pairing_unit_test_report.json`、`build/feat101_pairing_mcp_offline_test.json`。结论限于快照中的采样站。Creo 实机采集、原生建面与保存重载尚待单独验收。

### 2026-12-03 双边接缝 G2 离线检查

分支 `codex/FEAT-101-offline-seam-g2` 接续上一轮 G1 提交 `8799d468`。用双三次 Bézier 控制点解析求导，或读取同一接缝站已给出的一、二阶导数。输入曲率容差来自调用方，单位 1/mm。[使用示例及覆盖范围](../REFERENCE_SYNTAX.md#双边接缝的采样-g2)

- 平面与 R20 圆柱在接触母线的解析导数给出曲率差 0.05/mm。随附的平面与抛物柱面样例通过 CLI 和真实 stdio MCP 核验，17 站均相切，在 0.001/mm 容差下 G2 失败。将两片改为同曲率延续时最大差为 1.85×10⁻¹⁷/mm，通过；另一个变曲率样件将最大差定位在接缝中点。
- 对 240 对解析曲面局部导数改变 UV 方向、比例和斜度，用每站 8192 个切向的独立扫描核对最大曲率差。随机种子 31012，最大差异 6.51×10⁻⁸/mm 以内。四份历史原生回执中三份已有 G1 反例，贴合样件证据不足，四份均无可报告的曲率差。本机报告为 `build/feat101_g2_oracle.json`、`build/feat101_g2_replay.json`。
- 冻结受测提交 `3cc4b929009c048d531b834ebaa68152ae40716a`，`dirty=false`。Windows / Python 3.12.10 运行 `.venv/Scripts/python.exe tools/dev_check.py --work-item FEAT-101`，4862 项单测含 15 项跳过，失败 0、错误 0，三项离线验收通过。门禁源码 SHA256 为 `654632dbab9f07b862d8f4ad243bd0b087edbdee340a3de5146fd186cd4a229e`，单测源码指纹为 `f79b03134939fdb943da38bfc879b06901cc9822ed34a9546dc7ee8dec0265e7`。完整报告保存在 `build/feat101_g2_development_check.json` 与 `build/feat101_g2_unit_test_report.json`。本轮未连接 Creo，实机接缝导数采集、G2 边界约束施加及保存重载仍待宿主验证。

### 2026-12-03 · 第二批快照离线预检

本轮沿用 `creo_surface_loft(mode="preflight_references")` 与独立 JSON CLI。启用 `check_guide_intersections` 后，可按原始截面、导线下标定位漏交、多交和混序，读取最近点、距离及正反向。采样歧义和缺少测量均会在回执中注明。输入单位为 mm。[输入、回执与运行示例](../REFERENCE_SYNTAX.md#离线检查放样引用)

- 两个罩壳样例只有一个内部点相差 1 mm。正例的四对折线各有一个交点。负例在第二条导线与第二个截面测到 0.837218 mm 间隙，其他三对仍各有一个交点。实跑 CLI 与 stdio MCP，移除必需样点后均为 `incomplete`。
- 回放历史开槽板修订 2 的四条直线边（作业 `0a8fbb7541f54ac0aa0084741fde11fe`），四个角点距离均为 0 mm。另一个通用八截面放样样件（修订 1，作业 `f2ddaa75e8144810947abebb1cd75393`）的四条边各有 65 个样点，各对最近距为 2.35×10⁻¹⁷ 至 9.18×10⁻¹⁶ mm。四对均属于容差内接近，折线交点无法确认。核对原快照 SHA256、模型修订及毫米比例后直接回放，本机来源与结果见 `build/feat101_mesh_replay/provenance.json`。
- 用独立有理数方程核对 4200 对普通平面折线的分类和最短距、720 组截面顺序，差异均为 0。种子为 `6041226`。共线和顶点情形另有定向回归。此次验收范围为离线采样，Creo 内核建面、保存重载及 G1/G2 单列待实机核验。
- 统一门禁运行在 Windows / Python 3.12.10，基于 0.55.0，受测提交 `d0bfa19ef60b9f8eb410a5643b5b47f8aa459799`，`dirty=false`。运行 `.venv/Scripts/python.exe tools/dev_check.py --work-item FEAT-101`，4844 项单测中 15 项跳过，失败 0、错误 0。三项离线验收及风格检查通过。门禁源码 SHA256 为 `9014cc95c85d0fc603b40dcef278c462641bafff082c64f0c3094509a80192ba`，单测受控源码指纹为 `616b5d51365448242d550913c2b85450485adcacec1c96ab11f458cd2f07641b`。本机完整报告保存在 `build/feat101_mesh_development_check.json` 与 `build/feat101_mesh_unit_test_report.json`。

### 3A、3B 和 3C 历史记录

- 分支：`codex/feat-101-loft-smoothness`（基于 `main` `36d57a3f`）。
- 2026-11-30：登记 BACKLOG 与本卡；3A–3D 按 `.trae/documents/feat-101-loft-smoothness.md` 执行。
- **3A 实机前置——回调自启动（2026-11-30，本机 Creo 10.0.0.0，开发者实机，非产品行为）**：
  - 阻断：`resident_panel` 要求 `creo_callback_status readiness=ready`，而“辅助应用程序”位于原生功能区（工具→实用工具）。实测合成输入（`SetCursorPos`+`mouse_event`/`SendInput`，先 `SetForegroundWindow`）对 ODUI 功能区无效，对标题栏、对话框按钮与 Backstage 内嵌浏览器按钮有效；完整性级别一致、主窗口启用、无模态、`SendMessageTimeout` 9 ms、`NCHITTEST=HTCLIENT`、`GetAsyncKeyState` 高位置位，排除权限/挂起/未到达。`SendKeys {ESC}` 无效。trail `build/creo_session/trail.txt.N` 是最可靠的点击反馈。
  - 归因修正：`RELEASE_NOTES_0.28.0` 所记“Creo 10 会把注册文件 `delay_start` 写回 true”不准确。改写者是 MCP 启动路径——`creo_startup.py` 拉起 Creo 前调用 `bridge.build_native()`，`prepare_callback` 固定重新发布 `allow_stop true / delay_start true`（文件 17:39:10 改写、Creo 17:39:17 启动；17:52:17 又由探针 `wait_ready` 触发一次）。Creo 本身不改写：17:51:11 手动拉起后内容保持 false/false。
  - 做法：正常退出 Creo（Alt+F4 → 确认框“是(Y)”，trail 记 `~ Activate UI Message Dialog yes` / `!End of Trail File`）→ `build/blend_callback_protk.dat` 改为 `allow_stop false / delay_start false`（sha256 `D55ED28E…936AF0`）→ 以与 `launch_creo` 相同的 Explorer `ShellExecute`（`parametric.exe <psf>`，起始目录 `build\creo_session`；脚本 `build/launch_creo_manual.ps1`，不入库）直接拉起，绕过 MCP 启动路径。
  - 结果：`trail.txt.34` 记 `!Application (MCP_CREO_MechDog Blend 416a5d33): ... user_initialize; status is 0 ... started via registry`，未出现 DLL 安全提示；`creo_callback_status`：`readiness=ready`、`reason=live_identity_verified`、loaded `process_id=23228`、`initialize_code=0`、`dll_sha256=76284f84…`；`registration_status=unknown` 符合“MCP 不读 GUI 清单”。
  - 边界：服务仍固定生成 `delay_start true`，[CALLBACK_LIFECYCLE.md](../CALLBACK_LIFECYCLE.md)“条目出现后仍需手动启动”对 MCP 拉起的 Creo 仍成立；该文件随后被 `wait_ready` 重置为 true/true，下次重启 Creo 需重复本步骤。未验证：`allow_stop=false` 下的停止/回退路径、桌面快捷方式启动场景。
- **3A 实机验收（2026-11-30 17:54–18:03，本机 Creo 10.0.0.0，开发者实机）**：
  - 命令：`.\.venv\Scripts\python.exe tools\test_feat101_loft_smoothness.py --live --confirm-session-usable`；报告 `build\feat101_3a\20261130T180316.json`（35/35 通过）。环境：分支 `codex/feat-101-loft-smoothness`（基于 main `36d57a3f`，dirty：本卡 3A 改动未提交）；源码指纹 `build/source.sha256=3914d884…e951fd`，worker `C85B1A1E…`（17:04:45），回调 `readiness=ready`（协议 4，载荷 sha `76284f84…`）。
  - 正常组（作业 `d47c24c5…`，模型 `efb5b2f8…`）：面板路线建面成功，`panel_receipt.geometry_check.area_mm2=1600.0`，保存重载验证通过；compact `precheck.summary`：`pairs=6, ok_pairs=6, findings=0, missed=0, multi=0`，两条导线 `direction=forward, section_order=[1,2,3]`；回执携带完整 6 对表，裁剪块不含 `pairs`。
  - 反向组（`9dd4a2bd…`，模型 `b3a7664f…`）：`SURFACE_LOFT_PRECHECK_REJECTED`，“第 2 条导线方向（reverse）与第 1 条导线（forward）相反，建议反向该导线”，`suggested_reverse=[2]`。
  - 漏交组（`ff324a14…`，模型 `d52370a2…`）：三条“第 2 条导线漏过第 N 个截面（最近距离 15.00 mm）”。
  - 多交组（`a15020cc…`，模型 `4e9e079e…`）：“第 2 条导线与第 2 个截面相交 2 次（导线参数 t=0.07, 0.69）”。
  - 三组阻断均在预检阶段结束：`panel_never_opened=true`、`no_dialog_opened=true`、`macro_submitted=false`，失败作业带 `model_id`。
  - 过程中的产品修正：compact 状态视图原先只在失败时保留 `precheck`，成功建面丢失“预检已通过”的可见证据；`_status_core` 现对 `surface_loft` 成功记录也保留裁剪块（单测 `test_passed_status_core_keeps_the_trimmed_precheck_for_surface_loft_only`）。脚本侧修正：`panel_receipt` 不是合法 compact 分节名（带 `sections` 会过滤掉其余结果键），回执须从不带 `sections` 的 compact 视图读取。
  - 未测范围：WorkBuddy 黑盒验收未做；Creo 9/12.4 未测；闭环导线（`closed_unchecked`）未覆盖；面板路线以外（原生树）无此预检。
  - 提交：`7ef06349`（行为；实机报告对应其源码指纹，提交时 dirty 仅本卡文字）；`1dbd6512`（仅 clang-format，三原生文件去除全部空白后的字符流与前者完全一致，未重跑实机）。`tools/dev_check.py` 在 `1dbd6512` 上通过（unit_tests passed、lint 0、unformatted 0，ruff 0.17.0 / clang-format 23.1.3）；`check_doc_links.py`、`check_backlog_counts.py` 通过。
- **3B 方向原型与决定（2026-11-30 18:51–19:58，本机 Creo 10.0.0.0，开发者实机）**：
  - 背景：3A 把 `reversed` 当阻断。3B 要回答的问题是——面板路线（Creo 10 唯一可用路线）是否真的会把“与多数导线反向”的导线放错，从而需要实现 `auto_reverse`。
  - 决定性实验（报告 `build/feat101_3b/20261130T195858.json`，51/51 通过）：同一 40×40 mm 矩形（三条 40 mm 截面 z=0/20/40，两条 x=0/40 直线导线），`clean_plan()` 的两条导线均按截面顺序绘制（存储 `forward`），`reversed_plan()` 的第二条导线从 z=40 画到 z=0（存储 `reverse`，`section_order=[3,2,1]`，预检报 1 条 `reversed` finding、`suggested_reverse=[2]`）。面板路线照常放样后，用 `creo_measure_surface_curvature` 的 `points[].xyz_mm` 在 **400 个 UV 采样点、8 种 UV 朝向下**逐点对照：两面的最大偏差 **0.0 mm**，内部 Z=10/30 截线一致 → verdict `kernel_aligns_reversed_guide`。即内核按截面顺序自行对齐导线，反向存储不改变面。
  - 样条组（同报告）：三条直线截面 + 两条向两侧鼓出的样条导线。基准 A（导线 1 正向、导线 2 反向）重复 5 次，每轮 5 票 code 0、方向均为 `[forward, reverse]`、面一致；B 把导线 2 的**点序**反转，存储方向仍为 `reverse`，与 A 的面对照偏差 **1.78e-14 mm**。结论：样条在草图中的存储方向由几何决定，sketcher 忽略点序，点序反转既不改方向也不改面。
  - 方向探针（`build/feat101_3b/probe_direction3.log`）：V1（YZ 平面、导线左→右）`[forward, reverse]`；V2（右→左）`[reverse, forward]`；V3（两条都左→右）`[forward, forward]`；V4 直线按绘制方向存储为 `[forward, forward]`；V5 XZ 平面样条放样因导线与截面共面而几何失败（`geometry_check=None`），与方向数据无关，未重跑。拟合假设（未证实机制）：sketcher 按起始切向 u 分量为正或首段右转决定样条存储方向。
  - 决定（按计划“原型若证实内核自动对齐则降为报告”分支执行）：`reversed` finding 永远 `blocking=false`，`report.blocking` 不再因 `suggested_reverse` 非空而为真；**不开放** `auto_reverse`（没有需要纠正的扭转），移除 `Options::block_reversed` 与 `reversed_policy`；面板路线的临时钩子删除；文案改为 `第 N 条导线方向（…）与第 M… 条导线（…）相反，不阻断（放样按截面顺序对齐导线）`。两条路线共用该策略。
  - 元素树路线：共用核心策略，但本机 Creo 10 的树路线放样本身无法完成 blend（BUG-135，`SURFACE_LOFT_ACCEPT_INCOMPLETE`），其 reversed 行为**本机未验证**。
  - 期间发现并修复独立缺陷 [BUG-210](BUG-210.md)（同一 Creo 会话第 N 轮面板运行：退出括号重复注册 + 标记替换失败文案含 GBK 字节 → `callback_result.json` 被截成 0 字节 → 600 s `unknown_outcome`）；修复后同一会话 11 轮面板运行全部 5 票 code 0、`exit_observation.method=command_bracket`、`panel_exit.entering=0`、无 `.tmp`（`build/check_panel_rounds.py "2026-11-30 19:33:00"`）。
  - 未测范围：`auto_reverse` 未实现故无该能力；闭合导线与 `mixed` 顺序未做自动处理；元素树路线（BUG-135）；Creo 9/12.4；WorkBuddy 黑盒。
- **3B 定稿后实机复跑（2026-11-30 20:18–20:29，本机 Creo 10.0.0.0，开发者实机）**：
  - 环境：分支 `codex/feat-101-loft-smoothness`（基于 main `36d57a3f`，dirty：3B 原生/驱动/文档改动未提交）；`bridge.py build` 源码指纹 `build/source.sha256=39b09095…`，回调载荷 `dll_sha256=1489f9efe16aae2aebf5bb65…`，loader `d24cfbac…`。Creo 20:18:21 以 `build\launch_creo_manual.ps1` 重启（`blend_callback_protk.dat` 改为 false/false），trail `trail.txt.38` 记 `started via registry`。
  - `--step 3B`：报告 `build/feat101_3b/20261130T202709.json`，**51/51 通过**。直线组 `lines_verdict_compared_on_the_raster`：同一朝向 400 点最大偏差 `0.0 mm`、内部 Z=10/30 截线 `0.0 mm`，其余 7 种朝向 38–53.74 mm（排除重参数化歧义），verdict `kernel_aligns_reversed_guide`；样条组 A 重复 5 次均 5 票 code 0、B 点序反转后 verdict 同为 `kernel_aligns_reversed_guide`。
  - `--step 3A`：报告 `build/feat101_3a/20261130T202925.json`，**31/31 通过**。反向组由 3A 的“拒绝”更新为“报告不阻断”：作业成功、保存重载验证通过，`precheck.blocking=false`、finding `blocking=false`、`suggested_reverse=[2]`，`orders` 记 `[forward, reverse]`、`section_order=[[1,2,3],[3,2,1]]`；漏交/多交两组仍提交前拒绝且面板未打开。
  - 同一会话面板轮次（`build/check_panel_rounds.py "2026-11-30 20:18:00"`）：10 轮全部 5 票 code 0、`exit_observation.method=command_bracket`、`panel_exit.entering=0`、无 `.tmp`、`callback_result.json` 450 B，与 BUG-210 修复后预期一致。
  - 提交：`c9cfaf2c`（3B 行为与文档，含 `loft_precheck.h`/`loft_precheck_sdk.h`/`surface_curvature.cpp`/`server.py`/驱动/单测/REFERENCE_SYNTAX/G5/本卡与 BACKLOG）；`6a91ad5f`（独立缺陷 BUG-210 的修复与卡）；格式检查：ruff check/format 全量通过，`clang-format 23.1.3 --dry-run --Werror` 对三个原生文件通过。
  - 未测范围：与上文 3B 相同；本轮未重复 3C/3D。
- **3C 原型与路线能力声明（2026-11-30 20:33–21:00，本机 Creo 10.0.0.0，开发者实机）**：
  - 目标：用一张现有面的一条边作导线边，在面板 Constraints 页设 `tangent`，用接缝角度证明条件生效，再决定是否开放 `guide_tangent`。
  - 准备工作：新建 `AI_PART_6B3A8385C58A`（40×40×10 块，顶面 z=10 上两条 y=10/30 的截面草图，两条 x=0/40 的导线草图），面板自由放样成功（800 mm² 平面带，`saved_file_reloaded_and_verified=true`）。
  - 原型结论：**本机无法录制 Constraints 页，条件写入未验证**。原因有三条实证：① 现有录制（T1-A/T2）只包含 Curves 页与 Second Direction 收集器，没有任何 Constraints 页步骤；② 仪表板在 Creo 10 中是功能区上下文页（ODUI），本机合成鼠标/键盘输入对功能区无效（既有结论，本轮再次确认：点击“分析”页签无反应、ESC 无法关闭仪表板）；③ Creo 资源里确实存在 Constraints 页控件名（`bbl_tanconds`、`ConstraintsLay`/`ConstraintTbl`、`BoundariesTbl`、`Ybbl_tanconds#edge_alignment@PANEL`，探针 `build/probe_panel_widgets*.py`），但页签激活与条件单元格的 trail 行无法在无 GUI 录制的情况下确定，不能凭猜测写入并当作已验证。
  - 因此按门控保持关闭：`resident_panel` 的 `guide_tangent=false`，不实现 `constraints_tangent_macro`，回执不新增 `boundary_conditions_applied[]`；面板请求带 `boundary_conditions`/`template` 在准入阶段即被拒（`surface_ops`，既有 BUG-120/D1 限制），本轮实机复核 `refused=true`、`new_jobs=0`、面板未打开（`build/probe_3c_refusal.py`），不会静默生成自由边界。
  - 能力声明：`creo_capabilities` 的 `surface_loft.routes.resident_panel` 新增 `capabilities`（`precheck=true`、`auto_reverse=false`、`guide_tangent=false`）与 `unsupported`（`boundary_conditions`/`template`/`auto_reverse` 各自原因），并同步修正 `surface_loft` 能力文本中 “opposed guide is asked to be reversed” 的旧措辞为“reported, blocking=false”。
  - 定稿构建与冒烟：`bridge.py build` 源码指纹回到 `39b09095…`（与 3B/3A 证据同一源码），回调载荷 `85cb7208…`；Creo 20:57:50 重启（`trail.txt.42` 记 `started via registry`），面板放样冒烟 1 轮 4 票 code 0、`exit_observation.method=command_bracket`、`entering=0`、无 `.tmp`（`build/check_panel_rounds.py "2026-11-30 20:58:00"`；脚本按 5 票判定的汇总标志因此为 false，属预期差异）。
  - 未测范围：相切边界的接缝角度与覆盖（本机不可达，元素树放样受 BUG-135 限制）；Constraints 页宏的真实性；Creo 9/12.4；WorkBuddy 黑盒。
  - 提交：`cd01b549`（能力声明、工具文本与文档）；`tools/dev_check.py` 在 `cd01b549` 上通过（unit_tests passed、lint 0、unformatted 0，ruff 0.17.0 / clang-format 23.1.3）；`check_backlog_counts.py`、`check_doc_links.py` 通过。
