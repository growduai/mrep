# AIP 数字人素材制作

适用于带 workshop 命令的本地开发构建。公开的 alpha.1 不含该命令。Studio 负责人物版本与人工确认，Workshop 负责文件加工。常用本地加工可从 Studio 直接调用，批量制作仍可使用 ZIP 和本地文件。手动解包的编辑目录独立于工作区，改动不会自动更新已发布人格、候选或已确认版本。

## 统一制作入口与模型配置

以下命令适用于带 models、open、make、collect 的本地开发版。先用 `aip provider list` 和 `aip provider capabilities` 查看工作区已登记的服务。下面的 text、speech、art、movie 是配置 ID，换成你的实际值。音色 ID 来自语音服务。

```bash
aip presentation studio Teacher models --chat text --voice speech --voice-id v1 --image art --video movie
aip presentation studio Teacher models
aip presentation studio Teacher doctor
aip presentation studio Teacher init
```

models 不带参数只查看。配置按人物和分支保存。对话用于品牌命名，语音用于样音与读音探针，图像用于主图和标识，视频用于片头和片尾。可以只改一个通道。更换模型会清空受影响配方的参考素材列表，切换语音服务时需重新指定音色。已确认版本保持原样。历史候选再生成沿用原配方。

首次制作请先发布人格，在 init 中逐步制作或导入并确认六项素材，保存后取得提交 ID。将下方的 COMMIT 替换为该 ID。open 从同一版本建立编辑目录，重复打开保留已有修改。make 在该目录运行，需安装制作依赖。

```bash
aip presentation studio Teacher open --commit COMMIT
aip presentation studio Teacher make character avatar
aip presentation studio Teacher collect logo
aip presentation studio Teacher preview logo ./new-logo.png
```

collect 支持 portrait、logo（头像）、intro 和 outro。它会读取编辑目录的当前文件，加入当前分支的候选区。先确认前置步骤，再预览并确认新候选。可用 status 查看候选 ID。确认后复核后续步骤并重新保存。

下列示例可能将描述、图片或文本发送给所选服务并产生费用。每次调用均须单独授权。原型图生成前应检查 open 返回的 model.json 中的外观描述。

```bash
aip presentation studio Teacher make --allow-remote character source
aip presentation studio Teacher make --allow-remote character generate
aip presentation studio Teacher make --allow-remote voice check --word 行锁 --samples 1
```

## 准备环境

