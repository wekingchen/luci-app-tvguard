# TVGuard 当前技术架构与安全约束（v0.1.18-r3）

## 模块关系

```text
电视 IPv4 流量 -> 平台防火墙适配器 -> tvguardctl / tvguardd -> 计时、额度、gate
电视助手 -> LAN CGI -> Agent Bridge / fusion / billing hint -> 核心策略
LuCI 五页 -> RPC 白名单 / 专用 wrapper -> 控制器、绑定、配对、备份、独立远程
家长手机 -> 私有 LAN HTTP 或 HTTPS Tunnel -> 独立 uhttpd/CGI -> 受限模式和奖励
```

| 源码/组件 | 责任 |
| --- | --- |
| `root/usr/libexec/tvguardctl`、`tvguardd` | 唯一控制器状态、儿童累计、奖励、时段、策略、同步；写操作共用控制锁 |
| `tvguard-device`、`tvguard-fw*`、`tvguard-isolation-audit*` | 绑定及平台防火墙适配、隔离审计；fw4 自有表，fw3 自有 raw 规则 |
| `tvguard-data`、`tvguard-retention`、`tvguard-portable` / `portable.lua` | 持久化、预算限制、配置同步、备份/事务回滚 |
| `bridge/root/` | LAN 接收、Agent 配对、上下文融合/学习与窄计费提示，不直接改额度或 gate |
| `htdocs/luci-static/resources/view/tvguard/` | 概览、设置、家长遥控、远程访问、备份恢复 |
| `root/usr/share/tvguard-remote/www/`、`tvguard-remote-*` | 独立 Web App、认证、管理员设备维护、自恢复 |
| `tvguard-tunnel*` | 受所有权限制的 cloudflared 容器，不直接管理 Docker 主机 |
| `profiles/n1/` | N1 存储、fw3 兼容、生命周期等显式覆盖；x86 默认 root |
| `native/`、Makefile、`ipkg/`、`scripts/` | 原生固件及普通 IPK 同源打包 |
| `tvguard-agent/` | Android 6+ 轻量助手，固定 Release 签名 |

## 数据和配置

- N1 持久核心 `/mnt/mmcblk2p4/tvguard`，兼容路径 `/etc/tvguard`，另有同卷 tvguard-remote 与 tvguard-cloudflared；x86 使用真正持久的根/overlay 下 `/etc/tvguard`，remote/cloudflared 为子目录。持久存储不可用不得创建伪持久秘密；观察/运行时可按既定策略降级 RAM。
- `/etc/config/tvguard` 是 UCI 配置；默认工作日 60、周末 120、奖励上限 120 分钟、允许时段 08:00–21:00、静默 60 秒、Bark 关闭、控制和管理员授权均关闭。迁移不能覆盖目标网络绑定。
- controller 互斥锁在 `/var/run/tvguard.lock`，存储脚本使用独立 writer flock、同目录唯一临时文件/完整性校验/原子替换；锁获取顺序不得反转。只读状态不应等待存储写锁。
- `portable.lua` 使用 Lua 5.1 版本化长度界定、SHA256、白名单、受限分块与目标持久快照；非通用归档提取。允许项、敏感项、恢复范围和合法路径必须显式验证。r3 名称按完整授权摘要加入可选敏感字段；旧备份缺项不删除目标已有名称。导入、撤销及中断恢复保持正式控制关闭。禁止恢复旧生效开关、浏览器 Cookie、远程 Token 或旧网络设置。
- 运行态上报、网络诊断/短环在 `/var/run`，持久追加预算和保留策略限制增长；系统升级配置叠加与便携备份是不同机制。Docker 数据目录由 OpenWrt 管理，TVGuard 不自动格式化、迁移或修改。

## 控制与识别不变量

儿童累计与页面分类解耦；home-only/严格当前暂停/严格 nonplaying 可免计，历史 hold、未知与重叠保守计时，不将低码播放误免。Agent 永远只是证据；电视无 helper 时核心仍可独立运行。儿童时间、家长模式、锁定、奖励以及 gate 由核心决定，不因一个 Agent ACK 或页面渲染改变。

正式控制需要管理员显式 UCI 授权及隔离审计通过，再由 LuCI 控制或允许的 controller 操作开启。默认无页面内解锁入口。兼容自检前保持三个安全开关关闭（fw3 要求三项，fw4 要求控制及授权关闭）；不得为测试删除代理规则或生产数据。

fw3 仅写自身 raw 规则，fw4 仅写自有 IPv4 nft 表，匹配目标设备和入接口。禁止改 NAT、mangle、filter、代理服务、MARK/TPROXY/REDIRECT/DNAT/SNAT、路由策略或全局 firewall reload。IPv6 未纳入控制；流量绕行及 offload 不可当成正常。修改 binding 前关闭双开关，失败不扩大范围。

独立家长 HTTP 默认只监听 localhost，LAN 手动启用且限私有 IP；CGI 最小状态、严格 Origin/Referer/Host 与有界 payload、一度配对、Cookie 受限路径、代际与撤销。Android PAIR1 只对受管电视和管理员短窗口授权。两个配对体系不同。公网只发布家长遥控端口，不暴露管理面。Tunnel、Bark、外部凭据均不得自动传播或日志泄露。

## 演进

阅读[开发交接](DEVELOPMENT_HANDOFF.md)、[验收](TESTING.md)及[历史归档](ARCHIVE.md)的设计决策。旧 N1 固定地址、N1-only 术语、早期 Shadow-only 假设均不是当前平台或能力规范。
