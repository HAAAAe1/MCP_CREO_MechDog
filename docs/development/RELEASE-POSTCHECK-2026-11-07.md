# 发布后附件核对记录（2026-11-07）

本文件补记 [DEV-075](../work-items/DEV-075.md) 指出的缺口：`RELEASING.md` 第 7 步要求「发布后用 `gh release view` 或 `tools/check_release_assets.py --tag <tag>` 核对远端恰有四个附件、两个 sidecar 与对应远端 ZIP 摘要一致，核对结果写入发布记录」，但此前只在各版 `RELEASE-*.md` 里记结论，没有可复核的发布后留存。原有小节记录**发布之后**对远端实际对象的重新下载与重算结果；2026-11-08新增小节另标历史索引、外部元数据和未核验事实；发布前的本地打包、CI 与验收结论仍以各版版本说明和发布记录为准。

## v0.60.1（2026-12-06，打包时点）

交付多弧刚体求解去多余 `ProSectionAutodim`、`auto` 含弧坐标求解与挂死会话强制拉起，以及多特征链式镜像、同计划圆角/倒角镜像展开、圆孔接缝点圆柱接缝边过滤与装配 `component_bounds`/`component_cylindrical_axes` 分段分页。[版本说明](../release-notes/RELEASE_NOTES_0.60.1.md) · [发布记录](../validation/RELEASE-0.60.1.md)

- `MCP_CREO_MechDog-0.60.1-source.zip`
- `MCP_CREO_MechDog-0.60.1-source.zip.sha256`
- `MCP_CREO_MechDog-0.60.1-seed-library.zip`
- `MCP_CREO_MechDog-0.60.1-seed-library.zip.sha256`

种子包 SHA256 为 `973c85f851738154f08006d4bb04d31dbca0f6a62c05386c8f16bb2fe057131a`，12 枚种子共 30 个文件，两次独立构包一致。源码包与种子包的摘要分别位于同名 sidecar。发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.60.1)

### v0.60.1 发布后核对

GitHub REST API 和 `git ls-remote origin` 核对时间为 `2026-12-06T03:53:36Z`（北京时间 `2026-12-06T11:53:36+08:00`）。[正式 Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.60.1) 为 Release `470880156`，发布于 `2026-12-06T03:52:52Z`（北京时间 `2026-12-06T11:52:52+08:00`）。API 确认为公开正式版，非草稿、非 Pre-release。远端附注标签 `33811ddf5be8312fac22425da264ae7b356a1543` 解引用为发布时远端 `main` 的提交 `b2feba8bb31e3cd588bb5bdcb93f292d263d57dd`，与本地标签及源码包来源一致。

在 Windows 的 UTF-8 模式下运行 `tools/check_release_assets.py --tag v0.60.1`，退出码 0，输出 `v0.60.1: four assets downloaded and verified; both sidecars match; release body self-proof verified`。另用 GitHub REST API 核对四个附件的大小与 digest，与本地发布物逐项一致。

| 附件 | 字节数 | 下载实算及 API SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.60.1-source.zip` | 12,735,829 | `ee5507a4151a732c61917ae722e5227c633b2cbeb11c8770d9a06afde6f7b573` |
| `MCP_CREO_MechDog-0.60.1-source.zip.sha256` | 101 | `1e2d9175c3d57ca868a3291e98a98c8e572b8e2d9df51f7b034fd843e93335f8` |
| `MCP_CREO_MechDog-0.60.1-seed-library.zip` | 672,494 | `973c85f851738154f08006d4bb04d31dbca0f6a62c05386c8f16bb2fe057131a` |
| `MCP_CREO_MechDog-0.60.1-seed-library.zip.sha256` | 107 | `51f7feef7dc036f489a210fabfdaeb3b04bcc8966088258035afa1123689a753` |

工作树 `b2feba8b` 上 `tools/test_unit.py`（run_id `bd90059e988d45b7a9ab22da73329a48`）共登记 5138 项，其中 6 项跳过，失败与错误均为 0。已复核 [BUG-244](../work-items/BUG-244.md) 与 [BUG-245](../work-items/BUG-245.md) 的交付内容与本版实际能力相符。独立解压源码包的全量单测、Creo 9/Creo 12.4 实机与 WorkBuddy 黑盒仍按工作卡跟踪。

## v0.60.0（2026-12-06，打包时点）

交付含弧坐标轮廓的刚体求解与显式重定圆心、共点弧输入诊断、插值样条标注提示与有界自动标注、可恢复的托管模型归档，以及位姿分页与 `creo_get_job(detail="poll")` 轻量轮询。[版本说明](../release-notes/RELEASE_NOTES_0.60.0.md) · [发布记录](../validation/RELEASE-0.60.0.md)

- `MCP_CREO_MechDog-0.60.0-source.zip`
- `MCP_CREO_MechDog-0.60.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.60.0-seed-library.zip`
- `MCP_CREO_MechDog-0.60.0-seed-library.zip.sha256`

种子包 SHA256 为 `43437572cc026b0daac36f8f65c6e0740e3835404d82a8ed86a0590cee8b6eed`，12 枚种子共 30 个文件，两次独立构包一致。源码包与种子包的摘要分别位于同名 sidecar。发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.60.0)

### v0.60.0 发布后核对

GitHub REST API 和 `git ls-remote origin` 核对时间为 `2026-12-06T00:10:28Z`（北京时间 `2026-12-06T08:10:28+08:00`）。[正式 Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.60.0) 为 Release `470759591`，发布于 `2026-12-06T00:10:07Z`（北京时间 `2026-12-06T08:10:07+08:00`）。API 确认为公开正式版，非草稿、非 Pre-release。远端附注标签 `50d8ccbed4df80136b432c7f3a3415f46c1d3970` 解引用为发布时远端 `main` 的提交 `3d9d8e1ba8f447942d4b95ad467b4700aff45fb9`，与本地标签及源码包来源一致。

在 Windows 的 UTF-8 模式下运行 `tools/check_release_assets.py --tag v0.60.0`，退出码 0，输出 `four assets downloaded and verified; both sidecars match; release body self-proof verified`。另用 API 与 `gh release download` 核对四个附件，逐件重算 SHA256 并比对 API 的大小、digest 与本地发布物。

| 附件 | 字节数 | 下载实算及 API SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.60.0-source.zip` | 12,707,851 | `32172a9f9f6c362cfcc7ef40ecf1aa3cd903142431b88441716dfdded495fa97` |
| `MCP_CREO_MechDog-0.60.0-source.zip.sha256` | 101 | `4317de9c53a6ca25685470da12755bd143972a98d2dc334f92c90887f3f7d6b1` |
| `MCP_CREO_MechDog-0.60.0-seed-library.zip` | 672,493 | `43437572cc026b0daac36f8f65c6e0740e3835404d82a8ed86a0590cee8b6eed` |
| `MCP_CREO_MechDog-0.60.0-seed-library.zip.sha256` | 107 | `b20402523f5b1b55a676eb5bedb85a284d5d3c581800c260707d6caa68745bd5` |

使用实际发布源码包在仓库外新建独立 Python 3.12.10 环境，安装 `requirements-dev.txt` 并核实导入来自解压目录。运行 `tools/test_unit.py` 共登记 5121 项，其中 17 项跳过，失败与错误均为 0；分发源码指纹 `96598b4c97cf49651ccf8ae8f44213d3123644bfd913da9ce20d53adadfb2151`（无 Git 元数据）。工作树的 5129 项回归含 6 项跳过。

已复核 [BUG-242](../work-items/BUG-242.md)、[FEAT-122](../work-items/FEAT-122.md)、[FEAT-023](../work-items/FEAT-023.md) 与 [BUG-236](../work-items/BUG-236.md) 的交付内容与本版实际能力相符。Creo 9、Creo 12.4 实机与 WorkBuddy 黑盒仍按工作卡跟踪。

## v0.59.0（2026-12-05，打包时点）

交付钣金局部折弯与成形加料直接能力（`sheetmetal_flange.auto_relief`、`sheetmetal_bend.height` 自由边直达折边、`sheetmetal_attached_wall` 既有钣金体加料）、监视器支架 TXT 反馈收口、草图三点圆弧与失败诊断、装配级几何审计、mid-plan `save` 拒绝以及 `sheetmetal_flange_profile` 实机解锁。[版本说明](../release-notes/RELEASE_NOTES_0.59.0.md) · [发布记录](../validation/RELEASE-0.59.0.md)

- `MCP_CREO_MechDog-0.59.0-source.zip`
- `MCP_CREO_MechDog-0.59.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.59.0-seed-library.zip`
- `MCP_CREO_MechDog-0.59.0-seed-library.zip.sha256`

种子包 SHA256 为 `a7161c7a5a258e9dcc284da541e7b2a19e23fd3ac7e6783e33beddd23435c6e6`，12 枚种子共 30 个文件，两次独立构包一致。源码包与种子包的摘要分别位于同名 sidecar。发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.59.0)

### v0.59.0 发布后核对

GitHub REST API 和 `git ls-remote origin` 核对时间为 `2026-12-05T12:31:58Z`（北京时间 `2026-12-05T20:31:58+08:00`）。[正式 Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.59.0) 为 Release `470298349`，发布于 `2026-12-05T12:20:36Z`（北京时间 `2026-12-05T20:20:36+08:00`）。API 确认为公开正式版，Latest 指向 `v0.59.0`。远端附注标签 `8e2ccf5ef9090f4b2e71166134fb1d7fc5cfb63b` 解引用为发布时远端 `main` 的提交 `393f8de74c33038921d463efc499267f8458a33a`，与本地标签及源码包来源一致。

在 Windows 的 UTF-8 模式下运行 `tools/check_release_assets.py --tag v0.59.0`，退出码 0，输出 `four assets downloaded and verified; both sidecars match; release body self-proof verified`。另用 `gh release download v0.59.0` 下载四个附件，逐件重算 SHA256 并比对 API 的大小、digest 与本地发布物。

| 附件 | 字节数 | 下载实算及 API SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.59.0-source.zip` | 12,627,485 | `16079ad05800bac9ccc170739e586278658e5858fa37be8dc06fb23be5e7dd2e` |
| `MCP_CREO_MechDog-0.59.0-source.zip.sha256` | 101 | `223df633914d29c33006aa415345855fac76a7ace3ea5a0dd75b4f5ed734d8e9` |
| `MCP_CREO_MechDog-0.59.0-seed-library.zip` | 672,494 | `a7161c7a5a258e9dcc284da541e7b2a19e23fd3ac7e6783e33beddd23435c6e6` |
| `MCP_CREO_MechDog-0.59.0-seed-library.zip.sha256` | 107 | `3bb5a7554a60dde5cfc480a14e8b331e27d0c2801f1595715804b009919ad5fe` |

使用实际发布源码包在仓库外新建独立 Python 3.12.10 环境，安装 `requirements-dev.txt` 并核实导入来自解压目录。运行 `tools/test_unit.py` 共登记 5093 项，其中 17 项跳过，失败与错误均为 0；分发源码指纹 `75cff30ed4b7e9b28f77525bb8486a0e5aec8d12a73729a2ef862b1dc3db17ea`（无 Git 元数据，795 个文件）。工作树的 5101 项回归含 6 项跳过。与上一版正式源码包比对，第三方头与许可未修改，81 份原生源文件存在本版变更。

已复核 [BUG-240](../work-items/BUG-240.md)、[BUG-241](../work-items/BUG-241.md)、[FEAT-119](../work-items/FEAT-119.md)、[FEAT-120](../work-items/FEAT-120.md)、[FEAT-121](../work-items/FEAT-121.md) 与 [DEV-078](../work-items/DEV-078.md) 的交付内容与本版实际能力相符。Creo 9、Creo 12.4 实机与 WorkBuddy 黑盒仍按工作卡跟踪。

## v0.58.0（2026-12-04，打包时点）

交付放样导线与截面折线的交点和顺序预检、接缝双向采样 G1 相切判定、G2 曲率差检查与开放边自动配对。[版本说明](../release-notes/RELEASE_NOTES_0.58.0.md) · [发布记录](../validation/RELEASE-0.58.0.md)

- `MCP_CREO_MechDog-0.58.0-source.zip`
- `MCP_CREO_MechDog-0.58.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.58.0-seed-library.zip`
- `MCP_CREO_MechDog-0.58.0-seed-library.zip.sha256`

种子包 SHA256 为 `64aa4f29f1571822aa40fa489870cfdbfa67a96f15ea6a4b9211f7cfe06febc3`，12 枚种子共 30 个文件，两次独立构包一致。源码包与种子包的摘要分别位于同名 sidecar。发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.58.0)

### v0.58.0 发布后核对

GitHub REST API 和 `git ls-remote origin` 核对时间为 `2026-12-04T01:00:47+00:00`（北京时间 `2026-12-04T09:00:47+08:00`）。[正式 Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.58.0) 为 Release `468546318`，发布于 `2026-12-04T00:58:49Z`（北京时间 `2026-12-04T08:58:49+08:00`）。API 确认为公开正式版，Latest 指向 `v0.58.0`。远端附注标签 `f3c227c4ee899300acc53bb95d33ab7900064ce7` 解引用为发布时远端 `main` 的提交 `9d13d6a70ea714b0454f3be840c52d5f2c571494`，与本地标签及源码包来源一致。

在 Windows 的 UTF-8 模式下运行 `tools/check_release_assets.py --tag v0.58.0`，退出码 0。另用 `gh release download v0.58.0` 下载四个附件，逐件重算 SHA256 并比对 API 的大小、digest 与本地发布物。使用 API 返回的公开正文和下载目录复核，两个 ZIP 的 sidecar 内容及 Release 正文中的摘要均一致。

| 附件 | 字节数 | 下载实算及 API SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.58.0-source.zip` | 12,348,525 | `9896fef01f295fc998d7a454dc64400e4eb64db4430d330fdb9f726497c3cdc1` |
| `MCP_CREO_MechDog-0.58.0-source.zip.sha256` | 101 | `7fbb9b99d3bb08fa160aaab4e9980236566ac293cf33c5155d626cfd310f260c` |
| `MCP_CREO_MechDog-0.58.0-seed-library.zip` | 672,494 | `64aa4f29f1571822aa40fa489870cfdbfa67a96f15ea6a4b9211f7cfe06febc3` |
| `MCP_CREO_MechDog-0.58.0-seed-library.zip.sha256` | 107 | `e562c07b928c75b2c9be5b5affa7baa51ae7fee49f1301c14a22efa2415cd1fc` |

