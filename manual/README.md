# 产品手册 · v0.1.0

从 [GitHub Release](https://github.com/growduai/mrep/releases/tag/v0.1.0) 下载适用于 Linux x86_64 或 Mac Apple Silicon 的运行包。

1. [安装、校验和创建工作区](002-安装与运行.md)
2. [使用数字人交付第一篇文档，处理退回与视频任务](001-平台上手指南.md)

本版使用 ./mrep 编排任务，包内 bin/aip 管理数字人。仅安装运行包即可开始文档流程，无需克隆 blog。下一版的 [aip 总体设计](../docs/001-总体架构与仓库划分.md) 与 [开发计划](../docs/010-v0.2.0开发计划.md) 供研发参考。

## 试用 AIP 0.2.0-dev

开发包由本地[构建流程](../package/README.md)生成。核心包可管理人物和工作区，文档与视频流程请选标准包。以下命令在 artifacts/native 目录执行，每次解压到新目录，校验失败时停止。

```bash
(
  set -eu
  case "$(uname -s)-$(uname -m)" in
    Darwin-arm64) host=macos-aarch64 ;;
    Linux-x86_64) host=linux-x86_64 ;;
    *) echo "当前平台没有开发包"; exit 1 ;;
  esac
  name="aip-standard-0.2.0-dev-$host"
  shasum -a 256 -c "$name.tar.gz.sha256"
  dest=$(mktemp -d "$PWD/install.XXXXXXXX")
  tar -xzf "$name.tar.gz" -C "$dest"
  "$dest/$name/bin/aip" --help
  echo "安装目录 $dest/$name"
)
```

进入输出的安装目录，按包内 README.md [初始化独立工作区并启用能力](../package/native-guide.md)。保留安装目录以便运行扩展。manifest.json 记录平台、组件提交和文件摘要。试用时请保留旧工作区，切回 v0.1.0 时使用原运行包和原工作区。
