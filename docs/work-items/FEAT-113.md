# FEAT-113：`creo_list_jobs`/`creo_list_models`/`creo_get_mass_properties` 响应偏慢

**分类：待规划**（2026-12-02 登记；目标版本：未排期）

## 问题与范围

- **来源**：2026-12-02 Creo 10 + `0.55.0` 娃娃机抓取机械爪全流程重建反馈（问题 5）。
- **现象**：同一会话实测 `creo_list_jobs` 17.1 s、`creo_list_models` 7.4 s、`creo_get_mass_properties` 8.2–9.1 s（`jobs/` 下积累了数百个历史作业目录，`models/` 下 40+ 模型）。
- **初步判断**：列表类工具可能逐作业/逐模型读取并解析 manifest/inspection；质量属性走 Toolkit 实时查询含连接开销。需先计时分解（Python 侧文件扫描 vs Toolkit 调用）再决定缓存/索引策略。
- **不做**：本轮不实施优化，避免在未分解耗时来源前改动调度或缓存。

## 验收（规划后填写）

1. 给出三类工具的耗时分解证据（文件扫描、JSON 解析、Toolkit 往返各占多少）。
2. 优化后同环境对比：`creo_list_jobs`/`creo_list_models` 目标 < 2 s，`creo_get_mass_properties` 目标 < 3 s；结果与优化前逐字节一致（允许新增缓存字段）。
3. 单测覆盖缓存失效（新作业/新模型/revision 变化后列表立即可见）。