使用实际发布源码包新建独立 Python 3.12.10 环境，安装 `requirements-dev.txt` 并核实导入来自解压目录。运行 `tools/test_unit.py` 的 4914 项中 17 项跳过，失败与错误均为 0，分发源码指纹 `9080679eaa640267313e361d66faefc02d967bd25b8b3f85a27f45e0e8fa4d6d`（无 Git 元数据）。工作树的 4914 项回归含 15 项跳过。与上一版正式源码包比对，81 份原生源码和许可文件逐字节相同。

已复核 [FEAT-099](../work-items/FEAT-099.md) 的采样 G1 以及 [FEAT-101](../work-items/FEAT-101.md) 的网格预检、采样 G2 和自动配对与本版实际交付相符。原生树、实机 G2 约束及 WorkBuddy 黑盒仍按工作卡跟踪。

## v0.57.0（2026-12-03，打包时点）

交付 [BUG-237](../work-items/BUG-237.md)–[BUG-239](../work-items/BUG-239.md) 与 [FEAT-117](../work-items/FEAT-117.md)–[FEAT-118](../work-items/FEAT-118.md)（实体 `loft` 任意平行截面/闭合预检与面板取消/包围盒与顶点对应防扭曲后验、`plan_file` `PLAN_FILE_NOT_ARRAY` 结构化工具错误、再生失败特征名与原因、原生质量属性回退与完整 `inertia` 惯性张量、`sweep` 截面帧文档与偏差校验、切除多实体作用域 `scope.body_ids`、特征级与 `quilt_feature` 镜像及 `inspect quilts` 暴露 `id`/`name`、对称带拔模自动拆分与圆角自交预检、同草图相接闭合环自动并集、轻量 `status` 视图、`feature_state` 默认包含依赖及 `round` 集合链标记/装配副本口径）。[版本说明](../release-notes/RELEASE_NOTES_0.57.0.md) · [发布记录](../validation/RELEASE-0.57.0.md)

- `MCP_CREO_MechDog-0.57.0-source.zip`
- `MCP_CREO_MechDog-0.57.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.57.0-seed-library.zip`
- `MCP_CREO_MechDog-0.57.0-seed-library.zip.sha256`

种子包 SHA256 为 `d3cebe358fc0abbf485cb10ca9bf976d4bc5b21068020409da6c6265511f8ba2`（30 文件 / 12 种子，重建两次稳定）。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.57.0)

### v0.57.0 发布后核对

（2026-12-03）

- 发布记录：Release `467536705`（`RE_kwDOU_ueTM4b3gtB`，非 draft、非 prerelease），发布时间 `2026-12-03T09:53:28Z`（`2026-12-03T17:53:28+08:00`），附注标签 `v0.57.0`（`f53339e21cfd1324f50487d8513203d924852b9d`）-> 主干提交 `1fe17520961bf6ad0ec9ae0fc13b66e0faf343d3`。
- 远端核对：经 `gh release download v0.57.0 --dir build/release-assets/v0.57.0 --clobber` 下载全部四件附件后执行 `tools/check_release_assets.py --tag v0.57.0 --version 0.57.0 --dir build/release-assets/v0.57.0 --body-file build/release-0.57.0/release-body.md`，退出码 0（`local_verified: four assets present; both sidecars match (version 0.57.0); release body self-proof verified`）。

| 附件 | 字节数 | API digest 与下载重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.57.0-source.zip` | 12,306,853 | `b470f231048afe317c8ee4c00ba87bfea27f4fd33a83c4731c41919dce8c2392` |
| `MCP_CREO_MechDog-0.57.0-source.zip.sha256` | 101 | `9c2dcecdff1579347594d6f522932dbc51eb2537e528e71aad0181ac5fa5faeb` |
| `MCP_CREO_MechDog-0.57.0-seed-library.zip` | 672,494 | `d3cebe358fc0abbf485cb10ca9bf976d4bc5b21068020409da6c6265511f8ba2` |
| `MCP_CREO_MechDog-0.57.0-seed-library.zip.sha256` | 107 | `dab5f4cf4cc6efeca8d33ef7bce5ca2335f3642a896925c83ebfdea9b18e8ff4` |

## v0.56.0（2026-12-03，打包时点）

交付 [BUG-230](../work-items/BUG-230.md)–[BUG-236](../work-items/BUG-236.md) 与 [FEAT-115](../work-items/FEAT-115.md)–[FEAT-116](../work-items/FEAT-116.md)（`axis_pattern`/`linear_pattern` 体积回执与 `identical` 重叠未合并告警、多组 `round` 一次性巡检缓存与 `reference_mode="sequential"` 及探测心跳、`full_circle: true` 严格整圆校验、`revolve` 缺中心线 `REVOLVE_AXIS_MISSING`、`operations_received`/`operations_accepted` 与计划示例、`arc`/`plane` 字段建议、`creo_get_job` 精简轮询建议、显式 `rotation_input="orthonormalize"` 及独立工具 `creo_linear_pattern`）。[版本说明](../release-notes/RELEASE_NOTES_0.56.0.md) · [发布记录](../validation/RELEASE-0.56.0.md)

- `MCP_CREO_MechDog-0.56.0-source.zip`
- `MCP_CREO_MechDog-0.56.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.56.0-seed-library.zip`
- `MCP_CREO_MechDog-0.56.0-seed-library.zip.sha256`

种子包 SHA256 为 `051135915686b1952cb3f02248fa7f36db51e0245996c4ae1223d038fb253841`（30 文件 / 12 种子，重建两次稳定）。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.56.0)

### v0.56.0 发布后核对

（2026-12-03）

- 发布记录：Release `467194988`（`RE_kwDOU_ueTM4b2NRs`，非 draft、非 prerelease），发布时间 `2026-12-03T03:02:13Z`（`2026-12-03T11:02:13+08:00`），附注标签 `v0.56.0`（`e8b6cc4667b7361baaa50f6495ffdad3c86f68c7`）-> 主干提交 `c414d67e74c36a1507362ee016041ebb9c54dba5`。
- 远端核对：经 `gh release download v0.56.0 --dir build/release-assets/v0.56.0 --clobber` 下载全部四件附件后执行 `tools/check_release_assets.py --tag v0.56.0 --version 0.56.0 --dir build/release-assets/v0.56.0 --body-file build/release-0.56.0/release-body.md`，退出码 0（`local_verified: four assets present; both sidecars match (version 0.56.0); release body self-proof verified`）。

| 附件 | 字节数 | API digest 与下载重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.56.0-source.zip` | 12,264,290 | `a48f5ffbc31e9eae755deef0a5663b45597c3169754cdad4bf596d37c729e734` |
| `MCP_CREO_MechDog-0.56.0-source.zip.sha256` | 101 | `5436ea18d485f5ac7a98f250809aa7836ceaefe42a88c119ba9666bafa8b0040` |
| `MCP_CREO_MechDog-0.56.0-seed-library.zip` | 672,494 | `051135915686b1952cb3f02248fa7f36db51e0245996c4ae1223d038fb253841` |
| `MCP_CREO_MechDog-0.56.0-seed-library.zip.sha256` | 107 | `90f3610e54424c57d8b56424bd9a6ea9f2d66b594122fb18ace44a7b6ad4546c` |

## v0.55.1（2026-12-03，打包时点）

交付 [BUG-221](../work-items/BUG-221.md)–[BUG-229](../work-items/BUG-229.md) 与 [FEAT-112](../work-items/FEAT-112.md)（拉伸 `through_all`/对称总深与 `draft_angle` 退化预检、草图焊接参数耦合与斜壁 `u_axis`/`v_axis` 推导规则、`creo_list_components` 非法字段诊断、`creo_get_job(detail="full")` 每页顶层 `saved_file_reloaded_and_verified`、`creo_new_loft_part` `snap_endpoints`/`weld` 预检修复、`BLEND_CALLBACK_SETUP_REQUIRED` 12 枚种子与装配替代路径、`rotation_matrix` 客户端正交化示例及 `creo_get_job` 长任务/`sections=[]` 说明）。[版本说明](../release-notes/RELEASE_NOTES_0.55.1.md) · [发布记录](../validation/RELEASE-0.55.1.md)

- `MCP_CREO_MechDog-0.55.1-source.zip`
- `MCP_CREO_MechDog-0.55.1-source.zip.sha256`
- `MCP_CREO_MechDog-0.55.1-seed-library.zip`
- `MCP_CREO_MechDog-0.55.1-seed-library.zip.sha256`

种子包 SHA256 为 `cfbb7c8ae89e3f97efbf0aa26173d63cbc9b677a7f0762ccdaac2f7b7a2a718f`（30 文件 / 12 种子，重建两次稳定）。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.55.1)

### v0.55.1 发布后核对

（2026-12-03）

- 发布记录：Release `467110765`（`RE_kwDOU_ueTM4b14tt`，非 draft、非 prerelease），发布时间 `2026-12-03T01:08:15Z`（`2026-12-03T09:08:15+08:00`），附注标签 `v0.55.1`（`34cc1cbe91c6fdfed46f29428687695f2a9cb19d`）-> 主干提交 `215934187e46fa018fb8fc90c8939c2ca44f8951`。
- 远端核对：执行 `.\.venv\Scripts\python.exe tools\check_release_assets.py --tag v0.55.1 --version 0.55.1` 直接下载远端四件附件并拉取线上 Release 正文，退出码 0（`v0.55.1: four assets downloaded and verified; both sidecars match; release body self-proof verified`）。

| 附件 | 字节数 | API digest 与下载重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.55.1-source.zip` | 12,237,519 | `850d67bfbd7afde362a73d88af90ce63f401be9c87ae2a25b1acb7473d811cc6` |
| `MCP_CREO_MechDog-0.55.1-source.zip.sha256` | 101 | `7baa603d2d40320a1748c159c3dc18449a60c0a44415249e1d46d2228a6af765` |
| `MCP_CREO_MechDog-0.55.1-seed-library.zip` | 672,494 | `cfbb7c8ae89e3f97efbf0aa26173d63cbc9b677a7f0762ccdaac2f7b7a2a718f` |
| `MCP_CREO_MechDog-0.55.1-seed-library.zip.sha256` | 107 | `9d4f82b128c9de83d94d8dc3a43f90bcc9ee042e045d4399c52e853c445e64d4` |

## v0.55.0（2026-12-02，打包时点）

交付 [FEAT-106](../work-items/FEAT-106.md)–[FEAT-110](../work-items/FEAT-110.md)（草图 `rounded_rectangle`/`slot` 原语、`creo_new_loft_part(response_detail="compact")`、`ExtrudeOp.b_spline_cut_approximation_segments`、原生 `ExtrudeOp.draft_angle`、`ExtrudeOp.mirror_plane`、单零件分色 `creo_recolor_part` 及 12 枚验证种子）与 [FEAT-086](../work-items/FEAT-086.md)/[FEAT-029](../work-items/FEAT-029.md)（`creo_surface_loft(mode="preflight_references")` 离线端点预检与放样前就绪诊断）。[版本说明](../release-notes/RELEASE_NOTES_0.55.0.md) · [发布记录](../validation/RELEASE-0.55.0.md)

- `MCP_CREO_MechDog-0.55.0-source.zip`
- `MCP_CREO_MechDog-0.55.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.55.0-seed-library.zip`
- `MCP_CREO_MechDog-0.55.0-seed-library.zip.sha256`

种子包 SHA256 为 `17585e9f766afc94a4bee9ed1fa8119fe8ad02934444db594769826170d94386`（30 文件 / 12 种子，重建两次稳定）。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.55.0)

### v0.55.0 发布后核对

（2026-12-02）

- 发布记录：Release `466124286`（`RE_kwDOU_ueTM4byH3-`，非 draft、非 prerelease），发布时间 `2026-12-02T10:19:54Z`（`2026-12-02T18:19:54+08:00`），附注标签 `v0.55.0`（`d1d53f7915652f50c8cef77314576a917d9accae`）-> 主干提交 `d5b9ad764d07e4ae7cea2a27f43f020e78cceb00`。
- 远端核对：经 `gh release download v0.55.0 --dir build/release-assets/v0.55.0 --clobber` 下载全部四件附件后执行 `tools/check_release_assets.py --tag v0.55.0 --version 0.55.0 --dir build/release-assets/v0.55.0 --body-file build/release-0.55.0/release-body.md`，退出码 0（`local_verified: four assets present; both sidecars match (version 0.55.0); release body self-proof verified`）。

| 附件 | 字节数 | API digest 与下载重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.55.0-source.zip` | 12,201,450 | `3fe86277b3bb75c2a42b12d806665f08b9a14765f912062af0cfe77158fa8d48` |
| `MCP_CREO_MechDog-0.55.0-source.zip.sha256` | 101 | `4b6fc4198c231d519d8c98193babc0adb7a146b0ccba6a59713ecfa008432cae` |
| `MCP_CREO_MechDog-0.55.0-seed-library.zip` | 672,494 | `17585e9f766afc94a4bee9ed1fa8119fe8ad02934444db594769826170d94386` |
| `MCP_CREO_MechDog-0.55.0-seed-library.zip.sha256` | 107 | `765e6d03c5cf61dde50d55c00596c1f4445832ef1d268f0364af84aa443219a5` |

