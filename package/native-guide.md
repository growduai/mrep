# AIP 0.2.0-alpha.2 预览包

数字人制作请打开包内 studio.md，形象训练请打开包内 portrait.md。以下步骤使用包内 bin/aip，运行手册里的 aip 命令前可执行 `export PATH="$PWD/bin:$PATH"`。先保存人物版本再创建口播任务。品牌视频渲染需要标准包。

解压到固定目录后进入包根目录。先在独立工作区试用，避免覆盖已有资料。

```bash
export AIP_WORKSPACE="$HOME/aip-demo"
./bin/aip workspace init --path "$AIP_WORKSPACE"
./bin/aip person create --name Teacher --bio "测试人物"
./bin/aip --help
```

在新工作区中按需执行以下命令。只用已有素材时可以跳过第一条，进入向导选择 i 导入。

```bash
./bin/aip provider add
./bin/aip presentation studio Teacher init
./bin/aip presentation studio Teacher doctor
```

Windows 与 macOS 核心包另有本机 Web 界面（Windows 是 bin\aif.exe，macOS 是 bin/aif），运行后打开终端输出的地址，说明见包内 aif.md。Linux 核心包只含 AIP。标准包附带文档能力 aik、视频能力 aiv，以及 Python 编写的 aid 与 aiu。按需安装可信组件，下面以 aik 为例。

```bash
./bin/aip capability install "$PWD/extensions/aik"
./bin/aip capability grant aik input.read
./bin/aip capability grant aik output.write
./bin/aip capability enable aik
./bin/aip capability list
```

图文适配与分发检查是 Python 组件，安装方式相同（以 aid 为例）：

```bash
./aip capability install "$PWD/extensions/aid"
./aip capability grant aid input.read
./aip capability grant aid output.write
./aip capability enable aid
./aip capability operations
```

安装视频能力时，在标准包根目录执行以下命令。

```bash
./bin/aip capability install "$PWD/extensions/aiv"
./bin/aip capability grant aiv input.read
./bin/aip capability grant aiv output.write
./bin/aip capability enable aiv
./bin/aip capability list
```

视频渲染需另装 Python 3、Pillow、fontTools 和带 libx264 的 FFmpeg。字体来源见 extensions/aiv/bin/SOURCE.json。口播需人工审核，录音可以本地导入，也可以通过配音候选流程试听和确认。包内不含账号和个人素材。
