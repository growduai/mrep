# AIF 数字人工作台用户手册

第一次使用时，先[启动 AIF，创建数字人并发送一句话](aif.md#启动并创建人物)。已经有数字人时，从首页点「进入工作台」，或点「最近对话」继续上次的工作。

## 我想做什么

| 目标 | 从哪里开始 |
| --- | --- |
| 写文章、把已有文章做成视频 | [用一句话发起创作](creation.md#制作口播视频) |
| 让读者动手试验，同时制作讲解视频 | [制作互动实验和讲解样片](creation.md#制作互动实验和讲解样片) |
| 了解哪些操作会自动执行、是否计费 | [选择审核方式](creation.md#选择审核方式) |
| 找回成片、下载、修改或继续中断的任务 | [回到原会话](creation.md#找回和修改成片) · [常见问题](creation.md#常见问题) |
| 调整数字人的知识、记忆或表达方式 | [培养数字人](aif.md#培养数字人) · [核对源码引用](aif.md#复核文章中的源码引用) |
| 准备人物形象、声音和品牌素材 | [形象训练实操](portrait.md) · [数字人制作与迭代](003-数字人制作与迭代.md) |
| 把文章保存到公众号草稿箱 | [创建并核对草稿](aif.md#创建并核对草稿) |

## 安装与进阶操作

已有 AIF 程序可以直接运行。下面的命令供使用 AIP 命令行或安装标准包的用户参考。

- [Apple Silicon 独立安装版](../repo/aip/docs/standalone.md)
- [管理自主工作目标、验收和周期任务](goals.md)
- [素材制作与模型配置](workshop.md)
- [技术自媒体母稿复核标准](editorial.md)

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