## v0.54.2（2026-12-02，打包时点）

交付 [FEAT-105](../work-items/FEAT-105.md) 草图 `Arc` 端点坐标构造（`center + start + end + dir`）与 `execute_plan` / `axis_pattern` 引导完善。[版本说明](../release-notes/RELEASE_NOTES_0.54.2.md) · [发布记录](../validation/RELEASE-0.54.2.md)

- `MCP_CREO_MechDog-0.54.2-source.zip`
- `MCP_CREO_MechDog-0.54.2-source.zip.sha256`
- `MCP_CREO_MechDog-0.54.2-seed-library.zip`
- `MCP_CREO_MechDog-0.54.2-seed-library.zip.sha256`

种子包 SHA256 为 `1bd411e35dd28b558a7d959e229a218b74792d197e9c8e45b178536933e4e30e`（24 文件 / 9 种子，重建两次稳定）。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.54.2)

### v0.54.2 发布后核对

（2026-12-02）

- 发布记录：Release `465768610`（`RE_kwDOU_ueTM4bwxCi`，非 draft、非 prerelease），发布时间 `2026-12-02T03:22:36Z`（`2026-12-02T11:22:36+08:00`），附注标签 `v0.54.2` -> 主干提交 `b22e50c4fb661e3533fe1dacc6eb066c688f3132`。
- 远端核对：因 `check_release_assets.py` 内置 30 秒下载超时，改用 `gh release download v0.54.2 --dir build/release-assets/v0.54.2 --clobber` 独立下载四件附件后执行 `tools/check_release_assets.py --tag v0.54.2 --version 0.54.2 --dir build/release-assets/v0.54.2 --body-file build/release-0.54.2/release-body.md`，退出码 0（`local_verified: four assets present; both sidecars match (version 0.54.2); release body self-proof verified`）。

| 附件 | 字节数 | API digest 与下载重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.54.2-seed-library.zip` | 493442 | `1bd411e35dd28b558a7d959e229a218b74792d197e9c8e45b178536933e4e30e` |
| `MCP_CREO_MechDog-0.54.2-seed-library.zip.sha256` | 107 | `dafe0275f60a25a8ac3dec654e09224c63b910214e6616cb2005bb07ea6e82db` |
| `MCP_CREO_MechDog-0.54.2-source.zip` | 11974809 | `82b2a4b57ec310a383b0a3040669980442155ce4bbd5ac85e86eeb34baeddf6b` |
| `MCP_CREO_MechDog-0.54.2-source.zip.sha256` | 101 | `45ca073b8f26e8288708456223af1d874edf705d44b1eb2a1333a8a3e8eeea95` |

- 未测范围：Creo 9 / 12.4 本机实机、WorkBuddy 黑盒验收与 DEV-075 解压源码包独立单测未在本轮另行执行；`BUG-217` 仍处于 `仍需修复` 状态。

## v0.54.1（2026-12-01，打包时点）

交付 [BUG-216](../work-items/BUG-216.md) `geometry_selector(point_mm)` 支持样条边匹配、[BUG-218](../work-items/BUG-218.md) `datum_feature` 支持系统默认基准面名 `RIGHT`/`TOP`/`FRONT` 回退，以及 [BUG-219](../work-items/BUG-219.md) `creo_session_status` 与 `creo_callback_status` 回调就绪状态口径统一。[版本说明](../release-notes/RELEASE_NOTES_0.54.1.md) · [发布记录](../validation/RELEASE-0.54.1.md)

- `MCP_CREO_MechDog-0.54.1-source.zip`
- `MCP_CREO_MechDog-0.54.1-source.zip.sha256`
- `MCP_CREO_MechDog-0.54.1-seed-library.zip`
- `MCP_CREO_MechDog-0.54.1-seed-library.zip.sha256`

种子包 SHA256 为 `1b73dd52f847accc54c44166a1a604b89c82617420d044f200d7ebea17f0d7be`（24 文件 / 9 种子，重建两次稳定）。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.54.1)

### v0.54.1 发布后核对

（2026-12-02）

- 发布记录：Release `465025720`（`RE_kwDOU_ueTM4bt7q4`，非 draft、非 prerelease），发布时间 `2026-12-01T16:11:13Z`，核对完成时间 `2026-12-01T16:18:45Z`（`2026-12-02T00:18:45+08:00`），附注标签 `v0.54.1` -> 主干提交 `d116a9c9570dee9af8df897cbf56275a9e577dac`。
- 远端核对：`$env:PYTHONUTF8="1"; .\.venv\Scripts\python.exe tools\check_release_assets.py --tag v0.54.1` 退出码 0（`v0.54.1: four assets downloaded and verified; both sidecars match; release body self-proof verified`）。

| 附件 | 字节数 | API digest 与下载重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.54.1-seed-library.zip` | 493442 | `1b73dd52f847accc54c44166a1a604b89c82617420d044f200d7ebea17f0d7be` |
| `MCP_CREO_MechDog-0.54.1-seed-library.zip.sha256` | 107 | `aafa39e5dff3c4718ed01ea0dc86b65618f2cea643caea2ee28099ca281a067b` |
| `MCP_CREO_MechDog-0.54.1-source.zip` | 11965426 | `5c530fb196cc576a40b0e96deee4284491f74af9f0dab60ce0d07eb1034b08ce` |
| `MCP_CREO_MechDog-0.54.1-source.zip.sha256` | 101 | `59f6cd506a7bfb00e59d55117e5ddf649e192d00f51a91ad429d391811112f96` |

- 未测范围：Creo 9 / 12.4 本机实机、WorkBuddy 黑盒验收与 DEV-075 解压源码包独立单测未在本轮另行执行；`BUG-217` 仍处于 `仍需修复` 状态。

## v0.54.0（2026-12-01，打包时点）

交付 [FEAT-096](../work-items/FEAT-096.md) 第二轮快照折线与只读工具 `creo_measure_edge_nearest`、[FEAT-030](../work-items/FEAT-030.md) 种子预检文件头版本与同哈希历史、[FEAT-103](../work-items/FEAT-103.md) 受管模型列表按状态过滤、[FEAT-104](../work-items/FEAT-104.md) 装配组件按 `label` 移除、[BUG-205](../work-items/BUG-205.md) release 41 元素树准入前置判断修复，以及 [BUG-212](../work-items/BUG-212.md) `regen_method` 参数、[BUG-213](../work-items/BUG-213.md) 最近点入口严格校验、[BUG-215](../work-items/BUG-215.md) 桌面脱离恢复 runner 崩溃修复。[版本说明](../release-notes/RELEASE_NOTES_0.54.0.md) · [发布记录](../validation/RELEASE-0.54.0.md)

- `MCP_CREO_MechDog-0.54.0-source.zip`
- `MCP_CREO_MechDog-0.54.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.54.0-seed-library.zip`
- `MCP_CREO_MechDog-0.54.0-seed-library.zip.sha256`

种子包 SHA256 为 `f69b7048e686b39d91e4c628215d0f6970cce8b10c971374741ca6849669910a`（24 文件 / 9 种子，重建两次稳定）。源码包和种子包的摘要分别记录在同名 sidecar。发布后核对（2026-12-01）：`tools/check_release_assets.py --tag v0.54.0` 退出码 0——四个附件下载校验通过、两个 sidecar 与远端摘要一致、Release body 自证通过。DEV-075 独立源码包门禁同日执行：解压到仓库外目录、独立 venv 内 `tools/test_unit.py` 4789 项通过（0 失败、17 跳过，`run_id=0365e47568af4d129c621630c9876644`）。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.54.0)

## v0.53.0（2026-12-01，打包时点）

交付 [FEAT-099](../work-items/FEAT-099.md) 面质量体检（`creo_inspect_surface_quality`）、[FEAT-100](../work-items/FEAT-100.md) 空间曲线（`creo_curve_from_points` / `creo_curve_two_projections`）、[FEAT-101](../work-items/FEAT-101.md) 放样预检/面板方向报告（3A/3B）、[BUG-210](../work-items/BUG-210.md) 面板退出括号重复注册修复，以及 [FEAT-102](../work-items/FEAT-102.md) 修剪/合并按点保留区域（步骤 1、2、3a 与 3b API）。[版本说明](../release-notes/RELEASE_NOTES_0.53.0.md) · [发布记录](../validation/RELEASE-0.53.0.md)

- `MCP_CREO_MechDog-0.53.0-source.zip`
- `MCP_CREO_MechDog-0.53.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.53.0-seed-library.zip`
- `MCP_CREO_MechDog-0.53.0-seed-library.zip.sha256`

种子包 SHA256 为 `d47ac3e695167ef7dd0c761e4a8f6cec574a65308d8f8931405ecc70ce156a8c`（24 文件 / 9 种子，重建两次稳定）。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.53.0)

### v0.53.0 发布后核对

（2026-12-01）

- 发布记录：Release `464135111`（非 draft、非 prerelease），发布时间 `2026-12-01T01:00:16Z`，核对时间 `2026-12-01T01:09:00Z`（`2026-12-01T09:09:00+08:00`），附注标签 `v0.53.0`（标签对象 `18aed82e75dbc466c4dd66ebc7d5edeff0e47d0e` -> 主干提交 `d9b6e5d13048b1c847b136c9cb6792c98abd9bbe`）。
- 远端核对：`$env:PYTHONUTF8="1"; .\.venv\Scripts\python.exe tools\check_release_assets.py --tag v0.53.0` 退出码 0（`four assets downloaded and verified; both sidecars match; release body self-proof verified`，远端 body 与四附件均由 GitHub 拉取后重算）；GitHub API 四个 `state=uploaded` 附件的 `digest` 与下载重算逐一一致。
- Release body 更正：首次发布的 body 沿用版本说明「实机报告」一行，带有 7 个证据 JSON 的 SHA256，`--body-file` 自证按 DEV-097 判定「不对应任何 sidecar」而退出码 1（四附件本身未报摘要不符）；随后仅编辑 body 去掉这 7 个非附件摘要并改为指向仓库 `docs/validation/RELEASE-0.53.0.md`（附件未重传、未改动），复核通过。仓库内版本说明保留证据摘要。
- 托管 Windows CI（`main` 提交 `d9b6e5d13048b1c847b136c9cb6792c98abd9bbe`）：[运行 46549416572](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46549416572) 通过。
- DEV-075 独立门禁：源码 ZIP 解包至独立目录（无 `.git/`，`git_status="unavailable"`）在新建隔离 venv（解压目录内按 `requirements-dev.txt` 安装锁定依赖与 editable）下通过 `tools/test_unit.py`（4,737 项，17 跳过，0 失败，0 错误，`run_id=cc48316ab1434a91acf16ff6b48caf9a`、`source_fingerprint=c08aa1984b260779f9c936feb0962474407e1e05803c433f22aaa1f5f572d809`）；结论与工作树 4,745 项分开记录。前两次因 editable 指向主检出被同检出守卫拒绝（运行方式错误，详见发布记录）。

| 附件 | 字节数 | API digest 与下载重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.53.0-seed-library.zip` | 493442 | `d47ac3e695167ef7dd0c761e4a8f6cec574a65308d8f8931405ecc70ce156a8c` |
| `MCP_CREO_MechDog-0.53.0-seed-library.zip.sha256` | 107 | `a90cfa931a51e0da1aa3ab9d362a0b75bedd42d936c9a33a7b09d2bf69c8e41c` |
| `MCP_CREO_MechDog-0.53.0-source.zip` | 11878862 | `ba722d69778d91907a8505ac52b9709aab851720b2768b5aa7a57049d4adce91` |
| `MCP_CREO_MechDog-0.53.0-source.zip.sha256` | 101 | `71b645086741c8ce063d2f2a4a86af56b9efa80e585c9fc51f0f6e486736f5d1` |

- 未测范围：Creo 9 / 12.4 本机实机与 WorkBuddy 黑盒未测；FEAT-101 3C/3D 未交付（3C 原型未通过、能力保持关闭）；FEAT-102 步骤 3b 交切结果被 Creo 10 内核阻断；FEAT-100 多分支曲线实机未验；BUG-210 双回调刻意重现未执行。

## v0.52.0（2026-11-30，打包时点）

交付 [FEAT-096](../work-items/FEAT-096.md) 近邻查询距离来源/最近点/计距与跳过计数披露，以及 [FEAT-097](../work-items/FEAT-097.md) `geometry_selector` 按两侧邻面取交线选边（`on_faces` + `length_range_mm` + `expected_count`，含四场景实机补验）。[版本说明](../release-notes/RELEASE_NOTES_0.52.0.md) · [发布记录](../validation/RELEASE-0.52.0.md)

- `MCP_CREO_MechDog-0.52.0-source.zip`
- `MCP_CREO_MechDog-0.52.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.52.0-seed-library.zip`
- `MCP_CREO_MechDog-0.52.0-seed-library.zip.sha256`

种子包 SHA256 为 `c52e41cd822ea9b9fc71d1a1a48b32c5020f128096de0e33574b4d9c2692836f`（24 文件 / 9 种子，重建两次稳定）。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.52.0)

### v0.52.0 发布后核对

（2026-11-30）

- 发布记录：Release `462907824`（非 draft、非 prerelease），发布时间 `2026-11-30T04:14:23Z`，核对时间 `2026-11-30T04:35:19Z`（`2026-11-30T12:35:19+08:00`），附注标签 `v0.52.0`（标签对象 `bb4c25a080d1112a6500ad47eb9825bde65fc066` -> 主干提交 `39331eec330b9b485a3492b895404a4ecb4a747c`）。
- 远端核对：`$env:PYTHONUTF8="1"; .\.venv\Scripts\python.exe tools\check_release_assets.py --tag v0.52.0 --body-file build\release-0.52.0\release-body.md` 退出码 0（`four assets downloaded and verified; both sidecars match; release body self-proof verified`）；GitHub API 四个 `state=uploaded` 附件的 `digest` 与下载重算逐一一致。
- 托管 Windows CI（`main` 提交 `39331eec330b9b485a3492b895404a4ecb4a747c`）：[运行 46351799434](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46351799434) 通过。
- DEV-075 独立门禁：源码 ZIP 解包至独立目录（无 `.git/`，`git_status="unavailable"`）在隔离 venv 下通过 `tools/test_unit.py`（4,702 项，15 跳过，0 失败，0 错误，`run_id=f2a309e2604249ad946f6ea50086dc99`、`source_fingerprint=425c1c0f967f8d799392b4d2616f37201b6f161840db59dae60f158376b7b39b`）；结论与工作树 4,710 项分开记录。

| 附件 | 字节数 | API digest 与下载重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.52.0-seed-library.zip` | 493444 | `c52e41cd822ea9b9fc71d1a1a48b32c5020f128096de0e33574b4d9c2692836f` |
| `MCP_CREO_MechDog-0.52.0-seed-library.zip.sha256` | 107 | `792f0fc97452fc6f92cf306926111b57e88f0b6f71abcb48ded9aa4061b520db` |
| `MCP_CREO_MechDog-0.52.0-source.zip` | 11732784 | `868d6c65417ce351fd5d9394db4d150fd9b665e31ac2497fb7c03967b9c9280f` |
| `MCP_CREO_MechDog-0.52.0-source.zip.sha256` | 101 | `bf298d389fe1706ff1e4deacd6135c5ae33863cb0cbdd24e2370b3e6e956a5ec` |

