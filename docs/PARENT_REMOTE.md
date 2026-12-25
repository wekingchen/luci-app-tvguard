# 家长遥控 · 独立 Web App

家长遥控与 LuCI 管理界面、电视助手是三个不同的入口。独立 uhttpd 提供手机查看额度与切换儿童/家长/锁定模式、奖励及撤销奖励，不提供 UCI、SSH、管理员解锁或 Docker 权限。启停独立遥控不会停止 TVGuard 核心计时和儿童控制。

## 开启与配对

1. 在 LuCI「家长遥控」启用服务，确认独立监听正常。默认回源为 `127.0.0.1:18765`；需要家中直连时另行开启「家中 Wi-Fi 直连」，使用页面实际显示的私有 LAN IP 与端口（不是旧 N1 固定地址）。
2. 家长用手机打开家中 HTTP 地址或已配置的公网 HTTPS 地址。LuCI 生成 5 分钟一次性配对码，在手机输入；不要转发或截屏分享。它不同于「设置」里的电视助手 120 秒配对窗口。
3. 最多 4 个家长会话。配对后服务端仅保存 token 摘要，长期授权默认有效直至撤销，Cookie 最长一年且使用时滚动续期。HTTP 与 HTTPS 不同 Origin，Safari 与主屏 Web App 也可能隔离 Cookie；清理网站数据后重新配对是正常现象。
4. 在「已授权的家长设备」选择「修改名称」再保存。可用中文和空格，上限 24 个界面字符/96 UTF-8 字节（不含引号、反斜杠、竖线或控制字符）。原始浏览器类别和短 ID 保留，改名不会重新配对。
5. 丢失设备、怀疑 Cookie 泄露时及时单台撤销；全部撤销会轮换授权代际并清理备注。手机遥控本身不能更改设备名称。

名称按完整授权摘要独立保存在 N1 `/mnt/mmcblk2p4/tvguard-remote/device-names/` 或 x86 `/etc/tvguard/remote/device-names/`，目录 0700、文件 0600。r3 的[备份恢复](PORTABLE_BACKUP.md)支持随有效授权迁移名称；需两端勾选配对与通知。r2 旧备份没有名称，不会凭空恢复已丢失备注。Cookie 不搬、新域名可能需要重新配对；不要导入备份之后已撤销的旧授权。

## 安全和连接

内网 HTTP 不抵抗同网段窃听或主动攻击，只在可信家庭 Wi-Fi 使用、无 WAN 端口映射。公网 HTTPS 通过 TVGuard 专用 Tunnel，回源只指向独立遥控端口；公众可能打开网页，但未配对不能控制。Cloudflare Access 可额外防护，不是当前已部署的必需组件。不要发布 LuCI、SSH、RPCD、Docker socket。iPhone 推荐[统一 HTTPS 图标](IPHONE_SINGLE_ENTRY.md)。

## 重启与健康检查

路由器冷启动 LAN 地址未就绪时，独立服务先保护本机监听，等待网络事件恢复 LAN 监听。独立 watchdog 每 60 秒校验匿名 CGI 为 401、已开启 LAN 时 HTTP 首页为 200；启动宽限 120 秒，连续两次异常才恢复，冷却 600 秒。未启用服务或持久化存储不安全则不擅自启动，只恢复专用 uhttpd，不重启 TVGuard 核心或 Docker。

```sh
/usr/libexec/tvguard-remote-admin status
/etc/init.d/tvguard-remote status
/etc/init.d/tvguard-remote-watchdog status
curl --noproxy '*' -sS -o /dev/null -w '%{http_code}\n' 'http://127.0.0.1:18765/cgi-bin/tvg?action=status'
logread | grep -E 'tvguard-remote|tvguard-remote-watchdog' | tail -30
```

仅在已启用时预期匿名状态 401。正常重启曾在 N1 及新 x86 环境确认服务/手机访问可用，不能由此推断每种固件升级、异常断电或新配对恢复均已验证。详见[测试](TESTING.md)。
