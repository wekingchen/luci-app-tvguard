# TVGuard 设备绑定与换网

现有 N1 和 x86 的绑定入口均为 LuCI「服务 → 电视时间管理 → 设置 → 电视设备绑定」，不是按视频 App 绑定。绑定目标必须是实际经本机的直连电视，切换绑定前关闭正式控制及管理员授权。

1. 唤醒电视，从路由器设备列表/电视网络设置核对真实 MAC 与 IPv4。刷新 LuCI 发现列表，选择电视所在 LAN 接口。
2. 推荐在保留真实源 MAC 的同一二层网络选择 **MAC 绑定**；若拓扑不满足条件，则用唯一、保留的固定 IPv4。不要绑上级网关、AP 或另一设备；有线/无线可能有不同的电视 MAC。
3. 校验并应用绑定；MAC 需要唯一活动邻居，新绑定不能仅凭 STALE 或 DHCP 租约确认。固定 IP 应确保不会被他人复用。若设备未出现，先让电视产生网络流量并刷新。
4. MAC 模式自动识别直连 IPv4 变化，UCI 的 ip 可保留首次绑定值，当前地址使用 `/usr/libexec/tvguard-device current`。不要只因配置 IP 未更新就重新绑定。若邻居冲突或 MAC 模块缺失，排查实际网络，不自动退回固定 IP。
5. **路由器换 IP 与电视换 IP 是两件事**：只改变电视地址通常无需改助手的接收端；换网关时将电视助手接收端地址改为新路由器 LAN IP，使用设置页的 120 秒电视助手配对窗口。不要用家长手机配对码。

换机的数据迁移请用[备份与恢复](PORTABLE_BACKUP.md)，目标机的接口和电视绑定始终保留。不要让旧、新网关同时控制同一台电视。

## 验收与诊断

```sh
/usr/libexec/tvguard-device current
/usr/libexec/tvguard-data status
/usr/libexec/tvguard-isolation-audit
/usr/libexec/tvguard-fw inspect
/usr/libexec/tvguard-status status
/usr/libexec/tvguard-agent-bridge-report status
```

兼容性检查 `/usr/libexec/tvguard-compat-check` 建议在正式控制、授权和实验观测三项均关闭时运行（fw3 为必需条件；fw4 要求控制与授权关闭）；会同步 TVGuard 自身规则，不是纯只读命令。审计必须为 `ok`，观察模式 gate 为 `allowed`。测试首页、低码播放、暂停、恢复、换 IP、旧地址不误计及重启；管理员解锁和开启正式控制前确认可恢复访问。

IPv4、入口保留电视 MAC、实际经过本机是控制前提。IPv6 提示不是 IPv6 封禁能力。MAC 模式下实验性回程观测关闭；fw4 流量卸载/flowtable 拒绝情形见 [x86 说明](X86_64.md)。

2026-12-23 N1 实测 MAC 换 IP、播放暂停恢复、正式阻断、家长放行与重启；x86 QEMU 验证过真实 IPv4 转发和防火墙重载。历史 r2/r3/r4 证据见[归档索引](ARCHIVE.md)，当前 r3 发布门禁见[测试](TESTING.md)。不能把该历史 N1 验收直接视作新家用 x86 计时已验收。
