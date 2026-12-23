# current — 工作台

人与 AI 共同的工作台入口：开工先读这里，收工前更新这里。记录项目所处阶段与各仓库的当前处理情况。

## 项目阶段

- 当前阶段：工作区搭建完成——五个仓库已就位（2026-12-23 归档盘点：need/001-002、docs/001-002）；各仓独立迭代，流水线已在产（blog 日常部署、aiv 第一期已出片、aid 出草稿、aiu 出包上传）
- 阻塞 / 风险：
  - **三条接缝在本工作区解析不到**：`aiv/aik.toml`、`aid/config.json`（`docs` 与 `knowledge` 两个键）、`aiu/blog.toml` 的缺省相对路径按旧平铺布局写死，在 `repo/` 嵌套布局下指向不存在的目录；本地跑用环境变量 `AIK_DOCS` / `BLOG_ROOT` 绕过，改各仓缺省值要走各仓自己的评审（见 docs/001 §五）
  - **四条 CI 工作流仍 checkout 已不存在的旧母稿层仓**（`growduai/aik`）：aiv 两条 + aid 两条，aiv `REPOS.md` §五-3 已标注待改

## 仓库状态

> 与 [repo/index.md](repo/index.md) 的仓库清单保持一致，新仓库两处同步登记。

| 仓库 | 状态 | 当前处理 | 关联产物 | 更新日期 |
| --- | --- | --- | --- | --- |
| blog | 进行中 | 母稿与知识树日常维护；hexo.yml 持续部署主站 + GH Pages 镜像；reading-rank 每日刷新阅读量 | repo/blog | 2026-12-23 |
| aim | 进行中 | 品牌片音轨降级与配乐窗口收尾（growdu/model.json 这个人已建模） | repo/aim | 2026-12-23 |
| aiv | 进行中 | 第一期（postgresql/L01-main/postgresql-module-architecture）已出片；成片层守卫（VV-\*）首次咬合 | repo/aiv | 2026-12-23 |
| aid | 进行中 | 台账批次与描述清理；头条号/公众号 adapter 与站点校验工作流在岗 | repo/aid | 2026-12-23 |
| aiu | 进行中 | 「期号」退役改文档键（身份 = 文档 id）的元数据重命名收尾；CI 缺位待补 | repo/aiu | 2026-12-23 |

状态取值：`未开始` / `进行中` / `待评审` / `待集成` / `已发布` / `已归档`

## 待办

- [ ] 三条接缝的缺省路径适配本工作区布局（或明确「本工作区统一用环境变量指缝」的约定）——涉及 repo/aiv、repo/aid、repo/aiu
- [ ] aiu 补 CI 工作流（其余四仓均有 GitHub Actions）
- [ ] aiv / aid 四条工作流的母稿 checkout 从 `growduai/aik` 改到 blog 仓（aiv `REPOS.md` §五-3、§五-5：AIK_TOKEN 顺带收窄成细粒度 PAT）
- [ ] 创作平台（`api/` + `front/`）未入工作区——观察窗 + 编辑器，唯一写点是母稿层 `drafts/`
