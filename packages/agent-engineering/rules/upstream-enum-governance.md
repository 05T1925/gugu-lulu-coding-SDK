---
id: upstream-enum-governance
level: should
description: 服务依赖上游 Agent/中台服务、上游协议枚举会渗进下游多个文件时读：设唯一防腐层、枚举遍历契约测试、子类型兜底、能力协商与消费者驱动契约，让上游加枚举不再改下游 N 处。
defaultVisibility: visible
when:
  operations: [code-change, design]
  surfaces: [server, llm]
  effects: [none]
phases: [design, implement, review]
verification: [single-translation-point, enum-contract-test, unknown-fallback, capability-negotiation]
metadata:
  activity: [design, implement, review]
  platform: [server]
  stack: [java, python, llm-agent]
  concern: [code-quality, stability]
  env: [any]
  purpose: [general]
---

# upstream-enum-governance：上游的词只翻译一次

**根因**：上游服务每加一个枚举值，下游就要在多个文件里各改一处；漏一处就静默出错。根因不是"没分层"，而是没有唯一的翻译点，每处都按"就近"复制一份枚举镜像。

## Scope
- 下游服务消费上游 proto/协议枚举（意图、技能、动作类型、展示形态等）的场景。

## Required practices

**唯一翻译点**：
- 全仓只有一个类认识上游枚举，把它翻译成下游自己的概念（如 `AnswerShape`）。
- 上游魔数（如 actionType 之类的协议码）在防腐层里变成具名的 `ActionKind`。
- 协议 DTO 与内部模型分离：端协议 / 上游协议 / 内部模型三类不混用同一个类型。

**契约测试**：
- 遍历上游枚举所有值，断言每处翻译对每个值都**显式登记**过（不是靠 default 兜底）。
- 上游 proto 升级时 CI 报红，而不是等线上下反馈。

**未知值兜底**：
- 不认识的值必须有兜底形态 + 计数指标/告警（`unknown_intent` / `unknown_skill`），
  不静默归"其他"或静默隐藏。
- 新意图初期复用已有的父形态，用子类型属性区分；下游不认识子类型时仍按父形态正常展示，不丢内容。

**发版解耦**：
- 请求带 `supported_shapes` 或协议版本，上游对不支持的下游自动降级。
- 消费者驱动契约（CDC）：下游维护"每种枚举样例 → 期望形态"，放进上游 CI。

**关系显式**：
- 在上下文映射里写明是遵奉者（直接用上游的词）还是客户-供应方（用防腐层翻译）。

## Forbidden practices
- 在下游多个文件里各自 case/switch 上游枚举。
- 用默认分支吞掉未知值而不计数。
- 以"记得同步改"作为发版协调方式。

## Verification
- 上游新增一个枚举值时，下游只改翻译表 1 行；契约测试通过或在缺失时失败。
- 未知值走兜底形态并有计数，不静默丢展示。

## Exceptions
- 上游枚举很少变化、且下游只有一处消费时，可以不单独建防腐层，但要有枚举遍历测试。
