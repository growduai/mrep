# current — 工作台

人与 AI 共同的工作台入口：开工先读这里，收工前更新这里。记录项目所处阶段与各仓库的当前处理情况。

## 项目阶段

- **视频制作已恢复**。[中文显示方框](bug/001-中文字体.md)已关闭，旧片与旧包仍不可发布。按知识树从 PostgreSQL 合集 L01 首篇[编译调试与代码布局](review/2026-12-23-编译调试与代码布局.md)出的新片已过审校登记，机器检查全绿。
- 新片 1920×1080 / 24fps / 41.126 秒 / 5.88 MB，9 个正文场景加品牌片头片尾。口播 10 句 / 268 字，对齐短档硬口径。旁白走人物模型音色（`Chinese (Mandarin)_Radio_Host`，pitch −1，speed 1.33）。
- **旁白合成已切到直连 MiniMax T2A**，不再依赖 MiniMax Code 桌面应用。服务配置在 `repo/aiv/video/voice/tts.toml`（后端、端点、模型、凭据引用名），模型经 `ci/tts_probe.py` 与上一版旁白对拍后锁定为 `speech-2.8-hd`。密钥按引用名 `MINIMAX_API_KEY` 从钥匙串取。老后端 `mcode-tools` 保留可用。
- `python3 ci/preview.py` 一次跑通，产出 Hexo 单页、头条图文包和 B 站视频包，清单状态 `local_preview`。线上发布与状态回填尚待验证。
- [工作区配置](config/workspace.toml)已接入本地入口。各仓独立启动仍沿用原配置，`aiv` 的 `aik.toml` 缺省路径不适配 `repo/` 嵌套布局，单独启动需给 `AIK_DOCS`。全站构建和 aid 全树编译仍需排查。
- aiv 与 aid 四条工作流仍将 aik 当作母稿来源。aik 已在本地，当前技术母稿位于 blog。

## 仓库状态

> 与 [repo/index.md](repo/index.md) 的仓库清单保持一致，新仓库两处同步登记。

| 仓库 | 状态 | 当前处理 | 关联产物 | 更新日期 |
| --- | --- | --- | --- | --- |
| aik | 进行中 | 通用规范与判据，后续从 blog 提取共性 | repo/aik | 2026-12-23 |
| blog | 进行中 | 母稿与知识树日常维护；hexo.yml 持续部署主站 + GH Pages 镜像；reading-rank 每日刷新阅读量 | repo/blog | 2026-12-23 |
| aim | 进行中 | 品牌片音轨降级与配乐窗口收尾（growdu/model.json 这个人已建模） | repo/aim | 2026-12-23 |
| aiv | 进行中 | L01 首篇（编译调试与代码布局）已出片，文本层与成片层 0 错 0 警；选题库 2 期 0 问题 | repo/aiv | 2026-12-23 |
| aid | 进行中 | 台账批次与描述清理；头条号/公众号 adapter 与站点校验工作流在岗 | repo/aid | 2026-12-23 |
| aiu | 进行中 | 「期号」退役改文档键（身份 = 文档 id）的元数据重命名收尾；CI 缺位待补 | repo/aiu | 2026-12-23 |

状态取值：`未开始` / `进行中` / `待评审` / `待集成` / `已发布` / `已归档`

## 待办

- [ ] `ci/font_check.py` 补等宽字体路径的检查。代码块里出现中文注释时现在的守卫不会报警
- [ ] `aiv` 自带字体子集在 macOS 的 CoreText 下仍不可用，单独在 macOS 跑仍会出方框
- [x] 旁白合成切到直连 MiniMax T2A：模型锁定为 `speech-2.8-hd`（`ci/tts_probe.py` 实测），旁白、成片与三个预览包已按直连产物重出，机器检查全绿
- [ ] 换机器时要在 `artifacts/python` 里重装 `scipy`（aim 的 `measure_voice.py` 与铭牌脚本都要它），并重新把 `MINIMAX_API_KEY` 存进钥匙串
- [ ] 按[配置迁移方案](docs/004-配置解析与迁移.md)适配输入路径，验证换机器与换用户
- [ ] 排查全站 Hexo 加载后停滞和 aid 对 index.md 文章目录的识别
- [ ] 按[联调设计](docs/003-blog全流程设计.md)核对站点、图文、成片与发布回执
- [ ] aiu 补 CI 工作流（其余五仓均有 GitHub Actions）
- [ ] 分类处理四条工作流的内核规则与实例内容依赖，核对读取权限
- [ ] 创作平台（`api/` + `front/`）未入工作区——观察窗 + 编辑器，唯一写点是母稿层 `drafts/`
