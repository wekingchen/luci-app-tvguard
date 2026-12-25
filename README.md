# TV Guard · 家庭电视时间管理

## 当前候选：v0.1.18-r3（N1 / x86_64）

- [本版变化、安装与验收范围](docs/RELEASE_0.1.18-r3.md) · [备份与恢复操作](docs/PORTABLE_BACKUP.md) · [电视助手说明](tvguard-agent/README.md)。
- LuCI 固件包 0.1.18-3 与固定签名的 Android 电视助手 0.3.8 分开发行。路由器升级不要求删除现有电视助手。请按目标平台选择 IPK；已有稳定设备不必为了迁移记录刷固件。
- 默认只迁移学习记录。如需迁移时间设置、Bark 或家长授权及自定义设备名称，先在可信设备保存双方备份，再分别确认旧机导出范围与新机恢复范围。不会自动打开正式控制、Bark 或远程入口。

## 历史候选 · v0.1.17-r4（N1 与 x86/64）

- N1：`luci-app-tvguard_0.1.17-4_all.ipk`，推荐使用 `TVGuard-N1-r4.tar.gz` 离线升级/校验/回退；保留 XFS 数据、Agent 密钥及原控制逻辑。
- x86/64：`luci-app-tvguard_0.1.17-4_x86_64.ipk`，OpenWrt 24.10.5 opkg/fw4 实际 QEMU 安装、转发、MAC 换 IP、封禁、重载和重启已在 r3 源码完成验证。
- 支持自定义直连 IPv4 或 MAC 绑定、选择 LAN 接口及刷新发现列表。默认观察模式，IPv6 暂不受控制。
- 原生 OpenWrt Makefile 按目标架构选用 N1 XFS 或 x86 存储配置。N1 的 all IPK 仅适用于 N1，不是通用 ARM 包。
- 电视 Agent 仍为原签名 0.3.7（versionCode 20），Bridge 已集成，现有电视无需重装。
- N1 r2 已真机验证；r4 的 LuCI 真机界面及实际 x86 硬件/电视联动仍需验收。合入主线不等于取代旧稳定 Release。

[设备绑定及验收记录](docs/DEVICE_BINDING.md) · [x86/64 安装说明](docs/X86_64.md)

## 上一正式稳定版 · v0.1.16-r27（N1 固件升级后 TVGuard 持久化链接自恢复）

- **N1 主包**：`luci-app-tvguard_0.1.16-27_all.ipk`。电视端 Agent 仍为固定签名 `0.3.7`（versionCode 20），无需重新安装或重新配对。
- **修复 N1 OTA 后电视 Agent HTTP 403**：旧系统 `/etc/tvguard -> /mnt/mmcblk2p4/tvguard` 在刷入新固件后变成普通目录。XFS 上 `.layout-v1` 仍存在，原一次性迁移直接跳过，Bridge 可能生成新密钥，电视使用旧密钥被拒绝，LuCI 显示「电视 Agent 暂无上报」。
- 现在每次 `tvguard-data prepare` 都会在确认 XFS 挂载、原目录及原配对密钥有效后，**直接删除新固件生成的 `/etc/tvguard` 普通目录并恢复软链接**；遵循既定方案，不额外备份该普通目录，不触碰 XFS 中的真实数据。
- 已存在正确软链接时幂等跳过；未挂载 XFS、旧密钥无效、异常软链接或 `/etc/tvguard` 为挂载点时拒绝破坏性替换。软件包升级不再使用临时新密钥快照覆盖 XFS 的旧密钥。
- `postinst` 在 Bridge 初始化前执行恢复，失败则停止而非重新生成密钥。覆盖正常恢复、无备份、无 XFS、异常目录、重复调用及密钥升级覆盖的自动化回归。
- 用户已实机确认**手动恢复软链接后**电视 Agent 恢复上报；**r27 自动修复机制仍需下一次真实 N1 固件升级验证**。

## 上一稳定版 · v0.1.16-r26（家长遥控健康巡检与自动恢复）

- **N1 主包**：`luci-app-tvguard_0.1.16-26_all.ipk`；电视 Agent 仍为同签名 0.3.7，不需要重装。
- 解决“重启 N1 后家长遥控偶发不可用，手动停止再启用后恢复”背后的**持续健康检测缺口**。除了 r25 的开机 LAN 地址竞态修复，新增由独立 procd 实例管理的轻量巡检 `tvguard-remote-watchdog`；即使 uhttpd 进程仍在但 HTTP 不通，也能自愈。
- 每 60 秒探测一次：本机匿名 CGI `127.0.0.1:18765/cgi-bin/tvg?action=status` 应返回 **401**，已开启 LAN 且 IP 已就绪时的私有 LAN HTTP 首页应返回 **200**。连续 2 次探测异常才尝试**只重启 /etc/init.d/tvguard-remote**；重启后再次探测并记录 `logread`。
- 开机 120 秒宽限；连续失败后每 600 秒最多恢复一次，锁防并发并能处理遗留锁；XFS 未以 rw 挂载、遥控服务被家长主动关闭、LAN 地址不存在时不会做不合适的重启。巡检没有 Docker、iptables、UCI、电视计时或网络接口操作。
- IPK 安装时自动注册并启动独立 watchdog procd，升级中停止、升级后恢复，卸载时停止并禁用；不会重新配对、清空授权或影响 Cloudflare HTTP/2 Tunnel。新增真实 Shell 模拟与包生命周期门禁，覆盖错误响应、短时故障、冷却、防并发与用户停用。
- **本轮需 N1 实机验收**：安装 r26 后核实 watchdog 服务运行，再用一次重启确认无人工干预即可恢复家长遥控。仓库 CI 全绿不等于完成真机冷启动验收。

