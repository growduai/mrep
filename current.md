# AIP 工作台

[AIE 互动作品引擎](repo/aie/README.md)已接入 AIP Capability v1，可独立安装，尚未随标准包分发。[接入说明](repo/aie/docs/aip.md)涵盖作品 JSON 校验、预览、人工审核和离线导出。AIP 负责人物归属、授权、任务历史和审批。

[Apple Silicon 独立安装版](repo/aip/docs/standalone.md)随包提供 Python 与音视频依赖，解压后运行 install.command。需先检出 repo/aip。

开发版支持[统一制作入口与模型配置](manual/workshop.md)。用 `aip presentation studio Teacher models` 查看当前分支的模型，open 打开已保存版本，make 制作素材，collect 回写候选。

[产品手册](manual/README.md) · [形象训练](manual/portrait.md) · [产品文档](product/README.md) · [设计文档](design/README.md) · [技术文档](docs/README.md) · [开发计划](docs/010-v0.2.0开发计划.md) · [验收](test/README.md)

## AIF 工作台适配

当前锁定 AIP e0caa69、AIF 5ac58f0。新增人物资料、[自主工作与编程工作区](manual/aif.md)。AIP 常规测试 238 项、AIF 测试 19 项通过。浏览器已验证目标管理和隔离测试。[growdu 首轮验证](test/growdu-run01.md)中的文章复核仍未通过。

2026-12-30：v0.2.0-alpha.2 在三个仓都发布了。**growduai/mrep** 的 Pre-release「AIP v0.2.0-alpha.2」有 Linux x86_64、macOS arm64 与 Windows x86_64 各一份核心包和标准包，附 SHA256SUMS 与 native-inventory.json（记录六个组件的固定提交）。**growduai/aip** 的 Pre-release 有 linux x86_64、macOS aarch64、x86_64 与 universal2 四个二进制归档。**growduai/aif** 此前没有发布路径（仓里既无工作流也无 Release），补了 release 工作流后发 macOS 三个二进制归档。三处标签都从旧提交重打到已审代码：AIP 原先的标签指向 208b605、AIF 指向 17f28e2，都不是当前锁定的提交。

2026-12-30 补 Windows 出包：Native manual packages 的矩阵加了 windows-2022 腿，产出 windows-x86_64 的核心包（aip.exe 与 aif.exe）和标准包（再加 aik、aiv、aid、aiu），在 CI 里做装包与冒烟验收。Windows 腿走 Git Bash 与 UTF-8 模式；目标流回归与出片回归不在 Windows 上跑——目标流生成的候选能力入口是 .py，宿主用 Command::new 启动不了脚本。Windows 是补充腿：跑挂了不拦住 Unix 的发布，发布资产按实际归档数核对，已有 Release 走追加资产而不是重建。期间修了三个只在 Windows 上暴露的问题：控制台 cp1252 打印中文报错、边界门禁按 Windows 路径写法比对基线导致误报新增耦合、aif 发布工作流在 crate 目录外跑 cargo metadata 与 cp 文档。macOS runner 在这个账号上很紧，排队满 15 分钟就被平台取消，发布往往要重派几次才排得上。

2026-12-31 收尾：aip 的标签重打到 c9b71ae（补 Windows 单写者锁与制品归属的文档订正）后重跑发布工作流，四个归档被同名覆盖，新包里的 docs/user-guide.md 已带订正后的 Windows 说明，BUILD-INFO 记的 commit 为 c9b71ae；本地重下归档核过 sha256，与发布清单一致。aif 三个 macOS 归档本地逐个 sha256sum -c 全过，BUILD-INFO 记 commit 4a7e776。mrep 的 Windows 核心包摘要 e79d6805…、标准包 cab98c62…，本地重下核对一致。

2026-12-31 收尾其二：验收 Windows 包时发现它的 `.sha256` 校验文件带 CR 行尾——Windows 上 Python 的 `write_text` 会把 `\n` 翻成 `\r\n`。用户在 Linux 上跑 `sha256sum -c` 会因文件名多出 `\r` 而报「文件不存在」，看起来像包坏了，其实包是好的。CI 没抓到，因为校验器用 `read_text()` 读，CRLF 被文本模式归一化掉了。修法：校验文件、归档内 manifest.json、能力清单一律 `write_bytes` 按字节写；校验器改比字节；发布时汇总 SHA256SUMS 前先 `tr -d '\r'`；守卫加一条「校验文件与清单都是 LF，且 `sha256sum -c` 直接可用」。修完重打标签（90f91f4）重出包，六个归档的校验文件行尾统一为 LF；重下 Windows 两个包在本地 `sha256sum -c` 直接通过，清单里 62 个文件摘要与包内实际文件零不匹配。

