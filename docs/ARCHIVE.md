# 历史材料与归档索引

文档于 v0.1.18-r3 发布后进行全面梳理。下列旧文档包含当时的命令、版本、实测证据与失败原因。**不再作为当前操作指南**；当前入口为 [README](../README.md)、[开发交接](DEVELOPMENT_HANDOFF.md) 与 [当前验收](TESTING.md)。所有历史原文已在不可变的 r3 发布提交 `5c3fa3e33d073f8293a1ebaa5dde266e95202c0c` 保留，可直接打开，不必维护另一份重复长文档。

| 历史快照（只读） | 内容 | 现行入口 |
| --- | --- | --- |
| [README.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/README.md) | 旧 README 历史版本长说明 | [当前首页](../README.md) |
| [bridge/README.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/bridge/README.md) | Bridge 0.2.1–0.2.8-r4 真实反例与开发记录 | [Bridge 当前指南](../bridge/README.md) |
| [docs/CALIBRATION.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/CALIBRATION.md) | 早期 Shadow/Adaptive、v3/v4/v5 结构与阈值试验 | [当前学习与诊断](CALIBRATION.md) |
| [docs/DESIGN.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/DESIGN.md) | v0.1 逐阶段技术设计与 N1 测量 | [当前设计](DESIGN.md) |
| [docs/DEVICE_BINDING.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/DEVICE_BINDING.md) | 0.1.17-r2/r3/r4 的 N1 与 x86 QEMU 验收 | [设备绑定](DEVICE_BINDING.md) |
| [docs/FINAL_STABILITY_REVIEW.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/FINAL_STABILITY_REVIEW.md) | 2026-11-18 N1 r16 稳定性验收 | [当前测试与验收](TESTING.md) |
| [docs/IPHONE_SINGLE_ENTRY.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/IPHONE_SINGLE_ENTRY.md) | 过去 N1 固定地址及快捷指令说明 | [iPhone 单入口](IPHONE_SINGLE_ENTRY.md) |
| [docs/LUCI_UI_STANDARD.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/LUCI_UI_STANDARD.md) | 早期四页视觉规范与 r20/r21 交接 | [五页与 PWA 标准](LUCI_UI_STANDARD.md) |
| [docs/MULTI_APP_GENERALIZATION.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/MULTI_APP_GENERALIZATION.md) | r5–r11 多 App 细分实验与 2026-11-16 真机证据 | [当前多 App 回归](MULTI_APP_GENERALIZATION.md) |
| [docs/NATIVE_OPENWRT_PACKAGE.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/NATIVE_OPENWRT_PACKAGE.md) | 旧 N1 原生固件初始化流程 | [双平台原生集成](NATIVE_OPENWRT_PACKAGE.md) |
| [docs/PARENT_REMOTE.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/PARENT_REMOTE.md) | r16 名称与 r25/r26 冷启动和 watchdog 的历史开发记录 | [家长遥控](PARENT_REMOTE.md) |
| [docs/PWA_IOS_LAYOUT.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/PWA_IOS_LAYOUT.md) | r17–r22 iPhone Web App 顶部安全区、缓存和文案历史 | [视觉标准](LUCI_UI_STANDARD.md) |
| [docs/REMOTE_ACCESS.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/REMOTE_ACCESS.md) | r23 HTTP/2 对照、r24 本地镜像更新的历史记录 | [远程访问](REMOTE_ACCESS.md) |
| [docs/REMOTE_ACCESS_AUDIT_2026-11-18.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/REMOTE_ACCESS_AUDIT_2026-11-18.md) | 未合并 PR #13 时期的安全审计（当时 Access 被列为阻断项，不是现行部署政策） | [当前远程安全边界](REMOTE_ACCESS.md) |
| [docs/TESTING.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/TESTING.md) | v0.1–v0.1.13 长篇原始 N1 联调、失败证据和特定历史包哈希 | [当前验收](TESTING.md) |
| [docs/X86_64.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/docs/X86_64.md) | 0.1.17-r4 初代 x86 候选的存储、网络和验证 | [x86 当前说明](X86_64.md) |
| [tvguard-agent/ACCEPTANCE.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/tvguard-agent/ACCEPTANCE.md) | 2026-11-12 Agent 阶段验收边界 | [当前助手验收](../tvguard-agent/ACCEPTANCE.md) |
| [tvguard-agent/README.md](https://github.com/wekingchen/luci-app-tvguard/blob/5c3fa3e33d073f8293a1ebaa5dde266e95202c0c/tvguard-agent/README.md) | 0.1.1–0.2.8 JobScheduler 保活等逐阶段证据与旧安装说明 | [助手当前指南](../tvguard-agent/README.md) |

早期单独的 FINAL_STABILITY_REVIEW、REMOTE_ACCESS_AUDIT_2026-11-18 与 PWA_IOS_LAYOUT 不再是活跃文档，信息已分别纳入 TESTING、REMOTE_ACCESS 及 LUCI_UI_STANDARD。Git 原始内容保留于上表；旧 Release 说明仍原位，不重新编写历史。

## 保留 Release 说明

- [v0.1.16-r27 稳定版交付及验收](RELEASE_0.1.16.md)
- [v0.1.18-r2 预发行说明](RELEASE_0.1.18-r2.md)
- [v0.1.18-r3 预发行说明](RELEASE_0.1.18-r3.md)

旧记录中出现已过时的 N1 固定地址、未完成任务、旧软件包、当时计划启用的 Access 或 Shadow-only 策略，都只应按记录日期和版本解读。不得拿旧阈值、旧下载命令、旧状态作为现在的操作依据。