## 上一稳定版 · v0.1.16-r25（家长遥控冷启动自恢复修复）

- **N1 主包**：`luci-app-tvguard_0.1.16-25_all.ipk`；电视 Agent 仍为 0.3.7，不需重装。
- r24 真实 N1 重启出现过一次家长遥控不可用、手动停止再启动后恢复。源码确认 `/etc/init.d/tvguard-remote` 在 `START=97` 时立即依赖 br-lan 私有 IPv4：LAN 地址缺失直接 `return 1`，导致独立 uhttpd 实例没有完成 procd 注册，没有自动重试。**这是确定存在的冷启动竞态；但单次现场故障的直接根因仍需开机日志核实。**
- 新版对 br-lan IP 做有限重试；仍未就绪时**先保持 127.0.0.1:18765 回环监听**（Tunnel 回源可用），不再因 LAN 失败而放弃整个家长遥控服务。利用 OpenWrt procd 的 `interface.up/interface.update` 网络事件在 LAN 地址就绪后重启专用 uhttpd、重新绑定私有 LAN IP，不重启其它网络/防火墙。
- LuCI「家长遥控」不再将「内网访问选项已开启」误报为「内网可用」。通过 N1 自己访问 LAN HTTP:18765 校验实际响应，未就绪显示「待恢复」，可刷新状态。
- 新增真实 Shell/mock procd 冷启动测试：无 IP、延迟获得 IP、网络恢复、LAN 禁用、遥控服务禁用；补充 LuCI/UI 及状态探测回归。家长配对、Token、儿童模式、Agent、Bark、HTTP/2 Tunnel 镜像更新及其它 Docker 服务均不修改。
- **N1 真机验证仍需做**：升级后确认家长遥控状态，再在方便时通过一次 N1 重启观察自恢复；不凭 CI 断言已经实机验证重启。

## 上一稳定版 · v0.1.16-r24（应用 Portainer 已下载的 cloudflared 镜像）

- **N1 主包**：`luci-app-tvguard_0.1.16-24_all.ipk`；电视 Agent 仍为 0.3.7，不需重装。
- 用户已在 Portainer 拉取 `cloudflare/cloudflared:latest`。本轮**不检查远端、不拉取镜像**，只负责将已下载的新镜像安全应用到 TVGuard 自己的运行容器。
- LuCI「远程访问 → 维护与诊断 → 本地镜像更新（高级）」比较运行容器的不可变镜像 ID 与 N1 本地 `latest` 的 ID。不同才允许点击「应用本地最新镜像」，相同则禁用，普通「重启」不会切换镜像。
- 更新前检查 Token、XFS、容器所有权、HTTP/2、运行状态和本地镜像兼容版本。仅备份重命名 `tvguard-cloudflared`，使用新镜像创建原参数容器（HTTP/2、host、只读 Token、最小权限、仅本机 Metrics），并确认真实 HTTP/2 边缘连接且新容器镜像 ID 匹配后清理备份；失败恢复原容器镜像和运行状态。
- 已停止的服务不会擅自启动；不动 Vaultwarden、ntfy、ZeroTier、电视 Agent、Bark、家长设备配对或控制逻辑。新增真 Docker CLI 模拟场景的镜像相同/更新/回退/停用/外来容器/备份冲突检查，以及 LuCI/IPK 实物门禁。
- 真机仍需从 N1 由用户确认镜像 ID、日志 `protocol=http2` 和 iPhone 5G 外网访问。不要通过 `docker restart` 期待镜像替换。

## 上一稳定版 · v0.1.16-r23（Cloudflare Tunnel HTTP/2 稳定性修复）

