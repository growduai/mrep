# AIP 工作台

[Apple Silicon 独立安装版](repo/aip/docs/standalone.md)随包提供 Python 与音视频依赖，解压后运行 install.command。需先检出 repo/aip。

开发版支持[统一制作入口与模型配置](manual/workshop.md)。用 `aip presentation studio Teacher models` 查看当前分支的模型，open 打开已保存版本，make 制作素材，collect 回写候选。

[产品手册](manual/README.md) · [形象训练](manual/portrait.md) · [产品文档](product/README.md) · [设计文档](design/README.md) · [技术文档](docs/README.md) · [开发计划](docs/010-v0.2.0开发计划.md) · [验收](test/README.md)

## 数字人制作

形象迭代使用 portrait-recipe 和 portrait-compare，见[八步操作](manual/portrait.md)。本地已验证双候选、对照、定稿和导出主图一致，沿用 Growdu 无铭牌和有铭牌素材，未调用图片服务，未训练模型权重。

数字人制作工具已集成到 AIP Workshop，先验收单一 Person 的人格、声音、图片、视频。L01-03 保留为有声分镜预览，未发布。

AIP 的 [presentation bundle](repo/aip/docs/studio.md) 已通过 Studio 和口播离线回归。Growdu 样例包已核对摘要和解码，复用旧人格、形象、头像作为标识、品牌片头片尾及 L01-03 本地降速样音，未更改原任务绑定。尚未同步已打包的安装版。

AIF 顶部新增「能力管理」页，可查看已安装能力的版本、来源、入口、操作与权限，逐项授权或撤销、启停、卸载；目录被移动或清单被修改时显示缺失项并禁用操作。安装能力仍在 CLI 执行。任务详情可查看步骤与校验结果，口播稿支持退回、修订和接受，非口播审核可直接接受，并可暂停或取消任务。

AID 的 `article.adapt` 适配入口已按[能力规范](design/capabilities.md)实现，目前只支持公众号：输入一篇文档和已声明的图片，输出图文包与隔离预览，不联网不上传。已在 Windows 上用 AIP 的能力协议走通 discover、install、grant、enable、invoke。AIP 已登记 `article.adapt` 并提供图文任务用例，AIF 可直接新建图文任务、预览和下载产物。AIU 仓已检出并交付 `publish.check`、`publish.submit` 与 `publish.status`（当前只支持微信公众号：submit 上传封面临时素材并建草稿，status 按 media_id 查草稿，两者都不群发，也不等于内容已公开发布）；AIP 对发布类操作强制确认摘要，AIF 可发起提交并从已存回执发起只读状态查询。审核通过的图文包可在 AIF 一键做分发前检查并查看报告。Windows 已能出核心包与标准包（aip、aif、aik、aiv、aid、aiu），aik、aiv 在 Windows 编译与自带测试通过（装包后调用与 render.py 出片尚未验收）；AIF 可直接上传 ZIP 安装能力；每位数字人有「能力」页选择加载内置与外部能力，未加载的能力在库层被拒绝。标准包纳入 aid 与 aiu。头条号尚未接入。
AIF 的「制作」页已接入素材工作室，按 CLI 向导同一套操作完成本地导入、预览、逐项确认、选回历史候选和保存提交。Windows 上 aip 与 aif 已用 Rust 1.89 + MinGW-w64 通过 fmt、clippy、全部测试和 Edge 浏览器验收，工作区写锁改用 LockFileEx。远程生成、片头片尾合成和配音候选生成仍在 CLI 中执行。2026-12-27 起「制作记录」可直接新建 AIV 制作（选一篇 .md/.txt，走 `script.propose` 进口播审核），接受后点「继续」按 CLI `aip production resume` 同一套人工门推进到配音、分镜、渲染；是否可新建以能力报告为准（aiv 已安装、启用、无缺失项并授予权限）。

## 架构目标

架构目标定为「内核稳定、能力可插拔、业务零侵入」，规则与偏差台账见[架构三原则](docs/011-架构三原则与内核边界.md)。边界门禁为 `python3 test/check_kernel_boundary.py`。

