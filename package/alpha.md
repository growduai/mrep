# AIP v0.2.0-alpha.2

本次预发布面向数字人制作与离线验收。建议先用独立工作区试用，保留已有工作区备份。

- 用 Studio 导入或生成样音、人物图、品牌名、标识、片头、片尾，逐项查看后保存人物版本。
- 用 portrait-recipe 按反馈修订外观描述，用 portrait-compare 离线对比两轮候选。
- 用 presentation bundle 从同一提交导出已发布人格、音色参数和媒体文件。素材 ZIP 不含完整工作区历史。
- 支持审核后试音、录音绑定、分镜和视频渲染。外部模型须单独配置并授权，可能产生费用。

## 下载与运行

Apple Silicon 选择 macos-aarch64，Linux x86_64 选择 linux-x86_64。只制作数字人可选 core，文档和视频任务选 standard。下载归档和同名 .sha256，在同一目录校验。以下示例适用于 Apple Silicon。

Windows x86_64 有 core 和 standard 两个包，都包含 aip.exe 和 AIF 本机 Web 界面 aif.exe；standard 另带 aik、aiv、aid、aiu 四个扩展（aiu 与 aid 需要 Python 3.12）。在 AIF「能力管理」里把 extensions 下的目录压缩成 ZIP 上传即可安装。解压后运行 bin\aif.exe 打开工作台，在「制作」页按声音、形象、品牌名、标识、片头、片尾的顺序预览并确认候选，六项有效后保存人物提交。aik、aiv 在 Windows 上已通过编译与自带测试；装包后的能力调用与 render.py 出片尚未验收。Windows 包由 CI 的 Windows 腿构建，该腿失败时本次预发布只有 Unix 的四个归档。

```bash
shasum -a 256 -c aip-standard-0.2.0-alpha.2-macos-aarch64.tar.gz.sha256
tar -xzf aip-standard-0.2.0-alpha.2-macos-aarch64.tar.gz
cd aip-standard-0.2.0-alpha.2-macos-aarch64
./bin/aip --version
```

打开包内 README.md、studio.md 和 portrait.md。标准包渲染另需 Python、Pillow、fontTools 和带 libx264 的 FFmpeg。

## 已知边界

形象迭代保存配方和候选，不训练模型权重。参考音频测量、自动抠图、多姿态与品牌片合成已进入开发版，未包含在本预发布包内。真实生成质量需要人工验收。请勿在未审核的情况下直接发布素材。
