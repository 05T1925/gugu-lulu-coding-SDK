---
id: config-and-flags
level: should
description: 新功能上线、读写配置、加功能开关或灰度时读：先有开关再改代码、安全的默认值、单一读取入口、回读与回滚，以及连接信息不进代码。
defaultVisibility: searchable
when:
  operations: [write-config, add-feature, gray-release]
phases: [design, implement, verify, release]
verification: [flag-off, flag-on, missing-config, rollback]
metadata:
  activity: [design, implement, release]
  platform: [server]
  stack: [any]
  concern: [experiment, security]
  env: [any]
  purpose: [general]
---

# 配置与开关

## Scope
- 新功能上线、配置读写、功能开关、灰度、AB 实验。

## Required practices
- **先有开关再改代码**：新行为默认关闭，可观测、可回滚。
- 开关关闭、未命中、配置缺失或读取异常时，回落到安全的原有行为。
- 开关和配置在**一个入口**统一读取并做决策（一个 Provider/Flags 模块），业务代码不散落读取。
- 默认值的取舍：可降级的业务开关给默认值；「写到哪个库」这类目标绑定做成缺失就启动失败。
- 连接信息（地址、账号、密码、token）不进代码和普通配置文件：代码只写资源名或环境变量名，密钥放密钥管理。
- 改配置后回读实际生效值，记录目标环境、值、灰度范围和回滚值。回读要在运行中的进程里做：默认值不等于生效值；进程内缓存了开关的，冷启后再回读；被重定位（shaded）的依赖要用重定位后的属性名，改原名静默无效；验证开关关闭分支前，先确认读到的确实是 false，否则反例无效（见经验卡 L0112）。

## Forbidden practices
- 不无开关上线有风险的新行为。
- 不用开关跳过既有的校验、幂等或安全逻辑。
- 不硬编码可调参数（阈值、超时、比例）在业务代码深处。

## Verification
- 覆盖：开关关、开、配置缺失/异常回落、回滚。

## Tool handoff
- 生产配置变更走 `safe-ops`。

## Exceptions
无；例外必须说明依据和回滚方式。