- **N1 主包**：`luci-app-tvguard_0.1.16-23_all.ipk`；电视 Agent 仍为原签名 0.3.7，不需重装。
- N1 实测：TVGuard 与 ntfy 的 QUIC/UDP 长连接多次超时，Vaultwarden 的 HTTP/2/TCP 连接相对稳定。因此只把 **tvguard-cloudflared 固定为 HTTP/2（TCP 7844）**，不改 Vaultwarden、ntfy 或 N1 全局网络。
- 新建容器直接传入 `cloudflared tunnel --no-autoupdate --protocol http2 … run --token-file`；更新旧主包后，若 TVGuard 专用 Tunnel 正在运行，自动进行一次性迁移。对已停用容器不擅自启动。
- 自动迁移仅处理带原 TVGuard 所有权标签的同名容器：停止并暂存旧容器，创建 HTTP/2 容器；**只在日志中出现实际 `Registered tunnel connection … protocol=http2` 后清理旧容器**。失败时恢复旧容器与运行状态。XFS Token、容器权限、Metrics 回环地址保持原样。
- LuCI「远程访问」可查看启动协议；不以 Docker `running` 冒充 Cloudflare 健康连通。新增模拟 Docker 生命周期测试，覆盖迁移、握手失败回退、异物拒绝和重复重启。
- 不修改儿童计时、Agent、配对授权、Bark、Tunnel Token、Cloudflare 配置或 iPhone 快捷指令。**N1 真机是否稳定仍需检查新容器日志和蜂窝访问。**

## 上一稳定版 · v0.1.16-r22（家长遥控连接状态格式统一）

- **N1 主包**：`luci-app-tvguard_0.1.16-22_all.ipk`，电视 Agent 仍为 `0.3.7`，无需重装。
- iPhone 家长遥控 Web App 将连接标签统一成 **「连接方式 · 状态」**：家中为「内网直连 · 在线」，外网为「远程连接 · 在线」。
- 配对、连接异常及操作待确认也使用相同格式，不再对外网「在线」单独显示「远程连接正常」。
- 无改动控制、计时、设备配对、Cookie、Bark、Agent、Tunnel 或 iPhone 安全区/UI 结构；仅调整一处 Web App 文案生成函数。
- 自动测试覆盖内外网各状态以及 IPK 实际打包脚本；CSS/JS 和 LuCI 页面缓存标识同步 r22，防止 iPhone 仍使用旧 JS。
- 本次完成代码和测试后，iPhone 主屏新标签仍需真机确认。

## 上一稳定版 · v0.1.16-r21（Web App 同步统一视觉）

- **N1 主包**：`luci-app-tvguard_0.1.16-21_all.ipk`；电视 Agent 保持原签名 0.3.7，已安装无需重复安装。
- 在 LuCI 四页以概览统一之后，将同一视觉语言应用到家长遥控 Web App：透明面板、灰阶指标、细边框、标题/按钮/状态信息层级与紧凑间距；浅色及深色模式同步。
- 保持 PWA 原生优势：44px 触控目标、iOS 27 真实验证的顶部安全区回退、底部安全留白、单行连接标签、内外网独立配对和现有快捷指令分流。
- 未修改控制、计时、授权 Cookie、设备配对、Tunnel、Agent 或 Bark；更新 CSS/JS 资源版本至 r21，防止旧缓存复用。
- 已增加视觉一致性及可读性自动化测试，**真实观感仍需 iPhone 主屏验收**。
- [PWA iOS 布局与历史修复](docs/PWA_IOS_LAYOUT.md) · [TVGuard 视觉规范](docs/LUCI_UI_STANDARD.md)

## 上一稳定版 · v0.1.16-r20（四页 LuCI 视觉统一）

- **N1 主包**：`luci-app-tvguard_0.1.16-20_all.ipk`；电视 Agent 仍为 0.3.7，沿用固定签名，不需重复安装。
- 以已验收的「概览」为唯一视觉基准：设置、家长遥控和远程访问使用同样的 980px 页面宽度、透明卡片、灰阶统计块、细边框、标题字体、按钮和手机端间距。
- 设置保持原生 UCI 字段、验证与保存机制；家长授权、Tunnel Token 和观看计时逻辑完全不动。
- 保留 r19 配对码高对比度修复；三页共享 CSS 更新资源版本，附四页视觉契约、真实 LuCI 交互和 IPK 实物测试。
- **自动化通过不代表真机视觉已验收**，需升级后分别在桌面/手机、浅色/深色模式确认。
- [LuCI 四页统一规范](docs/LUCI_UI_STANDARD.md)

## 上一稳定版 · v0.1.16-r19（LuCI 深色模式对比度修复）

- **N1 主包**：`luci-app-tvguard_0.1.16-19_all.ipk`，电视 Agent 仍为固定签名 0.3.7，无需重装。
- iPhone Chrome 实机截图发现 LuCI「家长设备配对」的配对码在深色模式下几乎不可读，辅助说明偏暗、卡片标题被主题绘成深灰底板。
- 仅调整两页共享的 `panel.css` 及标题元素：配对码强制浅色文本、提高辅助文字对比度、取消 LuCI 全局 h3 主题样式干扰；保留桌面/手机响应布局。
- 家长遥控与远程访问两页均加载 `panel.css?v=0.1.16-r19`，减少旧 CSS 缓存复用；新增颜色对比度、DOM 和 IPK 实物门禁。
- **不改控制、计时、配对、Tunnel、Agent、Bark 等业务逻辑**。是否符合最终视觉效果仍待新版本安装后 iPhone 真机确认。

