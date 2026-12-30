# growdu 首轮真实验证记录

[计划](growdu.md) · 本机证据保存在 `artifacts/growdu-validation/run01/`，不入库。

本轮使用 AIP 329bcab、AIF 94ae0a4 和博客 6d16fd2。隔离工作区复制自 growdu 本机数据，未写回原库。AIF 使用当前代码构建，浏览器通过本机工作台操作，模型为 MiniMax-M3.1-Flash。未授权发布。未设置独立费用额度，未取得实际计费数据。

## 身份与知识

AIP 人物完整性自检通过，加载了已发布人格，内容偏重视觉形象，未验证写作风格。原有 10 篇文档均能按摘要追溯到 PostgreSQL 母稿。通过 AIF 手工补充 4 篇，故属于人工准备的样本。AIF 成长页搜索以下词，逐一核对结果来源，命中数为界面显示片段数，最多 20 条。

| 栏目 | 文档 | 查询 | 片段 |
|---|---|---|---|
| PostgreSQL | pgsql_main_structure.md | PostmasterMain | 13 |
| Linux | vlan使用指北.md | vlan | 18 |
| Redis | 03-zmalloc与内存记账.md | zmalloc | 20 |
| Nginx | 11-upstream与轮询.md | upstream | 20 |
| PostgreSQL | insert_data.md | heap_insert | 19 |

另一人物查询 zmalloc 为零条，按编号读取 growdu 文档返回 E_DOCUMENT_MISSING。AIF 中确认的测试偏好在另一人物长期记忆列表不可见。第一次自动清理未确认停用弹窗，复测时停用该偏好并退回重复候选，测试标记剩余零条。此项只覆盖界面可见性，未测跨人物模型召回。

## 指定任务

AIF 提交复核 insert data 的目标。AIP 保存了待确认目标，编号末尾 5e25470c。两个操作为 stats.words_unique_digits_maxlen 和 text.frequency。均无法对照源码、提供版本证据或给出修改建议。规划失败，未批准执行，动作数和交付物均为零。AIP 扩展列表为空，基础知识检索可用。此结果不能证明已完成文章复核。

## 对照验证和结论

- 同一模型的 /work research 请求在 180 秒后由 AIP 返回 E_TIMEOUT。请求期间 CLI 查询目标出现 E_BUSY，结束后恢复，未新增目标。
- AIF 普通对话识别了 insert_data.md 对应的文档编号。运行编号末尾 9fd5b3f1 达到工具轮次上限，未给出结论。不能据此断言模型读完了全文。
- 本轮人工指定文章，不能计入自主选题。第一阶段身份、检索和界面隔离抽查通过。真实复核任务未通过，尚未开展独立选题盲测或连续运行。
- 下一次复测先让 AIP 在没有适用能力时明确报告缺口，核查工具循环、超时和只读查询阻塞，再安装并授权可核对指定版本源码的能力。保留本次失败目标，不执行统计计划。
