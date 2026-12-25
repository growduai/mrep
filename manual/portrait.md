# AIP 人物形象训练实操

本节用数据库讲师 Teacher 演示两轮形象制作。目标是选出一张能在头像、课件和片头里被认作同一人物的主图。AIP 保存的是外观描述、每轮提示词、候选图和选择结果。此流程不训练 LoRA 或基础模型权重，也不保证同一提示词每次生成同一张脸。需要严格保留五官时，请直接修订选中的 PNG 并重新导入。

## 1. 检查版本和工作区

在解压目录运行。源码开发者也可把 PATH 指向新构建的 aip 所在目录。已有工作区时改用实际路径，跳过初始化和创建。以下命令在同一个终端运行，文件放在新建的练习目录中。

```bash
export PATH="$PWD/bin:$PATH"
export AIP_WORKSPACE="$HOME/aip-teacher"
aip presentation studio Teacher --help
aip workspace init --path "$AIP_WORKSPACE"
aip person create --name Teacher --bio '给后端工程师讲数据库内核的教师'
mkdir -p "$HOME/teacher-portrait"
cd "$HOME/teacher-portrait"
aip presentation studio Teacher status
```

帮助里应有 portrait-recipe 和 portrait-compare。若缺少，先确认终端调用的 aip 路径和构建版本。所有输出文件都请用新文件名。普通导入无需账号。请在空的练习目录中创建示例文本和配方，重定向会覆盖同名文件。只有下文带 --allow-remote 的生成命令会调用图片服务，可能计费。

## 2. 把人格翻译成可观察的特征

人格决定表达习惯。外观说明规定画面中能实际检查的细节。已有正式人格时沿用它，避免用练习文本替换。

```bash
printf '%s\n' '我是数据库讲师。面对后端工程师，先讲现象，再解释机制。讲解时冷静、专注，遇到不确定的问题明确指出。' > persona.md
aip persona edit --person Teacher --from persona.md
```

核对文件内容，复制返回的 revision_id，再发布。这里只把人格设为该工作区的正本。

```bash
REV='替换为刚才的 revision_id'
aip persona publish --person Teacher "$REV"
```

| 人格或用途 | 写入外观说明的约束 | 看图时怎么判断 |
|---|---|---|
| 冷静 | 嘴角微扬，眼睛自然睁开 | 没有夸张张嘴、用力挑眉 |
| 专注 | 视线平视镜头，身体轻微前倾 | 缩小后仍能看出视线方向 |
| 工程师 | 深蓝工装背心，单枚琥珀色圆柱徽章 | 口袋整齐，徽章数量和位置稳定 |
| 课件与头像共用 | 透明背景，头顶和肩部留白 | 深浅底都无白边，圆形裁切不切耳朵 |

把不会随姿势改变的特征写在前面。主图先做正面，暂时不加手势、复杂道具和字幕。以下是可直接修改的说明。

```bash
cat > look.txt <<'LOOK'
原创 3D 卡通小象讲师。浅蓝灰皮肤，圆耳，短象牙，头顶一撮毛。
深蓝工装背心 #2B4C7E，左胸一枚琥珀黄 #F5A623 圆柱徽章。
平视镜头，嘴角微扬，正面半身，双肩自然下垂。柔和均匀照明。
方形透明背景 PNG，耳朵与头顶四周留白约一成。无文字、无水印、无其他人物。
LOOK
```

## 3. 先通过试音，再进入形象步骤

Studio 按 voice → portrait → brand → logo → intro → outro 确认。可以提前写形象配方，实际导入或生成形象前要确认声音。status 中 voice.confirmed 已为 true 时跳过本步。准备本人有权使用的 sample.wav，并把下例音色 ID、语速和音高改成真实设置。local/import 仅记录本地来源，后续合成要配置可用的语音服务。

