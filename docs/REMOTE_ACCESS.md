# Cloudflare Tunnel · 远程访问

使用专为 TVGuard 家长遥控建立的 Cloudflare Tunnel。Docker 容器名称固定为 `tvguard-cloudflared`，只管理带 `org.tvguard.owner=luci-app-tvguard` 所有权标签的容器。不得接管其他 Tunnel 或修改代理、Docker 全局配置。

## 首次设置（N1 / x86）

1. 确保路由器持久存储、Docker 守护进程已正常运行。x86 如果是 squashfs/overlay，推荐为 Docker 使用直接挂载的 ext4 数据盘，见[x86 存储指南](X86_64.md)。
2. 在 LuCI「家长遥控」先启用独立 uhttpd 服务；匿名本机 CGI 应返回 401。
3. 在 Cloudflare 后台创建专用 Tunnel 与 Published application route，Service URL 只指向 `http://127.0.0.1:18765`（host 网络）。填写属于自己的公网域名；本仓库当前 LuCI 的公网地址显示常量为 `https://tv.rqqr.de`，仅适用于配置了该域名的部署。其他部署应使用自己的路由地址，必要时调整展示常量，不把别人的域名当成自动可用。
4. 管理员在路由器拉取镜像（TVGuard 不自动下载）：

```sh
docker pull cloudflare/cloudflared:latest
docker run --rm --network none cloudflare/cloudflared:latest --version
```

版本需不低于 2025.4.0，支持 `--token-file`。Lua/Bridge 不依赖 Docker；只有远程 Tunnel 需要 Docker。镜像检查失败先解决 Docker/架构/存储问题。

5. 在 LuCI「远程访问 → 维护与诊断」保存专用 Tunnel Token，点击启动。不要在终端命令、聊天或日志中直接粘贴 Token，不需要手工拼接 docker run。CLI 等效启动为 `/usr/libexec/tvguard-tunnel start`，但前提是 LuCI 已保存 Token。
6. 看容器、日志、Cloudflare 后台与手机蜂窝网访问。容器运行不等于公网已通：如果是 Host Error，优先确认本机独立家长遥控服务是否已启用并返回 401，不盲目重建容器。

## 容器、存储与更新

- 固定 host 网络、HTTP/2、仅本机 Metrics `127.0.0.1:20241`、`unless-stopped`、禁用容器内自动更新和有限日志。Token 通过只读文件挂载，x86 为 `/etc/tvguard/cloudflared/token`，N1 为 `/mnt/mmcblk2p4/tvguard-cloudflared/token`；不存入 Docker 环境、参数或 UCI。
- Docker 镜像可以在 Portainer/LuCI Docker 管理或终端手动拉取；正在运行的容器不会因 `docker pull` 或普通 restart 自动切换镜像。
- 在「远程访问 → 维护与诊断 → 本地镜像更新（高级）」选择「应用本地最新镜像」。模块比较容器与本地最新镜像 ID，按专用容器所有权安全替换，确认新的 HTTP/2 边缘连接注册及镜像 ID 后清理旧备份；失败尝试还原。外网短时中断，核心控制与 LAN 独立服务不受操作影响。
- 升级旧 auto/QUIC 运行容器时有受控 HTTP/2 迁移；如果原容器停止，不会在升级中擅自启动。不要手工删除用于回滚的专用旧容器或逐个清理陌生镜像。
- Token 与 Docker 数据盘分别管理；便携 .tvgb 不包括 Tunnel Token。新路由器需重新核对同一 Tunnel 的 Token、域名、家长遥控开关和回源；不要把旧路由器遗留容器当成已完成迁移。

## 只读诊断

```sh
/usr/libexec/tvguard-tunnel status
docker info --format 'Root={{.DockerRootDir}} Driver={{.Driver}}'
/usr/libexec/tvguard-tunnel logs | grep 'Registered tunnel connection'
curl --noproxy '*' -sS -o /dev/null -w '%{http_code}\n' 'http://127.0.0.1:18765/cgi-bin/tvg?action=status'
```

`storage_ready`、`configured`、`docker_ready`、`image_present`、`container=running`、`metrics_local`、`transport=http2` 与 `image_update=current` 说明本机条件正常；仍需真实公网请求。若版本探测报错，可运行上面的无 Token `docker run --rm --network none ... --version` 区分 overlay 挂载错误、容器启动失败和版本解析错误。

## 安全边界

家长遥控自身配对是必需认证。当前部署并未强制 Cloudflare Access；公网可加载配对页，长期 Cookie 泄露需立即撤销。若自行启用 Access，应正确验证策略和 JWT/AUD，并分别验证外层登录及内层配对。HTTP/2 是 cloudflared 到边缘传输协议，不等于内网回源自动加密。只允许可信局域网 HTTP，不在 WAN 端口映射 18765，不暴露 LuCI/SSH/RPCD/Docker。

N1 历史真实公网验收及 x86 新数据盘真实重启后手机访问均有通过记录；不代表未来 sysupgrade 或所有网络均无故障。见[测试与验收](TESTING.md)。