## 上一稳定版 · v0.1.16-r18（iPhone Web App 缓存更新）
- r17 真机顶部标题与深色模式通过，但强制覆盖安装后，在线状态仍显示旧的「Cloudflare Tunnel · 在线」。此时 GitHub 的新脚本已是「远程连接正常」，旧新脚本却共用 `/app.js?v=0.1.16-r17`，有 iOS 缓存复用风险。
- r18 将 JS/CSS 查询版本更新为 `0.1.16-r18`，并将版本联动检查纳入静态测试及 IPK 实物校验，避免重用旧缓存键；**不修改电视控制或配对**。
- 只有新版构建及实际 iPhone 主屏复查后，才能宣称本次标签展示问题真机解决；无须卸载 Web App、清空 Cookie 或重装电视 Agent。

## 上一稳定版 · v0.1.16-r17（iPhone 主屏 Web App 优化）

- **N1 主包**：`luci-app-tvguard_0.1.16-17_all.ipk`；电视 Agent 0.3.7 不变，已安装者无需重复安装。
- iPhone 主屏独立模式恢复标题、副标题及在线状态；用户于 2026-11-18 提供 r17 真机截图确认顶部不再遮挡。
- 在线标签精简为「远程连接正常」，避免 Cloudflare Tunnel 技术名称在窄屏折行；此标签微调通过代码测试，不能替代新版真机复测。
- 同步改善卡片密度、模式选中态与儿童观看进度；家长模式隐藏无意义进度条。
- 不修改后台计时、正式断网控制、Agent、配对与 Tunnel Token。
- [iOS Web App 布局修复与验收](docs/PWA_IOS_LAYOUT.md)

## 上一稳定版 · v0.1.16-r16

- **N1 主包**：luci-app-tvguard_0.1.16-16_all.ipk；原有 Android 6 电视 Agent 0.3.7 保持固定签名，已安装则无需重复安装。
- **真实验收**：儿童模式与正式控制、Adaptive 低码率计时和高可信暂停/首页免计时、Bark 日报、LuCI 两页桌面/手机 UI、家长配对与设备管理、家中直连和 tv.rqqr.de 外网 Tunnel 均已验证；用户于 2026-11-18 确认 N1 重启后功能正常。
- **外网**：https://tv.rqqr.de（无需家庭公网 IP），当前未配置 Cloudflare Access；操作仍须 TVGuard 配对授权。不要发布 LuCI、RPCD、SSH、Docker Socket。
- **iPhone 入口**：建议在 Safari 将 https://tv.rqqr.de 添加到主屏幕。该用户侧操作不需要 N1 软件新功能，r17 已提供主屏真机截图证明标题与基本布局可见。
- **维护**：以后以 Bug 修复与 OpenWrt/Agent 兼容为主；不再为优化单次样本放宽计时安全门槛。
- [正式 Release 说明](docs/RELEASE_0.1.16.md) · [家长遥控](docs/PARENT_REMOTE.md) · [远程访问](docs/REMOTE_ACCESS.md) · [稳定性验收记录](docs/FINAL_STABILITY_REVIEW.md)


## v0.1.16-r16 · 标题遮挡修复与可编辑设备备注

- r15 真机截图显示两页主标题被 LuCI 主题的全局 header/h2 样式覆盖，出现跨页面的蓝色遮挡栏。r16 将两页标题改为带 role=heading 的独立 div 元素，并收紧 CSS 作用域。
- LuCI「已授权的家长设备」新增「修改名称」，支持中文和空格，例如「妙妙的 iPhone」。最长 24 个界面字符、后端上限 96 UTF-8 字节。
- 备注持久保存于 N1 XFS 的独立受限文件，不修改授权 Token、会话、代际或有效期，不需要重新配对；撤销时清除对应备注。
- RPCD 只允许对合法设备标识执行 rename-device，服务器拒绝恶意字符、无效设备与过长名称；不会把改名能力开放给公网遥控 API。
- 新增标题主题兼容、修改设备名、中文持久化、非法输入拒绝与撤销清理测试；本轮不修改计时、电视 Agent、Tunnel Token 和 Docker 逻辑。r16 的 LuCI UI 已于 2026-11-18 获用户真机确认正常。

## v0.1.16-r15 · 家长遥控与远程访问 UI 产品化（历史阶段）

