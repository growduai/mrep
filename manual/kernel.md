# 内核 V1 稳定化候选验收

本轮发布通道为 alpha。接口的兼容要求见 [V1 约定](../repo/aip/docs/kernel-v1.md)。候选包依赖 Rust 1.89 或更高版本提供的文件锁 API，构建使用稳定工具链。

## 升级与恢复

1. 停止工作进程，保留原程序，备份工作区和独立安装的插件目录，保护备份内的配置与凭据。
2. 在独立副本上打开工作区。迁移 0037 新增插件入口摘要，0038 新增调度游标和运行计数。已安装的旧插件在明确升级时才绑定入口。新装和升级会核对入口，不能据此判断安装来源是否可信。
3. 检查人物、插件授权、历史任务和调度轮次。恢复时先在预览库迁移并检查 SQLite、外键及目标记录，再切换文件。切换前写入 .restore-pending，期间不要中断。若切换中途失败，停止其他进程，保留预览目录、日志与 backups/pre-restore-*。先使用同一版本重新打开工作区，程序按日志继续切换。若无法续做，使用原程序在新目录恢复升级前的完整备份。不要用旧程序直接打开已经升级的数据库。
4. 同一工作区同一任务并发运行会返回 E_BUSY。等待原执行结束后核对状态。若结果未知，先核对回执和外部实际状态，再决定确认或重置。插件升级核对制作记录更新数量，不一致时事务回滚。
5. 按[调度说明](goals.md)重启工作进程，比较 health 计数。当前工作进程在前台运行，异常退出需重启或由系统服务管理器接管。

## 验证入口

```sh
python3 repo/aip/tests/contract_guard.py
python3 test/check_kernel_boundary.py
AIP_STRESS_ROUNDS=8 cargo test --workspace --locked --manifest-path repo/aip/Cargo.toml --target-dir artifacts/package-target
cargo test --locked --manifest-path repo/aif/Cargo.toml --target-dir artifacts/package-target
python3 test/check_goals.py artifacts/package-target/debug/aip
```

最后一项使用临时工作区，第一轮完成后强制停止测试进程，重启后检查第二轮交付、人物隔离与回执。可追加秒数观察空闲轮询。持续生产负载、磁盘耗尽及跨平台隔离需要独立验收。

## 稳定版前仍需验证的事项

- 内置业务与审核仍保留兼容适配。新增业务关键词会触发检查，已登记的存量条目见 [基线](../test/builtin-boundary.json)。
- 备份恢复的跨文件切换仍需断电和空间耗尽演练。入口摘要不覆盖插件的全部附属资源。
- 兼容运行模式不强制隔离文件与网络。只安装可信插件。Windows 严格隔离尚不支持。
- 需要跨平台实机结果、持续负载下的资源趋势、任务公平性及长时间故障恢复记录，才能决定稳定发布。

## 文件任务提交异常

当 staging/dispatch 存在任务标记时，重新打开工作区会跳过仍持锁的提交。任务已入库时清除标记，未入库时将暂存目录移入 staging/aborted。核对任务和输入来源后再决定是否保留隔离文件。这个过程不会自动重放插件。
