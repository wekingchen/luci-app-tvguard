# 学习与诊断 · 播放、暂停、首页

TVGuard 管理电视设备，而非给每个视频 App 建白名单。正常使用无需每个 App 都做人工学习；如果迁移到另一网络或新版 App 导致计时偏差，才补采有问题的真实场景。

## 为什么不能只看 PPS

同一台电视的真实历史采样证明：正常播放与暂停的 PPS 区间重叠；免费 576p/720p 播放也可能呈现高 B/P、低 PPS 或周期性突发。故不能给一个全局低流量阈值，让所有低 PPS、stable_low、idle_overlap 免计时。播放器 Activity 也不等于正在播放或已暂停；音频提示不能单独作为真实播放结论。

当前方案：设备出站 IPv4 网络包计数 + 通用自适应和真机学习 + 新鲜 Agent 的 package、Activity、audio、screen、可选 UI 结构与时序。未知、失联、重叠与非严格确认的暂停保守计时。对已确认系统首页/App 首页、严格学习上下文暂停及允许的 shared nonplaying 提示才免计；主动封禁不产生可用于恢复额度的免费依据。

## LuCI 实际操作

1. 保持观察模式，唤醒电视，核对绑定与助手上报。让电视真实处在某一状态。
2. 「概览 → 学习中心」选择系统首页、视频 App 首页、正常播放、视频暂停之一，选 1/3/5 分钟（推荐 3 分钟）。根据真实画面选择，不要一边采样一边跳 App、快进、改变清晰度或锁屏。
3. 采集结束看有效样本数、Agent 链路覆盖、完整上下文覆盖和自动分析。网络-only/unknown 数据仍有诊断价值，不能声称高可信联合学习。
4. 对同一视频 App 的播放与暂停边界补学时，优先成对采样，使用实际低码率正常视频和真实暂停。然后在独立真实观看/暂停/恢复流程对照 watch_seconds 增量，而不是仅看显示标签。
5. 只在确认误计或漏计时补采对应场景，跨设备优先[迁移学习记录](PORTABLE_BACKUP.md)，但不同网络的分布不保证完全一致。

## 只读诊断

```sh
/usr/libexec/tvguard-status status
/usr/libexec/tvguard-status learning
/usr/libexec/tvguard-agent-bridge-report status
/usr/libexec/tvguard-agent-bridge-report summary
/usr/libexec/tvguard-data status
```

`combined_state/candidate` 是分类/证据而非唯一业务结果；watch_seconds、used_seconds、billing_state 及 gate 更重要。Agent 35 秒传输有效期、20 秒正式免计证据有效期不同。没有新鲜完整上下文，不能宣称暂停识别有效。

## 存储与开发

N1 持久目录 `/mnt/mmcblk2p4/tvguard`，x86 `/etc/tvguard`；学习数据 v3 网络聚合统计、v4 实验性回程观测、v5 Agent 联合样本、learning-sessions.csv 与 learning-last.txt，不记录视频内容。回程观测默认关且不授权计费；MAC 模式关闭。持久追加日志/学习采用 1 MiB 预算和保留策略，运行时诊断在 RAM；不把 RAM 回退当成成功持久化。

开发复验见[多 App 泛化](MULTI_APP_GENERALIZATION.md)、[验收](TESTING.md)；旧 v3/v4/v5 字段、逐版本诊断和真实 576p 反例详见[历史归档](ARCHIVE.md)。现行字段应以 tvguard-learn 和 evaluate-calibration/generalization 脚本为准，不以旧阶段固定阈值作为最新算法说明。