将可执行文件放入 PATH。制作引擎、字体和模型规则已编入 AIP。无需检出 AIM 仓库。使用 Python 3.11 或更新版本，图片和音频处理需要 Pillow、NumPy、SciPy、fontTools、pycairo、系统 Cairo、FFmpeg 与 ffprobe。先安装系统库，再在当前终端创建独立环境。

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install Pillow numpy scipy fonttools pycairo
aip workshop --help
aip workshop capabilities --json
```

所有路径相对当前目录。默认在 models 下查找模型，多个人物时显式传入 --model。用空目录或模型副本练习，部分操作会覆盖同名文件。请仅处理可信的本地模型和素材。


## 在 Studio 直接加工当前候选

本地开发版支持从当前人物分支的 Studio 草稿继续制作。已保存且仍有原草稿时无需重新解包。只有交付 ZIP 时请使用下文的 model unpack。切换人物前检查工作区和分支。

```bash
aip presentation studio Teacher status
aip presentation studio Teacher init --from portrait
```

向导仅在对应步骤提供以下选项。每次操作完成后检查自动导出的预览。输入 yes 确认，其他输入暂停。已提交的版本保持不变，直到重新 save。

| 输入 | 步骤 | 结果 |
|---|---|---|
| m | voice | 输入实际字数，查看当前样音的基频、语速与时长。测量不写入配方 |
| w | portrait | 从当前主图合成白底候选 |
| c | portrait | 从当前主图尝试去除矩形铭牌 |
| a | logo | 裁切已确认主图作为标识候选，需要先确认品牌名 |
| r | 有可用生成配方的步骤 | 复用供应商、模型和提示词，输入 send 才会调用。语音参数调整请使用 g |

下列命令可独立使用。先用 candidates 找到当前编号。示例按不同需求选择一条。每次切换主图后重新读取编号。加工产生不同文件时，下游步骤需要重新检查。相同结果且依赖有效时返回 reused 并保留原确认状态。

```bash
aip presentation studio Teacher candidates portrait
ID='替换为当前主图编号'
aip presentation studio Teacher refine white --candidate "$ID"
aip presentation studio Teacher refine clear-badge --candidate "$ID"
aip presentation studio Teacher refine avatar --candidate "$ID"
aip presentation studio Teacher measure --chars 225
```

测量命令中的 225 请替换为样音实际字数。加 --candidate 可测量历史样音。命令行测量不会确认或替换声音。主图候选可使用 portrait-compare 对比，选错时用 select 选回。已有依赖旧主图的标识须重新制作或选回匹配版本。

需要重新生成时，先核对当前配方和允许发送的内容。下例可能计费，仅适用于已注册的服务。会复用文字配方和既有引用，不会自动把当前主图上传为参考图。

```bash
aip presentation studio Teacher regenerate portrait "$ID" --feedback '保留衣色，增加头顶留白' --allow-remote
```

## 从已确认人物开始

先按照[制作手册](003-数字人制作与迭代.md)发布人格，确认六步素材并保存。用返回的 saved 值设置 COMMIT。已有 Teacher.zip 时跳过第一条命令。

```bash
aip presentation bundle Teacher --commit "$COMMIT" --output Teacher.zip
aip workshop model unpack Teacher.zip --person teacher
MODEL=models/teacher/model.json
aip workshop model build --person teacher --check
aip workshop --model "$MODEL" doctor --format json
```

unpack 校验原生 ZIP 的文件摘要和人物版本，在新目录生成 schema 3 模型以及主图、样音、Logo 和片头片尾。teacher 是本地编辑目录名，来源 ID 和提交记录在模型的 aip 字段。目录存在时拒绝覆盖。素材 ZIP 不含完整生成素材。首次体检可能报告缺少姿态表、背景、音色测量值或品牌文案。按报告逐项补齐，不要用空文件消除告警。

已有 schema 3 模型时直接使用其路径，例如 models/teacher/model.json。人物字段必须与目录名一致。也可用 aip workshop model build --person teacher --from draft.json 归一化人物草稿。写入前核对输出目录，避免覆盖现有模型。

## 形象

```bash
aip workshop --model "$MODEL" character avatar --size 512
aip workshop --model "$MODEL" character white
aip workshop --model "$MODEL" character clear-badge
```

结果放在模型旁的 assets/character。检查头像裁切、透明边缘、白底和去铭牌区域。clear-badge 适用于有可识别矩形铭牌的服装。要写入铭牌，先核对 brand.token、服装和文字颜色，再对副本运行 character badge；用 character badge --check 核对结果。内置字体缺少所需字符时应更换文案或补齐字库。

## 声音

```bash
aip workshop --model "$MODEL" voice prepare script.txt --out spoken.txt
aip workshop voice measure --path sample.wav --chars 220 --json
aip workshop voice check --audio sample.wav --from 0 --to 1
```

script.txt 是自备 UTF-8 文本。prepare 按 voice.pronunciation 生成独立试读稿，原文继续用于审核和字幕。把 sample.wav 替换为实际音频，220 替换为实际字数。可追加 --ref reference.wav --ref-chars 210 进行同口径对比。测量结果供人工调优，不自动覆盖 voice 配置。voice check 的离线模式检查指定时间段的摩擦音特征，不能替代全文识别。

## 品牌片

在 assets/brand/assets 放入 bg_intro.png、bg_outro.png、teacher_pose_thumbsup_nobg.png、teacher_pose_wave_nobg.png。文件名前缀使用实际人物名。补齐 brand 中的名称、站点、标语、片尾文案和标签。assets/brand/audio 中的 intro_mix.wav 与 outro_mix.wav 优先使用，其次为 voice_intro.mp3 与 voice_outro.mp3，缺音频时使用静音。仅使用已获授权的本地音频。

```bash
aip workshop --model "$MODEL" brand render --intro
aip workshop --model "$MODEL" brand render --outro
```

检查 assets/brand/clips 内的两段视频。每段 1920×1080、24 fps、68 帧。逐项核对中文字形、标识、人物、声音与最后一帧。需要从本地音频库混音时查看 brand audio --help，并提供自己的音频台账与窗口配置。

## 联网与批量命令

独立文件模式用 `aip workshop --model "$MODEL" --image-provider art --allow-remote character source`，语音探针用 `--voice-provider speech`。两者共用 AIP 供应商注册表。多步 assets build 可能连续消耗额度，预检要求同时具备下述两种扩展能力。

character generate、glasses 和 brand poses 需要外部图像适配器支持 `--references portrait` 和 `--image-ops remove-background`。brand backgrounds 需要 `describe`。内置普通生图服务无法完成这些扩展操作。仅在适配器实际支持时登记，例如

```bash
aip provider add --id art --provider custom --command /absolute/path/to/adapter --image MODEL --references portrait --image-ops remove-background,describe
```

扩展调用遵循外部适配器请求格式。image.remove-background 接收 input.model 和 input.path，返回 data.media_path 及 data.media_type。image.describe 还接收 input.prompt，返回 data.description。图像生成的参考文件位于 input.params.references，包含本地路径、角色和 SHA-256。

```bash
aip workshop --model "$MODEL" character source --help
aip workshop --model "$MODEL" assets build --help
aip workshop font install --help
```

font install 可将字体安装到用户环境，常规品牌片渲染直接读取内置字库。run --request 和 --result 用于兼容原有诊断请求，仅支持 doctor。各子命令保留原有输出格式，机器读取前请检查退出码。

## 回到 Studio

把加工后的文件按角色导入，先预览再确认。下面假定已有 Studio 的前置候选，intro.json 是对应的本地导入配方。

```bash
aip presentation studio Teacher import intro intro.json models/teacher/assets/brand/clips/teacher_intro_3s_1080p.mp4
aip presentation studio Teacher preview intro review-intro.mp4
```

看完后按预览编号 confirm，并依次检查后续步骤。所有角色都确认后重新 save，再用新提交导出。额外的头像、白底图、姿态表、编辑模型和音色测量结果请保留在编辑目录，六步交付包不会携带这些中间文件。
