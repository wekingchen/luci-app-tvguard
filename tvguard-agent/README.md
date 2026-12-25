# TVGuard 电视助手 · Android 6+（0.3.8）

TVGuard 助手（`com.tvguard.agent`，API 23 起，versionCode 21）把前台 package/Activity、audio、screen、可选 UI 结构观察及新鲜度发给**已配对路由器**。它不在电视上计费、阻断网络或记录观影内容。兼容验证主要在小米 Android 6 电视；厂商后台限制和特殊权限支持需逐机实测。

## 安装或覆盖升级（Windows ADB）

1. 下载 [r3 Release](https://github.com/wekingchen/luci-app-tvguard/releases/tag/v0.1.18-r3) 内的 `tvguard-agent_0.3.8-release-signed.apk`，用同一 Release 的 SHA256SUMS 校验。若已安装同签名 0.3.8 且正常，不需要重装。
2. **先在电视设置中打开 ADB 调试 / 网络 ADB 开关**，记录电视实际 IPv4。确认电脑与电视局域网互通；如电视提示授权，允许本次可信电脑。
3. 在 Windows 的 platform-tools 目录打开 CMD，确保 APK 在当前目录。把下一行输入的 IP 改为电视真实 IP（不是路由器地址）：

```bat
set /p "TVIP=TV IP: "
adb connect %TVIP%:5555
adb devices
adb -s %TVIP%:5555 install -r tvguard-agent_0.3.8-release-signed.apk
adb -s %TVIP%:5555 shell appops set com.tvguard.agent GET_USAGE_STATS allow
adb -s %TVIP%:5555 shell appops get com.tvguard.agent GET_USAGE_STATS
```

看到 Success、设备状态 device 及 GET_USAGE_STATS: allow 再继续。网络 ADB 端口由电视决定，5555 是本机常用示例。固定 Release 签名版本直接 `-r` 保留地址、密钥、开关；不要先卸载。仅早期临时 Debug 签名与永久签名不兼容时，确认会丢失旧助手配对设置后才卸载重装。

4. 在电视桌面打开「TVGuard 助手」，配置/核对接收端地址，按「开始监测」。同一仍有效配对无需重复配对。
5. 切换视频 App、播放器、暂停和系统首页；查看路由器上新鲜报告。完成授权后关闭电视的 ADB 调试，再确认助手继续响应。真实重启/待机后另查新鲜度，不以应用进程存在判定保活成功。

## 更换路由器或重新配对（N1 与 x86 通用）

- 先在路由器 LuCI 设置绑定实际电视 IP/MAC、接口并校验应用，再在助手「修改接收端地址」输入**运行 TVGuard 的新路由器 LAN IPv4**。
- 在新路由器「服务 → 电视时间管理 → 设置 → 电视设备绑定 → 电视助手配对」点击「开启 120 秒配对窗口」，120 秒内电视选择「自动配对接收端」。成功后窗口自行关闭，可在 LuCI 手动关闭。不是手机的 5 分钟家长配对码。
- 旧版本没有 LuCI 入口时才使用 `/usr/libexec/tvguard-agent-bridge-pair open`，无需将密钥手工发给电视或他人。
- 等一个上报周期（约 10 秒），路由器 `/usr/libexec/tvguard-agent-bridge-report status` 中应出现 `agent=online`、新的 `report_seq`、`age_seconds` 较小及合理 package/Activity。
- HTTP 403 常与配对窗口或电视 IP/MAC/入口校验有关：检查 `/usr/libexec/tvguard-agent-bridge-pair status` 与 `tvguard-device current`。404 先核对接收端地址和 CGI；失联先检查局域网，勿直接清空配对或学习记录。

## 可选的 UI 结构观察

使用情况访问权限是基础；无障碍 UI 结构观察由用户主动选择开启，用于当前节点结构/指纹等有限统计，不读取或上传画面/文本内容。优先使用系统无障碍设置，不为了安装而给助手 Root 或无关权限。部分定制 ROM 不显示设置入口；如果确有需求且了解风险，可通过授权 ADB 单独处理。WRITE_SECURE_SETTINGS 为额外、非必需权限，用于恢复已授权的 TVGuard 自身无障碍条目，AOSP/厂商设置限制因机而异；不应无条件授予，也不能覆盖其他无障碍服务。

## 资源、安全及局限

- 前台 usage events 每约 5 秒，心跳约 10 秒；内存中保留最新上下文及有限事件环，断网不补传。无运行日志、SQLite、离线队列或第三方遥测。Android 自己的设置/JobStore/元数据写入不等于助手历史日志。
- 按用户开关使用标准系统服务及 JobScheduler 快速恢复（7026/7027 非持久任务、7025 持久兜底），显式停止监测取消恢复；force-stop 按 Android 规则需再次打开，不能保证厂商永久保活。
- 配对与上报是可信家庭 LAN 的 HTTP，不对主动局域网攻击宣称加密/强身份验证。电视助手不应上报到公网或任意第三方。
- Activity 和音频提示不证明播放或暂停；路由器结合网络、已学习上下文与时序决定计时，失联/未知继续保守计时。详见[验收门槛](ACCEPTANCE.md)、[Bridge](../bridge/README.md)。

卸载只在明确需要时使用 `adb -s <TV-IP>:5555 uninstall com.tvguard.agent`，会清除电视助手本身设置；不影响路由器学习记录。普通更新不使用该命令。

历史 Agent 开发版本、JobScheduler 现场证据及旧兼容流程见[归档索引](../docs/ARCHIVE.md)。
