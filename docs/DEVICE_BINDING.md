# TVGuard 0.1.17-4 双平台设备绑定候选版

仅用于 opkg。默认构建 x86_64，N1 使用 sh scripts/build-n1.sh 单独生成 dist/n1 下的 all 包。N1 包依赖原 XFS 布局，勿用于其他 ARM 或 x86 主机。两端共享控制器、LuCI、Agent 认证和防火墙适配器。N1 r2 已完成下述真机回归；r3 的 x86 实际 QEMU 验收通过。r4 统一版本及双平台构建，仍是候选版。新平台保持观察模式，保留原版和数据备份。

## 绑定和迁移

已有安装沿用原有 IP 和接口。新安装默认仍为 192.168.101.76 / br-lan，正式控制关闭。先核实地址，避免采集到同地址的其他设备。关闭正式控制及其授权，保存已有编辑，唤醒电视，在设置中选择接入接口、MAC 或固定 IP，校验再应用。系统 LAN 由 netifd 查询，接口更名需要重新选择。仅在电视流量经过本机、入口保留电视真实源 MAC 时启用 MAC 绑定。不能绑定路由器、AP 或上游网关的 MAC。无线与有线可能使用不同地址。

邻居表用于确认 MAC，租约仅用于显示候选项。STALE 不能单独授权新绑定。固定 IP 模式请保证静态地址不被复用。MAC 模式中 UCI 的 ip 保留首次绑定地址，当前地址用 /usr/libexec/tvguard-device current 查看。正式控制下换 IP 无需重建 MAC 规则。若路由器本身换 IP，手动修改电视助手的服务地址并重新配对。迁移设备时不要直接复制 N1 符号链接，尚无跨机自动导入。

## 验收

- 依次检查 /usr/libexec/tvguard-compat-check、/usr/libexec/tvguard-isolation-audit 和 /usr/libexec/tvguard-status status。
- 在电视首页、低码率播放、暂停、恢复播放时核对 Agent 状态和累计时长。更换电视 IP 后确认助手恢复、旧地址其他设备不计时、当日额度及学习数据保留。
- 观察模式下重启和重载防火墙，核对唯一绑定和恢复状态。无法识别 MAC 时排查邻居表、接口和内核匹配模块，不自动切换成 IP。
- 本版仅控制 IPv4。IPv6 提示只是接口检测，不证明电视是否有 IPv6 出口。MAC 模式下实验性回程观测关闭。fw4 流量卸载会导致预检拒绝。未验证前不要启用正式控制。


## 2026-12-23 N1 r2 真机记录

- 从原 r27 离线升级，学习文件 SHA256 一致；保留原 XFS 数据目录。
- 固定 IP 及 MAC 模式播放计时、暂停免计时、恢复播放通过。电视应用 Activity 更新后现场补学播放/暂停各 180 秒。
- MAC 绑定设备从 192.168.101.76 切至 .78 后自动发现新地址，Agent 重连，防火墙审计 ok；旧邻居项 STALE 未被当成当前地址。
- 额度用尽后正式控制 gate=blocked；家长模式 gate=allowed、Agent 恢复，累计 4128 秒不变。
- N1 重启后 MAC、新 IP、家长模式、enforce=1、armed=1、4128 秒、XFS 挂载、Agent 与防火墙全部保持正常。
- LuCI 应用绑定路径问题经现场热修复并在 09329aa 中修复。r3 改善选择设备、刷新列表、界面及 IPv6 提示；固定 IP 无有效邻居时不再凭配置生成确认记录。
- 不代表 IPv6、实际跨网段、x86 OpenWrt 真机、重启后远程 Web App 已验证。r4 升级支持 r27、r2 和 r3；回退 r27 时 MAC 模式仍需先关闭控制及授权并确认电视 IP。

## x86 QEMU 验收基线（2026-12-23）

- 测试提交 af6ce25772439331afe5ec6e68aefd95f26f796b；[实际 OpenWrt VM #9](https://github.com/wekingchen/luci-app-tvguard/actions/runs/51341658528)、[完整回归 #17](https://github.com/wekingchen/luci-app-tvguard/actions/runs/51341658269) 均通过。
- 官方 OpenWrt 24.10.5 x86/64 ext4 镜像，fw4/nftables；真实 opkg 安装、持久化根、服务启动、固定 IP / MAC 实际 WAN HTTP 转发。
- 模拟电视从 192.168.77.76 换至 .78；旧邻居自然老化至 STALE，新邻居 REACHABLE，自动迁移；正式控制实际 HTTP 超时，独立管理地址正常；fw4 reload 仍阻断，切家长模式恢复。
- 真实重启（Boot ID 不同）后 MAC、.78、家长模式、正式控制标志、Agent 密钥及持久化存储保持；HTTP 再次通过。未模拟实际电视 APK、硬件流量卸载、IPv6 或跨网段迁移。
- r4 更新缓存键、N1 离线升级脚本及原生双平台构建。主线 CI 统一执行 N1 旧功能、真实 Linux 内核隔离、打包和实际 OpenWrt x86 VM；未通过不得发布候选 Release。

## r4 安装和回退

N1：解压 TVGuard-N1-r4.tar.gz，进入 tvguard-n1-r4 后执行 `sh n1-trial.sh check`，通过才执行 `sh n1-trial.sh upgrade`。保留自动快照，回退前关闭控制和授权并唤醒电视确认固定 IP。回退包为原始 r27、SHA256 已锁定。x86：安装 x86_64 IPK，先观察模式，核对兼容检查、防火墙审计和绑定；不直接导入 N1 软链接或使用 N1 包。

### r4 主线复核补充

主线 CI #681 在实际 x86 环境发现正式控制切换竞态：控制器进入互斥锁前读取 UCI，等待锁时另一个命令可修改 enforce/armed；等待者随后可能按旧配置更新 gate。修复为所有写命令取得同一控制器锁后才加载配置。增加确定性并发双向开关测试（旧实现复现失败，修复后通过）及跨至少一个 daemon tick 的三次实际 HTTP 阻断检测。不放宽防火墙隔离、MAC 唯一性或两级授权门禁。
