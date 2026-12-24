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
