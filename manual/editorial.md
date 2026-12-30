# 技术自媒体的母稿复核

在研发工作区运行，沿用 workspace.toml 和 local.toml 的人物、内容及输出目录。需已绑定数字人生产快照，博客母稿位于 docs/source-tracks。

```sh
./mrep editorial
./mrep editorial --postgres ~/cwork/postgres
```

第一条命令校验人物素材并生成 profile.json。目录清单跳过 _index.md、符号链接和头部标为 draft: true 的稿件。特征统计描述文章结构，不会修改已发布人格。

第二条命令另生成 review.md。程序只读本地 Git 对象，使用 HEAD 对照 PostgreSQL 栏目文章中唯一的完整 commit 标注。仅识别 src/ 下以 .c 或 .h 结尾、冒号后标明行号的引用。范围引用仅核对首行。没有明确版本或存在多条不同版本标注的文章不参与比较。版本标注本身仍需核实。

同一位置文本变化时，只有上下三行在两版中均能唯一定位才给出迁移候选，其余列为人工复核或缺失。每篇文章内的相同引用只统计一次。优先展示可定位数量多的稿件。旧版本文章可以继续使用原行号，报告不会直接改稿或发布。

输出在 artifacts/editorial 下按人物和内容摘要隔离。请在副本上批注，重新生成时会检查原报告一致性。素材不变时复用同一目录。运行以下命令验证合成样例。

```sh
python3 -m unittest discover -s test -p test_editorial.py
```
