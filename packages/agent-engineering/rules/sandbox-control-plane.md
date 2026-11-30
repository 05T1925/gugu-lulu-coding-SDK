---
id: sandbox-control-plane
level: should
description: 给 Agent 接入代码执行/文件/Shell 沙箱时读：生命周期由控制面独占、执行面只做数据通道；逻辑会话、物理实例、运行租约三者分开建模；归属键来自可信身份；先探测再宣告就绪；沙箱不可用时严格失败，不回退到本地执行。
defaultVisibility: visible
when:
  operations: [code-change, design]
  surfaces: [server, llm]
  effects: [none]
phases: [design, implement, review]
verification: [lifecycle-single-owner, trusted-owner-key, probe-before-ready, fail-closed-no-local-fallback]
metadata:
  activity: [design, implement, review]
  platform: [server]
  stack: [java, python, rust, llm-agent]
  concern: [security, stability]
  env: [any]
  purpose: [general]
---

# sandbox-control-plane：沙箱的生命周期只有一个主人

**根因**：模型生成的命令、第三方 Skill 脚本如果跑在服务进程容器里，就能读到服务的文件、
环境变量、网络和凭证——风险边界与服务完全重合。而把执行挪进沙箱后，又常见三个坑：
沙箱谁创建谁回收说不清、按会话 ID 复用导致跨用户串用、沙箱挂了悄悄退回本地执行。

## Scope
- Agent 的 Shell、脚本、文件读写、Skill 执行、需要落盘的大结果。

## Required practices

**分层**：
- 控制面（一般是业务后端）独占生命周期：创建、探活、租约、复用、回收、持久化。它是唯一事实源。
- 执行面只把文件/命令操作发到控制面已准备好的实例，不自己创建实例，也不代理大块数据给控制面。
- 低频生命周期流量走控制面，高频执行流量直连沙箱。

**三个概念分开建模**：

| 对象 | 含义 | 生命周期 |
|---|---|---|
| 逻辑会话 | 业务会话与沙箱资源的稳定绑定 | 跟随业务会话 |
| 物理实例 | 实际容器 | 可创建、复用、失效、回收 |
| 运行租约 | 某一轮对当前实例的独占使用权 | 从获取到释放或超时 |

- 状态拆成「实例主状态」（CREATING/READY/CLOSING/CLOSED/CREATE_FAILED/LOST）和
  「会话操作子状态」（UNBOUND/IDLE/IN_USE），列出合法组合。
- 归属键 = 环境 + 项目 + Agent + **可信身份** + 会话 ID 的哈希；身份取自认证上下文，不信任调用参数。

**就绪与隔离**：
- 启动时先实际探测隔离层（文件系统白名单、系统调用过滤）生效，再写就绪标记；探测失败不对外服务。
- 身份变量、PATH、动态库加载变量、代理等由沙箱托管，客户端传入的环境变量不能覆盖。
- 命令直接 exec，不经过 shell 拼接；超时杀整个进程组；输出有上限。

**回收**：
- 正常结束回到 IDLE 复用；空闲超时、租约超时、执行结果不确定时才关闭。
- 续租间隔不超过租约的 1/3；底层平台的兜底 TTL 必须大于控制面的空闲回收时间，只作为控制面异常时的兜底。
- 孤儿实例用数据库条件更新（CAS）回收，不靠内存标记。

## Forbidden practices
- 沙箱初始化失败或实例不存在时，回退到本地执行或在执行面自行新建实例。
- 只按会话 ID 复用沙箱。
- 隔离层未生效时只打一行日志继续执行（健康检查看不到）。
- 对结果未知的命令自动重试（见 `unknown-outcome-reconcile`）。

## Verification
- 同一会话 ID 在不同用户/项目下拿到不同实例。
- 关掉隔离层能力后服务拒绝就绪；沙箱不可用时请求失败而不是在本地成功。
- 租约过期后旧持有者的执行被拒绝。

## Exceptions
- 轻量隔离（如 namespace 级）只适合内部高可信场景，不能当作强对抗多租户边界；文档里要写明这一点。
