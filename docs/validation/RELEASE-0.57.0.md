# 发布记录 v0.57.0

2026-12-03 MINOR，公开工具数 118，内置验证放样种子 12 枚。上一版本：0.56.0（`v0.56.0`，提交 `c414d67e74c36a1507362ee016041ebb9c54dba5`）。

## 验收范围

基于 `main@458e8a93fd08fcfa0c4ec54974706ea8d6625f59`（`v0.56.0` 发布后核对主干，合并交付 `BUG-237`–`BUG-239` 与 `FEAT-117`–`FEAT-118`）：

- [BUG-237](../work-items/BUG-237.md)：实体 `loft` 任意平行截面（XY/YZ/XZ/自定义平行面）且沿法向单调、原生闭合/零面积预检与面板主动取消、包围盒与侧边顶点对应防扭曲后验（`LOFT_TWIST_DETECTED`）。
- [BUG-238](../work-items/BUG-238.md)：`plan_file` 对象包装报 `PLAN_FILE_NOT_ARRAY` 且入口转 `ToolError`、再生失败拼接特征名与原因、`feature_state` 默认 `include_dependencies=true`、`inspect_model(section="features", label=...)`、亚微米圆弧缝自动焊接与 panel 多曲线前置拒绝。
- [BUG-239](../work-items/BUG-239.md)：原生质量属性 `ProSolidMassPropertyGet` 回退与完整 `inertia` 惯性张量输出；`sweep` 截面坐标系文档化与求解顶点偏差校验（`SWEEP_PROFILE_DEVIATION`）。
- [FEAT-117](../work-items/FEAT-117.md)：切除多实体作用域 `scope.body_ids`（最多 100 实体）、同计划特征级镜像（含链式二次镜像）与原生 `quilt_feature` 安全解析、`inspect quilts` 暴露 `id` 与 `name`/`feature_names`。
- [FEAT-118](../work-items/FEAT-118.md)：对称带拔模自动拆两段拉伸与 `DRAFT_FILLET_SELF_INTERSECTION` 预检、同草图相接闭合多边形自动 2D 并集（`contour_union.py`）、轻量 `status` 视图（<1 KB）、`round` 集合链 `solving_mode` 标记及装配每实例副本磁盘口径文档化。

### Creo 10.0.0.0（release 42）实机验收摘要

- **BUG-237（YZ 平行截面实体放样 + 包围盒/顶点对应后验）**：YZ 平面 `X=0` 与 `X=40` 放样实测 `volume=37333.33 mm³`（精确平截头体）、`section_normal=[1,0,0]`、`lateral_edge_count=4`、`crossed_edge_pairs=0`、`bbox_overshoot_mm=3.55e-15`、`post_check_passed=true`、`saved_file_reloaded_and_verified=true`。
- **BUG-238（`feature_state` 默认包含依赖 + 再生失败回滚）**：单次删除 `sk_pad` 自动包含依赖 `pad` 与自动基准面，剩余 `volume=16000.00 mm³`、`saved_file_reloaded_and_verified=true`。
- **BUG-239（原生惯性张量 + 扫描截面帧与偏差校验）**：10×10×10 mm 立方体（`density_g_cm3=1.0`）实测 `mass_g=1.000`、`inertia.unit="g*mm^2"`、`about_cg.ixx=iyy=izz=16.6667`（解析值 `100/6`）、`about_csys.ixx=66.6667` / `ixy=-25.0`；`+Y` 扫描实测 `volume=5000.00 mm³`、`section_frame.normal=[0,1,0]`、`max_vertex_deviation_mm=0.0`、`post_check_passed=true`、`saved_file_reloaded_and_verified=true`。
- **FEAT-117（多实体单次切除 + 特征级/`quilt_feature` 镜像 + `inspect quilts` ID）**：三实体零件同时切除 `[52, 92]`，`volume=10000.00 mm³`、`non_target_bodies_unchanged=true`；实体特征镜像 `volume=52000.00 mm³`；`quilt_feature` 镜像产出 2 个曲面体（`quilt_ids=[82, 95]`），`inspect quilts` 均暴露 `id`，均 `saved_file_reloaded_and_verified=true`。
- **FEAT-118（H 形 3 矩形自动并集 + 对称拔模自动拆分）**：H 形 3 矩形自动并集拉伸 `volume=48000.00 mm³`（理论 `48000.00`）；对称 `-10°` 拔模拉伸自动拆分 `volume=46556.37 mm³`（理论 `46556.37`），均 `saved_file_reloaded_and_verified=true`。

