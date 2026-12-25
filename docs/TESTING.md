# 测试与验收 · 当前维护清单

编译成功、虚拟机通过、真机 UI 显示正常、真实业务计时成功是不同层级，不能互相替代。默认观察模式，只读优先；不为了验收主动重启家庭路由器、清空数据或撤销真实家长设备。

## 当前版本证据（截至 2026-12-26）

| 层级 | 已确认范围 | 尚未确认 |
| --- | --- | --- |
| N1 历史实机 | r27 持久化恢复、2026-11-16 多 App 播放/暂停/首页；12-23 MAC 换 IP、计时、阻断、家长放行、重启 | r3 新名称恢复、下一次实际 OTA |
| x86 实际 OpenWrt VM | 24.10.5 fw4 实际装包、IPv4 转发、MAC 换 IP、封禁、重载重启、备份/恢复、真实 sysupgrade -b 配置归档 | 实体路由器实际刷写、真实 App 业务 |
| 家用 x86（2026-12-25/26） | 独立 ext4 Docker 数据盘重启、Tunnel HTTP/2 与手机访问；0.1.18-2 在线升级、原学习/Bark 设置保留、Agent 0.3.8 fresh、隔离审计 ok、备份 UI 实机 | r3 真正恢复自定义名称、实际播放/暂停增量、Bark 实收、下一次固件升级 |
| r3 PR / main / release | [PR CI](https://github.com/wekingchen/luci-app-tvguard/actions/runs/51834709139) + [集成门禁](https://github.com/wekingchen/luci-app-tvguard/actions/runs/51834709152) 的 12 实际 job 全绿（3 预期 skip）；[main CI](https://github.com/wekingchen/luci-app-tvguard/actions/runs/51836393176) 6/6；[发布](https://github.com/wekingchen/luci-app-tvguard/actions/runs/51837011882) 成功 | 预发行不等于上述未完成真机项目全部通过 |

r3 发布提交 `5c3fa3e33d073f8293a1ebaa5dde266e95202c0c`；下载核对 5 个附件与 SHA256SUMS，N1 套件内候选包与单独 IPK 相同、固定 r27 回滚包保持原 SHA。旧版阶段的详细日志见[归档索引](ARCHIVE.md)。新维护工作应记录实际现象、版本、测试编号、结论和未覆盖项，不覆盖历史证据。

## 开发门禁

| 修改 | 对应实际测试（按需扩展） |
| --- | --- |
| 控制/额度/学习/代理隔离 | tests/test-controller.sh、test-policy.sh、test-learning.sh、test-daily-report.sh、test-proxy-isolation.py、test-isolation-audit.sh、test-package-safety.sh |
| 双平台存储和绑定 | test-data-writer-race.py、test-etc-symlink-recovery.py、test-x86-storage.py、test-binding-legacy.sh、test-x86-nft.sh、test-nft-init-race.py、test-device-binding-rpc.js |
| 迁移/恢复 | `LUA=lua5.1 python3 tests/test-portable.py`、`node tests/test-portable-ui.js`、test-portable-layout.py（Chromium）；旧文件、范围缩减、非法名称/密钥、重复未知 ID、链接、目标绑定、回滚、中断恢复 |
| 家长遥控 | test-remote-admin-e2e.py、test-remote-cgi-e2e.py、test-remote-origin.py、test-remote-coldboot.py、test-remote-watchdog.py、test-remote-pwa.js |
| Tunnel | test-tunnel-safety.py、test-tunnel-http2.py、test-tunnel-image-probe.py，确认凭据不暴露、只操作专用容器 |
| Agent / Bridge | bridge/tests/test_http_bridge.py、test_pairing.py、test_fusion_matrix.py、test_real_576p_burst_guard.py、test_billing_hint.py、tvguard-agent 的 Java unit/source guards/API23 emulator |
| UI | [视觉标准](LUCI_UI_STANDARD.md) |
| 打包 / 固件 | 两个平台 IPK、test-native-openwrt-package.py、verify-ipk.py、verify-n1-binding.py、verify-x86-ipk.py、test-n1-trial.py、实际 OpenWrt VM |

实际 GitHub workflow 以仓库 .github/workflows 为准：`ci.yml` 聚合核心与双平台、Bridge、OpenWrt VM、打包；`tvguard-agent-integration-gate.yml` 为 PR 的核心及 Android 联动门禁；`release.yml` 仅接受成功 main push aggregate CI 同一 SHA，检查固定签名、原始 r27 SHA、产物 hash 再发布。不通过不发布，不删旧失败记录凑绿。

主机测试必须使用隔离夹具、独立 netns/VM，不能在用户真实路由器直接跑会写规则的 test/ 回归脚本。不安装未经验证的测试候选到家庭生产网络。

## 路由器真机检查（读状态）

```sh
opkg status luci-app-tvguard | grep -E '^(Version|Status):'
cat /usr/share/tvguard/build-id
/usr/libexec/tvguard-data status
/usr/libexec/tvguard-device current
/usr/libexec/tvguard-isolation-audit
/usr/libexec/tvguard-fw inspect
/usr/libexec/tvguard-status status
/usr/libexec/tvguard-agent-bridge-report status
/usr/libexec/tvguard-tunnel status
```

正常应安装对应版本、持久数据 mounted、绑定真实电视、隔离 ok；观察模式 gate allowed；Agent online 且序号递增；Tunnel 如未配置/未启用可停止，不将其判为核心故障。不要输出 Token、具体 Bark Key、配对码、Cookie、原始含凭据档案。opkg 若提示旧 native 一次性文件不存在、旧服务未注册或保留 `tvguard-opkg`，检查实际版本与服务后判断；不拿新默认配置覆盖原用户配置。

## 业务验收

- 观察模式测试儿童低码率/高码率播放、暂停、恢复、系统首页、App 首页和待机；逐段真实看画面并核对 watch_seconds/used_seconds 增量，不仅检查 combined_state。
- 管理员确认隔离和恢复路径后，才执行兼容自检（先关闭 enforce/allow_enforcement/observe_reply；会同步本机 TVGuard 自身规则）。如确要实际控制，管理员 SSH 显式设置 `uci set tvguard.main.allow_enforcement=1; uci commit tvguard`，刷新概览确认解锁且审计 ok，再点开启正式网络控制。若异常先在概览关闭正式控制；撤销授权前完成关闭。不要靠远程手机页开启正式控制。
- 验证额度/允许时段、锁定与家长放行、奖励及撤回；同网其他设备和代理无变化，异常不扩展到整个 LAN。
- 完整迁移：保留双方备份，r3 新文件预览核对常规设置、Bark 双 ID、家长授权和自定义名称数量，导入前后核对名称及学习、目标 IP/MAC 不变、正式控制关闭。只有有意的测试设备可做撤销验证；旧 r2 文件可恢复其他内容但不能恢复未记录的名称。
- Bark 验收：保存正确服务器和 ID 后按需发送测试推送，确认收件端实收；即使定时日报未开启，主动测试也可发送今天的儿童累计，零记录不推送。跨设备恢复后推送保持关闭，需手动核实再启用。
- 电视助手/家长遥控：真实首页和播放 fresh 上报，配对、重开已授权浏览器、设备名称、手机 Wi-Fi 与蜂窝网。家长 Cookie 在新域/浏览器不保证可用。重启/固件升级后按 [x86](X86_64.md) 或 [N1 原生](NATIVE_OPENWRT_PACKAGE.md) 核实存储和安全状态；升级必须保留配置。

真实回归失败时先保留原现场与备份，记录 build-id、测试步骤和精确症状；不盲目强装、清空学习、格式化磁盘或降级。
