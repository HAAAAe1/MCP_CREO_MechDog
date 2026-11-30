# FEAT-102：修剪/合并按点保留区域（keep_near_point）

类型：功能

优先级：P1

状态：开发中（已登记，未开始实现）

目标版本：未排期（合入 `main` 只合并，发布另行；不升级版本、不打 tag）

来源与关联：用户任务 4。关联 [FEAT-039](FEAT-039.md)（`creo_surface_trim` / `creo_quilt_merge` 首版与 `keep_side` 语义）、[FEAT-101](FEAT-101.md)（同一台账口径：分步交付、本机 Creo 10 实机、合入只合并）。主入口：`native/surface_trim.cpp`（`generic_surface_trim`）与 `native/quilt_merge.cpp`（`generic_quilt_merge`）。

分类依据：范围与验收已明确，按用户要求拆为三个可分别交付的步骤（平面单刀切 → 曲面刀具 → 交切合并），每步独立提交与验收单元。

## 问题或目标

- **已证实现象**：`creo_surface_trim` 只能用 `keep_side=one|two` 选侧，而“one/two”的物理方向只能从回执 `kept_side_basis` 反读，调用方拿不到直观的“留哪一片”；选侧标志一旦写反，结果就是留下相反一侧，现有回执无法直接暴露。
- **预期行为**：`creo_surface_trim` 新增 `keep_near_point=[x,y,z]`（mm），与 `keep_side` 二选一；原生按参考点相对刀具面的带符号距离决定保留侧，并在修剪后校验该点的投影仍属于结果面，回执返回保留面积与 `projection_kept`。`creo_quilt_merge` 新增独立的交切模式（`mode="intersect"`），两张面各自指定一个保留点；首版只支持单张曲面、单条交线。

## 范围

三个可分别交付的步骤：

1. **步骤 1+2 · 平面单刀切（本机交付）**：`keep_near_point` 第一版只支持刀具为一张基准面（datum plane）切开一张面组。原生先解析参考点 P，取其投影 Q（参考点在目标面组上的最近点），按 Q 相对刀具面的带符号距离 `dQ` 决定 `keep_side`（`dQ>0` → `one`，`dQ<0` → `two`，符号→side 映射以实机锚定为准）；`|dQ| ≤ 1e-3 mm` 或投影不可用 → 建特征前拒绝“无法判断保留侧”（建特征前拒绝不改模型）。修剪后校验：Q 到保留面组的最近距离 ≤ 容差且 UV 在面内 → `projection_kept=true`；否则判定选侧写反，作业报错并由作业级回滚（reload checkpoint）恢复模型。
2. **步骤 3a · 曲面刀具（单张曲面、单条交线）**：刀具面组只含一张曲面时，用 `ProSurfaceXyzdataEval` 返回的法向求参考点投影 Q 到刀具面的最近点 R，按 `(Q−R)·N` 的符号决定保留侧；符号→side 映射需实机锚定。交线条数不测量，文档明示边界（调用方保证单条交线）。
3. **步骤 3b · 交切合并（四种保留组合）**：`QuiltMergeOp` 新增 `mode="join"|"intersect"`（默认 `join`），`mode="intersect"` 时必填 `target_keep_near_point` / `tool_keep_near_point`；`join` 禁止这两个字段。原生写 `PRO_E_SRF_MRG_TYPE=PRO_SRF_MRG_INTERSECT`，各成员 `PRO_E_SRF_MRG_QUILT_SIDE` 按各自参考点相对另一面法向的符号选择（映射以实机锚定为准）；合并后两投影都须属于结果面组，否则报错回滚。`retrimmed_target_quilt` 回退仅 JOIN。样件：XY 面 fill [0,40]×[-10,10] 与 XZ 面 fill [0,40]×[-10,10]，四种保留组合结果均为 800 mm²，bbox `y∈[0,10]` 或 `z∈[-10,0]` 可分辨。

## 验收标准

| 环境 / 用例 | 命令或操作 | 可判断的预期结果 |
| --- | --- | --- |
| Windows / 原生核心 | `tests/native/test_trim_keep_point_core.cpp` | 符号→side 映射、容差拒绝（`|d|≤tol` 拒绝、`>tol` 接受两侧）、mm→原生换算 |
| Windows / Python | `tests/unit/test_surface_trim_schema.py`、`tests/unit/test_job_projection.py`、`tools/dev_check.py` | `keep_near_point` 与 `keep_side` 二选一；偏置/曲线刀具拒绝；新回执键投影；文档与台账计数全过，无新增诊断 |
| 本机 Creo 10 / 步骤 1+2 正常组 | `tools/test_feat102_trim_keep_point.py --live --confirm-session-usable` | 40×20 fill，基准面 x=10 切开，参考点在 x<10 侧 → 保留 200 mm²，参考点在 x>10 侧 → 保留 600 mm²，`projection_kept=true`，`saved_file_reloaded_and_verified=true` |
| 本机 Creo 10 / 步骤 1+2 翻转法向组 | 同上 | 同一参考点，基准面 `flip=true` → 仍保留同一片（面积与几何同正常组），`decided_keep_side` 取反 |
| 本机 Creo 10 / 步骤 1+2 切线附近组 | 同上 | 参考点投影落在切线（x=10）上或 ±0.0005 mm 内 → `isError=true`，“无法判断保留侧”，模型 revision 不变 |
| 本机 Creo 10 / 步骤 3a | `tools/test_feat102_trim_keep_point.py --live --confirm-session-usable --step 3a` | 圆柱刀具（`surface_loft` 两圆截面）切同一 fill，两侧给点各得正确一侧，`projection_kept=true`，保存重载通过 |
| 本机 Creo 10 / 步骤 3b | `tools/test_feat102_trim_keep_point.py --live --confirm-session-usable --step 3b` | 两个交叉平片（XY/XZ 各 800 mm²），四种保留组合结果均 800 mm²，bbox 可分辨，`projection_kept` 两者均 true，保存重载通过 |
| WorkBuddy 黑盒 | 另行 | 未测，不在本卡当前验收内 |

原生 Creo 10 样件验收不以“宏执行成功/面积相同”作通过依据，须几何对照；证据标明实际环境。

## 实现与证据

- 分支：`codex/feat-102-trim-keep-point`（基于 `main` `4bc0b098`）。
- 2026-11-30：登记 BACKLOG 与本卡。
