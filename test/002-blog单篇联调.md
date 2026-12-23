# 002 — blog 单篇本地联调

2026-12-23，范围见[需求 003](../need/003-blog全流程验收.md)和[配置需求](../need/004-配置化与跨领域演进.md)。采用 [PostgreSQL 样例](../config/postgresql.toml)，本机第二次运行目录为 `artifacts/blog/tmp_lwrth_u/`。产物不入库。

| 项目 | 实测与限制 |
| --- | --- |
| F1 | 知识树唯一匹配，核对讲稿骨架的 source、人物标识、档位和发布元数据。清单记录本次母稿与模型摘要，历史口播没有对应母稿摘要，无法证明逐字同步 |
| F2 | Hexo 单篇生成成功，在知识树指定路径查到正文。全站试跑停在 Files loaded，已停止，未部署 |
| F3 | blog 编译文章后取前两节交给 aid 头条适配器，保留原文链接。标题按平台规则裁剪，未写远端草稿。aid 独立全树编译在 newbing使用教程/index.md 遇到缺失 _index.md，待兼容文章目录 |
| F4 | 使用现有口播、音轨和分镜重渲，8 场景，1920×1080，39.902 秒，H.264/AAC。FFmpeg 完整解码通过。未重新创作口播或完成人工复审 |
| F5 | aiu 在独立副本生成临时来源登记和 B 站包，包含独立视频文件、封面、10 条 SRT 字幕、简介及来源。核对成片摘要和链接，未改正式台账 |
| F6–F7 | 待验证授权发布、平台回执与失败重试。当前只做本地预览和文件完整性复核 |
| C1–C6 | 已从工作区外启动，覆盖本地配置覆盖、错稿、错人物、路径越界和文件替换。未完成跨机器、跨账号或第二实例的生产验证 |

## 复现

准备 Python 3.11+、PyYAML、Pillow、NumPy、pycairo、FFmpeg、Node 和 blog 的 npm 依赖。当前机器已将额外 Python 包与 Node 依赖放在 `artifacts/python` 和 `artifacts/node_modules`。其他机器可在 `config/local.toml` 覆盖 `[dependencies]` 的 python 和 node 路径。需要保留 aiv 的已有分镜、音轨和 aim 人物资源。

```sh
python3 ci/preview.py
python3 -B -m unittest discover -s test -p test_preview.py
```

每次独立生成目录，使用 `python3 ci/preview.py --verify 运行目录` 校验该次清单内的文件。清单不证明人工审批。流程固定为单篇 Hexo、头条和 B 站短视频，入口不执行上传或部署。
