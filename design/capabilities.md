# AIP 能力接入与交互规范

[框架设计](framework.md) · [进程协议 v1](../docs/009-能力接口与工作区.md) · [架构三原则](../docs/011-架构三原则与内核边界.md) · [离线演示](flow.html)

本文适用于编排方、能力开发者和界面开发者。第 1、2 节描述已有机制，后续各节定义新接入要求。标注“拟定”的操作须经实现、契约测试和授权验收后才能对用户开放。

## 1. 现状与接口边界

| 组件 | 已核对的依据（相对子仓库） | 接入判断 |
|---|---|---|
| AIP | `src/app/capability.rs`、`task.rs`、`production.rs`、`script_review.rs`、`pipeline.rs` | 通用进程调用已存在；阶段顺序、审核对象类型与操作规格由清单声明，宿主不按能力 ID 分支（D1、D3、D7 已整改） |
| AIF | `Cargo.toml` 引用同级 aip | 通过本地服务复用应用逻辑，页面不直接启动能力 |
| AIV | 根目录 `capability.toml`、`src/main.rs`、`src/storyboard.rs` | 有 v1 入口。平台子目录的同名文件另作平台规则使用 |
| AID | `platforms/wechat/capability.toml`、`publish/publishkit/capability.py` | 现有平台限额和适配规则可复用，需单独提供 AIP 入口 |
| AIU | 仓根 `capability.toml`、`adapter/aiu_adapter.py`、`tests/test_publish_check.py` | 已实现 `publish.check`、`publish.submit`、`publish.status`（当前只支持微信公众号草稿）；账号凭据按引用解析，许可与账号另行核对 |

