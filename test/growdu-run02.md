# growdu 第二轮业务验证

本轮通过 AIF 浏览器界面执行，使用 AIP e0caa69 和 AIF 5ac58f0 加本轮工作区改动，模型配置为 minimax。沿用首轮隔离工作区。人工指定文章和两份源码，结果按人工辅助计。未修改博客，未发布。

## 引用复核

选择知识库 insert_data.md（insert-data.dbd6，修订 1），比较 PostgreSQL 的 src/backend/access/heap/heapam.c。原版 REL_18_7 为 f5c41f6681c910b3f69951bf6fb97c6d74605d25，对照版 REL_18_STABLE 为 fc1dbe144d265f61bab632b1ea8aec598f68780a。复跑时按提交取文件，避免分支移动。

- 首轮错误的统计规划已被拦截。缺少适用能力时仍需人选择复核入口。
- 首次比对漏掉表格内两处引用。改用原文修订后共找到 12 个不同首行，独立核对一致。
- 9 处三行上下文在两版均唯一，位置有变化。2142、2148、2172 需要人工核对。没有验证范围终点和函数行为。
- 第一次模型建议直接更新行号。补充编辑目的后，选择保留原版本再次审稿，模型建议保留行号并注明待核对项。版本来源仍由人确认。

## 普通对话复测

首次分页读取成功，但旧 md@1 文档块漏掉表格，导致模型误报文末清单缺失，见 natural.txt。修复后，对话只读视图从保存的原文重新解析，保留原修订块。增加版本、末条和编号核对要求后，模型依次读取偏移 0、11647、22516，准确摘出版本和末条，发现第 3 步小标题缺失，见 legacy.txt。

模型两次列出无关 demo 工程目录，且怀疑文末引用过时。独立在上述原版提交执行 `git grep -n '^ExecConstraints(' f5c41f6681c910b3f69951bf6fb97c6d74605d25 -- src/backend/executor`，确认定义就在 execMain.c:2000。保留此引用。普通对话尚不能独立完成事实核验。

## 回归与证据

AIP 243 项通过，3 项默认跳过。AIF 20 项通过，前端构建通过。内核契约、依赖图、负向控制和业务边界检查通过。

本机记录位于 artifacts/growdu-validation/run02，含 verify.py、guard.png、local.json、initial-review.json、report.json 和 result.png。报告包含原文及源码摘录，未纳入仓库。