- **已真机验收的功能基线（r14）**：N1 家中 HTTP 直连及 iPhone 配对/模式/奖励、Cloudflare Tunnel 公网 HTTPS `https://tv.rqqr.de` 均正常使用；当前方案不启用 Cloudflare Access，公网操作继续依赖 TVGuard 自身配对授权。
- **r15 主要变化仅涉及 LuCI UI**：家长遥控与远程访问两页共享响应式视觉体系；桌面端卡片与摘要、手机端单栏/可点击的大按钮；状态、访问信息、配对设备、Token/日志维护合理分区。
- 家长遥控页新增清晰的三项状态、局域网入口与复制提示、5 分钟配对码倒计时、设备空状态与每台设备单独撤销；有危险性的操作保留确认。
- 远程访问页将外网入口、专用 Docker 容器状态和维护操作分层；高级 Token/诊断信息默认折叠，容器运行不被误报为 Cloudflare 连接 Healthy；直接展示既有外网域名。
- **核心计时、Adaptive 识别、RAW/正式控制、电视 Agent、Cloudflare Token、Docker 命令及 RPC 权限均未改动**。r15 需新一轮 LuCI 桌面/手机实际视觉验收，不能将源码/CI 测试等同于真机像素级验收。
- 后续阶段才推进 iPhone 单一主屏入口和最终全链路长期稳定性复查。详见 [家长遥控](docs/PARENT_REMOTE.md)、[远程访问](docs/REMOTE_ACCESS.md)。

## v0.1.16-r14 · 已真机验收的功能历史

- r14：手机端按访问地址区分「内网直连」/「Cloudflare Tunnel」；配对响应格式异常时通过只读状态确认；LuCI 管理长期授权设备列表及单独撤销。
- r13：修复 N1 实机 CGI XFS awk 存储检查错误，改为真实 BusyBox awk 与生产函数回归测试。
- r12：配对 Cookie 限定到 CGI 路径、完善 CSRF 和错误恢复。
- r11：状态字段最小化及会话撤销代际保护。
- r10-r7：逐步完善白名单 API、OpenWrt/uhttpd 兼容、HTTP 直连与安全约束。
- r6：Metrics 强制为 127.0.0.1:20241，并移除真机已迁移完成的一次性安全重建入口。
- 此前 r3-r5 Cloudflare Tunnel 管理与容器隔离演进记录保留在历史提交中；家长控制的具体使用与安全边界以当前文档为准。

## v0.1.15-r11 · 多 App 泛化与独立 App 首页画像（历史版本）

- N1 主包：`luci-app-tvguard 0.1.15-11`，build-id：`v0.1.15-r11-standalone-app-home-profile`；Bridge/Fusion 已整合进主包，不再单独安装 Bridge IPK。
- 电视 Agent：`0.3.7` / versionCode 20，沿用固定签名；Accessibility 自恢复、UI Structure、TVG5 诊断与 bounded-RAM 约束保持不变。
- 真机已完成爱奇艺、腾讯极光、芒果 TV 三条不同识别路径的儿童模式回归：正常播放计时、稳定暂停不计时、恢复播放重新计时；未发现真实播放被误判为 free。
- 系统首页已验证稳定不计时；r11 新增 standalone app-home profile 后，芒果独立 `ChannelHomeActivity` 首页经高可信人工 app_home 学习可稳定 `idle_verified/app_home`，首页停留 60 秒 `watch_seconds +0`。
- r11 不按 App/Activity 名称猜首页：只有 exact package+Activity 的 completed/high/joint-high app_home 会话、无同 context playing/paused 冲突、学习音频活跃率低，并在运行时连续两个 fresh audio-off report 后才授予 app_home/free。
- 当前仍保守 fail-closed：unknown、stale、上下文不完整或证据冲突继续 charge。暂停/首页从播放切换时存在约 10～22 秒确认延迟，暂不为了单次样本继续调参。

## 历史：v0.1.15-r1 · 多 App 泛化：共享上下文 generic nonplaying

- 新增 Type-D shared-context profile：只有同一 exact package+Activity 下同时存在 high/joint-high 的 playing + paused + app_home 三类人工会话，且 playing audio 高、paused/app_home audio 低并强分离时，才启用 generic nonplaying。
- Type D 下 audio=1 直接确认 playing；audio=0 第 1 个 fresh report 继续 charge，第 2 个 fresh report 才确认 `nonplaying` 并正式免计。网络即使表现 active/high PPS 也不能单独覆盖这份三态人工真值。
- `nonplaying` 是诚实的计费语义：系统知道“当前不是播放”，但不伪造 paused 或 app_home。UI 显示“已确认非播放 · 已暂停计时”。
- 腾讯极光真机已完成三态 180 秒学习：三态均为 `com.ktcp.video / HomeSingleTaskActivity`、上下文稳定 100%、joint=high；playing audio=100%，paused=5%，app_home=0%。静音继续播放连续 5 个 fresh report 仍 audio=1。
- r7 的芒果 Type-A playing/paused profile 保持不变；Type-D 只在同 exact context 存在高可信 app_home 冲突时启用，不用品牌/App 白名单。

## v0.1.14-r7 · Agent 联合学习 + 更快暂停确认（稳定基线）