```bash
printf '%s\n' '{"provider":"local","model":"import","voice_id":"teacher-local","speed":1.0,"pitch":0,"prompt":"一条查询如何返回结果？"}' > voice.json
aip presentation studio Teacher import voice voice.json sample.wav
aip presentation studio Teacher preview voice listen.wav
```

播放 listen.wav。听过并认可后，从 preview 输出复制 candidate。每个角色都有自己的编号。

```bash
VOICE='替换为试音候选编号'
aip presentation studio Teacher confirm voice "$VOICE"
```

## 4. 制作第一轮 A

**本地导入**。把已有主图放到当前目录，命名为 teacher-a.png。按实图修改 look.txt。执行以下命令，随后跳到预览。

```bash
aip presentation studio Teacher portrait-recipe --brief look.txt --output a.json
aip presentation studio Teacher import portrait a.json teacher-a.png
```

**图片服务生成**。与本地导入二选一。先查看服务能力，把 visual、image-model 替换为已配置的 ID 和模型。以下示例选择把已发布人格全文放入提示词。若包含私人信息，去掉 --include-persona，只使用经过筛选的 look.txt。

```bash
aip provider capabilities --channel image
aip presentation studio Teacher portrait-recipe --brief look.txt --include-persona \
  --provider visual --model image-model --output a.json
cat a.json
```

检查 a.json 中的 prompt。确认内容可以发给服务后再执行一次生成。

```bash
aip presentation studio Teacher generate portrait a.json --allow-remote
```

**预览 A**。在图片查看器中打开 review-a.png，记录最影响辨识度的一个问题。先保留候选，等两轮比较后再确认。

```bash
aip presentation studio Teacher preview portrait review-a.png
A='替换为第一轮 preview 返回的 candidate'
```

## 5. 只改一个问题，制作第二轮 B

假设 A 版耳朵被裁掉。保留脸型、眼神和衣服，只调整构图。--from 读取同一人物、同一分支的候选文字配方，继承供应商和模型。它不会上传 A 图，也不会自动修图。修订反馈会追加在提示词末尾，存在冲突时建议先整理生成的 JSON。

```bash
aip presentation studio Teacher portrait-recipe --from "$A" \
  --feedback '只把取景拉远，让两耳外缘与画框各留约一成空白。' --output b.json
cat b.json
```

本地路线先基于原图重新导出完整构图的 teacher-b.png。原始素材已裁掉耳朵时需回到完整源图。执行导入。

```bash
aip presentation studio Teacher import portrait b.json teacher-b.png
```

服务路线改为执行下方生成命令。若 A 来自本地，在生成 b.json 时同时添加 --provider 和 --model，指定真实图片服务。

```bash
aip presentation studio Teacher generate portrait b.json --allow-remote
```

两条路线都继续预览。忘记编号时，用 candidates 找回。candidate 是候选编号，hash 是文件摘要。

```bash
aip presentation studio Teacher preview portrait review-b.png
B='替换为第二轮 preview 返回的 candidate'
aip presentation studio Teacher candidates portrait
aip presentation studio Teacher portrait-compare "$A" "$B" --output compare-ab.html
```

## 6. 在离线对照页验收

双击 compare-ab.html。左侧为 A，右侧为 B。页面内嵌图片和提示词，包含人格全文时请保留在本地。对照操作不改变当前候选。背景左右深浅不同，便于发现不透明白底、杂边和半透明缺口。下方小图尺寸为 64 × 64。放大检查请打开原 PNG。

| 检查项 | 通过标准 | 不通过时下一轮反馈示例 |
|---|---|---|
| 身份 | 脸型、耳形、肤色与标志特征一致 | 恢复圆耳和短象牙，保留本轮构图 |
| 神态 | 眼神朝前，表情符合教学场景 | 收起夸张笑容，嘴角微扬 |
| 轮廓 | 头顶、两耳完整，深浅底都干净 | 去掉轮廓外白边，保留耳缘细毛 |
| 小图 | 缩小后能辨认轮廓和主色 | 去掉背心上的细碎文字，仅保留一枚徽章 |
| 复用 | 与品牌标识和开场视频看起来是同一角色 | 以定稿主图为准重新制作偏离的素材 |