首轮整改已完成：宿主支持能力清单的 `operation_specs`（平台、外部影响、审核、账号凭据格式与审核产物）与 `pipelines` 声明（aiv、aid、aiu、aik 四个扩展的清单都已声明）；宿主按操作解析能力提供者，不再写死 `aiv`、`aid`、`aiu`；发布与分发的平台、凭据规则来自清单；审核快照产物类型由清单声明。内核层（`src/core`、`src/ports`、`src/services`）仍为零业务侵入；`src/app` 中按能力 ID 分支的**违规为 0 处**，剩下的命中分三类登记在案：市场文案、兼容兜底登记、发行仓库清单。偏差台账 D1–D8 中 D2、D8 已整改，D1、D3、D4、D5、D7 部分整改，D6 待办。

## AIP 素材工具迁移

[操作手册](manual/workshop.md)。AIP 内置 19 个制作命令，包括 ZIP 转编辑模型及试读稿替换。已完成独立安装和双工作区离线验收，Growdu 体检 33 项通过。片头片尾直接读取内置字体，抽帧复核。Studio 已接入头像、白底、去铭牌、试音测量和按原配方重新生成。独立批量制作仍需显式导入。尚未验收在线生成、联网探针、批量计费、字体安装及 Linux 新构建。公开 alpha.1 保持原样。

## 下一步

- 按[架构三原则](docs/011-架构三原则与内核边界.md)继续整改：D1 制作记录表去业务化（阶段取值改由能力回执驱动）、D3 审核快照模板化、D7 市场文案与兼容兜底登记从清单生成。
- aiv、aid、aiu、aik 清单已补 `operation_specs`；未声明该字段的历史安装仍按旧登记兜底，计划在 v0.3.0 移除兜底。
- 四个扩展的清单都已声明 `pipelines`，宿主能解析并校验（阶段引用的操作必须在清单里声明）；但**宿主还没有按流水线驱动流程**——制作记录的分镜/渲染顺序仍由 `production` 写死，下一步是让阶段顺序从清单来。
- 按[开发计划](docs/010-v0.2.0开发计划.md)验收声音、图片和品牌视频工具的在线生成与跨平台构建，验证同一人物从新建到品牌成片的完整过程。
- v0.2.0-alpha.2 的 Windows x86_64 核心包（aip、aif）已在本机构建并通过解压验收。macOS arm64 与 Linux x86_64 的核心包与标准包需在 v0.2.0-alpha.2 标签上运行 Native manual packages 并勾选 publish_alpha，由 Actions 创建 GitHub Pre-release。见[预发布说明](package/alpha.md)。
- L01-03 已导入约 1.25 倍语速的本地降速录音，十句字幕对齐。有声分镜不含人物和品牌，不能登记为正式交付。保留原任务与审核来源。
- 独立验证中文字体、扩展授权和失败恢复。分发需要单独授权。
- 第 3、4 项已做：门禁进 CI（Workspace checks 跑边界、出包契约、能力清单声明、工作台脚本与五条离线回归），aif、aiu、aiv、aid 各补最小 workflow（Rust 门禁 / pytest）；文档口径对齐代码（AIU 的 submit/status 状态、标准包组成、Windows 验收范围、检出状态、边界例外）。剩下的：aif 的 workflow 还在 `feat/lan-access` 分支上（合进 main 才触发）；`check_aif_ui.py`（Playwright 浏览器验收）还没进 CI。

## 仓库同步

- 2026-12-29：私有仓的 CI 起不来，原因是账号而不是代码——`growduai/aif`、`aik`、`aiv`、`aid`、`aiu` 的 workflow 都是「job 没有启动：recent account payments have failed or your spending limit needs to be increased」。私有仓吃账号的 Actions 分钟，额度或付款没解决前，四个扩展的门禁形同虚设。工作台（公开仓）的 CI 不受影响：补上密钥后第一次真跑，三条检查（边界与出包契约、工作台脚本、五条离线回归）全绿。工作台的 workflow 之前红着是另一回事：仓库里根本没有 `NATIVE_COMPONENTS_READ` 密钥，已按本机 gh 令牌（对五个私有仓有读权限）补上；换成只读这几个仓的细粒度 PAT 更稳妥。补密钥后还发现两处真缺的东西：`python` job 少了 `ci/preview.py` 要的 PyYAML，少了脚本自测要读的知识目录 `growdu/blog`（公开仓），还少了交接用例要跑的 `repo/aiu`——补齐后本地按 CI 的检出集跑过，20 条全过。