- N1 只安装 `luci-app-tvguard_0.1.14-7_all.ipk`，已包含 CGI、Fusion、billing hint、配对、观察报告和 bridge 服务；电视继续使用同一签名的 0.2.9 Agent APK（versionCode 12）。
- r6 把 r4 已采集的 Agent 联合特征真正写入可复用学习模型：在原 18 列 `learning-sessions.csv` 后追加 joint quality、Agent 覆盖率、dominant package/Activity、audio/screen 比例和前台切换次数；旧 18 列历史行继续兼容，但不会获得新的 Agent 暂停授权。
- 只有人工标注的 playing 与 paused 会话在**同一 exact package+Activity** 下均为高可信联合样本，且音频活跃率存在强分离（playing 高、paused 低）时，Fusion 才启用 learned-audio profile。此时 audio=0 需连续 2 个新 Agent 心跳才确认 paused；网络即使突然升到高 PPS 也不能覆盖该人工学习出的暂停证据。audio=1 则立即恢复 playing，并保护 576p/720p 低码率播放不因低 PPS 漏计。
- app_home / system_home 仍要求 fresh + full_context；package-only / unknown Activity 永远不能授予首页或暂停免计时。没有成对高可信 Agent 样本时，继续走原有保守网络/Fusion 路径，不把 audio=0 写死成暂停。
- 2026-11-12 小米电视 + 芒果 TV 真机已确认四态上下文：播放/暂停同为 `com.hunantv.license / com.mgtv.tv.vod.activity.VodDynamicActivity`，区别为 audio 1/0；App 首页为 `com.mgtv.tv.launcher.ChannelHomeActivity`；系统首页为 `com.mitv.tvhome / com.mitv.tvhome.NewMyAppActivity`。r6 用这些现象验证“学习特征设计”，代码本身不包含芒果包名或 Activity 白名单。
- r5 的 Bridge clean-stop 修复与 r4 的 TVG2 前台诊断全部保留。
- r7 只收紧 learned-audio 专属暂停确认：从 3 个新 Agent report 调整为 2 个；旧的网络/时序暂停路径仍保持 3 个。2026-11-12 真机静音播放 50 秒期间 `audio_active` 始终为 1，因此该优化不会把“静音但仍播放”直接当成暂停；仍需 exact package+Activity 的成对高可信人工画像才生效。


## v0.1.13-r21 · Home-only 计时、儿童累计时长与双 Bark 日报（历史基线）

- **每日正式推送**：仅在前一天儿童模式有观看记录时推送；零记录当天不通知，也不会用设定额度截断累计时长。标题：`小明的电视观看小结`；内容示例：`11月11日，小明全天累计看了约2小时1分钟电视。`。家长模式不参与统计；这是网络活动计时的估算值，而非严格的播放时长。
- **手动测试**：LuCI「设置 → 每日观看日报 · Bark → 发送测试推送」，请先保存服务器和推送 ID。点击即由 N1 重新采集一次并持久化当天最新儿童计时，发送「截至某月某日 HH:MM」的测试通知；今日没有儿童观看记录则不发送，并在 LuCI 明确提示。即使日报开关未打开也可以测试连接，测试不占用每日正式日报去重标记。
- **安装**：主包为 `luci-app-tvguard_0.1.13-21_all.ipk`。儿童累计时长与 Bark 日报只依赖主包及 OpenWrt 依赖（包括 curl）；要启用已真机验证的系统首页/App 首页免计时，还需电视端 Agent 0.2.8 与 N1 bridge `tvguard-agent-bridge_0.2.8-4_all.ipk`。

- LuCI 概览新增 **今日累计观看** 和上一完整自然日时长。计时判断复用现有儿童 `charge` 状态，只在儿童模式下计时，家长、锁定模式均不计入。`watch_seconds` 与儿童 `used_seconds` 一致；观察模式超过额度也继续累计，不截断实际统计。
- **这不是严格的播放时长**：网络活动可能包含后台流量，Agent 尚未确认的暂停仍按保守规则计时；家长模式不计入。升级至 r19 时会丢弃 r18 可能包含家长时间的上一日旧归档，避免误报。
- 在「设置 → 每日观看日报 · Bark」设置孩子称呼、Bark 服务器根地址、设备推送 ID 和推送时间，启用后每天按 N1 本地时间发送**前一天完整自然日中仅儿童模式的累计时长**，默认 00:05；即使超过每日额度，也按完整累计时长发送。关闭通知时不发送请求、不影响本地累计。
- 推送仅由 N1 发出，使用 `curl` HTTP POST 与 Bark 官方 `/push` 接口；失败每 300 秒最多重试一次，成功记录日期避免重复；整个功能不会开启实际断网，也不会向电视写入额外日志。
- Bark 推送 ID 保存在 N1 的 UCI 配置（以及现有配置持久备份）中，不进入状态 JSON 或操作记录。r21 最多支持两个 ID：两个设备会收到同一份日报；若其中一台发送失败，5 分钟后只补发失败设备。公网服务器应启用 HTTPS。网络长期离线可能造成未及时发送，不保证 Bark App 最终投递成功。



