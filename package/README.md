# package — 打包与发布

存放版本包与发布相关内容，是整个流程的出口。

## 放什么

- 版本发布说明（release notes）：版本号、变更清单、兼容性说明
- 构建产物的归档说明（产物本体建议走制品库 / 对象存储，不入 git）
- 版本间依赖关系与升级指引

## 约定

- 版本号策略在此约定一次，全仓库共用。
- 发布说明中的变更需能回溯到 [repo/](../repo/) 的提交与 [bug/](../bug/) 的缺陷编号。

## 原生开发包

在 macOS arm64 或 Linux x86_64 使用 Python 3.12 以上和 Rust 工具链，按 native.json 检出三个组件并保持干净。运行 `python3 ci/native_package.py` 在 artifacts/native 中生成两个手动包和 SHA-256 文件。运行 `bash test/check_package.sh artifacts/native/aip-standard-*.tar.gz` 验证当前平台的单个标准包。测试需 jq、OpenSSL、Pillow、fontTools、FFmpeg 和 ffprobe。旧版出包入口保留。

### GitHub Actions 手动构建

在 main 分支运行 Native manual packages。工作流使用 package/native.json 的三个提交号，在 Ubuntu 24.04 x86_64 和 macOS 15 ARM64 构建并解压验收。需为 NATIVE_COMPONENTS_READ 配置仅可读取三个组件仓库内容的令牌。令牌仅用于检出，不写入组件 Git 配置。

公开仓库仅运行验收。私有仓库在两个平台验收成功后下载本次构建的开发包，复核四个归档并生成 native-inventory.json。开发包和清单保留七天。此工作流不创建标签或 Release，旧版 package.yml 仅处理 v0.1.x 标签及其预发布版本。手动开发构建可以留空版本号。请勿通过 package/release.txt 发布 v0.2.0。

### 双平台版本清单

将同一版本的四个归档和各自的 .sha256 放在 artifacts/native，在根目录运行以下命令。校验通过后，清单按文件名排序，包含组件提交、平台、包类型及 SHA-256。缺包或重复时命令失败，保留上一份清单。

```bash
python3 -m ci.check_native --inventory artifacts/native/*.tar.gz > artifacts/native-inventory.tmp &&
  mv artifacts/native-inventory.tmp artifacts/native-inventory.json
```
