# MCP_CREO_MechDog 0.53.0

- 发布日期：2026-12-01
- 类型：MINOR（公开工具 115，新增 3 个工具）
- 上一版本：0.52.0
- 基线：`main@76a6b515f52c092876b6c45bcd2edee190b1aa9c`（0.52.0 发布后依次合入 FEAT-099、FEAT-100、FEAT-101/BUG-210、FEAT-102 开发分支）

## 本版交付

### [FEAT-099](../work-items/FEAT-099.md)：查边与接缝体检

- `creo_measure_surface_group` 的开放边新增 `midpoint_mm`、`normal` 与 `inward_direction`；新增工具 `creo_inspect_surface_quality`，返回 `surface_quality` 回执（开放边方向、双边接缝、面光顺），`inspect_page` 分页输出 `surface_quality_summary`。
- Creo 10.0.0.0 实机（`tools/test_feat099_surface_quality.py --confirm-session-usable`，281.11 s）：矩形板/带孔板开放边方向、贴合/0.5 mm 缝隙/30° 折角/局部重合双边、平面/R20 圆柱/局部波纹面全部通过。

### [FEAT-100](../work-items/FEAT-100.md)：空间曲线

- 新增 `creo_curve_from_points`（IBL 点列建线与过点误差回读）与 `creo_curve_two_projections`（双投影关联曲线，多分支时披露候选）；`curve_from_surface_uv` 为原型。
- Creo 10 实机 3 组（`tools/test_feat100_spatial_curves.py --confirm-session-usable`，135.3 s）：最大过点误差 `8.7e-15 mm`；投影至 R30 圆柱面（`projected_curve_id=108`）并完成 `surface_trim`（面积 `2513.2741 → 1256.6371 mm²`），建面/改草绘关联更新/投影修剪均 `saved_reloaded=true`。

### [FEAT-101](../work-items/FEAT-101.md)：放样预检与面板方向报告（3A/3B）

- 3A：`creo_surface_loft` 建面前网格预检——导线×截面漏交、多交与顺序 mixed 在建面前阻断；导线反向存储时只报告不阻断（`finding blocking=false`、`suggested_reverse`）。
- 3B：面板方向报告——同一 40×40 mm 矩形、导线正向/反向存储的两张面在 400 个 UV 采样点、同朝向下最大偏差 `0.0 mm`（`kernel_aligns_reversed_guide`），不开放 `auto_reverse`。
- 3C 面板导线边 G1：本机无法录制 Constraints 页，`guide_tangent` 保持关闭并在能力页声明；带 `boundary_conditions`/`template` 的面板请求在准入阶段拒绝。3D 原生树扩展与 G2 独立排期。

### [BUG-210](../work-items/BUG-210.md)：面板退出括号重复注册与 0 字节 `callback_result.json`

- 根因：`MechDogPanelPrepare` 每轮重复注册同一 Done 命令的退出括号，长会话第 N 轮起同一事件 1 ms 内回调两次；`write_marker_atomic` 的 rename 无重试；本地化错误文案含 GBK 字节使 `outcome.dump(2)` 的严格 UTF-8 校验抛异常，文件已截断为 0 B，作业等满 600 s `unknown_outcome`。
- 修复：括号按命令只注册一次；rename 重试 12×5 ms，失败文案只含 ASCII 并以 `cannot replace` 开头；`persist()` 用 `error_handler_t::replace` 输出。修复后同一会话 11 轮面板运行 5 票 code 0、无 `.tmp`。

### [FEAT-102](../work-items/FEAT-102.md)：修剪/合并按点保留区域

- `creo_surface_trim` 新增 `keep_near_point=[x,y,z]`（与 `keep_side` 二选一）：按参考点相对刀具面的带符号距离决定保留侧，切线附近拒绝“无法判断保留侧”；支持平面刀具（步骤 1）与曲面刀具（步骤 3a，单张曲面、单条交线）。修剪后校验参考点投影仍属结果面，返回 `projection_kept` 与保留面积（步骤 2）。
- `creo_quilt_merge` 新增 `mode="intersect"` 与两侧保留点（步骤 3b）：schema 与服务端已准入；本机 Creo 10 实测交切特征只含 4 张无归属面组且面积/三角化均失败、顺序两刀第二刀被内核 -1 拒绝，因此原生按实测原因拒绝并回填两片面积与投影，不产生新特征。
- 实机：步骤 1+2 13/13（含翻转法向后同点仍留同一片、切线附近拒绝）、步骤 3a 16/16（圆柱刀具 314.159/1285.841 mm²）、步骤 3b 15/15（四组合均按实测原因拒绝、模型不变）。

## 环境与证据

- 本机：Windows x64 / Python 3.12.10 / Creo 10.0.0.0（release 42）/ 匹配 SDK 与 MSVC x64 构建（`bridge.py build`）。
- 实机报告：`build/feat099_live_report.json`（SHA256 `e75e5e068e445e397624c53aad654be0a0ccd31db51c4eb873fb33c97f5b4017`）、`build/feat100_live_report.json`（`176ae17fb6b4c210f19109ac99c29596e15fc512306ae82b17b4aae3c29bae5b`）、`build/feat101_3a/20261130T202925.json`（31/31，`79cd49f83a34a6a01ac955dd00b340f03e4284a9bc180388d5cf568b91950eea`）、`build/feat101_3b/20261130T202709.json`（51/51，`f2b9a0d75034533691c9b987c74434e526f15e36136f0c86ac2b8671976bea72`）、`build/evidence/feat102_1_20261130T165954.json`（13/13，`ea6a084d1a379132916f66eddf71309111970678247f0c95d16260b4bb9eec31`）、`build/evidence/feat102_3a_20261130T170054.json`（16/16，`c48557aefb79f4a214ad5205aca3887cbb1a2a645abd73aee5087286beab2915`）、`build/evidence/feat102_3b_20261130T170219.json`（15/15，`4141297a8f904a7dbc11cff1470c51701a50e3672aa1e0143a37d7ebfdb3d468`）。
- 单元与离线门禁：`tools/test_unit.py` 全量通过、`tools/dev_check.py` 退出码 0；逐项数字见[发布记录](../validation/RELEASE-0.53.0.md)。

## 未验范围

- **Creo 12.4 匹配 SDK 原生回归未执行**：本机无 Creo 12.4，本版原生改动（面质量体检、空间曲线、放样预检、修剪保留点）仅在 Creo 10 SDK 构建与实机验证。
- **Creo 9**：本机无 Creo 9 环境，未验证。
- **FEAT-101 3C/3D**：面板导线边 G1 未实现（能力关闭）；原生树扩展与 G2 未排期（待 Creo 12.4 宿主）。
- **FEAT-102 步骤 3b 交切结果**：`mode="intersect"` 的真实交切结果被 Creo 10 内核阻断，当前只会拒绝；交切树需内核升级后复测或引入面-面交线曲线刀具。
- **FEAT-100 多分支实机**、**BUG-210 修复后刻意重现双回调**：未执行。
- WorkBuddy 黑盒复测未执行。

## 升级提示

- 新增 3 个公开工具（`creo_inspect_surface_quality`、`creo_curve_from_points`、`creo_curve_two_projections`），工具数 112→115；现有工具只增参数（`creo_measure_surface_group` 开放边字段、`creo_surface_trim.keep_near_point`、`creo_quilt_merge.mode`、`creo_surface_loft` 预检/方向报告回执），未使用新参数时行为保持不变。
- callback DLL 因 BUG-210 重建，worker 因本版原生改动重建；`protk.dat` 注册路径不变，无需重新注册，新 DLL 随下一次 Creo 启动生效。
