# growdu 第三轮业务验证

沿用第二轮的 AIP、AIF 工作区及文章修订。通过 AIF 为 growdu 绑定本地 PostgreSQL 仓库和 REL_18_7 的完整提交，在工作页核对源码表，再通过普通对话请 MiniMax 复核指定章节。人工提供文章编号和修订，未指定工具或待核函数。

首次对话正确保留 ExecConstraints 的行号，但混合统计了两个章节。增加 Markdown 表格解析、章节过滤和分组计数后，用相同问题复测。模型先尝试“源码入口表”，未找到后继续分页阅读，自行改用实际标题“源码入口”，调用 document.verify_sources 成功。

- 源码入口 14 项中，同名匹配 12 项。执行器主循环第 1676 行和 table AM 抽象第 1367 行是描述性标签，仍需核实语义。
- ExecConstraints 在 src/backend/executor/execMain.c 第 2000 行出现，保留原行号。
- 正文的九个插入阶段单列，未计入上述 14 项。通过 Git 独立读回两表 23 行，与报告一致。

本轮仅验证指定文档的引用核对。仓库和提交由人绑定，未验证自主选题、语义正确性或独立交稿。没有修改博客或发布。AIP 244 项通过，3 项跳过，AIF 20 项通过，前端构建通过。

本机 artifacts/growdu-validation/run03 中的 initial.txt 与 natural.txt 保存前后对话，sources.json 和 audit.png 保存工作页结果。
