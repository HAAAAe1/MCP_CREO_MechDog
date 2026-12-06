# FEAT-124：凸台到面/贯穿终止条件（`up_to_surface`/`up_to_next`）与装配同源快照复用

**分类：待规划**（目标版本：未排期）

## 来源与背景

- **来源**：2026-12-06 六足蜘蛛爬行机器人（v1.6，19 零件 + 100 实例总装）纯 TXT 黑盒实机建模报告（问题 4 与问题 6）。
- **缺口 1**：`extrude(mode="add")` 当前仅支持 `blind`，不支持 `up_to_surface` / `up_to_next`（例如 P19 连接顶 `n4` 凸台跨端面贯穿，需人工换算精确深度 `20.6 mm`）。
- **缺口 2**：大规模同源件装配（如 100 实例中含 18 个舵机、12 个连接上/下）每次 `assemble_component` 均复制一份物理 `.prt.1` 文件，导致磁盘副本膨胀与单作业耗时偏高（100 实例约 145 s）。

## 待规划事项

1. 核对 Creo 9/10/12.4 SDK 中 `PRO_E_STD_EXT_DEPTH_TO` / `PRO_EXT_DEPTH_TO_NEXT` / `PRO_EXT_DEPTH_TO_SRF` 元素树与表面引用契约，设计并实机验证 `extrude(mode="add")` 的到面/到下一面终止条件。
2. 评估同一装配体内对相同 `(source_model_id, source_revision)` 复用同一份冻结只读零件快照文件的并发/隔离与重载边界，降低大装配磁盘占用与装配耗时。
