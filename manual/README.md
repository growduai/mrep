# AIP 数字人手册

使用 [AIF 工作台](aif.md) 操作数字人，或通过 [AIP 命令行](goals.md) 管理工作目标。

[自主工作目标、验收与周期任务](goals.md)

[用 AIF 从第一次对话到公众号草稿](aif.md)

[Apple Silicon 独立安装版](../repo/aip/docs/standalone.md)随包提供 Python 与音视频依赖，解压后运行 install.command。

开发版支持[统一制作入口与模型配置](workshop.md)。用 `aip presentation studio Teacher models` 查看当前分支的模型，open 打开已保存版本，make 制作素材，collect 回写候选。

**[人物形象训练实操](portrait.md)** 从零创建讲师，发布人格，确认声音，对比两版人物形象，选定主图并导出数字人。已有两张 PNG 时可以全程离线练习。

**[数字人制作与迭代](003-数字人制作与迭代.md)** 介绍供应商配置、制作向导、素材导入、历史候选、品牌视频、版本提交与迁移。

## 安装与检查

本手册适用于含形象配方、候选对照和素材包导出的 AIP 0.2.0-alpha.2 构建。下载与系统匹配的压缩包和同名 .sha256 文件。在下载目录打开终端。以下示例使用 Apple Silicon 标准包。

```bash
shasum -a 256 -c aip-standard-0.2.0-alpha.2-macos-aarch64.tar.gz.sha256
```

看到 OK 后解压到新目录。进入含 bin/aip 的目录后，在同一终端执行以下命令。

```bash
tar -xzf aip-standard-0.2.0-alpha.2-macos-aarch64.tar.gz
cd aip-standard-0.2.0-alpha.2-macos-aarch64
export PATH="$PWD/bin:$PATH"
aip presentation studio Teacher portrait-recipe --help
aip presentation studio Teacher portrait-compare --help
aip presentation bundle --help
```

三条命令均能显示帮助即可开始。若使用其他版本，请先核对命令是否齐全。工作区可以放在安装目录之外。已有工作区时设置 AIP_WORKSPACE 指向原目录，跳过教程中的初始化与创建人物。

## 准备素材

| 目标 | 本地练习需要的文件 |
|---|---|
| 制作并比较人物形象 | 一份 WAV 或 MP3 样音，两张人物 PNG，外观说明可用教程示例 |
| 导出完整数字人 | 再准备单行品牌名、标识 PNG、片头和片尾 MP4 |
| 生成新候选 | 配置相应服务，先检查提示词与费用，再允许远程调用 |

核心包和标准包均提供数字人制作和素材导出。将数字人用于课程视频还需[标准包与视频能力](../package/native-guide.md)。人物交付 ZIP 只包含选定版本，继续迭代请保留工作区。

开发构建新增 [AIP 数字人素材制作](workshop.md)，可从 Studio ZIP 建立编辑模型，处理形象、声音和品牌片。
