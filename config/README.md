# 工作区配置规则

**换用户、换机器、换内容实例时，只改配置就能运行同一套流程。** 判断一个值该放在哪里，可以问一句：把工作区交给另一位作者，他需要改这个值吗？如果需要，就把它从业务代码、脚本、提示词和 CI 中提取出来。

当前先用 `blog` 跑通站点、图文、视频和发布流程。母稿和知识树由 `blog` 提供。后续再把验证过的通用能力提取到 `aik`。内核位置与内容来源分别配置，安装了 `aik` 也不能自动切换母稿来源。

[本地预览入口](../ci/preview.py)已读取 [workspace.toml](workspace.toml) 和同级可选 local.toml。[运行样例](postgresql.toml)指定合集、视频档位及图文节数。各仓独立运行时仍沿用原入口。详见[联调报告](../test/002-blog单篇联调.md)。

## 哪些值放在哪里

| 归属 | 内容 | 规则 |
| --- | --- | --- |
| 工作区共享配置 | 各仓位置、当前内容实例、母稿与知识树入口、人物模型、产物目录 | 跨模块共用的值只定义一次 |
| 用户与环境配置 | 本机目录、字体、渲染工具、服务地址、发布账号、启用的平台 | 按需覆盖共享值，个人设置不提交 |
| 实例数据 | 作者、品牌、站点地址、领域规则、合集和文档 | 已有权威文件时只配置其入口，例如从 `model.json` 读取人物信息 |
| 模块内部 | 算法、格式校验、平台协议、稳定的接口字段 | 由所属模块维护，只有可变参数需要暴露 |
| 单次任务 | 合集 ID、视频档位、目标平台 | 运行时显式传入，不能把某篇文章或某个账号写成隐含默认值 |

密钥、令牌和登录态由本机凭据管理器或 CI 密钥服务提供。配置只记录引用名，禁止将明文写入配置、日志和产物清单。

## 文件与路径

约定使用 TOML。以下示例按当前目录布局编写，可作为 `config/workspace.toml` 的起点。示例中的仓库名和人物名只对本实例有效。

```toml
[repos]
aik = "../repo/aik"
aim = "../repo/aim"
aid = "../repo/aid"
aiv = "../repo/aiv"
aiu = "../repo/aiu"

[content]
id = "blog"
root = "../repo/blog"
docs = "docs"
knowledge = "data/knowledge"

[user]
identity = "../users/default/identity.json"

[outputs]
root = "../artifacts/blog"
```

1. 启动方从工作区根定位 `config/workspace.toml`，也可显式指定配置文件。独立启动子仓时由调用方传入配置位置，模块不猜父目录层数。
2. 共享配置随仓提交，使用相对路径。同目录的 `local.toml` 可选，只在本机使用，允许绝对路径。按完整键名覆盖，未指定的键保持原值，数组整体替换。
3. 路径相对于配置文件所在目录解析，唯有 `content.docs` 和 `content.knowledge` 相对于合并后的 `content.root` 解析。禁止依赖进程当前目录。运行时可以把解析后的绝对路径传给旧模块。
4. 例如移动 blog 仓只改 `content.root`。切换作者时改 `user.identity` 并核对发布账号。切换实例时同步调整实例 ID 和产物目录，避免混用旧产物。

## 模块如何交接

同一次运行使用同一份合并后的配置。模块只读取所需字段，不能修改上游配置，也不能自行搜索其他仓库作为备用输入。配置描述资源位置，实际内容和运行状态通过文件交接。

| 模块 | 当前入口 | 接入时的映射 |
| --- | --- | --- |
| blog | `docs/`、`data/knowledge/` | 提供当前实例的母稿与知识树 |
| aik | `spec/`、`rules/` | 按需从 `repos.aik` 读取通用规范 |
| aim | 人物目录下的 `model.json` | 下游统一通过 `user.identity` 选择模型 |
| aid | [config.json](../repo/aid/config.json) | 将解析后的母稿、知识树和可选模型映射到 `docs`、`knowledge`、`model`。现有读取器只认该文件 |
| aiv | [aik.toml](../repo/aiv/aik.toml)、[video/config.toml](../repo/aiv/video/config.toml) | 过渡期可通过 `AIK_DOCS`、`AIM_MODEL` 传入母稿目录和模型文件 |
| aiu | [blog.toml](../repo/aiu/blog.toml) | 过渡期通过 `BLOG_ROOT` 传入实例根目录。现有读取器要求其下有 `docs/` 和 `data/knowledge/` |

