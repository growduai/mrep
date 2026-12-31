# 写时复制讲解样片

开发工作区使用本目录和 repo/aie/src/core.js。制作独立插件目录可运行 `python3 capabilities/experiment/package_plugin.py <新目录>`。在 AIF 能力市场安装该目录，授予输入读取和输出写入，启用并加载给目标人物。运行依赖 macOS 的 STHeiti Medium 字体、Python 3、Pillow、Node.js 20+、FFmpeg 和 ffprobe。片头片尾均需音轨。

AIF 固定讲解稿并确认，AIP 按人物配置调用 MiniMax。experiment.narrated 消费九段附带摘要的配音、AIE 场景和已保存的品牌素材，离线生成 720p 样片、音频、字幕和时间轴。不会调用语音服务。旧版 experiment.draft 接口已移除。