- 2026-12-29：aiv 与 aid 各补最小 workflow——aiv 是独立 Rust 仓（fmt、clippy、cargo test），aid 是 Python 根套件（`requirements/dev.txt` 装 pyyaml 与 pytest 再跑 `pytest tests/`）。至此 aif、aiu、aiv、aid 四个扩展都有门禁，只剩 aif 的 workflow 还挂在 `feat/lan-access` 分支上（合进 main 才触发），`check_aif_ui.py` 的 Playwright 浏览器验收仍未进 CI。`package/native.json` 的固定提交随之更新。
- 2026-12-29：CI 一直是红的，原因找到了——仓库里**没有 `NATIVE_COMPONENTS_READ` 密钥**（`gh secret list` 是空的）。私有组件仓（aif、aik、aiv、aid、aiu）检不出来，三个 job 都在 checkout 处报「Input required and not supplied: token」。`Native manual packages` 从 2026-12-26 起也是同一个原因失败的，所以 alpha.2 的包从来没被 CI 出来过。workflow 改成先验令牌、缺了就报人话（写明要哪个仓的什么权限、`gh secret set` 怎么写），不再让 checkout 抛天书；顺手补上 `python` job 缺的两样东西——`ci/preview.py` 要的 PyYAML，以及脚本自测要读的知识目录 `growdu/blog`（公开仓）。本地按 CI 的样子验过：脚本自测要 aik、aid、blog 与 aip 的二进制，缺一个就红——所以这几个仓一个都不能少。
- 2026-12-29：能力清单补 `pipelines` 声明（第 5 项）。宿主早就解析并校验这个字段，但四个扩展一个都没声明——流程顺序仍散在宿主代码里。现在 aiv 声明「口播稿 → 分镜 → 成片」（口播稿这一步带人工门）、aid 声明「图文适配」、aiu 声明「预检 → 提交 → 回读」（提交带人工门）、aik 声明「候选稿」。守门有两条：`repo/aip` 的用例证明宿主会拒「阶段引用未声明的操作」和「阶段名非法」；工作台新增 `test/check_capability_declarations.py` 核四个清单的自洽（阶段操作必须在 `operations` 里、阶段名合法不重复、审核门与 `operation_specs` 一致、每个操作都要出现在某个阶段里），已进 Workspace checks。`package/native.json` 的固定提交随之更新（aif 仍留在 main 上的 b369bb3——它的 CI workflow 还在 feat/lan-access 分支上，合并前不进发布包）。**宿主按流水线驱动流程还没做**：制作记录的分镜与渲染顺序仍写死在 `production`。
- 2026-12-29：修文档矛盾（第 4 项）。逐条对齐代码与文档：**AIU 状态**——current.md 还写着「submit 与 status 明确拒绝」，实际 AIU 已交付 `publish.check`、`publish.submit`、`publish.status`（只支持微信公众号：submit 建草稿、status 按 media_id 查草稿，两者都不群发）；AIP 宿主有 `create_submit_task` 与 `create_status_task`，AIF 有提交与状态查询入口，aiu 自测 12 条通过。**标准包组成**——docs/010 还写「全部不依赖 aid、aiu」，出包脚本的 `package_members` 里标准包本来就带 aik、aiv、aid、aiu，改成「不依赖 blog 与平台账号，验收只走只读检查」。**Windows 验收**——alpha.md 说「aik、aiv 与 render.py 尚未验收」，current.md 说「编译与测试通过」：两句各自成立，但说的不是一回事，统一成「编译与自带测试通过，装包后调用与 render.py 出片尚未验收」。**检出状态**——repo/index.md 标着 aik「本地检出：是」，实际没检出；补检出 aik，并把 aim、blog 一并改成「是」。**边界例外**——current.md 写「按能力 ID 分支已清零」，门禁的口径其实是「违规 0 处 + 三类登记例外（市场文案、兼容兜底登记、发行仓库清单）」。顺带修 package/README.md 的「三个组件」（现在是六个）、native-guide.md 的「macOS 与 Linux 核心包只含 AIP」（macOS 核心包也带 AIF）、design/framework.md 的「标准包配套 AIK、AIV」（标准包还带 AID 与 AIU）。
- 2026-12-29：门禁进 CI。工作台新增 [Workspace checks](.github/workflows/checks.yml)：边界门禁与出包契约（只查源码）、工作台脚本自测（20 条 pytest）、五条离线回归（向导、隔离、素材、口播、成片——编译真 aip 与真 aiv，音轨由 ffmpeg 现造）。`repo/aif` 补 Rust 门禁 workflow（前端先构建，`build.rs` 要 `web/dist`），`repo/aiu` 补各平台 pytest workflow（每个平台目录都是独立项目根，要分别跑）。顺手补上 `check_studio.py` 缺的三份替身素材（`clip.mp4`、`test.wav`、`pic.png`）——脚本在仓里引用它们，缺了这条回归谁也跑不了。
- 2026-12-29：修 native 流水线（出包这一侧的两处硬伤）。**清单键落表**：`sha256` 与 `target_platform` 改为插到第一张表之前（顶层键必须留顶层），宿主于是真的会校验入口摘要与目标平台——实测篡改入口字节后安装被拒（「entry 摘要不匹配」）。**校验器与打包器互相否定**：成员清单收进 `ci/native_package.py::package_members`，两边共用，macOS 核心包不再被校验器判成「unexpected archive member」（旧校验器对同一个包确实报这句）。**CI 检出不全**：`native.yml` 补 aif、aid、aiu 三个 checkout，固定提交也从三个扩到六个。守卫见 `test/check_native_packaging.py`（已进 native workflow）。渲染失败后不可重跑的问题也一并修了：`production resume` 现在把任务的真实失败原因带出来，不再被「任务状态 Failed 不可运行」盖住（`repo/aip` 的 `production_recovery` 用例）。
- 2026-12-28：aiv 的**源码形态**装得上了。`bin/aiv` 增加协议形态（没有命令参数、stdin 是管道时把请求原样转交给 `target/release/aiv`；适配器没编译就回一条 `DEPENDENCY_MISSING` 的回执，而不是让人只看见「退出状态 1」），Rust 侧补源码形态的渲染器定位，`adapters/render.py` 补仓内字体兜底。此前清单指向的入口是 Python 命令入口——说不了能力协议，宿主只会报「退出状态 1」，`aip capability install repo/aiv` 装上也是坏的。现在源码目录本身就是一份能力目录，装上即用。
- 2026-12-28：`test/check_production.py` 改成装**真能力**（清单原文、原生入口、仓库里的渲染器与字体）并跑两种形态——源码形态与发布形态（按出包脚本的布局摆一份）；`test/check_narration.py` 同样换成真能力。红了一周的那条回归已绿：口播 → 审核 → 录音 → 分镜 → 成片 → 导出，两种形态都通。
- 2026-12-28：按架构三原则整改 AIP 宿主：新增清单 `operation_specs` 与 `pipelines`；`operations` 改为清单驱动；`production`、`script_review`、`publish`、`adapt`、`legacy_workflows`、`accounts` 去掉能力 ID 与平台硬编码；AIF 试运行与图文入口改用清单解析的平台与操作规格。aip 与 aif 全部 Rust 测试通过。


- 2026-12-27：aif 新增 `src/api/production.rs`（新建制作、继续推进）与「制作记录」入口，附假 aiv 的 Windows/Unix 回归用例；aif 子仓库尚未提交。
- 2026-12-26：aip 补齐 Windows 写锁、授权路径匹配和旧配置相对路径解析；aif 新增素材工作室接口与页面，子仓库提交见各自 git 日志。
- 2026-12-26：登记 [aif](repo/aif)（AIP 的单机 Web 界面），并确认 [aip](repo/aip)、[aid](repo/aid)、[aiv](repo/aiv) 已检出，见[仓库索引](repo/index.md)。子仓库为独立 git 仓库，源码不入库。
