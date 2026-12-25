# TVGuard 开发交接与版本维护

## 当前基线

- 主线是 main；当前发布 v0.1.18-r3，发布 tag 指向 `5c3fa3e33d073f8293a1ebaa5dde266e95202c0c`，只读历史版本及原始 N1 r27 回滚包保持不变。后续纯文档提交可使 main 超前，不代表 r3 Release 内容变化。
- 主包分 N1 all（仅该 XFS 平台）及 x86_64；Agent 0.3.8/API23/versionCode21 固定证书；Bridge 0.2.8-r4 内置。r3 修复家长自定义名称随有效授权恢复，旧 r2 文件没有该字段。
- [测试](TESTING.md) 列明 PR、main、发布和实体环境的实际证据与待验证边界。近期重点是新 x86 实体 r3 备份名称、真实播放/暂停、Bark 实收及下一次固件升级，不为追求形式完美反复修改稳定算法。
- [归档](ARCHIVE.md) 保留历史测量、失败原因、方案取舍与关键旧提交；不要把旧阶段“尚未开始”“仅 N1”“当前开发分支”当成如今状态。

## 接手顺序

1. 查看 git 状态与 main SHA、最近 release/tag/PR、实际 Actions 记录；不要假定工作区、旧分支或上一次模型上下文正确。
2. 读 [架构](DESIGN.md)、对应用户指南与实际代码。Core/Bridge/Android 三层独立版本，双平台代码路径显式分离。bug 先复现再修复，加负面与回归测试；不因想快速绿勾放宽安全或发布门禁。
3. 小功能在一个窄范围临时分支/PR 开发；本地夹具优先、CI 覆盖真实 entrypoint。打包时保持版本、cache key、release artifact、固定签名及测试预期一致；不要修改旧已发布 tag、附件或回滚包。
4. 全部规定的实际检查通过后再正常合入 main；主分支 CI 成功且 exact SHA 的同源测试产物才可预发行。核验发布元数据、资产、hash、签名和原始回滚包。不以 CI 代替真实家庭验收。
5. 合入后核对临时分支是否仍有独立提交，已合入且不再需要的清理。历史 release 分支、独立工作、已发布版本和诊断证据保留。不删红叉以制造成功。
6. 文档随实际代码更新，历史 Release 说明不重写。纯 Markdown 变更不需要重新发布相同版本；确认文档 PR 的检查及 diff 后，合并提交可明确 `[skip ci]` 避免重复触发 main 发布任务，不能应用于运行代码、配置或门禁变更。未通过的 PR 不得以跳过 CI 合入。

## 关键路径与常用查找

- 路由器实际入口、模式与防火墙：root/usr/libexec/tvguardctl、tvguardd、tvguard-fw*、tvguard-isolation-audit*；对应 tests/test-controller.sh、test-x86-nft.sh、test-proxy-isolation.py。
- 数据：root 与 profiles/n1 的 tvguard-data、root/usr/share/tvguard/portable.lua。恢复名单、配置项、敏感字段、快照、旧格式、事务回滚与预览必须一并考虑。涉及备份内容改变时，真实 rename/status 和 N1↔x86 双向、旧备份、未勾选、注入、撤销/断电回滚测试不可缺。
- 电视助手：tvguard-agent/app，AgentBridge 协议在 bridge/root/www/cgi-bin/tvguard-agent；密钥 32 个小写 hex，家长会话 hash 64 个 hex，不能混用。遇 403 优先确认本机绑定、地址、配对窗口或 key 协议。
- 防火墙: N1/fw3 与 x86/fw3/fw4 同时保护，MAC 真邻居、gate 观察与正式分离，必须保持代理、全局网络不变。切换或迁移不能在老/新网关同时控制一台电视。
- 安装：Makefile、native/、scripts/package-executables.txt、ipkg/、profiles/n1/ipkg；二进制产物从测试的精确提交发布。x86 独立 Docker 数据根是系统管理事项，不由 TVGuard 接管。其他固件仓库的 pin/.config 需要独立核实后才可以说明下一次固件包含此版本。

## CI 工作流说明

| 文件 | 作用 |
| --- | --- |
| .github/workflows/ci.yml | 聚合静态、完整测试及打包；PR 和 main |
| device-binding.yml | 两平台绑定、真实 netns、防火墙、候选包与 N1 离线套件 |
| x86-openwrt-vm.yml | 官方固定 OpenWrt VM 的真实装包、网络、重启与备份 |
| tvguard-agent-bridge.yml | 真实 Bridge 协议、融合、集成及包验证 |
| tvguard-agent.yml | Android6 构建、测试、固定签名 |
| tvguard-agent-integration-gate.yml | PR 跨模块联动 gate |
| release.yml | exact main 成功 CI 产物、固定 signer 与回滚包校验、不可变预发行 |

本地跑 `sh scripts/build-ipk.sh`、`sh scripts/build-n1.sh`、`python3 tests/test-native-openwrt-package.py`；Lua 5.1、Node、Python、POSIX sh、实际 netns/OpenWrt/Android 环境依任务准备。运行前阅读测试代码，不在真实路由器直接运行写入型测试。

完成时用易懂中文报告改动、测试、真实边界、发布版本、链接、清理情况。若仍需实体操作，给单一可复制步骤，不让用户在多套命令之间猜测。
