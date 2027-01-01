# AIP 数字人工作台

[用户手册](manual/README.md) · [首次使用](manual/aif.md) · [从对话到成片](manual/creation.md) · [工作台功能说明](product/aif.md)

从[产品手册](manual/README.md)开始，按[人物形象训练实操](manual/portrait.md)制作主图，或查看[数字人制作与迭代](manual/003-数字人制作与迭代.md)完成声音、品牌和视频交付。

AIP 是产品命令行入口，AIF 是其单机 Web 界面。此工作区用于多仓研发和交付。参阅[总体设计](docs/001-总体架构与仓库划分.md)、[开发计划](docs/010-v0.2.0开发计划.md)、[需求索引](need/README.md)、[产品文档](product/README.md)、[设计文档](design/README.md)、[技术文档](docs/README.md)和[配置规则](config/README.md)。

## 目录即流程

| 顺序 | 目录 | 用途 |
| --- | --- | --- |
| 1 | [need/](need/) | 需求：原始需求、需求拆解与变更记录 |
| 2 | [product/](product/) | 产品：用户场景、功能范围与业务规则 |
| 3 | [design/](design/) | 设计：功能方案、交互流程与原型 |
| 4 | [docs/](docs/) | 技术：架构、技术方案、跨仓库接口契约 |
| 5 | [repo/](repo/) | 代码：各子仓库的存放与索引 |
| 6 | [test/](test/) | 测试：测试计划、用例与报告 |
| 7 | [review/](review/) | 评审：方案与代码评审记录 |
| 8 | [bug/](bug/) | 缺陷：报告、跟踪与修复验证 |
| 9 | [ci/](ci/) | 集成：CI/CD 配置与跨仓库构建编排 |
| 10 | [package/](package/) | 发布：版本包、发布说明与升级指引 |
| 11 | [manual/](manual/) | 手册：用户、部署运维与上手文档 |

## 协作约定

- `current.md` 记录当前阶段与各仓库的处理状态，是人与 AI 共同的工作台入口。
- 子仓库本体不入库：`.gitignore` 排除 `repo/*`，仓库清单见 [repo/index.md](repo/index.md)。
- 各目录内的 `README.md` 说明该目录的用途与文件组织约定，进入目录先读它。
- 跨目录引用一律使用相对路径，保证人或 AI 能从任意产物追溯完整上下文。