偏差台账 D1–D8 见[架构三原则 §4.4](../docs/011-架构三原则与内核边界.md#44-当前偏差台账)。与本文相关的四项：D1（制作记录表去业务化）与 D3（审核快照模板化）已整改——阶段与审核对象由清单声明；D7（市场文案与兼容兜底登记从清单生成）已整改——市场条目与操作规格从清单生成，旧清单的兜底登记已移除；D2（按操作解析提供者）、D8（平台与凭据格式来自清单）此前已整改。D4 的意图和去重由通用任务层管理。D5 的表单只组织输入。D6 采用随程序交付的内置模块，按人物控制使用权限。

### 自己制作能力

| 步骤 | 用户做什么 | AIP / AIF 提供 |
|---|---|---|
| 1 想清楚操作 | 输入、产物、有无外部影响 | 协议说明与指南（市场页「自己制作」、`aip capability protocol`） |
| 2 写清单 | 填 ID、名称、操作、权限 | 脚手架生成清单、入口、示例、自测脚本、README（`aip capability scaffold` 或页面下载 ZIP） |
| 3 实现入口 | 读 stdin、干活、写 stdout | 协议 v1：请求 / 响应字段、产物范围与摘要规则 |
| 4 自测 | 运行 `test/selftest` | 自测脚本模拟宿主校验退出码、request_id、产物范围与摘要 |
| 5 安装 | ZIP 或目录 | AIF 市场页或 CLI，安装后默认禁用，记录清单摘要 |
| 6 启用授权试运行 | 启用、逐项授权、填请求 | 试运行：staging 下建任务目录、准备示例输入、返回响应与产物下载 |
| 7 加载与登记 | 加载给数字人；需要界面 / 编排时由开发者登记 | 人物能力页加载；未登记操作只能经工具步骤或试运行调用 |

### 第三方接入与升级验收

在工作台根目录执行 `python3 repo/aip/tests/kit_acceptance.py artifacts/package-target/release/aip`。需要 Python 3 和 Node。两个模板分别使用临时工作区，验证生成、自测、安装、授权、加载、制作、导出、撤权和卸载。只有已实现的示例操作自动生成操作规格与流水线。新增操作时同步补充清单和测试。

- 用 `aip capability pipelines --person Teacher` 查看当前人物可用的流水线。同名时指定 `--pipeline 能力ID:流水线名`。
- 外部写入走任务引擎。相同人物、操作及幂等键共享调用锁，锁保存在工作区数据库。未知结果先核实，确认未执行后再按原任务的人工恢复流程处理。直接协议调用不提供跨任务去重。
- 先备份工作区，保留原目录。把可信的新版本放在独立目录，用 `aip capability upgrade <目录>` 预检。核对版本、摘要和受影响的制作数量后执行 `aip capability upgrade <目录> --apply`，再复核人物授权和未完成制作。
- 只迁移版本递增、同主版本且声明契约相同的安装。0.x 还须保持次版本不变。依赖冲突、未确认调用或未绑定的相关旧制作会阻止升级。安装记录、活动与暂停制作的清单绑定和审计一起提交。旧调用回执保持原样。代码行为仍须由开发者用实际产物验证。

### 已有 AIV 操作

| 操作 | AIP 准备 | 返回及下一步 |
|---|---|---|
| `script.propose` | 一份 UTF-8 document，`options.max_chars` 为正整数 | script 候选，等待口播审核 |
| `storyboard.plan` | `from_task_id` 指向同人物同提交的上游阶段任务；宿主按清单声明的 `context` 注入 `context.artifact`（已通过的审核产物）、`context.recording`（同稿录音）与 `context.identity`（人物素材） | storyboard，供预览核对 |
| `video.render` | 同上，另加 `recording.wav` 输入文件与摘要 | 从结果中取 video，核对成片后交付 |

上游材料由清单的 `pipelines` 段声明（每阶段的 `context`、`from`、`assets`、`artifact`），宿主按声明取用并放进请求的 `context` 对象；能力侧读 `req["context"]["artifact"]` 等字段，不再读顶层的 `script`/`recording`。清单没声明 `context` 的阶段，宿主不注入任何材料。

分镜预览和渲染都依赖上游阶段任务。现有渲染入口不要求传入前一次分镜文件。若产品要求锁定审定分镜，需扩展渲染输入并校验其摘要。

## 2. 安装和一次调用

安装在工作区，加载在人物。AIP 内置能力（对话、人格、编程、文档与知识、记忆、示范学习、素材工作室、口播与录音、制作流程、素材包导出）与外部能力一起登记在 `person_capabilities`：新人物默认加载全部内置能力、不加载外部能力；外部能力安装后对已有人物默认不加载。任务引擎在调用外部能力前检查该人物是否加载，内置能力在各自用例入口检查，未加载时以 `PolicyDenied` 拒绝并指向人物的「能力」页。CLI 对应 `aip capability person <人物> list|load|unload`。

能力加载不属于人物时间线提交。外部工具调用完成后，任务步骤的 `input_version` 记录人物提交、能力 ID/版本、能力清单 SHA-256 和规范化请求 SHA-256；调用前还会按安装记录校验清单摘要、启用状态和权限。清单摘要不等于整个程序目录的内容哈希，协议 v1 仍要求只安装可信能力，不能据此宣称对恶意进程提供沙箱或完整供应链证明。

```mermaid
flowchart LR
  A[显式目录] --> B{清单校验}
  B -->|失败| C[显示原因]
  B -->|通过| D[已安装 · 默认禁用]
  D --> E[启用]
  E --> F{权限齐全且清单未变}
  F -->|是| G[准许调用声明的操作]
  F -->|否| H[阻止新调用]
  G -->|禁用或撤权| H
  H -->|重新核验| F
```

1. 使用独立目录和相对入口。发现阶段只解析清单。先检查 ID 冲突、平台、协议、入口及可选入口摘要。
2. 用户启用并逐项授权。调用前重新加载清单，校验安装记录和请求操作。清单声明权限对整项能力生效。
3. 任务用 `kind=tool`、`name=能力 ID`，content 保存请求 JSON。AIP 指定人物、任务和请求标识，准备步骤目录。工具步骤的 `timeout_secs` 为 1 至 120 秒，默认 120 秒。
4. 一次进程读取一个 UTF-8 JSON 对象。标准输出只写一个响应，诊断写标准错误。宿主核对协议、请求号、输出目录和 SHA-256，记录回执。详见[完整信封](../docs/009-能力接口与工作区.md)。
5. 任务步骤完成与业务审核分开记录。已完成步骤按回执恢复，退回后创建新步骤或任务，禁止覆盖已确认的调用。

## 3. 新能力交付规范

接入前先对齐[架构三原则](../docs/011-架构三原则与内核边界.md)：内核稳定、能力可插拔、业务零侵入。对能力方的三条底线是——业务规则只写在能力侧、宿主不因新能力而改代码、失败不留下半成品状态。下表的「AIP 登记」正是为消除这一耦合而存在，登记信息应从清单生成而不是手写常量。

每个扩展交付独立安装目录、可执行入口、依赖说明、操作说明和离线测试样本。示例为 AID 适配包，版本仅作示例。

```toml
id = "aid"
version = "0.1.0"
protocol = 1
entry = "bin/aid-adapter"
operations = ["article.adapt"]
permissions = ["input.read", "output.write"]

# 逐项声明操作约束：宿主按此校验，不在代码里登记能力与平台。
[operation_specs."article.adapt"]
title = "图文适配"
description = "把一篇审定文档和已授权图片转成平台图文包与隔离预览，不上传。"
input_kinds = ["document", "*image"]
platforms = ["wechat"]
external = "none"
review = true
```

| 开发方 | 必须提供 | 验证方式 |
|---|---|---|
| 能力方 | 每项操作的输入类型与数量、必填参数、产物种类与数量、错误、时限、外部影响；清单 `[meta]` 的名称、简介、Markdown 详细说明与逐项操作 / 权限说明；根目录 README | 正常、缺参和错误响应样本可独立执行；AIF「能力管理」点开后各项都有说明，无「清单未说明」 |
| AIP | 按能力 ID 和操作登记输入准备、前置审核、输出校验、恢复策略；登记内容由清单的 `operation_specs` 生成 | 未登记的操作不得被自动编入生产流程；新增能力不修改 `src/core` 与 `src/ports` |
| AIF / CLI | 复用登记信息展示参数、授权、预览和下一步 | 无专用组件时仅提供安全的文件信息和下载 |
| 发布方 | 目标系统、入口摘要、运行依赖、许可、可用平台 | 干净环境安装并完成一次离线调用 |

操作与权限使用小写字母、数字、点或下划线。新增操作优先使用“对象.动作”。保持 v1 信封，业务参数放 options，业务结果用 artifacts 引用文件。新增字段不得改变现有含义。破坏通信兼容性时升级协议。操作登记属于 AIP 应用层设计，不假设 v1 已支持自动生成界面。

操作约束由能力方在清单的 `operation_specs` 中逐项声明：支持平台、是否产生外部影响、是否需要人工审核、是否需要账号凭据及凭据格式、该操作的审核产物类型（`review_artifact`）。宿主据此校验并解析能力提供者，不再内置能力 ID、平台名或业务校验；详见[能力协议的操作声明](009-能力接口与工作区.md#操作声明)。未声明 `operation_specs` 的旧清单仍可安装，但宿主不再按旧登记兜底——清单没声明的操作不进市场、不进自动编排。

市场条目与操作说明也来自清单：`[meta]` 的 `provider`、`name`、`summary`、`description` 与逐项 `operation_specs` 的标题与说明就是页面上看到的一切。宿主不内置任何能力的介绍文案，新增能力不用改宿主。

多阶段流程同样由能力方声明：清单的 `pipelines` 给出阶段 ID、阶段操作、该阶段是否停在人工门前、该阶段需要的上游材料（`context`：`artifact` 上游已接受的产物、`recording` 同稿录音、`identity` 人物素材）、上游取自哪个阶段（`from`）、是否要人物素材文件（`assets`）与该阶段交付的产物类型（`artifact`）。宿主校验阶段引用的操作必须在 `operations` 里，阶段名合法且不重复；阶段的审核门要与 `operation_specs` 的 `review` 一致，两处说法不同宿主不知道听谁的。aiv（口播稿→分镜→成片）、aid（图文适配）、aiu（预检→提交→回读）与 aik（候选稿）都已声明。

宿主已按这份声明驱动流程：制作记录的阶段顺序、阶段标题与上下文需求都从清单来（`src/app/pipeline.rs`），一次「继续」推进一个阶段，已完成的阶段自动跳过，缺上游材料时报出缺哪项并停在原地。审核快照的对象类型同样取自 `review_artifact`，宿主不认「口播」这种业务形态。

### AID 图文适配（已实现 wechat）

```mermaid
flowchart LR
  D[审定文档和图片] --> H[AIP 准备相对路径]
  H --> A[AID 适配入口]
  A --> R[读取平台规则]
  R --> P[排版与资源检查]
  P --> O[图文包和预览]
  O --> V[AIP 核验并展示]
  V -->|不通过| D
  V -->|通过| L[本地交付或进入分发]
```

任务 content 示例，摘要为示意值，实际使用输入文件的 64 位十六进制 SHA-256。

```json
{
  "operation": "article.adapt",
  "inputs": [{"kind":"document","path":"in/lesson.md","sha256":"<document-sha256>"}],
  "options": {"platform":"wechat","title":"筷子为什么看起来弯了"},
  "output_dir":"out"
}
```

- 每次处理一个平台、一篇文档和零到多张已授权图片。缺图返回 `ASSET_MISSING`，不支持的平台返回 `PLATFORM_UNSUPPORTED`。超限时返回 `LIMIT_EXCEEDED` 和需修改的位置，禁止静默截断。
- 成功必须返回一个 `article_bundle`（ZIP）及一个 `preview`（本地 HTML）。包内 manifest.json 列出平台、标题、正文与资源相对路径及摘要。预览必须来自同一份正文，隔离展示，禁止脚本与远端加载。
- 本操作只做本地转换，不接收账号或触发上传。AIP 校验包内路径与文件清单，绑定审核到包摘要。AID 与 AIV 均通过 AIP 交接产物，不读取彼此工作目录。
- 实现状态：AID 仓 `adapter/aid_adapter.py` 已按本节交付，`platform` 目前只接受 `wechat`，其他平台返回 `PLATFORM_UNSUPPORTED`。本地图片必须作为 `image` 输入一并声明。Windows 的入口是 `bin/aid-adapter.cmd`。已用 AIP 的 `capability discover`、`install`、`grant`、`enable`、`invoke` 在 Windows 上走通，产物摘要经 AIP 校验。AIP 侧已登记 `article.adapt`（输入形态、平台、审核要求），`app::adapt::create_article_task` 把文件按摘要暂存进任务目录后调用并进入审核门；AIF 可直接新建图文任务并预览产物。头条号尚未接入。

## 4. AIU 分发契约

一次发布意图只对应一个平台、一个账号和一份已审核的交付物。多平台拆成独立任务。AIU 许可、能力启用、账号授权及本次发布确认分别核对。

| 操作 | 输入与权限 | 成功产物 | 外部影响 |
|---|---|---|---|
| `publish.check` | article_bundle 或 video 一份，目标平台、账号引用、可见范围，账号只读权限 | check_report，含可发布性、限制和原因 | 只读检查，不建草稿 |
| `publish.submit` | 同一文件及确认参数、发布意图 ID、幂等键，目标账号发布权限 | publish_receipt，含提交状态及可用远端 ID | 允许一次明确授权的提交 |
| `publish.status` | 当前公众号实现：账号引用和 `media_id`，只读查询 | publish_receipt，含草稿状态、标题与最近核对时间 | 只查草稿，不重发 |

实现状态（2026-12）：AIU 协议 v1 入口支持 `publish.check`、`publish.submit`、`publish.status`。提交和查询当前只支持微信公众号：submit 上传封面临时素材并创建公众号草稿，回执状态为 `draft_created`；status 按账号和 `media_id` 查询草稿并返回 `draft`。两者都不会群发，也不能证明内容已公开发布。其他平台返回 `PLATFORM_UNSUPPORTED`。`publish.check` 目前不含微信公众号平台限额声明，公众号适配不得把通用检查结果解释为平台可发布保证。AIP 可从审核通过的 `article_bundle` 创建公众号草稿任务，要求配置账号和封面，并在调用前校验交付物摘要；AIF 可发起任务、展示回执，并从已保存回执发起只读草稿状态查询。AIP 仍没有持久化发布意图、确认摘要冻结和未知结果自动恢复流程。因此这条链路只承诺草稿创建与基于已知 `media_id` 的人工状态查询，不承诺通用发布编排或公开发布追踪。

当前 AIP 生成的 `intent_id` 与 `idempotency_key` 会进入请求和回执，但 AIU 公众号适配器没有远端去重存储，公众号草稿 API 也未由本适配器实现幂等保障。它们目前是关联信息，不构成防重复提交保证。调用超时或进程中断后，任务进入 `NeedsHuman`；操作者应先在公众号后台按账号、标题和时间核实，再用 AIP 的人工步骤回填流程确认结果或在确认未创建后重试。AIF 任务详情在 NeedsHuman/ReviewRequired 下提供同一回填入口：「已在外部完成，补填证据」（JSON 对象，无证据不放行）或「未执行，允许重试」（需确认无副作用）；回填后任务转 Paused，再点「继续执行」。不得把未知状态的草稿任务直接重跑。

公众号草稿与公开发布是两个不同的外部动作。草稿创建前必须让用户核对账号、标题、封面和来源产物；创建后显示 `media_id`、账号与“未群发”状态。任何未来公开发布操作必须另建操作和确认步骤，不得复用创建草稿的确认，也不得在网络超时后盲目重发。

v1 按清单整体授权。只读与写入需独立授权时，将 check、status 和 submit 分装为 `aiu_read` 与 `aiu_publish` 两个能力，宿主再逐次检查写入许可。不得仅靠传入布尔值授权。凭据由受信任的账号服务按引用解析，禁止放入请求文件、产物或日志。缺乏可靠隔离时只安装可信程序。

以下是 submit 的 options 示例及回执文件内容。回执文件用 v1 的 kind、path、sha256 返回。

```json
{
  "platform":"demo","account_ref":"teacher_channel","visibility":"public",
  "title":"光的折射","intent_id":"pub-42","idempotency_key":"pub-42"
}
```

```json
{
  "intent_id":"pub-42","platform":"demo","account_ref":"teacher_channel",
  "state":"pending","remote_id":"item-82","checked_at":"2026-12-26T08:30:00Z"
}
```

```mermaid
stateDiagram-v2
  [*] --> Local
  Local --> Checked: 预检通过
  Checked --> Local: 取消或输入变化
  Checked --> Sending: 确认并持久化意图
  Sending --> Pending: 平台已受理
  Sending --> Unknown: 超时或丢失响应
  Unknown --> Pending: 查到受理记录
  Unknown --> Published: 查到发布记录
  Unknown --> Manual: 无法核实
  Manual --> Local: 已证实未提交
  Pending --> Published: 平台确认发布
  Pending --> Rejected: 平台拒绝
  Rejected --> Local: 修改后重新审核
  Published --> [*]
```

1. AIP 保存平台、账号、可见范围、标题、产物摘要、审核事件和确认人。确认时锁定这些字段，任一改变须重新预检和确认。提交前用条件更新将意图从已确认改为发送中，仅一个调用能取得执行权。
2. 同一意图的幂等键固定，区别于每次调用的新 request_id。提交成功只说明收到了响应。状态 pending 继续查询，只有 published 且对象身份一致才能显示已发布。
3. 超时、进程退出或回执损坏且无法排除外部影响时进入 NeedsHuman。保留原提交步骤，另建只读查询步骤。平台不支持可靠查询或去重时要求人工核实，禁止自动重发。确证未提交后重新授权。
4. 平台时延超过单次调用上限时，用短提交和独立查询分步处理。已发布内容的撤回需要独立授权，不随本地取消动作执行。

## 5. 验收矩阵

| 场景 | 必须观察到的结果 |
|---|---|
| 未安装、已禁用、权限不足或清单改变 | 指出阻塞原因，其他能力仍可工作 |
| 输入越界、摘要错误、响应请求号不符 | 拒绝产物，不进入审核和分发 |
| AID 缺图或标题超限 | 指出需要修订的资源或字段，没有外部写入 |
| AIV 未通过口播审核、录音不同稿或人物不同 | 分镜和渲染均在启动前停止 |
| AIU 未获许可或用户取消 | 保留本地交付，提交调用次数为零 |
| 确认后换账号、改文件 | 拒绝旧确认，重新展示差异 |
| CLI 与 Web 同时提交同一意图 | 仅一次写入，另一入口展示同一意图状态 |
| 平台已收件但进程超时 | 只读核对，不能再次提交或误报成功 |
| 任务重启或多平台部分失败 | 已完成步骤复用回执，仅处理未完成目标 |
| 能力整体卸载 | 其他能力与内核功能正常，该业务入口消失且无残留业务状态 |
| 新增一种交付形态 | 只提交能力包，不修改内核与端口即可接入 |

测试先用离线样本与模拟平台记录调用次数。真实平台联调需要独立许可与用户确认。参阅[测试入口](../test/README.md)。

## 能力依赖与版本兼容

外部能力可以在 capability.toml 末尾声明前置能力。旧清单省略该表即可。以下示例要求工作区安装并授权 lesson，当前人物还需加载 lesson 和内置文档能力。

```toml
[dependencies]
lesson = ">=0.2.0, <0.3.0"
"aip.document" = "=0.2.0-alpha.2"
```

版本要求按 Rust semver 的 VersionReq 解析。精确匹配用等号，预发布版本需显式指定。内置能力使用 AIP 版本。自依赖与错误格式在读取清单时拒绝。可以先安装依赖尚未齐备的扩展，人物加载和任务执行时检查全部间接依赖、版本、启用状态、授权和人物绑定。循环依赖会阻止使用。

在人物的「能力」页查看问题，从最底层依赖开始处理。撤销依赖后，上层能力保留加载记录，显示不可用，可手动卸下。恢复依赖后重新检查。工作区试运行仅核对工作区条件，不代表每个人物都可执行。依赖声明不触发自动安装、授权、加载或进程调用。

## 平台接口与限制

### 组合文件任务

在已授权的工作区运行 `aip capability flow --person Teacher flow.json source.md`。先按依赖顺序写入 JSON 数组，节点最多 64 个，每批并行上限 4。以下示例需要已加载提供 sample.count 的示例插件。

```json
[
  {"id":"left","operation":"sample.count","providers":["preferred","fixture-python"]},
  {"id":"right","operation":"sample.count","providers":["fixture-node"]},
  {"id":"summary","operation":"sample.count","providers":["fixture-python"],"after":["left"],"when":"document"}
]
```

providers 按顺序选择第一个可用提供者。未提供时要求唯一匹配。根节点把源文件视为 document。下游按 after 顺序接收各上游首个已完成产物，并校验摘要。when 匹配任一输入类型，否则跳过。上游失败、待审或跳过会阻止依赖节点运行。各节点有独立任务记录。当前没有跨审核点的整图自动续跑，仅支持无需账号和外部提交的本地文件操作。

### 进程隔离

只安装可信扩展。兼容模式限制继承环境、输出和超时，未对文件和网络做强制隔离。设置环境变量 `AIP_STRICT_ISOLATION=1` 可请求严格模式，取消设置恢复默认。macOS 使用 sandbox-exec，Linux 需要 /usr/bin/bwrap 和可用的用户命名空间。严格模式禁止网络，不适用于在线发布。Windows 严格模式拒绝启动。Unix 使用进程组清理和 CPU、单文件大小限制，Linux 另有地址空间限制。协议响应上限为 4 MiB。外部提交走带回执的任务入口。

### 签名目录与回滚

源码工具 `repo/aip/tools/registry.py` 需要 Python 3.11 以上和 OpenSSL。目录可以是本地路径或 HTTPS 地址。index.json 是包含 id、version、file、sha256 的数组，每个 ID 只保留一个候选。file 指向同目录的 ZIP，根部放 capability.toml。index.sig 为 index.json 原始字节的 SHA-256 签名，公钥从可信渠道单独获取。格式示例见 `repo/aip/tests/registry_acceptance.py`。

```sh
python3 repo/aip/tools/registry.py ./registry public.pem search count
python3 repo/aip/tools/registry.py ./registry public.pem install fixture --workspace ./workspace
python3 repo/aip/tools/registry.py ./registry public.pem upgrade fixture --workspace ./workspace
aip --workspace ./workspace capability rollback fixture
aip --workspace ./workspace capability rollback fixture --apply
```

只回滚最近一次兼容升级，保留原目录。回滚校验原清单及入口文件，依赖和权限契约仍需匹配。原目录中的其他资源需由发布方和管理员维护。签名目录工具独立于直接目录安装，直接安装不验证发布者签名。