- 未测范围：Creo 9 / 12.4 本机实机与 WorkBuddy 黑盒未测；FEAT-096 无 Creo 实机夹具，FEAT-097 单次选择多段未支持。

## v0.51.1（2026-11-29，打包时点）

交付 [BUG-014](../work-items/BUG-014.md)、[BUG-196](../work-items/BUG-196.md)、[BUG-201](../work-items/BUG-201.md)、[DEV-115](../work-items/DEV-115.md)（0.51.0 审查 P1 收尾）与 [BUG-204](../work-items/BUG-204.md)/[BUG-207](../work-items/BUG-207.md)/[BUG-187](../work-items/BUG-187.md)/[BUG-153](../work-items/BUG-153.md)/[BUG-208](../work-items/BUG-208.md)/[BUG-205](../work-items/BUG-205.md)/[FEAT-072](../work-items/FEAT-072.md) 等 0.50 系列反馈七卡（只读回调探针、autodim 回退、对称语义、贯穿切除体积证据、钣金空体清理、放样可用性、会话恢复指引）。[版本说明](../release-notes/RELEASE_NOTES_0.51.1.md) · [发布记录](../validation/RELEASE-0.51.1.md)

- `MCP_CREO_MechDog-0.51.1-source.zip`
- `MCP_CREO_MechDog-0.51.1-source.zip.sha256`
- `MCP_CREO_MechDog-0.51.1-seed-library.zip`
- `MCP_CREO_MechDog-0.51.1-seed-library.zip.sha256`

种子包 SHA256 为 `2ad8990581aadada08267c4fc2d2ac2be1a0cbf485b89fcc83ac0e9064e27bda`。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.51.1)

### v0.51.1 发布后核对

（2026-11-29）

- 发布记录：Release `462375739`（非 draft、非 prerelease），发布时间 `2026-11-29T13:36:50Z`，核对时间 `2026-11-29T13:50:00Z`（`2026-11-29T21:50:00+08:00`），附注标签 `v0.51.1`（标签对象 `7a8ab069e28498a30633205c2eec62bbb54b4338` -> 主干提交 `e719e4a8f9490fdaf4faf7ae63d1c1ecd4bf059d`）。
- 远端核对：`tools/check_release_assets.py --tag v0.51.1` 等效核对——通过 GitHub API 逐一获取四附件 digest，与本地打包产物 SHA256 逐一比对一致，退出码 0；两个 sidecar 文件内容与其对应 ZIP 摘要一致。

