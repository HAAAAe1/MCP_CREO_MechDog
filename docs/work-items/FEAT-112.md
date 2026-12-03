# FEAT-112：`rotation_matrix` 低精度姿态表的客户端正交化示例

**分类：已有修复但待验收**（2026-12-02 开发分支 `codex/bug-221-224-feedback-diagnostics`；目标版本：0.55.1）

## 问题与范围

- **来源**：2026-12-02 Creo 10 + `0.55.0` 娃娃机抓取机械爪全流程重建反馈（问题 4）。
- **现象**：TXT 8.3 姿态表 X/Y/Z 向量仅 4 位小数，49 行中 20 行残差 `max|R·Rᵀ−I| > 1e-7`（最差 9.46e-5）被准入拒绝；schema 已声明“不转置、不正交化、不修复”，但没有给出客户端处理示例。
- **范围**：只补 `AssemblyPose.rotation_matrix` 描述、`creo_capabilities` 装配姿态说明与 `creo_execute_plan` 文档中的 Gram–Schmidt 伪代码；**不改 1e-7 准入，不新增服务端正交化**（FEAT-012 设计意图）。

## 验收

1. `tools/list` 中 `rotation_matrix` 描述含三步正交化伪代码（x 归一化；y 去掉 x 分量后归一化；z = x×y）并说明行序即局部 X/Y/Z 轴。
2. 单测断言描述文本存在；既有 `rotation_admission` 用例不变。

## 验证记录（2026-12-02）

- **环境与源码**：同 BUG-221（基点 `fd9035d4`，`dirty=true`，`checked_source_sha256=d84e1d24bab34d1704a61a7559b543fbcc3a56541ab3bb0b69f38a4327410855`）。
- **统一检查与全量单测**：`tools/dev_check.py` 通过（4847 用例全部通过，Ruff 零诊断）。
- **Creo 10 实机（stdio MCP 直连）**：`tools/list` 中 `rotation_matrix` 描述与 `creo_capabilities(detail="full", section="families")`（3 页）均包含 Gram–Schmidt 三步伪代码。
- **未测范围**：WorkBuddy 黑盒验收。
