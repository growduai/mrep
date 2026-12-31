# 写时复制讲解样片

开发工作区使用本目录和 repo/aie/src/core.js。制作独立插件目录可运行 `python3 capabilities/experiment/package_plugin.py <新目录>`。在 AIF 能力市场安装该目录，授予输入读取和输出写入，启用并加载给目标人物。运行依赖 macOS 的 STHeiti Medium 字体、Python 3、Pillow、Node.js 20+、FFmpeg 和 ffprobe。片头片尾均需音轨。

0.3 从带 shots 的 AIE 作品读取每个镜头的标题、讲解和参数。AIP 只在用户确认后调用人物语音服务，渲染插件按相同顺序校验文本与输入摘要，用实际配音时长生成 720p 样片、音频、字幕和时间轴。缺少分镜或音频时停止。九段示例仅用于测试，支持 1 至 20 个镜头。
0.4 通过 narration_layout 声明讲解数组、文本字段和源文件名。人物素材由 input_kinds 按渲染顺序声明。需要支持该布局的 AIP。
