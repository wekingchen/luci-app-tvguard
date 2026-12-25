# TVGuard Agent Bridge · 0.2.8-r4

Bridge 与电视助手不是同一版本。电视 APK 当前 0.3.8；路由器 Bridge 0.2.8-r4 自 v0.1.14 起随主 LuCI IPK/原生固件安装。独立旧 Bridge 仅用于 v0.1.13 历史回退，**不要另装、预卸或把旧包覆盖在当前主包上**。主包通过 Conflicts/Replaces/Provides 接管旧组件。

## 链路

- 电视 POST 局域网 uhttpd `/cgi-bin/tvguard-agent`（TVG1–TVG5 协议）。校验 `tvguard-device authorize` 的电视地址及设置的接口/MAC，校验配对 key（32 个小写十六进制字符）。请求长度最大 1536、单行最大 1024；未知字段/版本拒绝。
- 配对是管理员开启 120 秒单次窗口，成功由受管电视领取 key。主包升级保留现有 key；新地址配对参见[助手指南](../tvguard-agent/README.md)。明文 LAN HTTP 不抵抗局域网主动攻击，不能当作公网认证。
- 最新报告在 `/var/run/tvguard-agent-bridge/latest`，短时历史/融合观察有界并位于运行时目录。持久的学习和模型由 TVGuard 数据根管理，电视不写运行日志。配置密钥不打包、不在状态输出回显。
- 传输新鲜度 35 秒；比它更严格的计费证据最多 20 秒。过期或 invalid 不授予免费时间。独立状态报告 `billing_effect=none` 表示该诊断入口不直接改 USED_S。

## 融合与计费边界

`tvguard-agent-fusion` 结合真实网络特征、前台 package/Activity、音频、UI 结构/时序及学习模型；`tvguard-agent-billing-hint` 仅给核心 free/charge 提示。它不修改 UCI、额度、规则或持久计时状态。已确认 system_home/app_home、严格 learned context/audio/UI/structure/activity-trail/recent-play transition 的暂停、以及严格 learned audio nonplaying 可免计；普通 pause hint、temporal hold、低流量重叠、未知或播放继续保守扣时。不能凭品牌名称或播放器 Activity 直接判定。r4 的学习播放器上下文保护需保持，App 首页一次突发不能覆盖已学习的播放器 Activity。

## 诊断与测试

```sh
/usr/libexec/tvguard-agent-bridge-report doctor
/usr/libexec/tvguard-agent-bridge-report pairing
/usr/libexec/tvguard-agent-bridge-report status
/usr/libexec/tvguard-agent-bridge-report summary
/usr/libexec/tvguard-agent-bridge-pair status
```

核对实际报告新鲜度、变化 sequence、上下文完整性和 combined_candidate，配合 `tvguard-status status` 的 watch_seconds。仅显示 online 不代表暂停或播放计时正确。

开发测试位于 `bridge/tests/`（认证、协议、配对、fusion、计费提示、过期与真实低码率反例矩阵），主包还运行两平台集成、Android API23、原生包与 OpenWrt VM 门禁。详见[测试](../docs/TESTING.md)。详细旧版本 0.2.1–0.2.8-r4 与 576p 反例记录见[归档](../docs/ARCHIVE.md)。
