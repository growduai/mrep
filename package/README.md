# AIP 原生开发包

核心包包含 AIP（macOS 与 Windows 核心包另带 AIF，Linux 核心包只有 AIP）。标准包增加 AIK、AIV，以及 Python 编写的 AID 与 AIU：打包时复制源码目录并按平台生成入口（Unix 为 `bin/<id>-adapter`，Windows 为 `.cmd`），运行需要 Python 3.12 以上。请先核对固定的 AIP 提交已包含 portrait.md、studio.md 和对应命令。独立试用包的安装方式见[产品手册](../manual/README.md)。

在 macOS arm64 或 Linux x86_64 使用 Python 3.12 以上和 Rust 工具链，按 native.json 检出六个组件并保持干净。运行 `python3 ci/native_package.py` 在 artifacts/native 中生成两个手动包和 SHA-256 文件。运行 `NATIVE_REPORT_DIR=artifacts/native bash test/check_package.sh artifacts/native/aip-standard-*-macos-aarch64.tar.gz` 验证 macOS 标准包。其他平台请替换文件名中的平台标识。指定 NATIVE_REPORT_DIR 后，标准包回归通过时会在该目录写入同名 .report.json，省略时仅打印报告。私有仓库 CI 随包上传报告。报告使用合成样例，人工审核和真实录音需另行验收。测试需 jq、OpenSSL、Pillow、fontTools、FFmpeg 和 ffprobe。

Windows x86_64 由同一脚本出核心包（aip、aif）与标准包（再加 aik、aiv、aid、aiu）：aik、aiv 用 Rust 1.89 与 MinGW-w64（或带 Build Tools 的 MSVC）编译。aif 需先执行 `npm --prefix repo/aif/web ci && npm --prefix repo/aif/web run build`。清单校验要求 macOS 与 Linux 各有核心包和标准包（四个归档），Windows 包可选：可以只交 Windows 核心包，也可以核心包与标准包一起交，但不能只交 Windows 标准包。

### GitHub Actions 手动构建

在 main 分支运行 Native manual packages。工作流使用 package/native.json 的六个提交号，在 Ubuntu 24.04 x86_64、macOS 15 ARM64 和 Windows 2022 x86_64 构建并解压验收。需为 NATIVE_COMPONENTS_READ 配置仅可读取六个组件仓库内容的令牌。令牌仅用于检出，不写入组件 Git 配置。

Windows 腿是补充腿：它跑挂了不拦住发布，只是这次没有 Windows 包——发布资产按实际产出的归档数核对。Windows 腿验的是编译、出包、装包与冒烟（装包后的能力调用与 render.py 出片尚未验收）；目标流回归与出片回归只在 unix 上跑。

校验文件与归档内的清单一律用 LF 行尾：Windows 上 `write_text` 会把 `\n` 翻成 `\r\n`，用户拿带 CR 的校验文件在 Unix 上跑 `sha256sum -c` 会因文件名多出 `\r` 而报「文件不存在」——看着像包坏了，其实包是好的。校验器比字节而不是比文本，否则这条会被文本模式的行尾归一化掩盖过去。

Windows 检出时 git 的 `autocrlf` 会把组件仓的文本文件转成 CRLF，因此 Windows 包里的文本文件（Python 源码、嵌套的能力清单等）字节与 Unix 包不同，包无法跨平台逐字节复现；清单里记的摘要与包内实际文件是一致的，功能不受影响。

在 main 上公开仓库仅运行验收。私有仓库在各平台验收成功后下载本次构建的开发包，复核归档并生成 native-inventory.json。开发包和清单保留七天。普通构建不创建标签或发布版本。

### 出包只在 CI 上做

交付用的包一律由 GitHub Actions 出（Native manual packages），发布时取该次运行的归档与清单。本地跑 `ci/native_package.py` 只会得到开发包：文件名带 `-dev`，清单带 `dev` 标记，`ci/check_native.py` 会以「development package is not a release artifact」拒绝。本地产物只用于打包前自查（归档成员、摘要、解压回归），不能当发布包交付。

### 版本清单

将同一版本的归档（macOS 与 Linux 各核心包、标准包，Windows 可选）和各自的 .sha256 放在 artifacts/native，在根目录运行以下命令。校验通过后，清单按文件名排序，包含组件提交、平台、包类型及 SHA-256。缺包或重复时命令失败，保留上一份清单。

```bash
python3 -m ci.check_native --inventory artifacts/native/*.tar.gz > artifacts/native-inventory.tmp &&
  mv artifacts/native-inventory.tmp artifacts/native-inventory.json
```

## 数字人手册与验收范围

两种原生包都包含 README.md、studio.md 和 portrait.md，分别来自 package/native-guide.md 与固定版本的 AIP 制作、形象手册。仓库内另有[完整操作示例](../manual/003-数字人制作与迭代.md)。标准包验收先生成静音样例，分别测试制作流程和品牌渲染。报告中的成片摘要对应组合交付样例，品牌渲染与候选测试结果见执行日志。


## Alpha 预发布

确认公开范围后，使用已审核的提交创建 v0.2.0-alpha.2 标签。在此标签上手动启动 Native manual packages，勾选 publish_alpha 会公开各平台的核心包与标准包，标准包含 AIK、AIV、AID、AIU 四个扩展与 render.py。需要配置 NATIVE_COMPONENTS_READ。仅发布核心包时请勿勾选。发布任务按实际归档数验证清单及校验文件后创建 GitHub Pre-release，不更新 Latest；已有的 Release 走追加资产，不重建。说明见[预发布说明](alpha.md)。