面向 OpenWrt/LEDE 的电视使用时间管理。当前优先适配 **Phicomm N1 / LEDE R26.11.3 / fw3 / iptables-legacy** 的单网口旁路由环境。

> **历史稳定版本：v0.1.16-r16。** 详细历史验收记录保留在下文，实际使用和安装以顶部稳定版说明、正式 Release 为准。

## 已实现的基础能力

- LuCI 中文管理页面：顶部聚合今日剩余、当前模式、控制状态和代理隔离；日常模式/奖励优先展示，算法实验、网络诊断和原始日志按需折叠
- 儿童模式、家长模式、手动锁定三种策略；家长模式持续生效，直到手动切回儿童模式
- 工作日 / 周末基础额度、允许时段、每日清零
- 儿童奖励时间 +15 / +30 / +60 分钟，可撤销最近一次未撤销奖励；孩子临时多看统一走奖励，不借用家长模式
- 独立 fw3 RAW PREROUTING 计数链：电视出站总包、TCP、UDP；不覆盖现有 SSR 透明代理、Docker 防火墙链
- **实验性回程观测（默认关闭）**：另在 raw PREROUTING、OUTPUT 增加无动作目标的只计数规则，分别观察经过 N1 的回程包与本地代理回程包；与计时、封禁完全隔离，尚未完成真机验证
- 10 秒间隔的轻量级联网活动影子计时
- **四状态智能识别学习**：家长只选择系统首页 / App 首页 / 正常播放 / 视频暂停和采集时长；N1 保留原有网络窗口，同时自动同步 fresh Agent 的 package、Activity、audio、screen、report seq。App 不再需要手工选择；Agent 不可用时自动降级为 network-only 学习，不伪造联合高可信样本
- 设置页按“每日额度 / 可使用时段 / 计时判断 / 每日观看日报 · Bark / 设备绑定”分区，时间输入有格式校验；正式控制和实验回程观测不出现在普通设置页
- 数据持久化及规则重载恢复，模拟环境回归测试和 GitHub Actions 开发版 IPK

## 默认智能平衡策略：设计目标与现状

**当前正式规则（v0.1.15-r11，Bridge 已并入主包）**：正常播放计时；fresh/full-context Fusion 明确确认的系统首页、已学习 App 首页、严格 paused/nonplaying 画像可以免计。暂停可来自 learned-audio、Type-D recent-play transition 或高可信 learned-UI 结构画像；独立 App 首页可来自 standalone app-home profile。`unknown`、Agent stale/invalid、上下文不完整、UI/学习证据冲突均继续 fail-closed 为 charge。网络低流量本身不授予暂停或首页免计权限；家长模式不扣儿童额度。

**v0.1.12 稳定版现状**：控制执行层已真机闭环，但儿童计时仍主要依据网络活动，所以电视停留系统首页也可能持续消耗额度。这是已确认的功能缺口，不应把“断网控制稳定”误认为“智能计时完成”。

**v0.1.15-r11 正式计时规则（继续沿用严格免计时门槛）：**
- fresh Agent + Fusion 明确 `system_home` → `idle_verified/system_home`，不扣儿童时间；
- fresh Agent + Fusion 明确 `app_home` → `idle_verified/app_home`，不扣儿童时间；
- Fusion 当前明确 `paused_confirmed_learned_context`，或 exact context 的成对高可信人工 playing/paused 会话学出 audio profile 后连续 2 个新心跳得到 `paused_confirmed_learned_audio_context` → `idle_verified/paused`，不扣儿童时间；
- `paused_temporal_hold`、普通 pause hint、`stable_low/idle_overlap`、`playing / unknown / ambiguous` → 有网络活动时继续 `charge`；
- Agent missing/stale/invalid 或 bridge 异常 → fail-closed，继续计时；
- Bridge/Fusion 继续防止 App 首页加载突发覆盖已学习的播放器 Activity；新 Activity 必须连续 3 次 strong-play 才能晋升为播放上下文；package-only/unknown Activity 永远不能产生首页或暂停免计时；
- 网络静默继续沿用既有 `idle_silent`；主动封禁产生的零流量不会被当作可用额度恢复依据；
- 2026-11-16 N1 + 小米电视真机已验证：Agent 0.3.7 可稳定取得 full_context；爱奇艺 learned-UI structural、腾讯 Type-D/recent-play transition、芒果 learned-audio 三条路径均完成儿童模式播放→暂停→恢复计时回归，稳定暂停 60 秒均为 `watch_seconds +0`。芒果独立 App 首页经 r11 standalone app-home 学习后同样稳定 `+0`，小米系统首页也已验证 `+0`。

### r4 · Agent-assisted Learning + Foreground diagnostics

