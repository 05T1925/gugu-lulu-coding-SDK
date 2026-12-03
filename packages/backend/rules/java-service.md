---
id: java-service
level: should
description: 改 Java/Spring 服务代码时读：线程池、超时、事务、异常、幂等等常见硬约束，以及以目标仓 Checkstyle/formatter 为最终标准。
defaultVisibility: searchable
when:
  languages: [java, kotlin]
  operations: [code-change, commit]
requires: [observability]
phases: [implement, verify]
verification: [compile, checkstyle, targeted-test]
metadata:
  activity: [implement, verify]
  platform: [server]
  stack: [java]
  concern: [stability, code-quality]
  env: [local]
  purpose: [general]
---

# Java 服务

## Scope
- Java/Kotlin 服务端代码的修改和提交。

## Required practices
- 线程池用项目或框架提供的封装，必须给线程命名并写出用途（`order-sync-%d`），不用 `Executors` 的无界队列工厂方法。
- `Future.get()`、`CompletableFuture.get()` 等阻塞等待必须带超时。
- `@Transactional` 加在 public 方法上，事务内不做 RPC/HTTP 调用，事务尽量短。
- 业务异常用统一的业务异常类型并带错误码；catch 记录完整堆栈。
- 写接口和 MQ 消费者要有幂等（见 `state-and-idempotency`）。
- 端口、地址不写死；资源用逻辑名，环境差异由配置处理。
- 目标仓的 Maven/Gradle Checkstyle 和 formatter 是最终标准：import 不用星号，按项目约定分组；if/for 始终带花括号。

## Forbidden practices
- 不用 `CHECKSTYLE:OFF`、宽泛 suppression 或无关格式化规避问题。
- 不写空 catch；不 `System.out.println`。
- 不在循环里查数据库（N+1）；大集合分页/分批。

## Verification
- 编译 + Checkstyle + 定向单测通过，`git diff --check` 干净；记录命令和结果。仓库基线本身有大量 Checkstyle 违规时，只比改动文件或改动行上的违规数（见 Rule `evidence-before-done` 第 5 条）。
- 依赖服务注册、配置中心的代码本地验不了，部署到自己的测试环境验证（见经验卡 L0006：单测全过不等于服务能跑）。

## Tool handoff
- 构建命令以目标仓为准。

## Exceptions
无；例外说明依据。