另记一条不影响功能但影响复现的事实：Windows 检出时 git 的 `autocrlf` 会把组件仓的文本文件转成 CRLF，所以 Windows 包里的文本文件（Python 源码、嵌套的能力清单）字节与 Unix 包不同，同一份包不能跨平台逐字节复现；清单摘要与包内实际文件仍是一致的。

出包只在 GitHub Actions 上做：本地跑 `ci/native_package.py` 只得到带 `-dev` 标记的开发包，`ci/check_native.py` 会以「development package is not a release artifact」拒绝，本地产物不能当发布包。main 的 Workspace checks 里离线回归仍红——aif 的 `skill_requires_latest_pass_and_owner_confirmation` 偶发 409（工作区写锁被并发写占用），本地连跑三次 19 项全过，属 aif 侧的偶发，未修；出包流程不跑 aif 用例，不受影响。

## 第二轮自主工作增强

当时锁定 AIP 329bcab、AIF 94ae0a4。支持[小型 Python 项目修订、确认测试后的修复、条件输入、行动预估、完成触发和待办发现](manual/goals.md)。AIP 工作空间常规测试 237 项和宿主隔离测试 3 项通过。CLI 验收使用开发构建和模拟模型。真实模型能力与新版安装包尚未验证。

## 自主工作增强

当时锁定 AIP 811b390、AIF 94ae0a4。[工作指令](manual/goals.md)支持 Python 草稿语法修复、交付物依赖、调度恢复及经验反馈。对话与目标测试共 28 项通过。尚未验证真实模型效果。

## 自主认知首版

