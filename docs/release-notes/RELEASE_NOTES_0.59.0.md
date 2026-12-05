# MCP_CREO_MechDog 0.59.0

2026-12-05 MINOR，公开工具 119，内置种子 12 枚。上一版本：0.58.0。

## 钣金局部折弯与成形加料

- `sheetmetal_flange` 新增 `auto_relief`（缺省 true）：省略 `relief` 时先按旧的无释放特征树建折边，创建后测量材料包络，只有相邻同侧材料确实被裁掉时才删除该特征并用 `rip`/`both` 重建一次。P10 缺口底边实测包络保持 `44.65×41×30 mm`，P08 侧唇不触发重试、体积与面积逐位不变；显式 `relief` 或 `auto_relief=false` 跳过探测。`reject_adjacent_material_loss=true` 可把无法修复的收缩作为硬失败并回滚。[[MCP-P10-01]](../REFERENCE_SYNTAX.md#草图折弯与折弯端让空feat-119)
- `sheetmetal_bend` 新增 `height`：折弯线为单条直线且其两端点唯一匹配当前模型的一条自由边时，执行器直接在该边生成同角度、同半径的折边，回执 `route="flange_on_free_edge"`，一次调用即可得到 P10 耳，不再因 Bend 创建失败中止整批作业。[[MCP-P10-02]](../REFERENCE_SYNTAX.md#草图折弯与折弯端让空feat-119)
- 新增 `sheetmetal_attached_wall`（工具名 `creo_sheetmetal_attached_wall`）：在**既有**钣金 body 内加矩形平面墙/凸台，原生走 Fill 树的 selected-body 分支，不新建 body，墙沿用零件板厚。2026-12-05 Creo 10 实测把 P10 的 5.5×6.35×2 凸台回填进原钣金体：体积增量 `69.85 mm³`、body 数 1→1、保存重载通过。[[MCP-P10-03]](../REFERENCE_SYNTAX.md#草图折弯与折弯端让空feat-119)
- `sheetmetal_planar_wall.profile` 接受 3…200 点的闭合多边形第一壁，按鞋带面积×厚度验证体积，P10 轮廓一次建成；矩形壁与多边形壁不能互相 resize。[[MCP-P10-04]](../REFERENCE_SYNTAX.md#草图折弯与折弯端让空feat-119)
- 同批交付的 `sheetmetal_bend`/`sheetmetal_rip`/`sheetmetal_split_area`、四种折弯端让空与 `sheetmetal_flange_profile` 的用法和实机边界见 [参考语法](../REFERENCE_SYNTAX.md#草图折弯与折弯端让空feat-119)。

## 监视器支架 TXT 反馈收口

- 终态作业新增 `native_outcome`，区分“原生已明确失败”和“无明确结论”；原生失败但回滚未完成时给 `creo_reconcile_model` → `restore_baseline` 的恢复路线，不重放原作业。钣金模板不匹配与同名残留空模型的原生失败消息补充下一步动作。
- `no_material_removed` 回执给出反向方向、深度区间、草图法向与一行摘要；质量属性新增 `diagnosis`，原生发布材质名、密度、查询码与可换算的 `density_g_cm3`，装配逐实例发布 `component_materials`（上限 256）。`merged_counts` 旁新增 `topology_normalization`，说明归并规则与跨软件不等价限制。导出视图接受 `iso` 别名；启动状态新增 `startup_owner`。
- `creo_erase_session_models(allow_empty_managed)` 只放行“本服务托管、未修改、非装配、无几何特征”的空残留模型；`inspect` 逐项发布空特征计数，token 冻结标志，`apply` 逐项复验。擦除不保存、不删磁盘文件。
- `ExtrudeOp.both_sides` 与 `into_material`：前者等价于 `direction="symmetric"`；后者仅用于切除，原生在创建前沿草图法向测量材料区间，把方向翻到有材料一侧并回执 `cut_direction`，同时 `extrude_depth.depth_span_mm` 给出实际区间。`sketch_frame_mapping` 发布 TXT/SolidWorks Top、Front、Right 视图到 MCP 平面的坐标与方向换算，Top 视图经 Creo 10 实机验证，Front/Right 标为未验证。[BUG-240](../work-items/BUG-240.md)

## 草图圆弧与失败诊断

- `Arc.three_points=[start, on_arc, end]` 由三点精确解圆，`on_arc` 决定短弧/长弧与 `dir`；与端点形式、角度形式互斥，冲突和共线直接报错。
- 失败作业在 compact 结果保留各阶段偏差，`failed_operation.geometry_deviation_summary` 给出一行摘要；`geometry_deviation.stages` 合并 parse 与 Python 轮廓检查，原生未测量时显式 `unavailable`。
- `snap_endpoints=true` 时相邻近共圆弧统一到成员圆并发布 `arc_cocircular` 逐弧位移；弧端点归一化的实际位移由 `arc_endpoint_normalization` 公示，邻接端点跟随实际建造点。装配 `near` 查询显式拒绝并给出逐件替代路线。
- 修复轮廓联合、region 与镜像三个适配器对未派生 `center` 的弧抛 `KeyError`，三点弧与端点式弧现在可以在实机提交、镜像与 region 切削。[BUG-241](../work-items/BUG-241.md)

## 装配级几何审计

`creo_inspect_model` 在装配上新增几何审计块：逐实例世界包围盒 `component_bounds`、按轴极值反查 `bounding_box_extremes`（极值点 → 实例 → 面）、逐实例圆柱面轴 `component_cylindrical_axes`（半径、单位轴、原点、面跨距）、包络自洽 `envelope_consistency`，以及原生再生轮廓 `native_outline_mm` 与 `outline_vs_tessellation` 三口径对照。摘要只带计数与极值，逐实例明细用 `detail="full"`。2026-12-04 Creo 10 实测 46 实例装配：Z 最小 `-42.0` 反查到 `feature_id=76`，205 条圆柱轴未截断，原生轮廓与 tessellation `consistent`（delta `0.042894 mm`）。[FEAT-120](../work-items/FEAT-120.md)

## 作业内保存位置

`creo_execute_plan` 在作业创建前拒绝 mid-plan `save`：执行器只在最后一个操作后保存一次，中间 `save` 是静默 no-op。错误说明 `save is terminal`、无 checkpoint，并给出拆作业、`expected_revision` 与 `creo_reconcile_model`/`restore_baseline` 路线，同时声明 `No job was created`；终止位置的 `save` 行为不变。作业内多 checkpoint 仍待规划。[FEAT-121](../work-items/FEAT-121.md)

## 升级与适用范围

从 0.58.0 升级后需重新编译原生执行器（本版修改 `native/advanced.cpp`、`native/generic.cpp`、`native/planar_wall.cpp` 与 `native/solid_bounds.h`）并重启 MCP 服务。已有 Python 客户端配置继续可用，公开工具数为 119。

本版在 Windows x64 / Python 3.12.10 / Creo 10.0.0.0 上完成钣金 P08/P09/P10、装配审计与草图圆弧实机验收，均含保存重载核验。Creo 9、Creo 12.4 实机与 WorkBuddy 黑盒未复测；P10 完整钣金件的 v5 下游切除/草图求解、FEAT-014 角部让空/斜接/成形、DEV-078 真实样件（Offset/PunchDie、格栅、非 mm）仍按工作卡跟踪。[本版发布记录](../validation/RELEASE-0.59.0.md)