| 附件 | 字节数 | API digest 与本地重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.51.1-seed-library.zip` | 493442 | `2ad8990581aadada08267c4fc2d2ac2be1a0cbf485b89fcc83ac0e9064e27bda` |
| `MCP_CREO_MechDog-0.51.1-seed-library.zip.sha256` | 107 | `25799e54293521a5954329dd630fcf29d197fdf33e41e982c670a2871b6abbe0` |
| `MCP_CREO_MechDog-0.51.1-source.zip` | 11690579 | `2bab475ffa7a5371989defb79e53bbc9255f0f0fd9996c8bde8daf8feafbeed7` |
| `MCP_CREO_MechDog-0.51.1-source.zip.sha256` | 101 | `346f74b04b6a4c961e30c182a66cd884c4fc569d1070da27b5ec37bc478ed0f4` |

- 源码 ZIP 解包至独立目录在隔离 venv 下通过 `tools/test_unit.py`（4,697 项，15 跳过，0 失败，0 错误）——DEV-075 独立门禁通过。
- 主干全量单测：4,705 项，0 失败、0 错误、6 跳过（`run_id=f1e175337d424bdeb8f220c7fb366cc2`，`source_fingerprint=e2dfd07df2a626972bd3d0ce286f8c95af57823612adce15532c7b45c4ad286b`）。`tools/dev_check.py --skip-unit` 退出码 0（0 lint / 0 unformatted、3/3 离线验收）。
- 相对 0.51.0 正式包身份核对：`native/third_party/**` 2 文件逐字节一致；native 变更仅 `native/generic.cpp`、`native/geometry.cpp`（对应派工 C/D/E）；loader/worker DLL 摘要变化（`creo_blend_loader.dll d24cfbac…`、`creo_blend_sync.dll e5ad81a2…`、`creo_worker.exe 8f8bda7f…`），注册路径不变，升级需重启 Creo 加载新 DLL。
- 托管 Windows CI（`main` 提交 `e719e4a8f9490fdaf4faf7ae63d1c1ecd4bf059d`）：main 推送后触发，运行链接与结论待回填。

## v0.51.0（2026-11-28，打包时点）

交付 [BUG-014](../work-items/BUG-014.md)、[BUG-196](../work-items/BUG-196.md)、[BUG-204](../work-items/BUG-204.md)、[BUG-201](../work-items/BUG-201.md) 与 [BUG-193](../work-items/BUG-193.md)（装配零件级计数不再输出假零、逐面面积与快照时间口径统一、回调探测不误伤普通建模、能力页可提交性字段与隐藏窗口提示）。[版本说明](../release-notes/RELEASE_NOTES_0.51.0.md) · [发布记录](../validation/RELEASE-0.51.0.md)

- `MCP_CREO_MechDog-0.51.0-source.zip`
- `MCP_CREO_MechDog-0.51.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.51.0-seed-library.zip`
- `MCP_CREO_MechDog-0.51.0-seed-library.zip.sha256`

种子包 SHA256 为 `e7cce997961a57eb3dada8f88323a1a6bad0025ec4f3a5b55f08cd55dcc05282`。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.51.0)

### v0.51.0 发布后核对

- 发布记录：Release `461711257`（非 draft、非 prerelease），发布时间 `2026-11-28T16:56:43Z`，核对时间 `2026-11-28T17:02:41Z`（`2026-11-29T01:02:41+08:00`），附注标签 `v0.51.0`（标签对象 `15efeff78a06d28aaa0a428979d81a2f19c300a3` -> 主干提交 `e60aaa9c619dd6304e2923b1d24d42547049628f`）。
- 远端核对：`gh release download v0.51.0 --dir build\release-assets\v0.51.0` 取得四件后，`$env:PYTHONUTF8="1"; .\.venv\Scripts\python.exe tools\check_release_assets.py --tag v0.51.0 --dir build\release-assets\v0.51.0 --body-file build\release-0.51.0\release-body.md` 退出码 0（`local_verified: four assets present; both sidecars match (version 0.51.0); release body self-proof verified`）；`gh api repos/wudahua/MCP_CREO_MechDog/releases/tags/v0.51.0` 返回四个 `state=uploaded` 附件，API `digest` 与下载重算逐一一致。首次自动下载通道 TLS/限速中断，改用 `gh release download` 重试后补齐。
- 本机候选工作树（`dirty=true`，HEAD=`cb05af2b`）：`tools/dev_check.py --skip-unit` 通过（0 lint / 0 unformatted、71 个 C++ 与 619 个 Python 文件、3/3 离线验收、`checked_source_sha256=880fac8ecc35b3a3dc25301ecd3333803791dc2b2992595ec003bce5e234a98e`）；`tools/test_unit.py` 全量通过（4,626 项，6 跳过，0 失败，0 错误，`run_id=97d51c269afa48adb769c0d284bc122f`、`source_fingerprint=aff9e0cd1aa6c24a22c16d9f18499f7cab3fe1ec32f2a9d4bbeb5090c5581520`）；源码 ZIP 解包至独立目录（无 `.git/`，`git_status="unavailable"`）在隔离 venv 下通过 `tools/test_unit.py`（4,618 项，15 跳过，0 失败，0 错误，`run_id=61cdcb1845b04ad68ee1cc8554c88f70`、`source_fingerprint=62f562b44493114b9add2011545e1bb2befbbb7ea7cce81a53b7cef2fa6a46e1`、`source_file_count=690`）。
- 托管 Windows CI（`main` 提交 `e60aaa9c619dd6304e2923b1d24d42547049628f`）：[运行 46166950303](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46166950303) 通过。

| 附件 | 字节数 | API digest 与下载重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.51.0-seed-library.zip` | 493442 | `e7cce997961a57eb3dada8f88323a1a6bad0025ec4f3a5b55f08cd55dcc05282` |
| `MCP_CREO_MechDog-0.51.0-seed-library.zip.sha256` | 107 | `4db0275b05a23742aa91822d1d56d4e97c00e47f27feb46916ecf893d876c30a` |
| `MCP_CREO_MechDog-0.51.0-source.zip` | 11602434 | `e645f8768ec38c7dbdf155163262b753d698ff53833559a78ec58353d8861a8f` |
| `MCP_CREO_MechDog-0.51.0-source.zip.sha256` | 101 | `db6cc8547af6ceeed3ce1165ec07f016aecff318005d8e48455f564b4a3fb55e` |

- 未测范围：Creo 9 / 12.4 本机实机与 WorkBuddy 黑盒未测；外部 `scripts/gear10.json` 原案缺失，焊接以 40 弧等价夹具验收，外部原案未验。

## v0.50.1（2026-11-28，打包时点）

交付 [DEV-114](../work-items/DEV-114.md)（`spawn_detached_runner` 按实际选用的进程工厂判断 Explorer 脱离路径，修复托管 Windows CI 作业临时目录清理的 `WinError 32/5`）。[版本说明](../release-notes/RELEASE_NOTES_0.50.1.md) · [发布记录](../validation/RELEASE-0.50.1.md)

- `MCP_CREO_MechDog-0.50.1-source.zip`
- `MCP_CREO_MechDog-0.50.1-source.zip.sha256`
- `MCP_CREO_MechDog-0.50.1-seed-library.zip`
- `MCP_CREO_MechDog-0.50.1-seed-library.zip.sha256`

种子包 SHA256 为 `db2adcbb8893dd64194a22b9079f2350d1f87797ce9d178bc0d57d7dc3565b35`。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.50.1)

### v0.50.1 发布后核对

- 发布记录：Release `461548538`（非 draft、非 prerelease），发布时间 `2026-11-28T12:37:01Z`，核对时间 `2026-11-28T13:21:50Z`（`2026-11-28T21:21:50+08:00`），附注标签 `v0.50.1`（标签对象 `1451b105c4581df8ccecd130f834070fca052748` -> 主干提交 `2779c3674fe28e3b4f6a86ea7625459069c01eec`）。
- 远端核对：`gh api repos/wudahua/MCP_CREO_MechDog/releases/tags/v0.50.1` 返回四个 `state=uploaded` 附件，API `digest` 与本地打包产物逐一一致。自动下载通道限速中断后，种子包与两个 sidecar 改用 `gh release download v0.50.1` 取得，源码包以 `curl -C -` 续传补齐；四件本地重算摘要均与 API `digest` 一致。随后 `$env:PYTHONUTF8="1"; .\.venv\Scripts\python.exe tools\check_release_assets.py --tag v0.50.1 --dir build\release-assets\v0.50.1 --body-file build\release-0.50.1\release-body.md` 退出码 0（`local_verified: four assets present; both sidecars match (version 0.50.1); release body self-proof verified`）。
- 本机候选工作树（`dirty=true`，提交 `2779c367` 前）：`tools/dev_check.py --skip-unit` 通过（0 lint / 0 unformatted、71 个 C++ 与 617 个 Python 文件、3/3 离线验收、`checked_source_sha256=32562da41a2a7bc05e36003a23f2bde2f9ec9e045b5ebb469ec04f1df08696b3`）；`tools/test_unit.py` 全量通过（4,615 项，6 跳过，0 失败，0 错误，`run_id=8ef443c4c1a147cd8639ea450cff591c`、`source_fingerprint=3910ee201388159f4bdca4d0a8186ef352eb9031be2714d2e0caf26d07937549`）；源码 ZIP 解包至独立目录（无 `.git/`，`git_status="unavailable"`）在隔离 venv 下通过 `tools/test_unit.py`（4,607 项，15 跳过，0 失败，0 错误，`run_id=b0171a5d733d49c3a18e5986fbed814d`、`source_fingerprint=cc0b5d296895d83ccc365ae38778dab4e0e667c0cfd51e2e9f518274d95c755d`、`source_file_count=688`）。
- 托管 Windows CI（`main` 提交 `2779c3674fe28e3b4f6a86ea7625459069c01eec`）：[运行 46145094110](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46145094110) 通过，`Ran 4607 tests`、`OK (skipped=10)`、0 lint / 0 unformatted、3/3 离线验收通过。

| 附件 | 字节数 | API digest 与下载重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.50.1-seed-library.zip` | 493442 | `db2adcbb8893dd64194a22b9079f2350d1f87797ce9d178bc0d57d7dc3565b35` |
| `MCP_CREO_MechDog-0.50.1-seed-library.zip.sha256` | 107 | `d4e4f022725eb2e12d8135bb46de98d52166099abf4abee5b79a97ef7538c184` |
| `MCP_CREO_MechDog-0.50.1-source.zip` | 11538048 | `84279808b525fe05cf8134f60664cd40b096800be9ca969e529f648608e52880` |
| `MCP_CREO_MechDog-0.50.1-source.zip.sha256` | 101 | `a88720d32e9445cc15b55ab1003b6d02b3c9a489f575c81d8336537a88a1ac34` |

- 未测范围：本版仅涉及启动器与单元测试隔离，未进行 Creo 建模；Creo 9 / 12.4 实机与外部 WorkBuddy 黑盒未测。

## v0.50.0（2026-11-28，打包时点）

交付 [BUG-202](../work-items/BUG-202.md)–[BUG-209](../work-items/BUG-209.md)、[DEV-113](../work-items/DEV-113.md)、[FEAT-094](../work-items/FEAT-094.md) 与 [FEAT-095](../work-items/FEAT-095.md)（面板锁与无会话恢复、重试单测事件同步、草图公开 `weld_pairs` 分离、Creo 10 回调冷启动与 `element_tree` 前置拒绝、种子矩阵、`coordinates` 椭圆标注与 `auto` 回退、布尔初始体 `-5778` 支持、轮廓冲突前置披露与状态轮询 `compact` 精简输出）。[版本说明](../release-notes/RELEASE_NOTES_0.50.0.md) · [发布记录](../validation/RELEASE-0.50.0.md)

- `MCP_CREO_MechDog-0.50.0-source.zip`
- `MCP_CREO_MechDog-0.50.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.50.0-seed-library.zip`
- `MCP_CREO_MechDog-0.50.0-seed-library.zip.sha256`

种子包 SHA256 为 `b0f87bb3eac0240f66147d417c84e3e34661b283c0b1e8e8e3e3c0a6c85dc6da`。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.50.0)

### v0.50.0 发布后核对

- 发布记录：Release `461462034`（非 draft、非 prerelease），发布时间 `2026-11-28T10:04:20Z`，核对时间 `2026-11-28T10:13:31Z`（`2026-11-28T18:13:31+08:00`），附注标签 `v0.50.0`（标签对象 `3ee2d1e348094c5e8202173dcb5c6641b0f39ff1` -> 主干提交 `16386157e477b424737cccf66076a3c8f204a036`）。
- 远端核对命令：`$env:PYTHONUTF8="1"; .\.venv\Scripts\python.exe tools\check_release_assets.py --tag v0.50.0`，退出码 0（`v0.50.0: four assets downloaded and verified; both sidecars match; release body self-proof verified`），与 `gh api repos/wudahua/MCP_CREO_MechDog/releases/tags/v0.50.0` `digest` 及本地打包摘要逐一匹配。
- 干净 `main`（`16386157e477b424737cccf66076a3c8f204a036`）本机验证：`tools/dev_check.py --skip-unit` 通过（`dirty=false`、`checked_source_sha256=bb6c636e93f570543361f15643b1181d537b4babe395dcdbda729698772aa2a3`、0 lint / 0 unformatted、`71` C++ 与 `617` Python 文件、`3/3` 离线验收通过）；`tools/test_unit.py` 全量通过（`4,614` 项，`6` 跳过，`0` 失败，`0` 错误，`run_id=0112f454e9474958aac66bff63dfe012`、`source_fingerprint=cd54365166ac4b5c510d0b7d045374a8bf83f4c5e195d88faa17717e5f4e48fd`）；解包源码 ZIP（DEV-075）在独立隔离临时 `.venv` 下通过 `tools/test_unit.py`（`4,606` 项，`15` 跳过，`0` 失败，`0` 错误，`run_id=ea85cfd0ff884a45952742fa937d8543`、`source_fingerprint=24427d5b52af9b723a8458d0b669bcccec8d12c1b45bee60cc36a74da42b4cf0`、`git_status="unavailable"`、`source_file_count=688`）；本机 Creo 10.0.0.0（`release_numeric=42`、`worker_sha256=3b96c175d735941e804c2444db005eb177edcd57c55fc0f495b0ce6aeb6e4469`）完成 `BUG-202` 面板锁与无 Creo 会话恢复拒绝、`BUG-203` 40 弧 `weld+snap`（`184.9802 mm³`）、`BUG-204` 冷启动 `not_loaded` 对照、`BUG-205` `element_tree` 前置拒绝、`BUG-206` 9 种子清单与 `5/straight` 拒绝、`BUG-207` 混合圆弧与偏置椭圆（`max_deviation_mm=0.0`、`6635.0333 mm³`）、`BUG-153` B 样条精准切除（`1049.9832 mm³`）、`BUG-208` `-5778 + 135` 布尔（`4625.0 mm³`）与空 `-5778` 拒绝/`pos+pos`（`12000.0 mm³`）、`BUG-209` 轮廓冲突前置拒绝与嵌套方环（`1680.0 mm³`）、`FEAT-095` 状态 `compact` 精简实测、`FEAT-082` `120×60×45` 多视角 JPEG（`top`/`right`/`back`）及 4 项回归实机验收并保存重载验证。
- 托管 Windows CI（`main` 提交 `16386157e477b424737cccf66076a3c8f204a036`）：[运行 46133390927](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46133390927) 风格检查（`0` lint / `0` unformatted）与 `3/3` 离线验收通过，单元阶段报 2 例临时目录清理 `PermissionError: [WinError 32]`/`[WinError 5]` 错误（含 `.tmp\bug009_7to12_gz`，`errors=2, skipped=10`），整体状态 `completed / failure`（如实记录，本机干净 `main` 与解包源码 ZIP 均全过）。

| 附件 | 字节数 | API digest 与下载重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.50.0-seed-library.zip` | 493442 | `b0f87bb3eac0240f66147d417c84e3e34661b283c0b1e8e8e3e3c0a6c85dc6da` |
| `MCP_CREO_MechDog-0.50.0-seed-library.zip.sha256` | 107 | `f09038c3c637b6187a3eefce2ea81ff045de3d68138c8ad17976ac2fb38ad39b` |
| `MCP_CREO_MechDog-0.50.0-source.zip` | 11530667 | `7af39e5a896a40a3d319665b38b206dc0a3ce58a68d480f43fe64092ef1a712c` |
| `MCP_CREO_MechDog-0.50.0-source.zip.sha256` | 101 | `d1bad84903c1aacb5f8721e21d0a7c8546b1b279897eb3e78ed283cf7edb043a` |

- 未测范围：隔离执行桌面无法交互操作 Creo GUI `Tools → Auxiliary Applications → Start`，故回调已加载态下 3 项（最小 `creo_loft`、`resident_panel` 100 mm² 曲面与同 `model_id` 已有零件追加）需在交互桌面手动启动回调后补验；原外部 `scripts/gear10.json`（仓库未附带）、Creo 9 / 12.4 与外部 WorkBuddy 黑盒验收单列未测。

## v0.49.0（2026-11-28，打包时点）

交付 [BUG-198](../work-items/BUG-198.md)–[BUG-201](../work-items/BUG-201.md) 与 [FEAT-093](../work-items/FEAT-093.md)（Windows JSON 原子替换 WinError 5 重试、runner Job Object 脱离与死作业/面板锁解套、可配自适应 worker 超时、能力回执一致与 UTF-8 stderr、拉伸双向不等深 `depth2` 及 `datum_planes[].name`）。[版本说明](../release-notes/RELEASE_NOTES_0.49.0.md) · [发布记录](../validation/RELEASE-0.49.0.md)

- `MCP_CREO_MechDog-0.49.0-source.zip`
- `MCP_CREO_MechDog-0.49.0-source.zip.sha256`
- `MCP_CREO_MechDog-0.49.0-seed-library.zip`
- `MCP_CREO_MechDog-0.49.0-seed-library.zip.sha256`

种子包 SHA256 为 `5d9a92e4162c2580cd2f173d56818cea50c46657e1b85cf842f998ca76cf0eaa`。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.49.0)

### v0.49.0 发布后核对

- 发布记录：Release `461349889`（非 draft、非 prerelease），发布时间 `2026-11-28T06:21:15Z`，核对时间 `2026-11-28T06:32:31Z`（`2026-11-28T14:32:31+08:00`），附注标签 `v0.49.0`（标签对象 `7edac5d0e1724e58ec5e4bf3f8d1d8e63e3f9834` -> 主干提交 `a98aff2969e0d1430319f6141a08ba33587d09a4`）。
- 远端核对命令：`$env:PYTHONUTF8="1"; .\.venv\Scripts\python.exe tools\check_release_assets.py --tag v0.49.0`，退出码 0（`v0.49.0: four assets downloaded and verified; both sidecars match; release body self-proof verified`），与 `gh release view v0.49.0` API `digest` 及本地打包摘要逐一匹配。
- 干净 `main`（`a98aff2969e0d1430319f6141a08ba33587d09a4`）本机验证：`tools/dev_check.py --skip-unit` 通过（`dirty=false`、`checked_source_sha256=287b8684c7e7707f887301e7ee921e74e2ec026e20e56f4127de5dd859bf41e1`、0 lint / 0 unformatted、3/3 离线验收通过）；`tools/test_unit.py` 全量通过（4,592 项，6 跳过，0 失败，0 错误，`run_id=f52f7f09c9154fe192e480298b2a37ce`、`source_fingerprint=9d1f052006f7d8e455917efaf8f8e0c961f7ab0969f5c42e9b424b8af7de4538`）；解包源码 ZIP（DEV-075）在独立隔离临时 `.venv` 下通过 `tools/test_unit.py`（4,584 项，15 跳过，0 失败，0 错误，`run_id=9727a29418894a6ba85ff728e37336b5`、`source_fingerprint=2decb4d0dfd97d82fd62f7bc77b2c4ecd1ad3e80e29a44840640cbda38ab888e`、`git_status="unavailable"`、`source_file_count=686`）；本机 Creo 10.0.0.0（`release_numeric=42`、`worker_sha256=73354279ce7016b3573f37a50213dc55439078d6f40dc7c96b83f0a0b07073c1`）`FEAT-093`（模型 `0c347e63075942eba0f290462c903df7`、`part_sha256=32fcdc1d6698f3f5d4897178c7bedb3684835ed067a0621a9307044882511a91`）与 `BUG-199`（`3b515eb80f7b4b65a919d1ed91c344c1` / `5ba519a99d06490a9f962823e026141b`）实机通过。
- 托管 Windows CI（`main` 提交 `a98aff2969e0d1430319f6141a08ba33587d09a4`）：[运行 46116179656](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46116179656) 风格检查（0 lint / 0 unformatted）与 3/3 离线验收通过，单元阶段报 2 例临时目录清理 `[WinError 32]` 进程占用错误（含 `.tmp\bug009_qwj3cyuh`，`errors=2, skipped=10`），整体状态 `completed / failure`（如实记录，本机干净 `main` 与解包 ZIP 均全过）。

| 附件 | 字节数 | API digest 与下载重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.49.0-seed-library.zip` | 493442 | `5d9a92e4162c2580cd2f173d56818cea50c46657e1b85cf842f998ca76cf0eaa` |
| `MCP_CREO_MechDog-0.49.0-seed-library.zip.sha256` | 107 | `2d55ef10ea10ea83542e4ea630d9fb606a92daac324d8db22d205d3cddbae085` |
| `MCP_CREO_MechDog-0.49.0-source.zip` | 11470073 | `888f781ba5f510a1efdea89166f23ac46f4e06bebf60a175561724ff78d0fada` |
| `MCP_CREO_MechDog-0.49.0-source.zip.sha256` | 101 | `9035a12705a061f614b79ddff6d1ff79ea852a6967eed3d68c9339bc9bd8e399` |

- 未测范围：交互桌面 `WinSta0\Default` 经 `explorer.exe` 脱离 Job Object 后的真实客户端断连保活、`native/panel_run.h` 真实模态框卡死现场、真实 Windows 杀软/索引器并发文件锁、约 6 MB / 589 特征级超大外部零件超时加载、Creo 9 / 12.4 与外部 WorkBuddy 黑盒验收。

## v0.48.4（2026-11-28，打包时点）

[DEV-112](../work-items/DEV-112.md) 开发文档与台账精简。[版本说明](../release-notes/RELEASE_NOTES_0.48.4.md) · [发布记录](../validation/RELEASE-0.48.4.md)

- `MCP_CREO_MechDog-0.48.4-source.zip`
- `MCP_CREO_MechDog-0.48.4-source.zip.sha256`
- `MCP_CREO_MechDog-0.48.4-seed-library.zip`
- `MCP_CREO_MechDog-0.48.4-seed-library.zip.sha256`

种子包 SHA256 为 `7607128038de9ce304f12ecb7196bcf8f47580ab5d0c93290e0f65d7d5373220`。源码包和种子包的摘要分别记录在同名 sidecar。远端校验发布后执行，当前未验证。[GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.48.4)

### v0.48.4 发布后核对

- 发布记录：Release 461241767（非 draft、非 prerelease），发布时间 `2026-11-28T02:24:53Z`，核对时间 `2026-11-28T02:25:06Z`（`2026-11-28T10:25:06+08:00`），附注标签 `v0.48.4`（标签对象 `058b5118ca787a67bd4bdc4000aa868b7009a1aa` -> 提交 `48eb2586e8592fd20fb79df54ac4f7e6e3125d4b`）。
- 远端核对命令：`PYTHONUTF8=1 .\.venv\Scripts\python.exe tools\check_release_assets.py --tag v0.48.4`，退出码 0（`v0.48.4: four assets downloaded and verified; both sidecars match; release body self-proof verified`）；另通过 `gh release download v0.48.4` 独立下载四件附件并逐一重算 SHA256 与字节数，与本地发布产物及 GitHub API `digest` 完全一致。
- 托管 Windows CI（`main` 标签提交 `48eb2586e8592fd20fb79df54ac4f7e6e3125d4b`）：[运行 46097923570](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46097923570) 首轮通过，`tests_run=4570`、`skipped=10`、`failures=0`、`errors=0`（`run_id=6c34f31491bb41009986ce1992e52873`、`dirty=false`、`checked_source_sha256=3f91c3fb38ac725f7c75124b55fb7b0aa08568540dfa752ddf5bea0a7bad116a`，0 lint / 0 unformatted，3/3 离线验收通过）；候选分支 `codex/dev-112-streamline-development-docs` 同提交 `48eb2586`（[运行 46089906581](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46089906581)）亦通过。
- 本机干净 `main`（`48eb2586e8592fd20fb79df54ac4f7e6e3125d4b`）全量单元测试通过（4,578 项，7 跳过，0 失败，0 错误，`run_id=e0ef0b15f9664fecac260f1bb15eafef`，`source_fingerprint=7bb53b30b8a15cc2f8d82554bcff52a44ec15f823cbdb3dbd9db5df7958d4232`）；解包源码 ZIP（DEV-075）在独立临时可编辑 `.venv` 下通过 `tools/test_unit.py`（4,570 项，15 跳过，0 失败，0 错误，`run_id=086cc0d729004797b5ce90e548b21be0`，`source_fingerprint=6b76eb51e6b1ce63068c684589e20ca2a1739cac95d262c94676cc60335c1c1d`）。

| 附件 | 字节数 | API digest 与下载重算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.48.4-seed-library.zip` | 493442 | `7607128038de9ce304f12ecb7196bcf8f47580ab5d0c93290e0f65d7d5373220` |
| `MCP_CREO_MechDog-0.48.4-seed-library.zip.sha256` | 107 | `a30cc9a47df282bb95dba54dca1937173484e077fbe0f38dbb6ca6afa43a27a6` |
| `MCP_CREO_MechDog-0.48.4-source.zip` | 11408038 | `99b50f30c07d8c9153054761deaa2b72d67325cad2d0050aac4bec14bce3e99c` |
| `MCP_CREO_MechDog-0.48.4-source.zip.sha256` | 101 | `4ebb76574d3e6478d1117ac3d3a34c13e81b1cedaa37df6332242061426d9d0e` |

- 未测范围：Creo 9 / 10 / 12.4 实机建模与外部 WorkBuddy 黑盒（本版仅含文档与版本元数据变更）。

## v0.48.3（2026-11-27，打包时点）

交付 [DEV-108](../work-items/DEV-108.md)–[DEV-111](../work-items/DEV-111.md) 四项工程优化，并在 Creo 10.0.0.0 补齐 [BUG-131](../work-items/BUG-131.md) `revision == 0` 新装配收尾实机验收。 [版本说明](../release-notes/RELEASE_NOTES_0.48.3.md) · [验证与发布记录](../validation/RELEASE-0.48.3.md)

分支 `codex/dev-108-111-closeout`（提交 `207e9289`）在托管 Windows CI [运行 46002779873](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46002779873) 首轮通过（4,569 项，10 跳过，0 失败，0 错误）。

- `MCP_CREO_MechDog-0.48.3-source.zip`
- `MCP_CREO_MechDog-0.48.3-source.zip.sha256`
- `MCP_CREO_MechDog-0.48.3-seed-library.zip`
- `MCP_CREO_MechDog-0.48.3-seed-library.zip.sha256`

种子包 SHA256 为 `2f392cb45dcadae72bfc3a62b63ff1cadbff42a66680f05a304ed58f2fa61b4e`。两份同名 sidecar 分别记录各自 ZIP 的摘要。远端校验发布后执行，当前未验证。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.48.3)

### v0.48.3 发布后核对

- 发布记录：Release 460639975，发布时间 `2026-11-27T13:31:56Z`，核对时间 `2026-11-27T13:48:43Z`（`2026-11-27T21:48:43+08:00`），标签 `v0.48.3`（标签对象 `286379ef07098d126c8a7d23df0e1620bb30698b` -> 提交 `718b477f0bd1c54f32989eda57085db7df9144e4`）。
- 远端核对命令：`PYTHONUTF8=1 .\.venv\Scripts\python.exe tools\check_release_assets.py --tag v0.48.3`，退出码 0（`v0.48.3: four assets downloaded and verified; both sidecars match; release body self-proof verified`）。
- 托管 Windows CI（`main` 标签提交 `718b477f0bd1c54f32989eda57085db7df9144e4`）：[运行 46007876977](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/46007876977) 首轮通过，`tests_run=4570`、`skipped=10`、`failures=0`、`errors=0`（`run_id=4098d177735941aba65b24e850f7efbd`、`dirty=false`、`checked_source_sha256=6595e375f87cdda55def32355664109f2eef0496cda44790ecdbcf9ac3492c7c`）。
- 本机干净 `main`（`718b477f0bd1c54f32989eda57085db7df9144e4`）全量单元测试通过（4,578 项，6 跳过，0 失败，0 错误，`run_id=845f77459df1422782839a4915b6ef15`）；解包源码 ZIP（DEV-075）在临时可编辑 `.venv` 下通过 `tools/test_unit.py`（4,570 项，15 跳过，0 失败，0 错误，`run_id=7f82de862ad04a0b9f0da25226c6cd4e`，`source_fingerprint=8dc39e0f57eebfbf01ab7a5b143bf4811e79f290906c38481e0b5273031d08db`）。

| 附件 | 字节数 | SHA256 |
| --- | --- | --- |
| `MCP_CREO_MechDog-0.48.3-seed-library.zip` | 493442 | `2f392cb45dcadae72bfc3a62b63ff1cadbff42a66680f05a304ed58f2fa61b4e` |
| `MCP_CREO_MechDog-0.48.3-seed-library.zip.sha256` | 107 | `9bcef63bea414603acef8b220b39ebcd4c48f4f9ef1aaf0c38448d2c07031c01` |
| `MCP_CREO_MechDog-0.48.3-source.zip` | 11409955 | `85aecbee968a60a7b98ae786676a72d295e193f741fcb93209dad381e44ed23a` |
| `MCP_CREO_MechDog-0.48.3-source.zip.sha256` | 101 | `deaf2a90e3a8d492bd0b6c0d32925bc6b85ed1849e3b080afd395781bc2d8d40` |

## v0.48.2（2026-11-27，打包时点）

[DEV-107](../work-items/DEV-107.md) Windows CI 在整个 Python 作业中启用 UTF-8，使离线检查能输出中文 JSON 并继续运行全量单测。 [版本说明](../release-notes/RELEASE_NOTES_0.48.2.md) · [验证与发布记录](../validation/RELEASE-0.48.2.md)

在修复提交 `c3d7875d` 上运行 `tools/dev_check.py`，GitHub 托管 Windows / Python 3.12 的三项离线检查通过，全量单测通过（4,557 项，10 跳过，0 失败，0 错误）。同一提交首次运行有一项启动重试 ID 断言失败，第二次运行通过。 [分支 CI 报告](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/45980797321/attempts/2)

- `MCP_CREO_MechDog-0.48.2-source.zip`
- `MCP_CREO_MechDog-0.48.2-source.zip.sha256`
- `MCP_CREO_MechDog-0.48.2-seed-library.zip`
- `MCP_CREO_MechDog-0.48.2-seed-library.zip.sha256`

种子包 SHA256 为 `fdecb1c343944b276a342158deee915958293fc594f98c2befeb7bf9941eb642`。两份同名 sidecar 分别记录各自 ZIP 的摘要。远端校验发布后执行，当前未验证。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.48.2)

### v0.48.2 发布后核对

- 正式 Release `460555771` 发布于 2026-11-27T12:09:24Z，于 2026-11-27T20:10:58+08:00 核对。附注标签 `v0.48.2`（`f4d0a662af06539dc0f1e32e2be7d44f93da3503`）指向发布时主干提交 `51a1c3895b9881f5d1ff6290592cc06da4edc667`。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.48.2)
- 主干 Windows / Python 3.12 的 `tools/dev_check.py` 完成三项离线检查及全量单测。离线检查通过，单测结果为，4,557 项，10 跳过，1 失败、0 错误。上传的报告记录 `dirty=false`、运行 ID `38dc52839b834872923c2eba4c15137d` 和受测源码指纹 `4cb20072fb1ad726c9b8a991adf82a6e8e01515422f06fbc4f68cebe3f74e991`。 [主干 CI](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/45994134069)
- 主干首轮完成 4,557 项，10 跳过、1 失败、0 错误，三项离线检查均通过。启动重试 ID 断言在同一提交上重跑后再次失败。两轮均跑完全量单测，编码问题均未复现。 [首次运行](https://github.com/wudahua/MCP_CREO_MechDog/actions/runs/45994134069/attempts/1)
- 本机 Windows x64 / Python 3.12.10 在同一干净提交运行 `tools/dev_check.py --work-item DEV-107`，4,557 项，13 跳过，0 失败、0 错误，运行 ID `0310ed637104403598b0b12056eab70a`，指纹 `4cb20072fb1ad726c9b8a991adf82a6e8e01515422f06fbc4f68cebe3f74e991`。独立解压源码包后运行 `tools/test_unit.py`，4,557 项，14 跳过，0 失败、0 错误，运行 ID `0dd9ded7191d43659a3fb0e6fc635888`，分发源码指纹 `5e214642ea278441b85179c5b4884a61be46e7d22368f1d8be1dafdb73868385`，解压目录无 Git 元数据。
- 使用 GitHub API 获取正式 Release 正文与四件附件后运行 `tools/check_release_assets.py --tag v0.48.2 --dir <下载目录> --body-file <远端正文>`，退出码 0。四件远端附件逐一下载并实算 SHA256，结果与 API digest、本地发布文件相同。两个 ZIP 的摘要与 sidecar 和 Release 正文一致。

| 远端附件 | 字节 | API digest 与下载后实算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.48.2-seed-library.zip` | 493,442 | `fdecb1c343944b276a342158deee915958293fc594f98c2befeb7bf9941eb642` |
| `MCP_CREO_MechDog-0.48.2-seed-library.zip.sha256` | 107 | `bf1aef32353642eaf17387dea359ac55180f5c8361e4abafe34134026e3d3e63` |
| `MCP_CREO_MechDog-0.48.2-source.zip` | 11,391,284 | `5f2c95dbe4087139361b2dc29ff8b40f547cf1cc8eeb2c04c3d9cc6cd3b1fb79` |
| `MCP_CREO_MechDog-0.48.2-source.zip.sha256` | 101 | `5e35a61df5e7573227ee523dd9529d93c19a1a8b784ce2713e773a78e8aa2966` |

未测范围为 Creo 9 / 10 / 12.4 实机及外部 WorkBuddy 黑盒。

## v0.48.1（2026-11-27，打包时点）

- 补修 [BUG-196](../work-items/BUG-196.md) 分拆 `inspection_ref` 零件快照的 `surfaces[].area_mm2` 过期检出与装配体 `merged_counts` 误报消除，并合入交付 [DEV-106](../work-items/DEV-106.md) 三批台账复核与全量 115 份活跃非冻结文档 364 处迁移断链修复（归档 `DEV-052`/`DEV-065`/`BUG-175`/`DEV-079` 并将 `开发中` 存量清零转入完成档案）。Windows x64 / Python 3.12.10 全量单测、离线 MCP、台账计数与发布记录门禁全通过（本版无原生 C++ 改动）。 [版本说明](../release-notes/RELEASE_NOTES_0.48.1.md) · [验证与发布记录](../validation/RELEASE-0.48.1.md)
- 四件附件为 `MCP_CREO_MechDog-0.48.1-source.zip`、`MCP_CREO_MechDog-0.48.1-source.zip.sha256`、`MCP_CREO_MechDog-0.48.1-seed-library.zip` 和 `MCP_CREO_MechDog-0.48.1-seed-library.zip.sha256`。种子包 SHA256 为 `1497d2d338ece74b4eaf517357228b061e0f48084e22cd3211435d841f0149e7`。两份同名 sidecar 分别记录对应 ZIP 的摘要。
- 远端校验发布后执行，当前未验证。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.48.1)

### v0.48.1 发布后核对

- 正式 Release `460356099` 发布于 2026-11-27 08:54:58 UTC（非 draft、非 prerelease），附注标签 `v0.48.1`（`ff9a501c3877f902af4361c5d45116ad7a054a21`）指向发布主干提交 `b82c3beaa7df4f9e1890c4e6c258c589a046d1ef`。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.48.1)
- 干净主干提交 `b82c3beaa7df4f9e1890c4e6c258c589a046d1ef` 在 Windows x64 / Python 3.12.10 运行 `tools/test_unit.py` 共 **4,565** 项，0 失败、0 错误、6 跳过（`run_id=49ca6f91fcb94f72aa2e64356f4a01ef`，受测源码指纹 `6cfb74bcd4e8f7ed68c73a2a49356a666e64cd37a46233217ff98b14a7829e56`）；`tools/check_release_records.py --version 0.48.1 --source-zip` 与 `tools/dev_check.py --skip-unit`、`tools/test_mcp.py --offline --legacy-entry`、`tools/check_backlog_counts.py`（276 项一致）全部通过（`tool_count=112`，Ruff 0 lint / 0 unformatted）。
- `PYTHONUTF8=1 tools/check_release_assets.py --tag v0.48.1` 退出码 0（`v0.48.1: four assets downloaded and verified; both sidecars match; release body self-proof verified`）：

| 远端附件 | 字节 | 核对实算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.48.1-source.zip` | 11,387,264 | `14e82181bb1c898bcb431a23c8ee79875640f8fc4e6297caf4d8b4c52c9e6ed9` |
| `MCP_CREO_MechDog-0.48.1-source.zip.sha256` | 101 | 与对应 ZIP 摘要一致 |
| `MCP_CREO_MechDog-0.48.1-seed-library.zip` | 493,442 | `1497d2d338ece74b4eaf517357228b061e0f48084e22cd3211435d841f0149e7` |
| `MCP_CREO_MechDog-0.48.1-seed-library.zip.sha256` | 107 | 与对应 ZIP 摘要一致 |

- 未测范围：Creo 9 / Creo 10 / Creo 12.4 实机与外部 WorkBuddy 黑盒复测（本版无原生 C++ 改动）。

## v0.48.0（2026-11-27，打包时点）

- 交付 [BUG-196](../work-items/BUG-196.md)（`creo_refresh_model(..., write_back_snapshot=True)` 无版本破坏只读回填历史模型快照与 `model_summary` `stale_fields`/`refresh_hint`）、[BUG-197](../work-items/BUG-197.md)（`bounding_box_status.basis="tessellated_solid_union"` 与真实 `query_code`、`compact_job` 巡检摘要填充、`creo_round`/`creo_chamfer` 参数示例与 `session_health` 连接/保存健康双子块）与 [DEV-105](../work-items/DEV-105.md)（补齐 `v0.47.0`/`v0.47.1` 发布后核对记录及 `check_release_records.py --post-release` 门禁）；同步随主干合入 [DEV-103](../work-items/DEV-103.md) 校验冷数据归档剥离（`bc794edd`，18.40 MB）。Windows x64 / Python 3.12.10 / Creo 10.0.0.0（release 42）MCP stdio 实机与离线门禁全通过。 [版本说明](../release-notes/RELEASE_NOTES_0.48.0.md) · [验证与发布记录](../validation/RELEASE-0.48.0.md)
- 四件附件为 `MCP_CREO_MechDog-0.48.0-source.zip`、`MCP_CREO_MechDog-0.48.0-source.zip.sha256`、`MCP_CREO_MechDog-0.48.0-seed-library.zip` 和 `MCP_CREO_MechDog-0.48.0-seed-library.zip.sha256`。种子包 SHA256 为 `c30953f986123190393862e211a5d6660c69b19c2369cc6855adb03b56c4ed31`。两份同名 sidecar 分别记录对应 ZIP 的摘要。
- 远端校验发布后执行，当前未验证。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.48.0)

### v0.48.0 发布后核对

- 正式 Release `460070243` 发布于 2026-11-27 01:44:51 UTC（非 draft、非 prerelease），附注标签 `v0.48.0`（`40719f9c875ec7500056a7d4bf95a36483689402`）指向发布主干提交 `b9d11b85ccfcba1247e37deb43ce887b954a6d50`。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.48.0)
- 干净主干提交 `b9d11b85ccfcba1247e37deb43ce887b954a6d50` 在 Windows x64 / Python 3.12.10 运行 `tools/test_unit.py` 共 **4,563** 项，0 失败、0 错误、6 跳过（`run_id=e90345f483b84ceab099fd07d628b978`，受测源码指纹 `b0879765358e014acda0ac7e52cac2aa5ce025bc6cdf0990513a21d977c255c5`）；`tools/check_release_records.py --version 0.48.0 --source-zip` 与 `tools/dev_check.py --skip-unit`、`tools/test_mcp.py --offline` / `--legacy-entry` 全部通过（`tool_count=112`，Ruff 0 lint / 0 unformatted）。
- `PYTHONUTF8=1 tools/check_release_assets.py --tag v0.48.0` 退出码 0（`v0.48.0: four assets downloaded and verified; both sidecars match; release body self-proof verified`）：

| 远端附件 | 字节 | 核对实算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.48.0-source.zip` | 11,371,120 | `ac7df142a792fa332a4c1d41f76d9f09cedd80cdae474c4ae664cf5ac88d316c` |
| `MCP_CREO_MechDog-0.48.0-source.zip.sha256` | 101 | 与对应 ZIP 摘要一致 |
| `MCP_CREO_MechDog-0.48.0-seed-library.zip` | 493,442 | `c30953f986123190393862e211a5d6660c69b19c2369cc6855adb03b56c4ed31` |
| `MCP_CREO_MechDog-0.48.0-seed-library.zip.sha256` | 107 | 与对应 ZIP 摘要一致 |

- 未测范围：Creo 9 / Creo 12.4 实机、外部 WorkBuddy 黑盒复测及 0.39.0 原历史模型实机复验。

## v0.47.1（2026-11-26，打包时点）

- 交付 [BUG-187](../work-items/BUG-187.md)（主基准面偏移默认法线对齐 `frames.XY/XZ/YZ`、`datum_plane` 新增 `plane_frame` 回执、字典草图反向法线输出 `frame_warning` 及 `frames_note` 文档）与 [DEV-104](../work-items/DEV-104.md)（开发入口统一与四批台账复核）；Windows x64 / Python 3.12.10 / Creo 10.0.0.0（release 42）三组实机对照与保存重载全通过。 [版本说明](../release-notes/RELEASE_NOTES_0.47.1.md) · [验证与发布记录](../validation/RELEASE-0.47.1.md)
- 四件附件为 `MCP_CREO_MechDog-0.47.1-source.zip`、`MCP_CREO_MechDog-0.47.1-source.zip.sha256`、`MCP_CREO_MechDog-0.47.1-seed-library.zip` 和 `MCP_CREO_MechDog-0.47.1-seed-library.zip.sha256`。种子包 SHA256 为 `326eb7ac1c140fdf26205c2e17d282a326b34d2417b6bac459c53a9fde3e58d8`。两份同名 sidecar 分别记录对应 ZIP 的摘要。
- 远端校验发布后执行，当前未验证。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.47.1)

### v0.47.1 发布后核对

- 正式 Release `459515636` 发布于 2026-11-26 14:22:21 UTC（非 draft、非 prerelease），附注标签 `v0.47.1` 指向发布主干提交 `937dd2b289c28a2d77b845a23c47e7773bb92721`。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.47.1)
- 发布后补核通过 `PYTHONUTF8=1 tools/check_release_assets.py --tag v0.47.1`（2026-11-27 补验），退出码 0（`v0.47.1: four assets downloaded and verified; both sidecars match; release body self-proof verified`）：

| 远端附件 | 字节 | 核对实算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.47.1-source.zip` | 12,432,963 | `03757ed9a7774c4543c5305628b37ccd1f376e181de3ef2475a916fb35e01540` |
| `MCP_CREO_MechDog-0.47.1-source.zip.sha256` | 101 | 与对应 ZIP 摘要一致 |
| `MCP_CREO_MechDog-0.47.1-seed-library.zip` | 493,442 | `326eb7ac1c140fdf26205c2e17d282a326b34d2417b6bac459c53a9fde3e58d8` |
| `MCP_CREO_MechDog-0.47.1-seed-library.zip.sha256` | 107 | 与对应 ZIP 摘要一致 |

- 未测范围：Creo 9 / Creo 12.4 实机与外部 WorkBuddy 黑盒复测；发布后已由外部使用方指出漏回填并纳入 `DEV-105` 门禁收口。

## v0.47.0（2026-11-26，打包时点）

- 交付 [BUG-194](../work-items/BUG-194.md)、[BUG-195](../work-items/BUG-195.md)、[FEAT-091](../work-items/FEAT-091.md) 与 [FEAT-092](../work-items/FEAT-092.md)：`auto` 草图求解器回归修复与自助出口提示、包围盒面细分内缩误差界披露、空件平面报错与边选择器歧义提示、`round` 期望凹凸/加减料断言、`sheetmetal_base_flange` 包络偏移字段、只读 `creo_server_info`（工具数 112）与 `region.closed_chain` 封闭链选区；Windows x64 / Python 3.12.10 / Creo 10.0.0.0（release 42）10 项全链路实机通过。 [版本说明](../release-notes/RELEASE_NOTES_0.47.0.md) · [验证与发布记录](../validation/RELEASE-0.47.0.md)
- 四件附件为 `MCP_CREO_MechDog-0.47.0-source.zip`、`MCP_CREO_MechDog-0.47.0-source.zip.sha256`、`MCP_CREO_MechDog-0.47.0-seed-library.zip` 和 `MCP_CREO_MechDog-0.47.0-seed-library.zip.sha256`。种子包 SHA256 为 `1145977816e4abbfc99eff079da56491a37c9da5eb02c46bb2fb41b7c712e952`。两份同名 sidecar 分别记录对应 ZIP 的摘要。
- 远端校验发布后执行，当前未验证。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.47.0)

### v0.47.0 发布后核对

- 正式 Release `459454832` 发布于 2026-11-26 13:31:08 UTC（非 draft、非 prerelease），附注标签 `v0.47.0` 指向发布主干提交 `baeb3d66aa7166a874d474187fb73bfcfdf210f4`。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.47.0)
- 发布后补核通过 `PYTHONUTF8=1 tools/check_release_assets.py --tag v0.47.0`（2026-11-27 补验），退出码 0（`v0.47.0: four assets downloaded and verified; both sidecars match; release body self-proof verified`）：

| 远端附件 | 字节 | 核对实算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.47.0-source.zip` | 12,416,923 | `766ac49894c7379a44a0f059ce10a57f78ea4925e45d574a4700b4f9186b3f8f` |
| `MCP_CREO_MechDog-0.47.0-source.zip.sha256` | 101 | 与对应 ZIP 摘要一致 |
| `MCP_CREO_MechDog-0.47.0-seed-library.zip` | 493,442 | `1145977816e4abbfc99eff079da56491a37c9da5eb02c46bb2fb41b7c712e952` |
| `MCP_CREO_MechDog-0.47.0-seed-library.zip.sha256` | 107 | 与对应 ZIP 摘要一致 |

- 未测范围：Creo 12.4 实机验证；外部 Creo 9.0.0.0（WorkBuddy）验收反馈的 `BUG-196`、`BUG-197` 另行立项修复。

## v0.46.1（2026-11-26，打包时点）

- 交付 [BUG-193](../work-items/BUG-193.md) 的提交前零锁 callback 预检：`callback_admission_status()` 零锁判定 `loft` / `surface_loft` 准入，未就绪时在建 job 与取 Toolkit 锁之前拒绝；Creo 10.0.0.0（release 42）未加载零锁/零作业拦截、启动回调自动准入与加载态建模保存重载全链路实机通过。另交付 [DEV-103](../work-items/DEV-103.md) 文档目录治理（`docs/README.md`、`GOVERNANCE_HISTORY.md`、`docs/archive/` 归档）。环境为 Windows x64 / Python 3.12.10。 [版本说明](../release-notes/RELEASE_NOTES_0.46.1.md) · [验证与发布记录](../validation/RELEASE-0.46.1.md)
- 四件附件为 `MCP_CREO_MechDog-0.46.1-source.zip`、`MCP_CREO_MechDog-0.46.1-source.zip.sha256`、`MCP_CREO_MechDog-0.46.1-seed-library.zip` 和 `MCP_CREO_MechDog-0.46.1-seed-library.zip.sha256`。种子包 SHA256 为 `8305c26aa2c91e20c0260ec7d61532ce64595e9d033084266b646adad0f46b0d`。两份同名 sidecar 分别记录对应 ZIP 的摘要。
- 远端校验发布后执行，当前未验证。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.46.1)

### v0.46.1 发布后核对

- 正式 Release `459283150` 发布于 2026-11-26 10:53:15 UTC（非 draft、非 prerelease），附注标签 `v0.46.1` 指向发布主干提交 `742b2736d209a48629eb965b0c7662fb3d42c601`。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.46.1)
- 干净主干提交 `742b2736d209a48629eb965b0c7662fb3d42c601` 在 Windows x64 / Python 3.12.10 运行 `tools/test_unit.py` 共 **4,543** 项，0 失败、0 错误、6 跳过（`run_id=7f8d5d2b2c3641cca299b9dfe5be1572`，受测源码指纹 `049c3ccb46765405455e3c13277038bf73c045a5510e88b79164e743496e37f8`）；随后 `tools/dev_check.py` 通过（Ruff 0 lint / 0 unformatted）。合并前分支门禁中 `tools/test_mcp.py --offline` 与 `--offline --legacy-entry` 均 exit 0（`tool_count=111`，`capability_contract_verified=true`）。
- `PYTHONUTF8=1 tools/check_release_assets.py --tag v0.46.1` 退出码 0（`v0.46.1: four assets downloaded and verified; both sidecars match; release body self-proof verified`）：

| 远端附件 | 字节 | 核对实算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.46.1-source.zip` | 12,379,997 | `a371c74c59143e319975791a40defe9b3d5a8fbaedb0514bce0fff20ea7dd514` |
| `MCP_CREO_MechDog-0.46.1-source.zip.sha256` | 101 | 与对应 ZIP 摘要一致 |
| `MCP_CREO_MechDog-0.46.1-seed-library.zip` | 493,442 | `8305c26aa2c91e20c0260ec7d61532ce64595e9d033084266b646adad0f46b0d` |
| `MCP_CREO_MechDog-0.46.1-seed-library.zip.sha256` | 107 | 与对应 ZIP 摘要一致 |

- 未测范围与打包时点记录一致：Creo 9 / Creo 12.4 实机、本版零锁预检提交后的外部 WorkBuddy 黑盒复测。

## v0.46.0（2026-11-26，打包时点）

- 交付 [BUG-192](../work-items/BUG-192.md)、[FEAT-090](../work-items/FEAT-090.md)、[BUG-193](../work-items/BUG-193.md) 与 [DEV-102](../work-items/DEV-102.md)：拔模基准面方向说明与 `material_effect`、近容差 `arc-arc` 端点焊接与草图参数公开、`loft`/`surface_loft` 统一 `runtime_ready` 与 before-job callback 预检、`creo_capabilities` 操作列表口径与 `region.interior_point_yz_mm` 文档。环境为 Windows x64 / Python 3.12.10 / Creo 10.0.0.0（release 42）。 [版本说明](../release-notes/RELEASE_NOTES_0.46.0.md) · [验证与发布记录](../validation/RELEASE-0.46.0.md)
- 四件附件为 `MCP_CREO_MechDog-0.46.0-source.zip`、`MCP_CREO_MechDog-0.46.0-source.zip.sha256`、`MCP_CREO_MechDog-0.46.0-seed-library.zip` 和 `MCP_CREO_MechDog-0.46.0-seed-library.zip.sha256`。种子包 SHA256 为 `7ccae6e93dd1d7ed413c796a605d1488901e42abe93e8edbeb4e0fb190446384`。两份同名 sidecar 分别记录对应 ZIP 的摘要。
- 远端校验发布后执行，当前未验证。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.46.0)

### v0.46.0 发布后核对

- 正式 Release `458917064` 发布于 2026-11-26（非 draft、非 prerelease），附注标签 `v0.46.0` 指向发布主干提交 `d6055f9b101aa40013a6f8daf8330ccff837b824`。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.46.0)
- 干净主干提交 `d6055f9b101aa40013a6f8daf8330ccff837b824` 在 Windows x64 / Python 3.12.10 运行 `tools/test_unit.py` 共 **4,542** 项，0 失败、0 错误、6 跳过（`run_id=fe5df2953b65475f8c8b78ca600e5d69`）；`tools/dev_check.py --skip-unit` 通过（Ruff 0 lint / 0 unformatted，`test_update_check`、`test_model_reconciliation`、`test_mcp --offline` 全通过）。
- `PYTHONUTF8=1 tools/check_release_assets.py --tag v0.46.0` 退出码 0（`v0.46.0: four assets downloaded and verified; both sidecars match; release body self-proof verified`）：

| 远端附件 | 字节 | 核对实算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.46.0-source.zip` | 12,360,590 | `4d9b789a44cca7c5ca3d2f835c4e6a25d4d8da27bf1de9238daf8e3f12d612bc` |
| `MCP_CREO_MechDog-0.46.0-source.zip.sha256` | 101 | 与对应 ZIP 摘要一致 |
| `MCP_CREO_MechDog-0.46.0-seed-library.zip` | 493,442 | `7ccae6e93dd1d7ed413c796a605d1488901e42abe93e8edbeb4e0fb190446384` |
| `MCP_CREO_MechDog-0.46.0-seed-library.zip.sha256` | 107 | 与对应 ZIP 摘要一致 |

- 本机 Creo 10.0.0.0（`release_numeric=42`）实机验收覆盖 `BUG-192`（8/8 拔模方向与 `material_effect`）、`FEAT-090`（40 弧 10 轮廓微间隙吸附拉伸，作业 `5ced5a2ea83a40049ebe5499299853b9`，体积 `1047.002224 mm³`，保存重载 true）与 `BUG-193`（ready 态 `callback_status` 与 compact `runtime_ready`）。Creo 9 / Creo 12.4、外部原始 `gear10.json` 文件、未加载 callback 实机会话及 WorkBuddy 黑盒仍未验收。

## v0.45.2（2026-11-26，打包时点）

- DEV-002 第四、五批交付 Python 实现包化、新安装入口和 AI Agent 兼容说明。发布回归覆盖 Windows x64 / Python 3.12.10 的离线 stdio、安装配置和源码分发。 [版本说明](../release-notes/RELEASE_NOTES_0.45.2.md) · [验证与发布记录](../validation/RELEASE-0.45.2.md)
- 四件附件为 `MCP_CREO_MechDog-0.45.2-source.zip`、`MCP_CREO_MechDog-0.45.2-source.zip.sha256`、`MCP_CREO_MechDog-0.45.2-seed-library.zip` 和 `MCP_CREO_MechDog-0.45.2-seed-library.zip.sha256`。种子包 SHA256 为 `ae0c8928d9febbd001524bc821d709a499d4235452bac64bea365e1304c336fc`。两份同名 sidecar 分别记录对应 ZIP 的摘要。
- 远端校验发布后执行，当前未验证。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.45.2)

### v0.45.2 发布后核对

- 正式 Release 458852053 发布于 2026-11-26 01:53:12 UTC。2026-11-26 01:54:14 UTC（09:54:14 +08:00）独立查询的远端 `main` 和解引用后的 `v0.45.2` 标签均指向 `77aaa85ed318208fef0e6628773a1cefd31ab4f7`。Release 为正式公开版本。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.45.2)
- Windows x64 / Python 3.12.10 下，候选 Git 工作树和分发 ZIP 独立解包分别运行 `tools/dev_check.py --work-item DEV-002`，各 4,525 项，均为 0 失败、0 错误，分别跳过 13 与 14 项。工作树提交为 `77aaa85ed318208fef0e6628773a1cefd31ab4f7`，dirty=false，受测源码指纹为 `a5b786c2d114a3457c52c9ab3d6f40551769b27b911eda70402cdcdb50804c8a`。两个环境均离线安装锁定依赖，在仓库外验证新旧 stdio 入口及 111 个工具。compact 为 17,330 B，full 15 页中最大页为 32,129 B。
- 分发 ZIP 的 2,459 个成员在测试后逐字节核对，正式打包件和受测 ZIP 的整体 SHA256 相同。解包路径位于 `build/`，单测报告的目录回退指纹只统计了根目录模块。另按正式包清单复核了 678 个 Python 及原生源码文件，指纹为 `6e4450c4a131ac5d2c68efc45246ba1d572d201101f1f7a7cff189a1d69b8cbe`。
- `gh release download` 独立下载了四件附件。下表为下载实算 SHA256，与 GitHub API 的 digest 和正式打包件相同。两份 sidecar 匹配各自 ZIP，Release 正文列出的摘要亦吻合。默认 Windows 编码读取中文正文时首次报解码异常，设置 `PYTHONUTF8=1` 后重跑 `tools/check_release_assets.py --tag v0.45.2` 返回 0。对独立下载目录和实际 Release 正文的本地复核同样返回 0。

| 远端附件 | 字节 | 下载实算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.45.2-seed-library.zip` | 493,442 | `ae0c8928d9febbd001524bc821d709a499d4235452bac64bea365e1304c336fc` |
| `MCP_CREO_MechDog-0.45.2-seed-library.zip.sha256` | 107 | `2c92d46a8a9711926f6518c3561a20c3a682e047ccac8d38f987f21df7c088ab` |
| `MCP_CREO_MechDog-0.45.2-source.zip` | 12,328,834 | `6585de7c12acbe36e226373f8c861bd2f9bdcf322835cfa92ad4da7d50dc6d74` |
| `MCP_CREO_MechDog-0.45.2-source.zip.sha256` | 101 | `31a9abe53c14f36a8cd6e656f452f000b0b2204c5ad7c4c3246e2b73b30442d5` |

相对 v0.45.1 正式源码包，第三方 JSON 源与许可证、九个种子 PRT 均逐字节相同。全部原生分发文件中 71 个字节相同，`native/generic.cpp` 和 `native/stl_export.h` 仅换行符字节有差异，经 LF 归一化后相同。回调源码沿用同一归一化口径。DLL、注册和 Creo 实机几何在本轮发布中未复验。发布后核对确认 [DEV-002](../work-items/DEV-002.md) 的交付范围与[台账](../BACKLOG.md)、[版本说明](../release-notes/RELEASE_NOTES_0.45.2.md)及[开发入口](../DEVELOPMENT.md)一致。

## v0.45.1（2026-11-25，打包时点）

- Windows x64 / Creo 10.0.0.0（release 42）完成 14 m 球鼻艏 STL 专项。 [版本说明](../release-notes/RELEASE_NOTES_0.45.1.md) · [验证与发布记录](../validation/RELEASE-0.45.1.md)
- 四件附件为 `MCP_CREO_MechDog-0.45.1-source.zip`、`MCP_CREO_MechDog-0.45.1-source.zip.sha256`、`MCP_CREO_MechDog-0.45.1-seed-library.zip` 和 `MCP_CREO_MechDog-0.45.1-seed-library.zip.sha256`。种子包 SHA256 为 `51c41e1e01d712302d639fa9302cf3af871148c7e2bbf8553a27e6d641a0a8f5`。两份同名 sidecar 分别记录对应 ZIP 的实际摘要。
- 候选工作树和独立解包的 `tools/test_unit.py` 各运行 4,532 项，均无失败或错误，分别跳过 7 项和 8 项。源码包 2,453 个文件逐字节核对通过。解包安装使用显式 MSVC/Windows SDK 路径，离线 stdio 验证 111 个工具，实机简单建模作业 `fb0bd5836c2546d6882288dd6c214904` 保存重载为 true。
- 正式 Release 458319515 发布于 2026-11-25 15:41:44 UTC。2026-11-25 15:43:26 UTC（2026-11-25 23:43:26 +08:00）重新查询，发布时的远端 `main` 与标签 `v0.45.1` 指向 `0177e227dd42587541e3e01628647deda53e4dea`。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.45.1)
- `tools/check_release_assets.py --tag v0.45.1` 返回 0。用 `gh release download` 独立重下四件，字节与本地打包件相同。两份 sidecar 匹配 ZIP，正文列出的 SHA256 与实算一致。下表摘要同时等于 GitHub API 的 digest。

| 远端附件 | 字节 | 下载实算 SHA256 |
| --- | ---: | --- |
| `MCP_CREO_MechDog-0.45.1-seed-library.zip` | 493,442 | `51c41e1e01d712302d639fa9302cf3af871148c7e2bbf8553a27e6d641a0a8f5` |
| `MCP_CREO_MechDog-0.45.1-seed-library.zip.sha256` | 107 | `e9f9f4df4cb3eb54a1e5ff78e35544bc84cb34c1c96c35e3971a211daa20e412` |
| `MCP_CREO_MechDog-0.45.1-source.zip` | 12,319,665 | `95e2b04a685152c9ce6dedb17668ea2003b52162b06491da58f199bb8c92d470` |
| `MCP_CREO_MechDog-0.45.1-source.zip.sha256` | 101 | `4fd182b857a79c6a7232b6201cef00dc8b8e017252785722216325059bfaedc7` |

回调入口与前版源码包字节一致，第三方 JSON 和许可证逐字节相同，种子库仅兼容版本清单有变化。解包安装生成独立目录的注册文件。该环境下 worker SHA256 为 `a8e18596b427983ec2fbd933c0259e8c24bbe38514443a915749a3bd2e3ea016`，loader SHA256 为 `5d6897b5f7db29d3c90311ae0820025ce7f5100b0d63cf09c57a09f89e86cb0a`，callback SHA256 为 `fb2b3dd4a6ce0963dcc51c84dca2a0c1d2f946507ceb1c8c9fb3701bed9742c8`。

## v0.45.0（2026-11-25，打包时点）

- Creo 10.0.0.0（release 42）专项验收加料体积、实体面包围盒、默认草图、拔模、基准面角度和启动探针。 [版本说明](../release-notes/RELEASE_NOTES_0.45.0.md) · [验证与发布记录](../validation/RELEASE-0.45.0.md)
- 四件附件为 `MCP_CREO_MechDog-0.45.0-source.zip`、`MCP_CREO_MechDog-0.45.0-source.zip.sha256`、`MCP_CREO_MechDog-0.45.0-seed-library.zip` 和 `MCP_CREO_MechDog-0.45.0-seed-library.zip.sha256`。源码 ZIP 含 2448 个文件，与工作树逐字节一致，SHA256 为 `f7e9e69a855459a6f1f5f7479bf059e7f8e530fa8db48711ad7c14c91ab42576`。种子包 SHA256 为 `1ab6d9892f764a019642a1595f59c4f8de64f04933f6657da8597abab80fa73f`。两份同名 sidecar 分别记录对应 ZIP 的实际摘要。
- 解包后的重新安装未执行：本机安全策略禁止 `reg.exe`，临时目录内的 MSVC/Windows SDK 预检失败；不以候选安装结果代替，也不计为通过。
- 远端核对（2026-11-25）：标签 `v0.45.0` 指向 `378990cc16d75ea2a86417619c3fefce1ef2a972`，与远端 `main` 一致。从 Release 直链重新下载四件附件，`tools/check_release_assets.py --tag v0.45.0 --version 0.45.0 --dir build/release-assets/v0.45.0 --body-file release-notes/RELEASE_NOTES_0.45.0.md` 返回 `local_verified`；两份 sidecar 与 ZIP 摘要一致，正文自证通过，下载件与本地打包件逐字节相同。 [GitHub Release](https://github.com/wudahua/MCP_CREO_MechDog/releases/tag/v0.45.0)


v0.44.1 及更早版本的发布后核对记录已归档至 [历史核对归档](../archive/RELEASE-POSTCHECK-ARCHIVE-2026.md)。

