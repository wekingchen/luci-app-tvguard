# 原生 OpenWrt / LEDE 固件集成

适用支持 opkg 的 N1（aarch64、专用 XFS 布局）及 x86_64（持久根/overlay），当前源代码版本 0.1.18-3。不要把 N1 profile 当成任意 aarch64 通用包。

## 固件仓库怎样集成

在固件仓库的既有 diy-part2（例如 x86 的 diy-x86-part2.sh）获取并固定已经验收的 TVGuard 源码提交/Release 到 `package/luci-app-tvguard`，在该目标 .config 选择 `CONFIG_PACKAGE_luci-app-tvguard=y`，沿用固件原有编译流程。不要把临时安装脚本另放到 Actions 发布工作流中。

```sh
make defconfig
make package/luci-app-tvguard/compile V=s
```

**IPK 在线更新不会自动修改另一个固件仓库的源码 pin。** 后续固件构建需确认实际指向当前期望版本、rootfs manifest 包含正确版本，并保留用户配置；不能仅因 GitHub Release 出现就认定下一次固件已内置。

## 代码的唯一打包路径

- Makefile 使用 OpenWrt `package.mk`；`scripts/stage-openwrt-native.sh` 将核心、指定平台 overlay、LuCI、整合 Bridge 与 native 专属文件分层组合并拒绝路径冲突。普通 IPK 用 `scripts/build-ipk.sh` / `scripts/build-n1.sh`，权限共同由 `scripts/package-executables.txt` 定义。
- 两种打包方式共用实际生命周期脚本（N1 有明确 profile 覆盖），不另写一份 postinst；声明 Lua、LuCI、rpcd、curl、uhttpd、jsonfilter 等依赖。
- 固件 rootfs 构建设置 IPKG_INSTROOT，不运行真实路由器的初始化。native 专属 `99-tvguard-native-init`、`S94tvguard-native-bootstrap` 在首启调用同一平台 postinst；N1 等待 XFS 挂载，x86 检查可写持久根，成功后禁用一次性启动项。缺少存储时拒绝假持久化，保留待初始化状态。
- 普通 opkg 升级使用实际 postinst；可能清理已执行或不存在的 native 一次性文件。不存在的旧服务/文件警告不等于升级失败；用[验收检查](TESTING.md)证实实际状态，不用强制覆盖用户 UCI。
- 固件不得打入用户的 XFS 数据、学习记录、Token、配对密钥、Bark ID 或私有配置。原生包不能依赖自定义工作流把数据写进去。

## 构建与真机边界

```sh
sh scripts/build-ipk.sh
sh scripts/build-n1.sh
python3 tests/test-native-openwrt-package.py
```

门禁分别对两平台独立 IPK 和 native staging 做文件字节、权限、钩子与差异清单校验。完整 LEDE 构建、固件 rootfs manifest 与真实开机仍要分别验证。固件更新前保留配置/备份；x86 Docker 独立盘另见 [存储说明](X86_64.md)。N1 升级后核对原 XFS 和 `/etc/tvguard` 软链接、Agent、远程、学习记录是否保持。
