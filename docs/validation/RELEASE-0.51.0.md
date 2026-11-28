# 发布记录 v0.51.0

2026-11-28 MINOR，公开工具数 112。上一版本：0.50.1（`v0.50.1`，提交 `2779c3674fe28e3b4f6a86ea7625459069c01eec`）。

## 验收范围

基于 `main@2670da411ae6c706014334a166d7fce19574c3b7` 处理 0.49.0 三份外部反馈：

- [BUG-014](../work-items/BUG-014.md)：装配零件级计数假零改为 `null` + `counts_applicability="not_applicable_for_assembly"`，保留组件数、体积、面积与普通零件真实零。
- [BUG-196](../work-items/BUG-196.md)：`surface_areas_available`/`surface_areas_state` 在 compact job 与 inspect 入口统一；`snapshot.at/saved_at` 保持保存时间，新增 `measured_at`/`measured_at_source`。
- [BUG-204](../work-items/BUG-204.md)：只读回调探测 `not_loaded` 不失效普通建模；真实断连保留保护，预检拒绝补 `retry=true` 恢复指引。
- [BUG-201](../work-items/BUG-201.md) / [BUG-193](../work-items/BUG-193.md)：compact `runtime_callable`/`runtime_status` 与顶层 `runtime_callable_summary`；隐藏窗口超时 `hung_window_note`。
- 复用 [DEV-114](../work-items/DEV-114.md)：0.49.0 临时目录清理两次 run ID 与 `2779c367`/`2670da41` 绿色 CI 回填，保留清理断言。
- 复验 [BUG-203](../work-items/BUG-203.md)、[BUG-205](../work-items/BUG-205.md)、[BUG-206](../work-items/BUG-206.md)、[FEAT-094](../work-items/FEAT-094.md)：40 弧焊接、100 mm² 曲面、追加 loft、种子矩阵。

逐项结论与证据：[ACCEPTANCE.md](feedback-0.49.0-2026-11-28/ACCEPTANCE.md) · 紧凑实机摘要：[live/concise.md](feedback-0.49.0-2026-11-28/live/concise.md)。

## 单元与离线门禁

- 本机候选工作树（`dirty=true`，HEAD=`cb05af2b`）：`tools/test_unit.py` 全量通过（4,626 项，6 跳过，0 失败，0 错误，`run_id=97d51c269afa48adb769c0d284bc122f`、`source_fingerprint=aff9e0cd1aa6c24a22c16d9f18499f7cab3fe1ec32f2a9d4bbeb5090c5581520`、`source_file_count=707`）。
- 源码 ZIP 解包至独立目录（无 `.git/`，`git_status="unavailable"`）在隔离 venv 下通过 `tools/test_unit.py`（4,618 项，15 跳过，0 失败，0 错误，`run_id=61cdcb1845b04ad68ee1cc8554c88f70`、`source_fingerprint=62f562b44493114b9add2011545e1bb2befbbb7ea7cce81a53b7cef2fa6a46e1`、`source_file_count=690`）。
- `tools/dev_check.py --skip-unit`：退出码 0，0 lint / 0 unformatted、71 个 C++ 与 619 个 Python 文件、3/3 离线验收通过、`checked_source_sha256=880fac8ecc35b3a3dc25301ecd3333803791dc2b2992595ec003bce5e234a98e`。
- 托管 Windows CI（`main` 提交 `e60aaa9c619dd6304e2923b1d24d42547049628f`）：[运行 46166950303](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46166950303) 通过。

## 逐 ID 状态核对

[主台账](../BACKLOG.md) · [开发入口](../DEVELOPMENT.md) · [版本说明](../release-notes/RELEASE_NOTES_0.51.0.md)

| ID | 交付版本 | 实际 Release | 技术状态 | 卡首页 | 主台账 | 差异说明 |
| --- | --- | --- | --- | --- | --- | --- |
| BUG-014 | 0.51.0 | v0.51.0 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | Creo 10 两实体装配三入口通过；Creo 9 外部原案未重放。 |
| BUG-193 | 0.51.0 | v0.51.0 | 部分交付 | 部分交付 | 部分交付 | 隐藏窗口提示与能力页字段完成；Creo 9/12.4、WorkBuddy 黑盒未测。 |
| BUG-196 | 0.51.0 | v0.51.0 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 三入口面积口径与 `measured_at` 通过；Creo 9/12.4 未测。 |
| BUG-201 | 0.51.0 | v0.51.0 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | compact 可提交性字段通过；Creo 9/12.4 与 WorkBuddy 黑盒未测。 |
| BUG-204 | 0.51.0 | v0.51.0 | 已有修复但待验收 | 已有修复但待验收 | 已有修复但待验收 | 两条件实机通过；Creo 9/12.4 与 WorkBuddy 黑盒未测。 |

本版不新增工具，验证性条目 [BUG-203](../work-items/BUG-203.md)、[BUG-205](../work-items/BUG-205.md)、[BUG-206](../work-items/BUG-206.md)、[DEV-114](../work-items/DEV-114.md) 与 [FEAT-094](../work-items/FEAT-094.md) 的实机/证据回填结论见 [ACCEPTANCE.md](feedback-0.49.0-2026-11-28/ACCEPTANCE.md)；它们的代码交付版本仍为 0.50.x。

## 附件与远端核对

- `MCP_CREO_MechDog-0.51.0-source.zip`
- `MCP_CREO_MechDog-0.51.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.51.0-seed-library.zip`
- `MCP_CREO_MechDog-0.51.0-seed-library.zip.sha256`

种子包 SHA256 为 `e7cce997961a57eb3dada8f88323a1a6bad0025ec4f3a5b55f08cd55dcc05282`，源码包 SHA256 为 `e645f8768ec38c7dbdf155163262b753d698ff53833559a78ec58353d8861a8f`。源码包摘要记录在同名 `.zip.sha256` sidecar，种子包摘要同样记录在其同名 sidecar；两个 sidecar 分别与对应 ZIP 一致。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.51.0)

发布后核对：Release `461711257`（非 draft、非 prerelease），发布时间 `2026-11-28T16:56:43Z`；`tools/check_release_assets.py --tag v0.51.0 --dir build\release-assets\v0.51.0 --body-file build\release-0.51.0\release-body.md` 退出码 0（四附件齐全、两个 sidecar 与 ZIP 一致、Release body 自证通过），`gh api` 四个附件 `state=uploaded` 且 `digest` 与下载重算一致。