- `calibration-v3.csv` 继续保存旧网络特征，保持现有 Adaptive/Shadow 模型与历史数据兼容；
- `calibration-v5.csv` 在原字段后追加 Usage Access、前台来源、诊断状态和 context quality；旧 14 列数据继续兼容；
- `tvguard-learn` 分开统计 Agent 传输在线率、已知 package 覆盖率与完整 package+Activity 覆盖率；只有完整上下文覆盖和稳定度都达标时才称为“高可信 Agent 联合人工学习会话”，fresh + unknown 不再可能误升高可信；
- LuCI 开始学习前直接显示电视 Agent 当前识别的 App/Activity；Agent stale/missing 时仍允许采集，但明确降级为 network-only；
- `scripts/evaluate-generalization.py` 同时支持旧 v3 和新 v5。读取 v5 时直接按真实 package 做 leave-one-app-out，不再依赖人工填写腾讯/爱奇艺/芒果标签；
- v5 与 v3 一样由 N1 持久数据根管理，mmc 暂不可用时只落 `/var/run`，恢复后一次性合并；总 append-only 持久预算仍为 1 MiB；
- Agent package/Activity/audio/screen 与 TVG2 诊断字段都是学习证据，不是独立计费授权；package-only 与 unknown 上下文不会绕过 confirmed-pause / home-only 安全门槛。

## 代理工具隔离是硬约束

TV Guard 的网络控制实现遵循以下不可越界规则：

- 所有 iptables 写操作统一经过一个硬编码的 `raw` 表入口，并使用短时 xtables 锁等待；禁止写 `nat`、`mangle`、`filter`。
- 禁止 `TPROXY`、`REDIRECT`、`MARK/CONNMARK`、`DNAT/SNAT`、`NOTRACK`、策略路由修改、网络 sysctl 修改和全局链清空。
- 核心入口必须同时限定 **电视 IPv4 + br-lan**；正式封禁只可能命中这台电视经过 N1 的 IPv4 流量。
- 回程观测规则没有 `-j` / `-g` 判决目标，只计数；默认关闭，而且不参与儿童计时或 gate。
- TV Guard daemon 不订阅全局 firewall reload，不重启/重载代理服务，也不调用全局 firewall restart/reload。
- FW3 调用 TV Guard include 时，即使 TV Guard 自身同步失败也只记录日志并返回成功；不能把自身故障传播成全局 firewall/代理 reload 失败。
- 正式 `enforce on` 除双开关外还要求运行时隔离审计精确返回 `ok`；未知或异常状态都拒绝开启。
- 安装和卸载只操作经路径/type 校验确认属于 TV Guard 的 `firewall.tvguard` include；同名外部 section 会被保留。
- 运行时只读隔离审计会检查 TVG 规则是否越界；异常时实验观测拒绝启用，核心规则也拒绝继续修改。
- CI 会扫描并拒绝任何未来引入的代理表、策略路由、全局链或代理服务操作。

这些约束用于保证 TV Guard **不重新配置现有代理工具，也不改变其他设备的代理路径**。正式封禁开启后，电视自身被 TV Guard 阻断时当然不会再把该电视流量交给代理，这是产品的预期控制结果，不属于代理配置被修改。

## 保护开关

`/etc/config/tvguard` 中默认：

```uci
option enforce '0'
option allow_enforcement '0'
option observe_reply '0'
```

双开关未同时开启时不允许 TV Guard 主动封禁电视。回程观测开关也默认关闭，其开启不赋予封禁权限。**不要在完成正式网络阻断专项验收及可靠回滚准备前打开正式封禁。**

网络控制仅覆盖实际经过 N1 的 IPv4 数据包。电视如果手动换网关直接走主路由，N1 无法可靠阻止；严格防绕过需要主路由配合。

## 开发和验证

- 代码：[PR #1](https://github.com/wekingchen/luci-app-tvguard/pull/1)
- 构建：PR Checks 下 `package` 产出开发版 IPK（具体版本以相应 Action 产物为准）；v0.1.11 观察模式下的操作日志、移动端界面与代理兼容自检已由用户确认在 N1 通过；后续版本仍需逐版验收。
- `tests/test-controller.sh` 验证额度、奖励以及“高回程流量不能影响计时/gate”；`tests/test-firewall.sh` 验证代理样例规则在同步、观测、gate 切换和卸载前后保持原样。
- `tests/test-proxy-isolation.py` 是源码硬门禁；`tests/test-isolation-audit.sh` 验证 N1 运行时隔离审计；`tests/test-package-safety.sh` 验证安装/卸载不会取得或删除外部 firewall section。
- 候选包内置 `tvguard-compat-check`：仅在三项安全开关均为 0 时运行，执行一次 TVG 自身 sync，并验证 raw/mangle/nat/filter 的所有非 TVG 规则前后完全一致。
- 新增回程观测仅在开发分支和模拟环境中通过测试；N1 尚未启用或验收回程观测，继续保持关闭。
- [通用识别、验证方法及已知限制](docs/CALIBRATION.md)
- [设计与已知限制](docs/DESIGN.md)
- [N1 联调与回滚清单](docs/TESTING.md)

> 开发版 IPK 能打包不代表已在 N1 验证。请勿将其视作稳定可用版本。
