# AIP 验收指南

[growdu 技术自媒体人真实业务验收计划](growdu.md)

在工作台根目录运行。`$AIP` 指向 aip 可执行文件，`$AIV` 指向 **aiv 源码目录**（`repo/aiv`）或已编译的**原生适配器**（`cargo build --locked --release` 的产物），`$CLIP` 指向含音轨的测试 MP4，`$FONT` 可选（字幕字体，默认用仓里那份）。使用独立的临时工作区，避免把个人资料、密钥或真实账户放入自动化测试。

```bash
python3 test/check_kernel_boundary.py
python3 test/check_native_packaging.py
python3 test/check_capability_declarations.py
python3 test/check_provider_wizard.py "$AIP" "$CLIP"
python3 test/check_studio.py "$AIP" "$CLIP"
python3 test/check_narration.py "$AIP" "$CLIP" "$AIV"
python3 test/check_production.py "$AIP" "$AIV" "$CLIP" ["$FONT"]
```

`check_native_packaging.py` 不需要二进制：它核出包契约——能力清单的 `sha256` 与 `target_platform` 必须留在顶层（追加到末尾会落进 `[operation_specs.…]` 表，宿主于是不校验入口摘要与目标平台），打包器与校验器共用同一份成员清单（否则 macOS 核心包会被校验器判成「unexpected archive member」）。

`check_capability_declarations.py` 核能力清单的流水线声明：每个能力都要声明 `[pipelines]`，阶段引用的操作必须在 `operations` 里，阶段名合法且不重复，阶段的审核门要与 `operation_specs` 的 `review` 一致，每个操作都要出现在某个阶段里。流水线由能力方描述、宿主只校验——能力方漏声明，流程就会在半路断掉。

**前置条件**：渲染要 PATH 上的 `python3` 装得下 Pillow 与 fontTools（`python3 -m pip install Pillow fontTools`），另需带 libx264 的 FFmpeg（`ffmpeg` 与 `ffprobe`）。

**固定输入**：`clip.mp4`（3 秒无声视频+测试音轨）、`test.wav`（口播音轨）、`pic.png`（占位图）是 `check_studio.py` 的替身素材，仓里已带；`$CLIP` 可以给仓里任一份含音轨的 MP4。

**门禁**：这些脚本由 [Workspace checks](../.github/workflows/checks.yml) 在每次推送与 PR 上跑——门禁不在 CI 里，就等于没有门禁。这条 workflow 需要仓库密钥 `NATIVE_COMPONENTS_READ`（对 `growduai/aif`、`aik`、`aiv`、`aid`、`aiu` 的只读令牌）：缺它，私有组件仓检不出来，门禁就无从谈起，所以 workflow 会直接报错而不是悄悄跳过。设置：`gh secret set NATIVE_COMPONENTS_READ --repo growduai/mrep`。

**装的是真能力**：`$AIV` 给的是仓库里那一份 aiv——清单是 `repo/aiv/capability.toml` 原文，入口是原生适配器（源码目录则由 `bin/aiv` 转交给 `target/release/aiv`）。`check_production.py` **两种形态都跑**：源码形态与发布形态（按出包脚本的布局摆一份）——宿主看得见的差别只有入口在哪，其余必须一样。

| 阶段 | 核对内容 |
|---|---|
| 边界门禁 | 内核层不出现业务名词与具体能力 ID；`src/app` 命中列入偏差台账 D1–D8 |
| 出包契约 | 清单的入口摘要与目标平台在顶层；打包器与校验器的成员清单一致 |
| 向导 | 配置脱敏、取消发送、恢复预览和服务切换 |
| Studio | 候选切换、跨人物隔离、缺少人格时拒绝打包、拒绝覆盖、逐文件摘要 |
| 人工形象审核 | 同时查看透明边缘、五官、铭牌方向和小图辨识度，对照定稿图与解压后的主图 |
| 口播 | 人工确认脚本摘要，验证候选复用、退回、试听、录音一致性 |
| 视频 | 在同一人物版本下检查来源、分镜、品牌片头片尾、字幕、音画同步与导出 |
| 恢复 | 中断后核对当前人物和任务版本。不得跳审、重复外发或串用其他人物的素材 |

测试目录中的固定输入用于回归对比。测试通过后仍要人工验收真实声音和画面。安装包检查见[出包说明](../package/README.md)。
