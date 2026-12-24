# AIP 0.2.0 开发包

解压到固定目录后进入包根目录。先在独立工作区试用，避免覆盖已有资料。

```bash
export AIP_WORKSPACE="$HOME/aip-demo"
./bin/aip workspace init --path "$AIP_WORKSPACE"
./bin/aip person create --name Teacher --bio "测试人物"
./bin/aip --help
```

核心包只含 AIP。标准包附带文档能力 aik 和视频能力 aiv。按需安装可信组件，下面以 aik 为例。

```bash
./bin/aip capability install "$PWD/extensions/aik"
./bin/aip capability grant aik input.read
./bin/aip capability grant aik output.write
./bin/aip capability enable aik
./bin/aip capability list
```

安装 aiv 时将上述命令中的 aik 换成 aiv。视频渲染需另装 Python 3、Pillow、fontTools 和带 libx264 的 FFmpeg。字体来源见 extensions/aiv/bin/SOURCE.json。口播需人工审核，录音由用户导入。包内不含账号和个人素材。