## 单元与离线门禁

- 本机候选工作树全量单测：通过 `tools/test_unit.py --report build/unit_test_report_0.57.0.json` 运行并经 `tools/check_release_records.py` / `tools/package.py` 核验（0 失败、0 错误）。
- `tools/dev_check.py --skip-unit`：退出码 0（Ruff lint / 格式、clang-format、离线验收通过）。
- `tools/check_backlog_counts.py` 与 `tools/check_doc_links.py`：均已执行并通过。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.57.0.md)

| ID | 技术状态 | 交付版本 | 实际 Release | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| [BUG-237](../work-items/BUG-237.md) | 已有修复但待验收 | 0.57.0 | v0.57.0 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 YZ 实机放样与全量单测通过；待 WorkBuddy 黑盒与 Creo 9/12.4 验收。 |
| [BUG-238](../work-items/BUG-238.md) | 已有修复但待验收 | 0.57.0 | v0.57.0 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 `feature_state` 实机与全量单测通过；待 WorkBuddy 黑盒验收。 |
| [BUG-239](../work-items/BUG-239.md) | 已有修复但待验收 | 0.57.0 | v0.57.0 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 立方体惯性张量与 `+Y` 扫描实机通过；待 WorkBuddy 黑盒与 Creo 9/12.4 验收。 |
| [FEAT-117](../work-items/FEAT-117.md) | 已有修复但待验收 | 0.57.0 | v0.57.0 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 多实体切除与特征/曲面镜像实机通过；待 WorkBuddy 黑盒与 Creo 9/12.4 验收。 |
| [FEAT-118](../work-items/FEAT-118.md) | 已有修复但待验收 | 0.57.0 | v0.57.0 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 H 形并集与对称拔模实机通过；待 WorkBuddy 黑盒与 Creo 9/12.4 验收。 |

本版公开工具数维持 118 个，内置种子数维持 12 枚。

## 附件与远端核对

- `MCP_CREO_MechDog-0.57.0-source.zip`
- `MCP_CREO_MechDog-0.57.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.57.0-seed-library.zip`
- `MCP_CREO_MechDog-0.57.0-seed-library.zip.sha256`

种子包 SHA256 为 `d3cebe358fc0abbf485cb10ca9bf976d4bc5b21068020409da6c6265511f8ba2`（30 文件 / 12 种子，重建两次稳定）。源码包摘要记录在同名 `.zip.sha256` sidecar，种子包摘要记录在其同名 sidecar；两个 sidecar 分别与对应 ZIP 一致。发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.57.0)

## 相对上一正式包核对（上一版本：0.56.0）

| 项目 | 上一版 | 本版 | 结论 / 注册影响 |
| --- | --- | --- | --- |
| native/third_party 原字节（含 json.hpp、第三方许可） | `json.hpp aaf127c0…`、`LICENSE.nlohmann-json 46a65cff…` | 相同 | 未变 |
| 回调指纹（sha256-repo-lf-v1） | `90033f2f3fdbba79e17da128ef2d43ead3ce0861a2dc4fa9d67b018b6d87611a` | 未变 | 回调 DLL 源码零改动 |
| loader DLL SHA256 | `d24cfbac7442efd7cd02c8b3980703d6be34c282d7b1161cb587dba0a23f2b59` | 未变 | 无需重新注册 |
| callback DLL SHA256 | `89ac5e9909fe9af137cc3f05e2a498b89d18a23f6131d36a7ea60bde621659f3` | 未变 | 无需重新注册 |
| worker SHA256 | `7b284247517c7c6b8979218c6a37640fdaac23d0104f4aac826b52e1e31d1c17` | `62d45948b2aa9760d2f1d7ced5c57ff0b9314d52bb48c96d83a90170d5930977` | 改动 `generic.cpp`/`advanced.cpp`/`blend_create.cpp`/`feature_state.cpp`/`quilt_query.h`，需重编译执行器 |
| protk.dat / 注册表路径 | 不变 | 不变 | 无需重新注册；升级需重编译 worker 并重启 MCP 服务 |
