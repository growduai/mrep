# 数字人自主工作

在已初始化的工作区里，用已有数字人 Alice 处理一个本地文件。命令行使用 `aip goal --person Alice`。目标由 JSON 定义，规划器读取交付条件和插件清单，标题不会自动转成业务规则。

## 跑通一次统计

将以下内容保存为 goal.json，另建 input.txt，写入 `one two three`。

```json
{
  "objective": "统计以空白分隔的词数",
  "targets": [{"kind":"document","operation":"text.word_count","json_keys":["words"]}],
  "max_actions": 4,
  "max_retries": 1
}
```

```sh
aip goal --person Alice create goal.json input.txt
# 将上一步输出的 id 填到这里
ID='目标编号'
aip goal --person Alice run "$ID"
```

看返回的 status。completed 表示验收通过，打开 evidence 中 deliverable 为 true 的文件，本例应看到 words 等于 3。blocked 时检查 reason 与 candidates。waiting 时先处理 task_id 对应的任务审批，再运行同一目标。

缺少 text.word_count 或 text.frequency 时，run 可以用 Python 模板生成目录并运行固定样例。前者按空白计数，后者按空白切分并忽略大小写，均不做中文分词。检查候选的 path、清单、入口代码和文件摘要，确认可信后执行以下命令。安装后保留该目录。已有同名插件时先检查授权和版本。

```sh
aip capability install '替换为候选目录的实际路径'
aip capability grant local-word-count input.read
aip capability grant local-word-count output.write
aip capability enable local-word-count
aip capability person Alice load local-word-count
aip goal --person Alice resume "$ID"
aip goal --person Alice run "$ID"
```

## 规划与验收

- 单个输入不超过 8 MiB，初始类型为 document。支持 1 到 16 个交付目标。限制为已加载、已授权的本地文件操作，排除账号操作和外部发布。请仅安装可信插件。
- 用 plan、step、verify 加目标编号逐步操作。plan 按类型找最短路径。providers 为可选的有序插件白名单。相同优先级参考同一人物、同一插件清单和操作的验收记录。experience 显示通过与拒绝次数。
- 通过回执核对产物类型、非空和摘要。可选 min_bytes、contains 字符串数组、json_keys 顶层非空值字段数组和 options 对象。字段存在不保证业务结果正确。
- 每轮 max_actions 默认为 16，最多 100。max_retries 默认为 0，最多 10。发生明确失败时可排除失败的插件和操作，保留通过验收的步骤。没有其他路径时会阻塞。可选 deadline 为 Unix 秒，限制新行动开始时间。
- list 查看全部目标。show 和 history 加编号查看状态与历史。pause、resume、cancel 控制后续推进。取消不会撤销已执行的操作。输入摘要变化后需重新创建目标。

## 周期工作

给尚未执行的新目标设置轮次。第一轮立即到期，后续各轮从上一轮验收完成时计算间隔，输入摘要与截止时间沿用原值。

```sh
aip goal --person Alice schedule "$ID" --every 3600 --runs 3
aip goal --person Alice worker --poll 10
```

间隔单位为秒，总轮数为 1 到 365。worker 在前台按人物轮询，Ctrl+C 退出，再次启动可续跑。也可用 tick 单次推进，每个到期目标每次最多新建一个任务。目标命令共享工作区维护锁，不同人物最多占用四个目标运行槽位，同一人物的写操作互斥。查询不占槽位。遇到 E_BUSY 等待当前操作结束再试。旧轮次证据保存在 history 中。

## 多人物轮转与诊断

```sh
aip goal --person Alice worker --also Bob --poll 5 --batch 2
aip goal --person Alice health
```

每轮选择一位人物，最多检查 batch 个到期目标，取值 1 到 64，默认 1。人物按名称排序后轮转。同一人物的游标保存在工作区，重启后接续。tick 仍会遍历该人物的全部到期目标。

health 返回上次轮询时间 last_poll（Unix 秒）、轮询次数 polls、状态有变化的目标累计数 advanced 和单目标调度异常数 errors。blocked 或 failed 属于业务状态，需另看 show 和 history。轮询时间不再变化时，检查进程、人物状态和工作区锁。

同一人物的同一插件操作连续三次执行失败或返回可重试错误，且都在最近 60 秒内时，规划器暂时跳过它。窗口过去可再次选用。已阻塞的目标需要 resume。审批未完成或外部执行结果不明时，先核对原任务。

## 在对话中安排工作

先选用能按要求返回 JSON 的对话模型。默认 mock 只适合演示控制指令。用一次消息提交以下两行，首行是目标，后面为原文。

