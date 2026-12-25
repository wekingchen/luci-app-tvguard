# 多 App 泛化与真实计时回归方法

当前 TVGuard 沿用通用媒体上下文学习，不按腾讯、爱奇艺、芒果等品牌硬编码判定。历史 N1 实测的多 App 路径证据仍是重要反例和回归数据，不等价于任意新 App 或换网络都自动准确。

## 最小测试矩阵

| 真实场景 | 检查要点 |
| --- | --- |
| 播放/暂停 Activity 不同 | 是否完整上报；切换边界与实际 watch_seconds |
| 同一 Activity，音频 1/0 可分 | 成对学习、确认后免计，不靠音频单独判定 |
| 同 Activity 且音频相同 | UI 结构/时序、真实低码率负例；重叠保持 unknown/charge |
| App 首页与播放器共享 Activity | learned audio/nonplaying 与近期播放链；首页加载突发不晋升为播放 Activity |
| package-only / unknown、失联 | 有网络活动保守计时，不能产生未验证的免费状态 |
| 新 App 首次出现 | 强播放证据建立媒体上下文，不使用品牌白名单 |
| 576p/720p 免费视频、缓冲、切换码率 | 不把低流量、稳定低位或高 B/P 当暂停 |
| 1080p/4K、恢复播放、快速切 App、首页/待机 | 不退化计时，不延续上一个暂停状态 |

## 验证流程

先只读采集完整上下文与网络状态，人工标注真实播放、暂停与首页。必要时在[学习中心](CALIBRATION.md)各采集约 3 分钟；保留独立留出会话，不以正在学习的窗口作为泛化结论。检查累计秒数、结合 billing_state 和 combined_candidate 解释变化。真机 N1→x86 迁移后先观察，在发现分布改变时再补学，不强制重学所有 App。

开发运行 `python3 tests/test-generalization.py`、`python3 bridge/tests/test_fusion_matrix.py`、`python3 bridge/tests/test_real_576p_burst_guard.py` 和 `python3 bridge/tests/test_billing_hint.py`；配合 `scripts/evaluate-generalization.py` 使用实际采集但脱敏的 v3/v5 数据，验证留出 App。不把单次真实回归当统计泛化证明。

2026-11-16 N1 爱奇艺 learned UI、腾讯时序及芒果 learned audio 三条暂停路径已有真机 evidence，系统首页与芒果独立首页也有免计记录。2026-12-23 N1 MAC 换 IP 与计时回归通过；最新 x86/电视助手组合需实际播放与暂停复验。原始各阶段 Type A–E、r5–r11 推演、样本与失效反例保留在[归档](ARCHIVE.md)，新功能开发须参考。
