# 两层 SDK：过程纪律与运行时契约

这套东西由两个 SDK 组成，管的是同一个命题的两个高度：

```text
            写代码的过程                          程序跑起来的过程
   ┌──────────────────────────────┐   ┌──────────────────────────────┐
   │  wskill（Python）             │   │  loom（Node，runtime/）      │
   │  规则选择 · 阶段状态机 · 门禁 │   │  事件日志 · turn 循环 · 编排 │
   │  证据 · 决策账本 · 经验卡片   │   │  工具受管 · 指标 · 调研      │
   └──────────────┬───────────────┘   └──────────────┬───────────────┘
                  │                                   │
                  └──────────── 同一条原则 ────────────┘
                    声明的东西必须在真实路径上被执行
```

## 同一条原则，两处落点

| 原则 | 过程层怎么落 | 运行时层怎么落 |
|---|---|---|
| 声明即执行 | `wskill gate`：配置里写的检查必须真跑，不跑要说明原因 | `tools.mjs`：`timeoutMs` 用 Promise.race 真切断；`maxTurns` 真限制轮数 |
| 状态可重建 | 阶段文件、决策账本、交付记录，换台机器也能接着做 | 事件日志 + checkpoint，进程死了也能回放和续跑 |
| 上限显式 | `--base`、超时、`MAX_UNJUDGED` 都有明确值 | `concurrency`、`depth`、`sourcesPerAngle` 都有明确值 |
| 失败不静默 | 诊断分 error/warning，跳过要写原因 | 工具失败回错误消息，不吞异常；结构化输出失败返回 `null` |
| 只写方法 | 不出现组织名、项目代号、私有路径 | 不依赖任何内部服务，provider 可换 |

一句话：**过程 fail-open、结论 fail-closed**（`wskill`）和 **有界、可回放、契约在运行时执行**（`loom`），说的是同一件事。

## 为什么是两个 SDK 而不是一个

| 考虑 | 选择 |
|---|---|
| 语言 | `wskill` 面向仓库操作、文本处理、门禁，Python 标准库最省事；`loom` 面向流式 IO、SSE、并发编排，Node 生态最直接 |
| 依赖 | 两个都零第三方依赖；合成一个会引入跨语言运行时 |
| 用途 | 一个在「还没跑」时用（写、审、交付），一个在「已经跑」时用（执行、恢复、度量） |
| 边界 | 两者不互相 import；唯一的交叉是门禁会把运行时测试一起跑 |

## 交叉点

1. **门禁**：仓库根 `wskill gate` 里有一项「运行时单测」，改动 `runtime/**` 时跑 `node --test`。过程层的门禁管住运行时层的回归。
2. **Skill 格式一致**：`packages/*/skills/<名>/SKILL.md` 与 `runtime/src/core/skills.mjs` 读的是同一种 frontmatter；`loom` 可以直接加载本仓库的 Skill 目录。
3. **经验回流**：运行时踩的坑写成 `notes/lessons/`，攒够两三次升级成 Rule 或包内 Skill——和过程层的沉淀流程是同一条。

## 怎么选

| 你在做什么 | 用哪层 |
|---|---|
| 接需求、改代码、评审、交付 | `wskill`：`dev-loop` + `wskill rules` + `wskill gate` |
| 写一个会调用模型、跑多步、要恢复的程序 | `loom`：`core/agent` + `flow` |
| 做一次需要出处的调研 | `loom` 的 `deep-research`，产物按 `delivery` 留痕 |
| 给 Agent 加能力包 | 两层都要：`SKILL.md` 放 `packages/`，需要本地执行时写 `handler.mjs` |
| 只想抄一条规则 | 读 `packages/agent-runtime/rules/`，不装 SDK 也能用 |

## 最小接入

```bash
# 过程层：投影 + 安装到本机 Agent
bin/wskill apply && bin/wskill install --apply

# 运行时层：拷走 runtime/ 即可，零依赖
cd runtime && npm test && node examples/quickstart.mjs
```