旁白合成的**服务配置**是 aiv 自己的一份：`repo/aiv/video/voice/tts.toml`。它只管用哪个后端、连哪个端点、拿哪个模型合成，以及凭据的**引用名**。音色参数（voice_id、pitch、speed、emotion、多音字表）是「这个人是谁」，仍在人物模型里，不进任何配置。密钥本身由同名环境变量或 macOS 钥匙串提供，配置、日志与产物清单里都不写明文。

例如，aiv 完成渲染后，应在配置指定的产物目录下写出清单，记录实例 ID、文档 ID、档位和成片相对路径。aiu 按清单取片，核对来源后出包，发布状态另行记录。下游无需知道上游的仓库布局。

## 接入与验收

- 新增配置项时写明用途、类型、读取模块、是否必填、默认行为和路径基准。先复用已有字段。
- 启动时只校验本次任务所需的依赖。缺必填项、类型错误、显式指定的文件不可读时，报告配置文件、键名和原因并停止。不得静默切换到其他作者、账号或内容源。
- 本地与 CI 使用相同的解析规则。迁移期间由启动方适配旧入口，避免长期手工维护多份相同配置。
- 验收时移动整个工作区，从不同目录启动，确认读取同一篇母稿。再换一份本地配置，检查图文与视频使用同一人物、发布包可追溯到正确实例，且无需修改业务代码。发布测试止于预览或出包，正式发布仍需人工确认。

## 按合集选稿

`python3 ci/preview.py --queue` 输出剩余文档。按任务指定的合集和档位读取进度，无记录时从首篇开始。此进度由操作者显式维护，预览、退稿和失败均不自动推进。任务不再接受固定的 `series`、`document` 或 `episode`。

## 流程入口与进度

`python3 ci/preview.py --plan` 只读检查当前母稿、站点布局、人物及已启用的视频审校状态。它不构建产物，也不校验所有外部工具是否已安装。

| 配置 | 类型与用途 |
| --- | --- |
| `workflow.task` | 工作区相对路径，默认任务文件。命令行 `--task` 优先 |
| `workflow.progress` | 可选路径。指定时文件必须存在。按实例、合集、档位读取上次完成的文档 ID，见 [progress.toml](progress.toml) |
| `workflow.reviews` | 视频分支需要的审校根目录，记录路径为 `实例/文档/档位.json` |
| `include_video` | 任务布尔值。省略时启用通用视频。当前 PostgreSQL 任务设为 false，仅导出完整文档与附件 |

三个工作区路径均相对配置文件目录。任务中的显式 `after` 优先于进度文件，临时回放请使用独立任务文件。单独预览图文不会推进视频进度。切换作者时，任务可省略 `person`，显式填写时必须与模型一致。独立账号可通过 `local.toml` 指向不同任务、审校和进度文件。

## 用户绑定

在本机 `config/local.toml` 的 `[user]` 中指定 `identity`。使用[样例](identity.example.json)创建自己的文件。用户目录和本机配置已加入工作区忽略列表。目录可放在工作区之外。

- `user` 是用户标识，`person` 是模型标识，两者可不同。用户和账号别名使用小写字母、数字、下划线或短横线，以字母或数字开头。
- `model` 相对身份文件解析。模型遵循 aim 的 model.json 格式，`voice.voice_id`、pitch、speed 和 emotion 控制声音。assets 下的 avatar、mascot 等图片路径相对模型目录解析。模型目录连同素材由用户维护。
- `accounts` 以平台为键，值为本地账号别名。不要存储密码、令牌或 Cookie。使用 aiu 时在子命令之前传 `--identity <身份文件>`，例如在 automation 下运行 `python3 -m browser.cli --identity /path/to/identity.json doctor --platform bilibili`。该模式在身份文件旁按 sessions/用户/平台/账号隔离浏览器目录，不能同时指定 --profile 或 --cdp。别名不证明网页实际登录身份，发布前仍需核对。省略 --identity 时独立命令沿用旧行为。
- 预览输出按用户、内容实例分目录。选稿和只读队列无需提供模型。口播审校记录由 workflow.reviews 定位。制作进度由用户目录独立保存。

