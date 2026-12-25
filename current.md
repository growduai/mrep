# AIP 工作台

[产品手册](manual/README.md) · [形象训练](manual/portrait.md) · [设计](docs/README.md) · [开发计划](docs/010-v0.2.0开发计划.md) · [验收](test/README.md)

## 数字人制作


形象迭代新增 portrait-recipe 和 portrait-compare，见[八步操作](manual/portrait.md)。独立工作区 artifacts/portrait-8gh6yywu 已验证本地双候选、对照、定稿和导出主图一致。沿用 Growdu 无铭牌和有铭牌素材，未调用图片服务，未训练模型权重。macOS 本地试用构建放在同目录，未替换固定版本安装包。

当前主线是将 AIM 全部能力迁入 AIP。先验收单一 Person 的人格、声音、图片、视频。L01-03 保留为有声分镜预览，未发布。

AIP 新增 [presentation bundle](repo/aip/docs/studio.md)，本地 release 构建已通过 Studio 和口播离线回归。独立验收工作区 artifacts/growdu-g3pr3o99/ws，提交 sha256:135d6d564580919a8a365a8069df627664223a65dee9aa8f7637f8f6b9cedbb0。[Growdu 样例包](artifacts/growdu-g3pr3o99/Growdu.zip) 已核对摘要和解码。复用旧人格、形象、头像作为标识、品牌片头片尾及 L01-03 本地降速样音。未更改原任务绑定。尚未同步已打包的安装版。


## 下一步

- 按[开发计划](docs/010-v0.2.0开发计划.md)逐项迁移声音、图片和品牌视频工具，验证同一人物从新建到品牌成片的完整过程。
- AIP 0.2.0-alpha.1 的 macOS arm64 与 Linux x86_64 核心包、标准包均已通过本地解压验收，Linux 采用 Docker。见[预发布说明](package/alpha.md)。
- L01-03 已导入约 1.25 倍语速的本地降速录音，十句字幕对齐。有声分镜不含人物和品牌，不能登记为正式交付。保留原任务与审核来源。
- 独立验证中文字体、扩展授权和失败恢复。分发需要单独授权。
