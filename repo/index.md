# 仓库索引

多仓库清单：名称、职责、依赖关系与负责人。仓库本体 clone 到 `repo/<名称>/`（已被 .gitignore 排除，不入库）；各仓库当前状态与处理进展记录在 [current.md](../current.md)。

以下依赖列描述旧版工作区。目标架构中 aik、aiv 平级，aid、aiu 可选，blog 为独立用户实例。

| 仓库 | 职责 | 依赖 | 负责人 |
| --- | --- | --- | --- |
| mrep | 多仓研发、集成验收与交付管理 | v0.1.0 兼有临时运行入口 | growdu |
| aip | 数字人身份、人格、学习、版本与生产交接，目标为产品入口和能力调度 | Rust CLI | growdu |
| aik | **通用内容内核**。维护母稿接口、判据与共享规则，后续从 blog 提取共性 | 独立维护规范 | growdu |
| blog | **母稿层 + 知识体系 + 站点**：`docs/` 母稿树是当前技术实例的内容源；`data/knowledge/` 三级知识树（合集/系列/文档）；Hexo + matery 编译部署静态站（growdu.cn） | ——（内容源头，无上游） | growdu |
| aim | **兼容层，保留原有校准与素材工具**：把「这个人是谁」（音色、形象、人格、品牌片）确认完落成一份契约 `models/<slug>/model.json`，渲染成这个人的素材与片子；CLI `./aim` | ——（自足：ffmpeg + 内置字体；生成类脚本要 mcode-tools 额度） | growdu |
| aiv | **视频线**（aivideo）：母稿树 → 口播稿 → 审校 → 成片（short/mid/full 三档）→ 视频平台适配（抖音/视频号/B站）；CLI `./bin/aiv` | blog（母稿树，`AIK_DOCS`）、aim（人物模型，`AIM_MODEL`） | growdu |
| aid | **图文线**（aidoc）：母稿树 → 内容单元 → 图文平台适配（头条号/公众号）；站点构建部署归 blog 仓自己的 CI；CLI `./aid` | blog（母稿树 + 知识树，`config.json`）、aim（人格缝，可选） | growdu |
| aiu | **上传线**（aiupload）：aiv 的成片 → 出包（封面/文案/清单）→ 浏览器自动化上传 → 人工确认发布 → 回填状态 | blog（知识体系与母稿树，`BLOG_ROOT`）；成片产物来自 aiv（文件缝） | growdu |

> 跨仓**零 import**——仓与仓只通过**文件**说话。每条缝的地址、配置文件与环境变量见 [docs/002-跨仓库接口契约索引.md](../docs/002-跨仓库接口契约索引.md)；总体架构见 [docs/001-总体架构与仓库划分.md](../docs/001-总体架构与仓库划分.md)。

> 另有一个**未入工作区**的项目：创作平台（`api/` + `front/`）——浏览器里的观察窗 + 编辑器，不是流水线的第三段；它唯一的写点是母稿层的 `drafts/`（见 aiv 仓 `REPOS.md` §一）。
