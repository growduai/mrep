# AIP 验收指南

在工作台根目录运行。AIP 和 AIV 指向本机原生可执行文件，CLIP 指向含音轨的测试 MP4，FONT 指向可显示中文的字体。使用独立的临时工作区，避免把个人资料、密钥或真实账户放入自动化测试。

```bash
python3 test/check_kernel_boundary.py
python3 test/check_provider_wizard.py "$AIP" "$CLIP"
python3 test/check_studio.py "$AIP" "$CLIP"
python3 test/check_narration.py "$AIP" "$CLIP" "$AIV"
python3 test/check_production.py "$AIP" "$AIV" "$CLIP" "$FONT"
```

| 阶段 | 核对内容 |
| 边界门禁 | 内核层不出现业务名词与具体能力 ID；`src/app` 命中列入偏差台账 D1–D8 |
|---|---|
| 向导 | 配置脱敏、取消发送、恢复预览和服务切换 |
| Studio | 候选切换、跨人物隔离、缺少人格时拒绝打包、拒绝覆盖、逐文件摘要 |
| 人工形象审核 | 同时查看透明边缘、五官、铭牌方向和小图辨识度，对照定稿图与解压后的主图 |
| 口播 | 人工确认脚本摘要，验证候选复用、退回、试听、录音一致性 |
| 视频 | 在同一人物版本下检查来源、分镜、品牌片头片尾、字幕、音画同步与导出 |
| 恢复 | 中断后核对当前人物和任务版本。不得跳审、重复外发或串用其他人物的素材 |

测试目录中的固定输入用于回归对比。测试通过后仍要人工验收真实声音和画面。安装包检查见[出包说明](../package/README.md)。
