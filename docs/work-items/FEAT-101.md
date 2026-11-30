# FEAT-101：放样防扭与光顺（网格预检 / 面板方向控制 / 导线边 G1 / 原生树 G2）

类型：功能

优先级：P1

状态：开发中（3A 开工；3B/3C 原型门控；3D 独立排期）

目标版本：未排期（合入 `main` 只合并，发布另行；不升级版本、不打 tag）

来源与关联：用户任务 3。关联 [BUG-120](BUG-120.md)（`curve_fit_check` 仅报告）、[FEAT-065](FEAT-065.md)（元素树路线 `TAN_COND_TYPE`/`STRETCH` 写入，Creo 12.4 测得）、[FEAT-099](FEAT-099.md)（`creo_inspect_surface_quality` 接缝角度）、[FEAT-100](FEAT-100.md)（`creo_curve_from_points` 造不对称样条与点序反转导线）。实施计划：`.trae/documents/feat-101-loft-smoothness.md`。

分类依据：修改范围已明确，按用户确认拆为四个可分别交付的步骤，3A 直接开发；3B/3C 需先证明面板路线可行再开放能力；3D 需待支持元素树补全的宿主。

## 问题或目标

- **已证实现象**：`creo_surface_loft` 双向放样在导线漏交、多交、方向倒放时会扭转或失败，回执只有内核失败，AI 拿不到“该改哪条线”的信息。现有 `curve_fit_check`（BUG-120）只报告最小距离与方向，不阻断也不给出可操作建议。
- **已证实现象**：Creo 10（release 42）可用的 `resident_panel` 路线对 `boundary_conditions` 不做任何处理——用户请求 G1 时会悄悄得到自由边界曲面（现有 Creo 10 样件在放样、JOIN、重载都成功后测出接缝 22.4332°，见 `docs/validation/CREO10-PANEL-LOFT-JOIN-0.45.2-2026-11-26.md`）。
- **预期行为**：建面前按各路线允许的输入解析真实几何并做网格预检，每条导线是否与每个截面唯一相交、交点顺序是否一致，拒绝时返回具体导线、截面、建议反向的链；路线做不到的条件在提交前以 `capability_missing` 明确拒绝；已证实可行的面板功能按原型门控逐步开放。

## 范围

四个可分别交付的步骤，对外只保留 `creo_surface_loft` 一个工具：

1. **3A · 两条路线共用的建面前网格预检（本机交付）**
   - `native/loft_precheck.h`（Toolkit-free，`mechdog_loft_precheck`）：输入各曲线采样折线与容差；`count_crossings` 折线段–段最短距 ≤ tol 计相交；每对 (导线, 截面) 判 `missed`/`multi_crossing`/`ok`；每条导线按交点 `guide_t` 沿截面顺序的单调性判 `forward`/`reverse`/`mixed`；跨导线比较给出 `suggested_reverse`。第一版只处理开曲线，闭合曲线记 `closed_unchecked` 只报告不判定。
   - `panel_run.h` 在 `fit_diagnostics` 复用同一套采样，“漏过”结论用 `analyse_pair` golden 精修复核（≤ tol 记 `grazing=true` 计 1 次），阻断时在打开对话框前抛 `SURFACE_LOFT_PRECHECK_REJECTED`；`surface_loft.cpp` `generic_surface_loft` 解析完成后调用同一适配。
   - 阻断规则：`missed`/`multi_crossing`/`mixed` 阻断；`reversed` 在 3A 先阻断并给出 `suggested_reverse`，3B 原型若证实内核会自动对齐则降为报告。
   - Python：`surface_ops.py` 透传 `failed_precheck`；`job_projection.py` 加 `precheck` 键（`findings[]`、`blocking`、`closed_unchecked[]`）；`operation_results.py` 读出；`server.py` 工具说明；`REFERENCE_SYNTAX.md` 新增“建面前网格预检”。不新增工具。