如果 B 修复了裁切却改变脸型，从 A 再开一轮，使用新的 c.json 和候选编号。若 B 身份稳定，只余徽章问题，就从 B 继续。多轮反馈互相矛盾时，整理 look.txt 后重新从 --brief 起步。建议记录每轮的候选编号、唯一改动、保留理由和淘汰原因。

## 7. 选回、确认并检查后续依赖

下面假设 A 胜出。若 B 胜出，将第一行改成 WIN="$B"。select 会切换当前候选，preview --candidate 只查看。核对 winner.png 后再运行 confirm。

```bash
WIN="$A"
aip presentation studio Teacher select portrait "$WIN"
aip presentation studio Teacher preview portrait winner.png --candidate "$WIN"
```

```bash
aip presentation studio Teacher confirm portrait "$WIN"
aip presentation studio Teacher status
```

确认 steps.portrait.candidate 与 WIN 一致且 confirmed 为 true。替换主图会清除后续确认，旧提交仍可查。先核对品牌、标识，再检查两段视频的首帧、中间帧、尾帧，尤其注意耳形、徽章左右和衣色。若引用了旧图摘要，要重新生成依赖素材或选回匹配版本。仅靠重复 confirm 无法更新画面。

## 8. 从主图扩展到品牌和视频

头像、讲解手势、挥手、点头可从定稿图分别制作。建议先裁一张方形头像，再制作姿势图，最后放入开场和结束镜头。每次只改变动作，按第 6 步复查。当前 Studio 只保存一张主图和一个标识，额外姿势、源图和分层文件请另存。开发构建可以通过 aip workshop 加工头像、白底图、眼镜、铭牌和姿态图，再导入 Studio。

已有本地素材时，准备单行品牌名 brand.txt、透明标识 logo.png、带音轨的 intro.mp4 和 outro.mp4。以下操作每次只做一个角色。先运行第一段，再依次将 ROLE 和 EXT 改成 logo 和 png、intro 和 mp4、outro 和 mp4。若已通过向导完成这些步骤，直接检查 status。

```bash
ROLE=brand
EXT=txt
printf '{"provider":"local","model":"import","prompt":"本地导入 %s"}\n' "$ROLE" > "local-$ROLE.json"
aip presentation studio Teacher import "$ROLE" "local-$ROLE.json" "$ROLE.$EXT"
aip presentation studio Teacher preview "$ROLE" "review-$ROLE.$EXT"
```

逐份查看预览，视频请同时听声音。复制该角色本轮的候选编号。

```bash
ID='替换为刚查看的 candidate'
aip presentation studio Teacher confirm "$ROLE" "$ID"
```

六项都确认后，核对当前分支没有不希望一同提交的改动，再保存。

```bash
aip presentation studio Teacher status
aip presentation studio Teacher save -m '讲师正面形象定稿，确认品牌与片头片尾'
aip presentation identity Teacher
```

复制 save 返回的 saved 值，保留 sha256: 前缀。导出固定版本后解压检查，确认 assets/portrait.png 与 winner.png 一致。包内还有 persona.md、model.json、manifest.json、样音、标识和两段视频。保留工作区备份以便继续迭代，交付 ZIP 不包含候选历史。

```bash
COMMIT='替换为 saved 值'
aip presentation bundle Teacher --commit "$COMMIT" --output Teacher.zip
unzip -q Teacher.zip -d delivered
cmp winner.png delivered/assets/portrait.png
```

cmp 无输出且退出码为 0 表示定稿图逐字节一致。若提示没有已发布人格，先发布，再保存新提交并使用新编号。若提示输出已存在，改用新文件名，避免覆盖以前的验收记录。
