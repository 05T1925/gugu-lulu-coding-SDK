---
name: progressive-skill-disclosure
description: 要把可复用能力做成 Skill、或设计 Skill 在 Agent 系统提示里的加载策略时使用：索引只含 name/description/tags 进 prompt，正文按需加载，5 分钟 TTL 缓存，本地 handler 懒加载。避免全量塞进上下文。
defaultVisibility: visible
metadata:
  activity: [design, implement]
  platform: [server, cli]
  stack: [llm-agent, node, python]
  concern: [performance, api-contract]
  env: [any]
  purpose: [general]
---

# progressive-skill-disclosure：索引入 prompt，正文按需加载

## 问题

Skill 越积越多，全量塞进系统提示 → 上下文预算耗尽、无关 Skill 干扰模型、成本上升。

## 解法

**三层分离**：

```text
系统提示注入：Skill 索引（name + description + tags）
                ↓ 模型选择调用 load_skill(name)
按需加载：Skill 正文（使用说明、约束、示例）         ← TTL 缓存 5 min
                ↓ 模型选择执行 run_skill(name, args)
懒加载：本地 handler（handler.mjs / skill.py）       ← 首次调用时动态 import
```

## SKILL.md 格式

```markdown
---
name: my-skill          # 和目录名一致，全局唯一
description: 一句话说清「什么时候调用这个 Skill」（20–1024 字）
defaultVisibility: visible | searchable | hidden
metadata:               # 六维标签，取值来自 spec/tags.json
  activity: [implement]
  platform: [server]
  stack: [python]
  concern: [stability]
  env: [local]
  purpose: [general]
---

正文：给模型看的使用说明。200 行以内；包的说明只写别处没有的。
```

## 组件要求

| 组件 | 职责 |
|---|---|
| `SkillRegistry` | 扫描目录、注册、`.index()` 只返回三字段、`.body(name)` TTL 缓存 |
| `load_skill` 工具 | 参数 `name: string`；调用 `.body(name)` 返回正文；不存在返回 `null` 而不是报错 |
| `run_skill` 工具 | 参数 `name, args`；调用 `handler(args, ctx)` 执行；handler 不存在返回明确错误而不是跑别的 |
| 系统提示块 | `registry.systemPromptBlock()` 生成索引，放在系统提示末尾，不放在用户消息里 |

## 注意

- 同名 Skill：先注册的优先，后来者报 warning（不报 error）；一个 Skill 出问题不能让别的 Skill 消失。
- 本地 handler 失败：记录诊断后返回 `{ ok: false, error }`，不让异常冒泡给模型。
- 正文不缓存时会每次磁盘读；TTL 过期只影响下一次加载，不影响当前 turn 已用的正文。

## 验证

- 二次 `.body()` 命中缓存不读磁盘；TTL 到期后重读；`run_skill` 调用不存在的 Skill 返回错误而不是异常；并发注册同名 Skill 只有一个存活。
