---
name: realtime-voice-latency
description: 做实时语音或音视频 Agent（ASR → LLM → TTS、打断、全双工）时使用：把响应用 token / chunk 折算成毫秒、分层设延迟预算、区分级联与端到端、先量化首包再优化。用户问语音助手延迟、卡顿、抢话、打断、端到端时延、Benchmark 时读。
defaultVisibility: visible
metadata:
  activity: [design, measure, verify]
  platform: [any]
  stack: [llm-agent]
  concern: [performance, stability]
  env: [local, test-env]
  purpose: [general]
---

# realtime-voice-latency：先算账，再优化

## 先把时间单位统一

实时语音里所有延迟最后都要落到毫秒。两把尺子最常用：

| 尺子 | 换算 | 用途 |
|---|---|---|
| 音频 token | 1 token ≈ 80 ms（8 kHz 级帧） | 估生成侧时长：N token ≈ N × 80 ms |
| 视频/音频 chunk | 1 chunk ≈ 320 ms（4 token） | 估播放侧最小粒度：chunk 大小就是延迟下限 |

**结论**：chunk 320 ms 意味着任何"边生成边播"的方案，首包不可能低于这个粒度；想降首包只能缩 chunk 或改用更细的流。

## 延迟预算分层

```text
用户说完（VAD 判定）
  → ASR 出最终文本        ≤ 300 ms
  → 首 token（TTFT）      ≤ 500 ms
  → 攒够首 chunk          = chunk 时长
  → TTS 首帧              ≤ 300 ms
  → 网络 + 播放缓冲        ≤ 200 ms
  ─────────────────────────────
  端到端首响              ≈ 1.2～1.5 s（做语音助手的常见目标）
```

- 每一层单独测 p50/p95，不只看平均；p95 决定用户体感
- 总预算固定，子调用从总预算里扣，不各自设独立超时
- 首响和后续连续播放分开看：首响看 TTFT，连续看 chunk 供给是否跟得上

## 级联 vs 端到端

| 方案 | 优点 | 代价 |
|---|---|---|
| 级联（ASR + LLM + TTS） | 每段可替换、可观测、可单独优化 | 串行叠加，延迟是各段之和；打断要跨组件协调 |
| 端到端（原生流式） | 延迟低、语气与打断自然 | 难调试；能力升级要重训；可观测性差 |

**先跑级联 baseline，量出瓶颈在哪一段，再决定要不要端到端。** 没有 baseline 的端到端优化无法判断是否真的更好。

## 打断与全双工

- 打断要能**立即停 TTS**，并把已播文本回填给模型，避免"它以为说完了"
- 全双工需要 VAD + 回声消除；半双工至少要有 barge-in 阈值（音量 + 时长）
- 打断后重新计预算：打断不是重置，已消耗的 token 仍计费

## 评测

- 固定一组脚本化对话（含打断、抢话、长停顿、噪声），测首响、打断响应、完成率
- 记录环境：模型、采样率、chunk 大小、网络条件
- 报告分维度：延迟、打断正确率、内容质量；不要合成一个总分

## 反模式

- 只报平均延迟，不报 p95
- chunk 设得很大却声称低延迟
- 用"端到端更快"当结论，却没给级联 baseline 的数字
- 打断只停前端播放，不停后端生成
