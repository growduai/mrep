# AIP 工作区与服务配置

AIP 按命令行 --workspace、环境变量 AIP_WORKSPACE、当前目录的顺序确定工作区。建议用户各自使用独立目录。首次初始化参考[人物形象训练](../manual/portrait.md)。

```bash
export AIP_WORKSPACE="$HOME/aip-teacher"
aip workspace status
aip provider list
aip provider capabilities --channel image
aip presentation studio Teacher doctor
```

## 服务与配方

- 使用 aip provider add 注册服务。语音合成模型写入配方 model，具体说话人写入 voice_id。不要把音色名当作 TTS 模型。
- 配方中的 provider 引用工作区配置 ID。已有样本可选本地导入。生成前核对模型、提示词、参考素材与授权，避免将人格中的私密内容发往外部。
- 图片与视频引用的角色需要已确认，并且服务支持对应引用。更换主图后检查标识和视频所依赖的摘要。
- 通过 aip capability list 检查已安装能力。安装、授权、启用分别执行。按[标准包指南](../package/native-guide.md)核对扩展文件与运行依赖。

## 数据与恢复

工作区模型配置可能含明文凭据，请限制目录访问并妥善保管备份。外部配方、分层源图、原始录音另行备份。更换机器时先在独立目录恢复，重新核对服务授权、依赖与人物提交，再恢复任务。交付包不能替代工作区备份。

详细配置、导入与调优示例见[制作手册](../manual/003-数字人制作与迭代.md)。
