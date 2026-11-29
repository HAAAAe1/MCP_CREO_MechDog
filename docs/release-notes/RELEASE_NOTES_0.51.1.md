# MCP_CREO_MechDog 0.51.1

- 发布日期：2026-11-29
- 类型：PATCH（公开工具 112，无工具增删）
- 上一版本：0.51.0
- 基线：`main@59394e980f1a008b7cb40281cd1d753465d2d36f`（v0.51.0 发布后核验回填之后）

## 本版交付

### 0.51.0 审查 P1 收尾

- [BUG-014](../work-items/BUG-014.md)：`counts_applicability` 判定覆盖全量 full 回读路径，装配零件级空数组一律 `null`，普通零件实测零保持 `0`。
- [BUG-196](../work-items/BUG-196.md)：作业摘要显式发布实测字段与来源时间戳，不再虚构测量时间；compact 摘要派生保持默认 compact 形态。
- [BUG-201](../work-items/BUG-201.md)：能力统计不再把未验证家族计为 `confirmed callable`。
- [DEV-115](../work-items/DEV-115.md)：实机验收驱动加固——退出码、证据留存与会话隔离，替身 6 场景退出码 0/1/2/3/1/3、11 项回归通过。

### 0.50 系列反馈七卡（派工 A–G，2026-11-29）

- **A｜[BUG-204](../work-items/BUG-204.md)/[BUG-201](../work-items/BUG-201.md)/[BUG-193](../work-items/BUG-193.md) 只读回调探针**：只读 `creo_callback_status` 失败不再写通道健康、按观测开始时间判失效（1 ms 竞态根修）；冷启动/断连实机三情况通过（探测后建模无需 retry、回调未加载创建前拦截且普通建模可用、断连首拒含 `creo_startup_status(retry=true)` 指引）。
- **C｜[BUG-207](../work-items/BUG-207.md)/[BUG-101](../work-items/BUG-101.md)/[BUG-203](../work-items/BUG-203.md) autodim 回退**：`AutodimensionSketch=-1` 的 `ProError` 路径现在可达 `auto→coordinates` 回退（原实现只捕获 `std::exception`）；低于 1e-6 mm 端点缝隙的诊断措辞改为点名实测缝隙并指向 `snap_endpoints`；原案根因判定为 85.6 m 尺度 R0.1 艉圆角（艏尖 2.78e-7 缝隙非根因），gear10 原案正对照 V=184.9802956 mm³ 回填。
- **B｜[BUG-187](../work-items/BUG-187.md)/[BUG-150](../work-items/BUG-150.md)/[BUG-183](../work-items/BUG-183.md) 方向/中面对称切除**：`direction="symmetric"` 的 `depth` 语义修为总跨度（±depth/2）并在回执分解 `depth_semantics="total_span"`/`per_side_mm`；XZ 偏移凸耳方向与 frames 约定一致（预登记探针逐项吻合，V=36540）；中面对称双轴孔去料与 Steinmetz 自洽、真零去料反例正确判 `no_material_removed`。Creo 9 原案待原环境复现。
- **E｜[BUG-153](../work-items/BUG-153.md)/[BUG-183](../work-items/BUG-183.md) B 样条贯穿切除**：`through_all`/`through_next` 切除保留 `cut_volume_check` 与 before/after 体积对，精确 B 样条切除去料 1049.9832 mm³（理论 1049.9997，误差 -0.0165）。
- **F｜[BUG-205](../work-items/BUG-205.md)/[BUG-193](../work-items/BUG-193.md)/[BUG-201](../work-items/BUG-201.md) 能力页/回调路径/开放曲面**：`surface_loft` panel 路径拒绝文案点名 `callback_free_route: none`（`creo_new_loft_part` 为 `scope=new_part_only`，不能生成开放曲面、不能追加到已有零件）；`creo_new_loft_part` 免回调新件放样 V=7000 mm³（截锥精确解）实机通过；已有零件 100 mm² 开放曲面定档「人工加载后可用」（`delay_start=true` 冷启动注册为未激活，需 Auxiliary Applications Start）。
- **G｜[FEAT-072](../work-items/FEAT-072.md)/[BUG-141](../work-items/BUG-141.md)/[FEAT-001](../work-items/FEAT-001.md) 会话恢复**：`force_new_session` 重启歧义（-36）回执点名本次新进程 pid 并给两条互不冲突的恢复步骤；连接阶段瞬时失败（-4）回执携带 `connect_failure{resubmit_as_new_job=true, replay_this_job=false}`，指引提交新作业而非原地重放。
- **D｜[BUG-208](../work-items/BUG-208.md)/[FEAT-014](../work-items/FEAT-014.md)/[DEV-078](../work-items/DEV-078.md) 钣金**：空钣金体清理对不可删体（`ProSolidBodyDelete=-1`）改为跳过并披露（`empty_body_cleanup` 回执）；钣金体 target 的 `boolean_bodies(union)` 在 Creo 10 与 12.4 均安全回滚拒绝——**一体成形不可用，DEV-078 门禁保持**。[BUG-046](../work-items/BUG-046.md) 范围维持其它 agent 处理。

## Creo 10 实机验收（摘要）

环境：Windows x64 / Python 3.12.10 / Creo 10.0.0.0（release 42）/ 匹配 SDK 构建。代表性实测：A① 探测后拉伸 V=500 mm³ 无需 retry；A② 回调未加载放样创建前拦截（`BLEND_CALLBACK_SETUP_REQUIRED`）且后续增料 V=556.55 mm³；A③ 断连 `-4` → 恢复后 V=300 mm³；对称拉伸 per_side=37 mm、孔去料 5811.946409 mm³；中面对称双轴 V=789042.80 mm³（Steinmetz 自洽）；空钣金增料 V=2500 mm³（`empty_body_cleanup={deleted:0,skipped:[-5778]}`）；免回调放样 V=7000 mm³；gear10 正对照 V=184.9802956 mm³。全部成功件 `saved_file_reloaded_and_verified=true`。两操作作业 `get_job` 回执 full=15421 B / compact=14677 B（32 KiB 预算内）；非对称件顶/侧/后三视角 JPEG 导出可用（`view_matrix_matches=true`），作业自带 preview.jpg 为固定等轴测、不可选视角。

## 未验范围

- **Creo 12.4 匹配 SDK 原生回归未执行**：native 改动（`native/generic.cpp` 等）仅在 Creo 10 SDK 构建/实机验证；Creo 12.4 缺口如实标注。
- **Creo 9 原案与匹配 Toolkit 9**：本机无 Creo 9 环境，B 卡方向/中面对称原案待原环境复现；已按 Creo 10 对照诊断登记。
- WorkBuddy 黑盒复测未执行。
- 已有零件开放曲面（`resident_panel` 100 mm²）需手动 Auxiliary Applications 加载回调后可用；开箱（`delay_start=true`）状态为未激活。
- 真实双会话 -36 歧义的「点名新 pid」回执实机、钣金真实样件（Offset/PunchDie/格栅）未验。

## 升级提示

新增回执字段均为向后兼容增量：`depth_semantics`/`per_side_mm`（对称拉伸）、`empty_body_cleanup`（钣金空体清理）、`connect_failure`（连接失败重提交指引）、`callback_free_route`（放样拒绝提示）。钣金 union 一体成形仍被准入拒绝（保护行为不变）。完整逐项结论见 [发布记录](../validation/RELEASE-0.51.1.md)。
