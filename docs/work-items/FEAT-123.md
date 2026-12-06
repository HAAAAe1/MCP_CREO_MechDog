# FEAT-123：原生螺旋扫描（Helical Sweep）与修饰螺纹（Cosmetic Thread）支持

**分类：待规划**（目标版本：未排期）

## 来源与缺口

- **来源**：2026-12-06 夹爪总装（team 7570 gripper v1.7）纯 TXT 建模报告，P01 螺钉（M6×0.25，360 圈，段长 90 mm，60° 梯形牙型）。
- **现状**：`supported_features` 仅有普通 `sweep`，缺少原生螺旋扫描（`helical_sweep`）与修饰螺纹（`cosmetic_thread`）特征，导致螺纹杆件只能按光杆近似（单件体积偏差 `+2.3849%`、表面积偏差 `-21.21%`）。

## SDK 初步核查（Creo 10.0.0.0）

- 本机 `ProFeatType.h` 包含 `PRO_FEAT_COSMETIC` (933)、`PRO_FEAT_UDF_THREAD` (948)、`PRO_FEAT_THREAD` (1070)，且存在 `ProThread.h`。
- 独立螺旋扫描元素树头文件未在 `includes/` 中以 `*Helix*` 命名出现，后续规划需先按《中文 TOOLKIT 指南》第 5 节查证元素树定义并完成 Creo 10 参照特征取样与重建验证。
