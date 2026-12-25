# AIP 持续集成

原生构建由 [native.yml](../.github/workflows/native.yml) 调度，固定版本见 [native.json](../package/native.json)。构建前核对组件提交、工作树与手册版本。打包后对解压文件执行命令检查和离线回归。

1. 用 [native_package.py](native_package.py) 构建核心包和标准包，生成归档摘要。
2. 用 [check_package.sh](../test/check_package.sh) 核对安装、扩展授权、数字人制作和任务交付。
3. 用 [check_native.py](check_native.py) 核对双平台清单、文件集合和摘要。验收不自动发布。

[测试说明](../test/README.md) · [打包命令](../package/README.md)
