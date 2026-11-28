# 0.49.0 反馈：全量单测中 `TemporaryDirectory` 清理被 Windows 文件锁打断，稳定产生 1 error

- 反馈日期：2026-11-28
- 版本：`MCP_CREO_MechDog` **0.49.0**（`main@949c7f6b`，tag `v0.49.0`，工具数 112）
- 关联：与已修复的 [BUG-198](docs/work-items/BUG-198.md)（我方 0.48.3 反馈的 WinError 5 原子替换误判）**同源的 Windows 文件锁问题**；BUG-198 修复了生产代码 `bridge.py` / `panel_session_guard.py` 的重试与清理，但测试侧 `tempfile.TemporaryDirectory` 的清理未纳入防护。

## 一、现象

本机升级到 0.49.0 后，连续两轮 `tools/test_unit.py` 全量单测均在**同一个用例的清理阶段**报 1 error（测试体断言本身全部通过，输出为 `... ERROR` 而非 `... FAIL`）：

| 轮次 | 结果 | 耗时 | run_id |
|---|---|---|---|
| 首轮 | 4592 项 / **1 error** / 4 skipped / exit 1 | 1604.1 s | `a900429906df4727aa90e6ef0506e6e1` |
| 重跑（未改代码/环境） | 4592 项 / **1 error** / 4 skipped / exit 1 | 1629.2 s | `e31d86e1378a4c4b9d6c8e2ec77cc0ed` |

失败用例：`unit.test_toolkit_channel.ToolkitChannel.test_plate_and_generic_submissions_share_one_reservation`

## 二、错误堆栈

```text
ERROR: test_plate_and_generic_submissions_share_one_reservation (...ToolkitChannel...)
Traceback (most recent call last):
  File "...\shutil.py", line 631, in _rmtree_unsafe
    os.rmdir(path)
PermissionError: [WinError 32] 另一个程序正在使用此文件，进程无法访问。:
  '...\.tmp\bug009_bey92s91'
During handling of the above exception, another exception occurred:
  File "...\tempfile.py", line 910, in onexc
    _os.unlink(path)
PermissionError: [WinError 5] 拒绝访问。: '...\.tmp\bug009_bey92s91'
...
  File "...\tempfile.py", line 955, in cleanup
    self._rmtree(self.name, ignore_errors=self._ignore_cleanup_errors)
```

两轮失败的临时目录不同（`bug009_bey92s91` / `bug009_jsy0eh9e`），且失败后目录均为空——即测试体已正常完成，`doCleanups()` 阶段 `TemporaryDirectory` 删除目录时，被外部句柄短暂锁住。

## 三、定位与判定（功能正常，属测试基础设施 flaky）

- 失败来自 `tests/unit/test_toolkit_channel.py` 的 `setUp`：`enterContext(tempfile.TemporaryDirectory(dir=self.checkout / ".tmp", prefix="bug009_"))`，清理由标准库 `TemporaryDirectory` 在 `doCleanups()` 自动执行，**不经过产品代码**。
- 该测试体 `test_plate_and_generic_submissions_share_one_reservation` 的 `Popen` 全部被 mock，未启动真实子进程；断言在两轮中都通过（否则会记为 `FAIL` 而非 `ERROR`）。
- 相关测试文件 `tests/unit/test_toolkit_channel.py` 在本版（0.48.3→0.49.0）**未改动**；全测期间 `ps` 检查无 Creo / worker / nmsd / python 子进程占用。
- **单跑该用例 5/5 通过**（1.0–1.4 s）；**跑整个 `ToolkitChannel` 类 3/3 通过**（22 用例，each ~45 s）。
- 只有在约 27 分钟的全量单测上下文中，该用例固定在接近末尾执行时才会撞上本机外部程序（杀软/文件索引器/WorkBuddy 文件监视）对 `.tmp` 目录的瞬时扫描锁。本机 `.tmp` 下长期存在多批 10 月的空残留目录，佐证该目录被外部机制频繁访问。

## 四、建议（供作者评估，优先级低）

1. `tests/unit/test_toolkit_channel.py` 的 `setUp` 改用 `tempfile.TemporaryDirectory(..., ignore_cleanup_errors=True)`（Python 3.10+ 支持），或封装一个带 WinError 5/32/33 有限重试的 cleanup helper，让全测不因外部瞬时锁出现红字。
2. 若希望与其他测试保持一致，可把 BUG-198 新增的 `_is_readonly_file()` / `_unlink_with_retry()` 思路抽成测试用工具，供 `TemporaryDirectory` 清理复用。
3. 也可考虑在 `test_unit.py` 的临时根目录选择上避开被扫描路径（例如系统临时目录而非仓库内 `.tmp`）。

## 五、说明：为何仍写这份反馈

- 这不是产品功能缺陷，作者可以据此判断是否需要加固测试清理；我如实披露"单跑/整类全通过、仅全测上下文复现"，避免夸大为回归。
- 上一轮我方反馈的同类 WinError 5 问题已被作者逐字节归档并修为 BUG-198（`JSON_REPLACE_TIMEOUT` 1.0→4.0 s、100 次重试、`.tmp` 重试清理），修复质量良好并已验证；本反馈仅覆盖当时未纳入的测试侧边角。

## 六、本轮其余验证（全部通过，供参考）

- 0.48.3→0.49.0（跨 v0.48.4、v0.49.0）：逐件备份运行时文件至 `build/runtime_backup_20261128/`，checkout 6 s 完成，运行时文件完好、tracked 工作树干净，历史反馈文档保留。
- editable 升级到 0.49.0；种子安装完成（种子摘要 `5d9a92e4…`）；native 有改动（generic.cpp / geometry.cpp / panel_run.h），`bridge.py build` 重编译成功（creo_worker.exe 刷新至 16:40，大小 12003840→12017664）。
- stdio 冒烟 3 组全 exit 0：`--protocol-only` / `--offline` / `--protocol-only --legacy-entry`，均 `tool_count=112`、`capability_contract_verified=true`、`capability_pages=3`。
- 0.49.0 版本说明中 BUG-198/199/200/201/FEAT-093 均有对应单测（新增 `tests/unit/test_feedback0483_0471_fixes.py` 14 项），我方 0.48.3 反馈原件已逐字节归档至 `docs/validation/feedback-0.47.1-0.48.3-2026-11-27/originals/v0483-json-replace-winerror5.md`（SHA256 `2cfe9b2d…`，与本轮提交文件一致）。

## 七、未测范围

- Creo 9 / 12.4 实机、外部 WorkBuddy 黑盒；Creo 10 交互式断连保活、真实模态框卡死、超大外部零件加载（均为作者声明的未测范围，本机同样未验证）。