2. **3B · Creo 10 面板方向控制（原型门控）**：稳定选中（重复 ≥5 次参照回读一致）→ 读取方向（`ProCurveXyzdataEval` 与预检 forward/reverse 对照）→ 可复现反向（冻结 `direction_flip_macro`，重复 ≥5 次同一输入同一结果）。通过后开放 `auto_reverse: bool`（默认 `false`），回执 `auto_reverse[]`；`mixed`/闭合曲线只报告不翻。找不到可回放的反向操作则记录“面板无方向控制”，停在原型。
3. **3C · Creo 10 面板导线边 G1（最小原型门控）**：一张现有面的一条边作唯一导线边、2 截面、Constraints 页设“相切”，验证稳定选中与条件写入生效（接缝角度明显变化），再扩到两条导线边与首末截面边。实现 `constraints_tangent_macro`，回执 `boundary_conditions_applied[]` 与 `tan_cond_source="panel"`；`capabilities.py` 新增 `surface_loft.routes = {resident_panel, element_tree}` 各自 `precheck`/`auto_reverse`/`guide_tangent`，请求路线做不到的导线边 `tangent` 时提交前拒绝 `status="capability_missing"`。
4. **3D · 原生树扩展与 G2（独立排期）**：在 Creo 12.4 等宿主上验证链反向写入元素树、导线边 `TAN_COND`（条目 2/3）、`surface_curvature.cpp` 新增 `curvature_g2_block`（负例 = 平面 K=0 相切接圆柱 K=1/R，须判 G2 不通过）。本机不做实机，元素树路线能力在登记表中保持 `pending`。

不包含：新增队列（BUG-009）、WorkBuddy 黑盒、发版、闭合曲线与 `mixed` 顺序的自动翻转、新增 dry-run 工具、3B/3C 原型未通过前的能力开放。

## 验收标准

| 环境 / 用例 | 命令或操作 | 可判断的预期结果 |
| --- | --- | --- |
| Windows / 原生核心 | `tests/native/test_loft_precheck_core.cpp` | 干净/漏过/双交/mixed/反向/闭合各一，断言 `kind`、序号文案、`suggested_reverse` |
| Windows / Python | `tests/unit/test_loft_precheck_projection.py`、`tools/test_mcp.py --offline`、`tools/dev_check.py` | `precheck` 键投影、`failed_precheck` 透传、文档与台账计数全过，无新增诊断 |
| 本机 Creo 10 / 3A 正常组 | `tools/test_feat101_loft_smoothness.py --confirm-session-usable --step 3A` | 3 截面 + 2 导线不对称样条，面板建面成功，`precheck.findings` 为空，`saved_file_reloaded_and_verified=true` |
| 本机 Creo 10 / 3A 反向组 | 同上 | 一条导线点序反转 → `isError=true`，指出该导线与 `suggested_reverse`，`inspect_model` 无新面 |
| 本机 Creo 10 / 3A 漏交组 | 同上 | 指出导线/截面/最近距离，`isError=true`，模型不变 |
| 本机 Creo 10 / 3A 多交组 | 同上 | 指出相交次数与导线参数，`isError=true`，模型不变 |
| 本机 Creo 10 / 3B | 同上 `--step 3B` | A 基准 / B 故意反转不纠正 / C 反转 + `auto_reverse=true`：C 与 A 对应截线逐采样点与四角点偏差 < 1e-3 mm，B 与 A 有可测差异，C 保存重载复测一致；原型三步记录齐全 |
| 本机 Creo 10 / 3C | 同上 `--step 3C` | 相同输入自由边界 vs 相切边界，`creo_inspect_surface_quality` 同一接缝相切件最大法向夹角 < 0.5° 且覆盖完整，自由件复现 ≈ 22.4°–90° 负对照；`guide_tangent=false` 路线请求导线边 `tangent` 提交前 `capability_missing` |
| Creo 12.4 / 3D | 对应实机测试 | 链反向与 `TAN_COND` 写入后几何正确、`curvature_g2_block` 负例判不通过、写后 G2 ≈ 0；保存重载通过。**本机无该宿主，独立排期，不在本卡当前验收内** |

原生 Creo 10 样件验收不以“宏执行成功/面积相同”作通过依据，须几何对照；证据标明实际环境。

## 实现与证据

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
