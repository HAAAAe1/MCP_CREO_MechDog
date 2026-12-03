# MCP_CREO_MechDog 0.58.0

2026-12-03 MINOR，公开工具 118，内置种子 12 枚。上一版本：0.57.0。

## 曲面建模前后的离线检查

- 放样前，在 `creo_surface_loft(mode="preflight_references")` 的快照中启用 `check_guide_intersections` 并提供毫米折线，即可定位一条导线漏过哪个截面、是否多次相交或改变了通过截面的顺序。回执附各对折线的最近距离和位置。[放样预检示例](../REFERENCE_SYNTAX.md#离线检查放样引用)
- 检查相切时，`seam.sampled_g1` 综合两条边的间隙、最大折角和双向采样覆盖，记录失败原因。已有接缝测量回执也可从命令行重放。[G1 输入与输出](../REFERENCE_SYNTAX.md#双边接缝的采样-g1)
- 检查曲率连续性时，`creo_inspect_surface_quality` 的 `offline_g2_snapshot` 接受两张双三次 Bézier 曲面片或带两侧一、二阶导数的回执。对于开放 Bézier 边界，程序按弧长取站并自动寻找对应点。改变间距和反转边方向的样件均配齐 17 站，能定位最差站并检出 0.05/mm 的曲率跳变；对应点有多解时报告证据不足。[G2 输入与输出](../REFERENCE_SYNTAX.md#双边接缝的采样-g2)

## 升级与适用范围

从 0.57.0 升级后重启 MCP 服务以加载 Python 更新。已有原生执行器和回调注册可继续使用。结果描述快照所覆盖的采样位置。Creo 9、10、12.4 本轮实机建面、G2 约束施加、保存重载与 WorkBuddy 黑盒仍待单独验收。[本版发布记录](../validation/RELEASE-0.58.0.md)