### 模型、配音服务与发布身份

- 运行 `python3 repo/aim/scripts/build_model.py --identity <身份文件> --check` 校验用户模型。生成时使用 `--from <草稿>`，去掉 `--check`。已有模型与当前人物不符时拒绝写入。
- `tts_config` 指向身份目录内的服务配置。可从 `repo/aiv/video/voice/tts.toml` 复制模板，按用户设置服务和凭据引用。音色探针忽略继承的 AIV_TTS_* 配置，`--lock` 仅更新用户文件。不同用户应使用不同凭据引用名。
- 模型的 brand.site 表示画面上的品牌。文章链接使用站点配置 url，打包时传给 aiu 的 AIU_SITE_BASE。独立运行可在 aiu 的 blog.toml 设置 blog.site_base。
- 启用身份文件后，上传前按 account_checks 中的平台配置打开 HTTPS 账号页，要求可见元素的文字与 expected 一致。url、selector、expected 三项都要提供。模板中的选择器仅作示意，实际配置应选稳定的账号 ID。未配置、账号不符、跳到其他域名时停止。doctor 和 probe 可在尚未配置核对项时使用。

### 内容输入

`content.adapter` 选择输入方式，默认保留 hexo。此时 `content.site_base = "auto"` 从实例的 _config.yml 读取来源地址。使用普通 Markdown 时，可在 local.toml 覆盖以下字段。

```toml
[content]
id = "school"
adapter = "markdown"
root = "../users/demo/course"
docs = "lessons"
knowledge = "catalog"
site_base = "https://school.example"
```

两种输入均可导出通用 Markdown 与附件，视频按任务启用。纯文档只需用户标识和内容实例，来源链接可选。旧 sections 参数不再截断母稿。平台适配单独运行，见[任务交接](../docs/006-任务与产物交接.md)。

用户内容根可由 [aik 创作入口](../repo/aik/spec/10-用户工作空间与审稿.md) 初始化。Markdown 模式下对应 docs 和 data/knowledge。工作区读取已入库母稿，草稿审核与成品审核分别记录。

## 从工作区发起创作

`python3 ci/author.py help` 列出内核提供的创作命令。可用 `--config` 在子命令前选择工作区。创建内容时只读取 repos.aik 与 content 路径，无需人物或平台账号。请先将 content.root 配到独立的用户目录，使用 docs 和 data/knowledge 布局。初始化只接受空目录或新路径，现有内容库不会自动转换。

```sh
python3 ci/author.py init math basics --collection-title 数学 --series-title 基础
python3 ci/author.py new math basics 01-fractions --title 分数
python3 ci/author.py status math basics 01-fractions
```

正式入库后，使用 revise 开始修订，versions 查看历史。详见[审稿与修订](../repo/aik/spec/10-用户工作空间与审稿.md)。

## 制作进度

选稿依次采用任务指定的 after、用户本地进度、workflow.progress 中的初始位置。临时指定 after 的任务不写回。用户进度保存在身份文件同级的 progress/用户/实例/合集/档位/ 下，article.json 和 video.json 各自记录进度及历史。视频任务同时要求图文与视频审核通过，只更新视频分支。

```sh
python3 ci/progress.py status
python3 ci/progress.py advance "$RUN"
python3 ci/progress.py rollback --reason "重新制作上一期"
```

自定义 --config 与 --task 放在子命令之前。advance 仅接受当前队首文档、本用户、本任务且审核通过的运行。rollback 撤销本分支最近一次尚未撤销的推进，不删除成品或审核历史。初始进度不通过 rollback 修改。

数字人主入口为 [aip 生产交接](../docs/007-数字人生产接口.md)。digital_person.cli 相对配置目录解析。身份文件有 aip 绑定时优先校验生产快照，不静默回退。
