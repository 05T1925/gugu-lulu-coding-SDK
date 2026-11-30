---
name: streaming-agent-gateway
description: 把已有同步/unary 服务升级为流式 Agent 网关时使用：LLM 调用从 Java/其他语言迁到 Python Agent、unary RPC 升级为 server-stream、多 slot 并行生成顺序转发、首帧保兼容；做 AI 对话后端迁移、流式改造、gRPC streaming 时读。
defaultVisibility: visible
metadata:
  activity: [design, implement, review]
  platform: [server]
  stack: [python, java, llm-agent]
  concern: [performance, stability, code-quality]
  env: [any]
  purpose: [general]
---

# streaming-agent-gateway：流式网关迁移

## 先把「动 / 不动 / 删」写成表

迁移前，把所有触及的类/函数分成三列。评审对着表逐项核，不靠架构图想象。

| 类别 | 示例 | 迁移策略 |
|---|---|---|
| 迁走（LLM 调用） | 模型平台的客户端类、`callStreaming`、串行 `callBlocking` | 改成消费 gRPC slot 流 |
| 保留（决策/骨架/落库） | 意图→Function 链、骨架拼接、`history_cache` 写入 | 完全不动 |
| 删除（历史遗物） | 旧 HTTP 直连 LLM 的 Client、未使用的 Streaming Handler | 新链路通后删除 |

## 首帧保兼容

server-stream 的**第一帧**必须是原来 unary 的完整响应对象（含所有 attr/ctx），
旧消费者拿到首帧行为不变；LLM token 作为**后续帧**追加在同一调用生命周期里。

```
unary   旧协议: → (等待 N 秒) → AIRecoResponse
stream  新协议: → 首帧: AIRecoResponse (立即) → 后续帧: LLM token chunks
```

这样零兼容成本：旧消费者只用首帧，新消费者同时消费后续帧。

## 多 slot 并行生成，下游顺序消费

有多个并发 LLM 产出（主答案 slot=MAIN_ANSWER、相关搜索 slot=REL_SEARCH、
Plan 步骤 slot=PLAN_STEP(i)）时：

- **生产侧**：`asyncio.gather` 并行调 LLM，不等慢的那个
- **转发侧**：按 `step_index` 顺序转发给下游，下游看到有序的 token 流
- **消费侧**：Java Function 只从 `AiChatStreamContext` 按 slot 读，不再直接调 LLM

> 并行换的是延迟（P50 4-5s → 1-1.5s），顺序换的是确定性——两者不冲突。

## 验证切片

- [ ] 新链路首帧内容与旧 unary 完整响应一致
- [ ] `asyncio.gather` 并行；下游按 step_index 顺序接收
- [ ] 旧 HTTP 直连 Client 已删除，`make check-imports` 通过
- [ ] Plan 步骤 P50 下降达目标（需在联调环境确认）

## 反模式

- 迁移时把「意图→Function 链」也一起挪走 → 一次改动太大，风险高
- 新旧两套 LLM Client 并存超过一个迭代周期 → 保留了暗路，出问题不知道走哪条
- 首帧不带旧响应 → 旧消费者全部需要同步修改
