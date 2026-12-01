# 治理规则演进与历史说明

本文件承接从 [AGENTS.md](../../AGENTS.md) 抽离的历史时间线、已废止规则背景及例外来源说明，供追溯审计使用；当前生效规则以 `AGENTS.md` 为准。

## 1. 架构迁移背景（DEV-002 ~ DEV-004）

- 早期仓库将 `server.py`、`bridge.py`、`capabilities.py`、`schema.py`、`airfoil.py`、`profile_checks.py`、`seeds.py` 平铺在根目录；当前服务、桥接和启动实现已迁入 `src/creo_mechdog/`（标准可编辑包，见 `pyproject.toml`）。
- 根目录同名文件保留为兼容转发入口，`version.py` 保留唯一版本定义；当前布局与迁移目标分别记录在 [ARCHITECTURE.md](ARCHITECTURE.md)。

## 2. Creo 10 / Creo 9 验收口径演进

- **2026-10-15**：用户取消全项目 Creo 10 独立复测、双版本验收及正式基线门槛，不再因缺少 Creo 10 结果阻塞完成、合入或发布。朋友反馈具体问题后再登记或沿用条目跟进；历史版本、环境和未测事实保留，不把本机通过外推为其他环境通过。
- **Creo 9 与 Toolkit 9**：[BUG-033](../archive/work-items/BUG-033.md) 编译探测修复已实现；本机无 Creo 9 SDK，实机编译及建模运行时均未验收，范围见 [COMPATIBILITY.md](../COMPATIBILITY.md)。

## 3. BUG-001 历史限制与 2026-11-19 常设授权演进

- **2026-10-17**：[BUG-001](../archive/work-items/BUG-001-FEAT-018-RECOVERY.md) 按用户决定关闭，此前实机回归 Creo 卡死根因未定。当时的「停止新的 Toolkit 连接/故障注入、先完成根因核对并确认会话可操作」要求，以及全部失败与恢复记录，按原件逐字节保留在 [BUG-001-recovery-2026-10-17.md](../validation/BUG-001-recovery-2026-10-17.md)、离线快照与工作卡中，**不作为当前规则执行**。
- **2026-11-09 ~ 2026-11-19**：实机放行条件由逐次确认修订为 **2026-11-19 常设授权**（详见 `AGENTS.md`「本机开发联调与实机授权」一节）。历史验收记录、接手清单与反馈原件中残留的「先核对根因 / 确认会话可操作、停止新连接 / 逐次确认」等措辞均为其当时时点的记录，逐字节保留、不改写，也不构成当前规则。

## 4. DEV-092 SDK 头文件例外记录

- **2026-11-19**：用户指定的唯一例外（DEV-092）允许将 `Creo13.4.0.0/includes.zip` 及其 433 个原始头文件保存在 `references/creo13.4.0.0-sdk/`，作为开发查证资料并在本地开发分支登记。该目录保留原始版权声明、原 ZIP 与逐文件 SHA256，不属于项目 MIT 代码，不参与产品构建、常量生成、公开源码包或发布附件；Git archive 通过 `export-ignore` 排除。SDK 版本只按来源目录标注，未独立认证。

## 5. main 文档直通规则（2026-12-01）

- **2026-12-01**：此前「合入或直接提交 `main`（含文档、工程配置）必须同流程发布新版本」把纯叙述文档也绑进发布流程；0.53.0 发布复盘时两段规范澄清（DEV-075 解压单测运行方式、DEV-097 Release body 摘要限制）按旧规则需单独发一个仅文档的补丁版本，或滞留在侧分支等待下一版。鉴于单测证据的源码指纹只哈希 `.py/.h/.hpp/.cpp`，且 `check_release_records --post-release` 与 `check_backlog_counts` 两道记录门禁已覆盖台账单元格、卡首页与 releases 记录的一致性，`AGENTS.md` 与 [RELEASING.md](RELEASING.md) 新增「文档直通」：仅 `.md`、`docs:` 前缀、不动版本标识与门禁消费的元数据、提交后两道门禁通过，即可直接提交 `main` 而不发版；代码、工程配置与元数据合入 `main` 仍必须发版，已发布 Release、标签与附件不回填。