```text
/work plan 统计词数和词频，分别交付两份结果
red blue red
```

模型最多提出八项有序交付物，默认读取原文。可用 input_from 引用一个已验收的前序产物，下标从 0 开始。例如第二项设置 `"input_from":0` 就会处理第一项的输出。执行时核验输入摘要。返回的 goal 是编号。确认 targets 后发送 `/work run 编号`。对话记录会保存输入，原文另存于人物的 work-inputs 目录。规划请求包含目标、操作名、已发布人格与审核记忆摘录及历史操作组合。原文不直接放入规划请求。使用 `/work research` 替换 plan 会额外检索最多三条人物资料摘录。使用远端模型前请确认这些信息可以发送。

| 指令 | 效果 |
|---|---|
| `/work inbox` | 查看最近 50 项待开始、待审或异常的目标 |
| `/work status 编号` | 查看状态、证据及候选目录 |
| `/work pause 编号`、`/work resume 编号`、`/work cancel 编号` | 暂停、恢复或取消 |
| `/work reflect 编号` | 将目标与最近事件摘要交给对话模型复盘，返回建议，不执行新动作 |
| `/work lessons` | 查看本人已完成目标中的操作组合和来源 |
| `/work schedule 编号 3600 3` | 对尚未执行的新目标授权执行三轮，轮间隔一小时 |

周期任务仍需启动 worker 或调用 tick。若因缺少可用路径停下且尚未派发当前任务，后续轮询会重新规划。新授权的替代插件也可满足目标，仍遵守提供者限制。其他阻塞仍需人工处理。

统计插件可用 stats.words_unique_digits_maxlen 的有序非空子集组合，共 15 种。words 按空白计数，unique 区分大小写，digits 统计 ASCII 数字，maxlen 取最长词字符数。生成器只组合内置表达式，产物先用样例测试再等待人工审核。统计直出结果另按原文复核，非 ASCII 词频仅核对总数与计数格式。其他交付依赖清单、摘要和指定条件。

## 编程草稿与经验反馈

发送 `/work code demo 编写一个统计标准输入行数的程序`，在当前人物的 code/demo/main.py 创建草稿。需要能直接返回 Python 源码的模型，最多生成三次，失败时把语法诊断交给模型修正。已有文件不会覆盖。通过语法检查后保存，程序不会自动运行，仍需审查和功能测试。

对已完成的目标发送 `/work useful 编号` 或 `/work unhelpful 编号`。重复评价只取该目标最后一次。用 `/work lessons` 查看当前人物最近更新的 100 个已完成目标中，按操作序列与输入依赖合并的经验。好评加一，差评减一，总分为负的组合不进入规划参考。其余按质量、反馈分和验收目标数降序取前五组。质量分为（首次通过数 + 好评数 + 1）除以（已完成数 + 已评价数 + 2），换算成整数百分比。仅统计完成的目标，不能代表整体任务成功率。反馈不会修改模型权重或授予权限。

## 小型 Python 项目

1. 发送 `/work project demo 实现整数求和并编写单元测试`。项目名使用 ASCII 字母、数字或下划线。生成 2 到 8 个平铺的 Python 文件，含 main.py 和 test_ 开头的测试。模型返回的 JSON 至多 32 KiB。
2. 查看源码后，运行 `aip code --person Alice demo --confirm 快照摘要`。用实际人物和返回的 snapshot 替换示例值。测试使用隔离快照，诊断按摘要保存在人物目录 test-reports 下。
3. 若测试失败，发送 `/work repair fixed demo`。若需改需求，发送 `/work revise next demo 支持负数`。两者都创建新项目，保留原测试。新快照需要再次审查和确认。使用远端模型时，修订会发送整个项目源码，修复还会发送测试诊断。

## 任务决策和主动工作

- `/work estimate 编号` 只读预览可用路径、预计行动数和剩余额度。未估算费用和耗时。
- 对已有两项同类交付的计划，后续目标可设置 `"input_from":0,"fallback":{"below_bytes":100,"from":1}`。第一项不足 100 字节时读取第二项。两项都需通过验收。
- `/work after 后续编号 前置编号` 为新目标设置一次触发。前置目标完成后由 worker 或 tick 推进，后续目标沿用自己的输入。前置目标取消时，可在待办中查看并处理。
- `/work deadline 编号 Unix秒` 设置或提前未来截止时间。`/work agenda` 列出最多 50 项需要关注的目标，包括逾期、前置取消、受阻、24 小时内到期和未安排的工作。查看建议不会启动任务。
