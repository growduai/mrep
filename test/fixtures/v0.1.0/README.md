# v0.1.0 M0 基线夹具

这里保存 v0.1.0 发布包摘要和中性流程期望。夹具只描述数学示例，不包含真实用户资料、录音、账号、平台链接或可识别内容。发布摘要来自公开 GitHub Release 的 `SHA256SUMS` 与资产元数据。

`scenarios.json` 是文档交付、暂停恢复、口播审核门和进度回退的输入与期望结果。`test/test_m0_baseline.py` 校验基线结构、摘要格式和夹具完整性；`test/test_console.py` 与 `test/test_person_handoff.py` 用临时目录执行实际流程。

本机 `artifacts/` 中可能存在重建后的本地包，其哈希可与公开发布包不同。以本文件记录的公开 Release 哈希为准。