当时锁定 AIP 0752f43、AIF 94ae0a4。支持[从对话建立工作目标](manual/goals.md#在对话中安排工作)、确认执行、统计复核、复盘、经验参考和周期调度。AIP 工作空间 226 项与 AIF 16 项通过。规划契约使用模拟模型验证，未评估真实模型的规划质量。

## 第二轮架构治理

当时锁定 AIP c578feb、AIF 94ae0a4。入口包与八个内部包通过 Cargo 工作空间管理。常规测试通过 220 项，另在 macOS 宿主验证 2 项严格隔离测试，AIF 16 项通过。见[依赖约定](repo/aip/docs/kernel-v1.md)与[恢复手册](manual/kernel.md)。

## 第一轮架构治理

当时锁定 AIP 26ec1cd、AIF 4a1d338。时间线领域算法和模型媒体端口拆为独立 Rust 包。任务与目标绑定共用数据库事务，恢复切换支持日志续做。工作流、能力生成器通过接口装配。目标调度按人物互斥，维护操作继续使用独占锁。详见[架构边界](docs/011-架构三原则与内核边界.md)与[恢复操作](manual/kernel.md)。

## 内核稳定化候选

当时锁定 AIP 5489684、AIF 02b52b5。新增迁移 0037 和 0038，记录插件入口摘要、工作进程游标与轮询计数。参见[内核验收与恢复](manual/kernel.md)和[多人物调度](manual/goals.md#多人物轮转与诊断)。发行通道保留 alpha。

## 数字人自主工作

引入时锁定 AIP a44eb95、AIF 02b52b5。通过 [aip goal](manual/goals.md) 创建结构化文件目标，记录计划、任务和验收结果，支持失败换路、按人物学习插件偏好、生成两类待审插件和有限周期调度。迁移 0036 增加目标和事件表。入口在 CLI，未新增 Web 控件。

## 平台稳定化验收（历史基线）

本地固定 AIP 8679644、AIF 02b52b5。AIP 常规测试 198 项，另有 macOS 宿主严格隔离 2 项，AIF 测试 16 项通过。32 人物与 16 扩展并发验证 8 轮。旧库 28、32、33、34 版已验证迁移中断回滚和重试。macOS arm64 核心包和标准包已通过解压回归。详见[平台接口与限制](design/capabilities.md#平台接口与限制)及[编程手册](manual/aif.md#让数字人写代码)。跨平台复验、长时间运行与线上目录仍待验证。

## 能力框架五阶段验收

本次打包锁定 AIP 967daaa 和 AIF 73f8aa5。外部操作确认与去重、图文文件任务、内置制作能力边界、兼容升级和第三方脚手架均已提交。见[接入与升级验收](design/capabilities.md#第三方接入与升级验收)。迁移 0034 为新调用增加工作区去重键。旧回执不追溯补键。

本机通过 AIP 195 项和 AIF 16 项 Rust 测试、Python 与 Node 模板验收、真实 AID 图文待审核流程、模拟外部提交去重、macOS arm64 核心包和标准包解压回归。未向真实账号提交内容，其他平台仍需复验。

## 上一轮能力选择与续跑（2026-12-29）

AIP 9540abf 和 AIF 73f8aa5 已写入打包清单。用 `aip capability pipelines --person Teacher` 查看人物可用流水线。存在多条时，可在制作页选择兼容的口播流水线，或在 `aip production create` 加 `--pipeline aiv:oral-video`。图文与分发操作有多个可用提供者时，请为该人物只加载其中一个。

迁移 0033 在制作记录上保存提供者清单摘要。原提供者不可用或清单发生变化时，先恢复原能力和授权再继续。旧记录按已有阶段、操作和调用证据匹配，首次继续时保存绑定。升级前请备份工作区。上一版标准包的待审核任务已在新版保留原任务 ID，禁用其他扩展不再干扰自动选择。AIP 九组专项测试 42 项、AIF 16 项、macOS 两种包的解压回归通过。

## 上一版本地交付验收（2026-12-29）

macOS arm64 的 v0.2.0-alpha.2 核心包与标准包按 package/native.json 构建，归档校验、解压回归和两次恢复验证通过。AIF c7b9a83 已适配 AIP 7b0570c 的制作流水线，16 项接口等测试、Chrome 成长与版本恢复、20 项工作台脚本测试通过。标准包回归使用离线合成素材。跨平台发布和在线生成仍待验收。

## 数字人制作

形象迭代使用 portrait-recipe 和 portrait-compare，见[八步操作](manual/portrait.md)。本地已验证双候选、对照、定稿和导出主图一致，沿用 Growdu 无铭牌和有铭牌素材，未调用图片服务，未训练模型权重。

数字人制作工具已集成到 AIP Workshop，先验收单一 Person 的人格、声音、图片、视频。L01-03 保留为有声分镜预览，未发布。

AIP 的 [presentation bundle](repo/aip/docs/studio.md) 已通过 Studio 和口播离线回归。Growdu 样例包已核对摘要和解码，复用旧人格、形象、头像作为标识、品牌片头片尾及 L01-03 本地降速样音，未更改原任务绑定。尚未同步已打包的安装版。

AIF 顶部新增「能力管理」页，可查看已安装能力的版本、来源、入口、操作与权限，逐项授权或撤销、启停、卸载；目录被移动或清单被修改时显示缺失项并禁用操作。安装能力仍在 CLI 执行。任务详情可查看步骤与校验结果，口播稿支持退回、修订和接受，非口播审核可直接接受，并可暂停或取消任务。

AID 的 `article.adapt` 适配入口已按[能力规范](design/capabilities.md)实现，目前只支持公众号：输入一篇文档和已声明的图片，输出图文包与隔离预览，不联网不上传。已在 Windows 上用 AIP 的能力协议走通 discover、install、grant、enable、invoke。AIP 已登记 `article.adapt` 并提供图文任务用例，AIF 可直接新建图文任务、预览和下载产物。AIU 仓已检出并交付 `publish.check`、`publish.submit` 与 `publish.status`（当前只支持微信公众号：submit 上传封面临时素材并建草稿，status 按 media_id 查草稿，两者都不群发，也不等于内容已公开发布）；AIP 对发布类操作强制确认摘要，AIF 可发起提交并从已存回执发起只读状态查询。审核通过的图文包可在 AIF 一键做分发前检查并查看报告。Windows 已能出核心包与标准包（aip、aif、aik、aiv、aid、aiu），aik、aiv 在 Windows 编译与自带测试通过（装包后调用与 render.py 出片尚未验收）；AIF 可直接上传 ZIP 安装能力；每位数字人有「能力」页选择加载内置与外部能力，未加载的能力在库层被拒绝。标准包纳入 aid 与 aiu。头条号尚未接入。
AIF 的「制作」页已接入素材工作室，按 CLI 向导同一套操作完成本地导入、预览、逐项确认、选回历史候选和保存提交。Windows 上 aip 与 aif 已用 Rust 1.89 + MinGW-w64 通过 fmt、clippy、全部测试和 Edge 浏览器验收，工作区写锁改用 LockFileEx。远程生成、片头片尾合成和配音候选生成仍在 CLI 中执行。2026-12-27 起「制作记录」可直接新建 AIV 制作（选一篇 .md/.txt，走 `script.propose` 进口播审核），接受后点「继续」按 CLI `aip production resume` 同一套人工门推进到配音、分镜、渲染；是否可新建以能力报告为准（aiv 已安装、启用、无缺失项并授予权限）。

## 架构目标

架构目标定为「内核稳定、能力可插拔、业务零侵入」，规则与偏差台账见[架构三原则](docs/011-架构三原则与内核边界.md)。边界门禁为 `python3 test/check_kernel_boundary.py`。

首轮整改已完成：宿主支持能力清单的 `operation_specs`（平台、外部影响、审核、账号凭据格式与审核产物）与 `pipelines` 声明（aiv、aid、aiu、aik 四个扩展的清单都已声明）；宿主按操作解析能力提供者，不再写死 `aiv`、`aid`、`aiu`；发布与分发的平台、凭据规则来自清单；审核快照产物类型由清单声明。内核层（`src/core`、`src/ports`、`src/services`）仍为零业务侵入；`src/app` 中按能力 ID 分支的**违规为 0 处**，唯一的例外是发行仓库清单（`preflight.rs`）。偏差台账 D1–D8 中 D1、D2、D3、D7、D8 已整改，D4、D5 部分整改，D6 待办。

第二轮整改（2026-12-29）把宿主真正改成按清单驱动：**制作记录去业务化（D1）**——`productions` 只留「记录 + 当前阶段 + 流水线 + 选项」，每个阶段一行放在 `production_stages`，阶段 id、顺序、操作、上下文需求与产物类型全部取自清单的 `pipelines`（迁移 0030）；**审核快照模板化（D3）**——`script_reviews` 改为通用 `reviews` 表，审核对象类型由清单 `review_artifact` 声明，旧登记兜底已删除（迁移 0031）；**市场文案与兼容兜底从清单生成（D7）**——能力市场与操作规格都从清单读，宿主的 `catalog.rs` 只剩自有内置能力（口播与录音、素材工作室）的说明文字（迁移 0032 记下创建时的选项）。

## AIP 素材工具迁移

[操作手册](manual/workshop.md)。AIP 内置 19 个制作命令，包括 ZIP 转编辑模型及试读稿替换。已完成独立安装和双工作区离线验收，Growdu 体检 33 项通过。片头片尾直接读取内置字体，抽帧复核。Studio 已接入头像、白底、去铭牌、试音测量和按原配方重新生成。独立批量制作仍需显式导入。尚未验收在线生成、联网探针、批量计费、字体安装及 Linux 新构建。公开 alpha.1 保持原样。

## 下一步

- aiv、aid、aiu、aik 清单已补 `operation_specs`；宿主已不再按旧登记兜底——没声明 `operation_specs` 的清单，其操作不进市场、不进自动编排，v0.3.0 前需给历史安装补声明。
- 四个扩展的清单都已声明 `pipelines`，宿主已按它驱动流程（阶段顺序、上下文需求、审核门都从清单来）；下一步是让更多扩展声明 `context` 与 `from`，并把「还缺什么」在 CLI 与页面上一致地展示。
- 按[开发计划](docs/010-v0.2.0开发计划.md)验收声音、图片和品牌视频工具的在线生成与跨平台构建，验证同一人物从新建到品牌成片的完整过程。
- v0.2.0-alpha.2 的原生包已由 CI 出完并发布：Linux x86_64、macOS arm64 与 Windows x86_64 各一份核心包和标准包，见[预发布说明](package/alpha.md)。Windows 腿的遗留限制是目标流候选能力入口为 .py 脚本、宿主在 Windows 上启动不了脚本，故目标流回归与出片回归不在 Windows 上跑。
- L01-03 已导入约 1.25 倍语速的本地降速录音，十句字幕对齐。有声分镜不含人物和品牌，不能登记为正式交付。保留原任务与审核来源。
- 独立验证中文字体、扩展授权和失败恢复。分发需要单独授权。
- 第 3、4 项已做：门禁进 CI（Workspace checks 跑边界、出包契约、能力清单声明、工作台脚本与五条离线回归），aif、aiu、aiv、aid 各补最小 workflow（Rust 门禁 / pytest）；文档口径对齐代码（AIU 的 submit/status 状态、标准包组成、Windows 验收范围、检出状态、边界例外）。剩下的：aif 的 workflow 还在 `feat/lan-access` 分支上（合进 main 才触发）；工作台 checks.yml 已加入 AIF 跨仓测试及 Playwright 浏览器验收，待远端运行。

## 仓库同步

- 2026-12-29：架构整改第二轮，宿主改成按能力清单驱动（D1、D3、D7）。**制作记录去业务化**：`productions` 不再固化和口播、分镜、成片三个业务阶段，只留「记录 + 当前阶段 + 流水线名 + 提供方 + 选项」，阶段行挪到新表 `production_stages`（迁移 0030），阶段 id、顺序、每阶段调什么操作、需要哪些上游材料（`artifact` 已通过的审核产物、`recording` 同稿录音、`identity` 人物素材）、上游取自哪个阶段、该阶段交付什么产物，全部由清单的 `pipelines` 段声明。宿主按声明推进：**一次「继续」只走一个阶段**，已经完成的阶段自动跳过（人做过的审核不被一次点击花掉），阶段要的上游材料没备齐就报出缺哪项、为什么缺并停在原地，不替能力方编造。**审核快照模板化**：`script_reviews` 改为通用 `reviews` 表，审核对象类型由清单 `review_artifact` 声明（迁移 0031），旧数据搬过来记为 `script`；`script_recordings` 与 `narration_candidates` 重建为外键指向它。清单没声明审核对象的操作不进审核。**市场文案与兜底从清单生成（D7）**：能力市场的条目、名称、简介、说明、提供方全部来自各能力自己的清单（未安装的取自扩展目录里的清单，已安装的取自它自己的清单），宿主不再内置任何能力的介绍；操作规格与能力清单校验也不再调宿主的登记表，旧清单的兼容兜底删除——没声明 `operation_specs` 的操作不进市场、不进自动编排。能力侧的请求形状随之改为读 `req["context"]["artifact"]` 等字段，上游材料由宿主按声明放进 `context` 对象。**记住创建时的选项**（迁移 0032）：字数上限与字幕字数记在制作记录上，继续推进时用回当初的值，CLI 与 AIF 都不必让人再填一遍。CLI 新增 `production create --pipeline`（多条流水线时指定）、`--subtitle-chars`；`resume` 的两个选项改为可选。页面侧：制作记录按清单显示阶段标题与「还缺什么」，AIF 新建制作返回 `pipeline`/`stage`/`task_id`/`stages`，`resume` 新增 `pending`（现在等人做的事：缺材料还是停在审核门）。台账 D1、D3、D7 改为已整改，D2、D8 早已完成，D4、D5 部分整改，D6 待办；Q1、Q2 定案：阶段由清单声明，通用制作记录表（两张）能承载全部业务。文档同步：`docs/011` 台账与判据、`docs/009` 协议（`[meta]` 与 `pipelines` 阶段字段）、`design/capabilities.md`（现状表标注 D1–D6、AIV 操作表改成 `context` 形状）、`repo/aip/docs`（detailed-design 迁移、modules、runtime、cli、user-guide、testing）、`repo/aif/docs/design.md` 与 README、`current.md`。验证：`cargo test --release` 全绿、`cargo clippy -D warnings` 干净（顺带修了两个新工具链才报的 lint：aip `recording.rs` 的 match 折叠、aif `market.rs` 的无用 `format!`）、aif `cargo test` 17 条全绿且前端 `vue-tsc + vite build` 通过、`test/check_production.py` 两种形态都通、`check_narration.py`/`check_studio.py`/`check_provider_wizard.py`/`check_person_workspaces.py` 全过、边界门禁与能力清单自检通过、工作台 pytest 20 条通过、aid/aiu/aik 自测全过。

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
