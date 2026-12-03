---
description: 新写或重写一条 Rule 时读：Rule 头部字段（id、level、when、requires、verification）和正文六节模板，以及什么时候用 must、什么时候用 should。
defaultVisibility: visible
metadata:
  activity: [document]
  platform: [any]
  stack: [any]
  concern: [code-quality]
  env: [any]
  purpose: [template]
---

# Rule 模板

## 头部

```yaml
---
id: kebab-case-唯一标识          # 全局唯一，别的物料按 id 引用它
level: must | should            # 冲突时谁优先，见下
description: 什么时候该读它（写触发条件），读了能知道什么
defaultVisibility: visible      # visible 进 RULES.gen.md 索引；searchable 只能搜到
when:                           # 可选：按任务画像自动选中；键之间是「且」，同键多值是「或」
  operations: [code-change, call-external]
  surfaces: [http, rpc]
always: false                   # 可选：true 表示每个任务都选（红线类）
phases: [design, verify]        # 可选：在哪些阶段必须遵守
requires: [另一条规则的-id]       # 可选：选中我时一并要读的规则
verification: [timeout, retry]  # 可选：verify 阶段要逐项给出证据的检查点
metadata:
  activity: [...]
  platform: [...]
  stack: [...]
  concern: [...]
  env: [...]
  purpose: [general]
---
```

`when` 的维度只有六个（operations、languages、surfaces、effects、platforms、phase），取值只能用受控词表 `spec/profile.json` 里的正式值（`wskill rules --vocab` 查看；别名、拼错、`any`、`none` 都会被 `wskill check` 报错，因为这样的规则永远选不中）。不限某一维就不写这个维度。专项规则的 operations 写专项动作（如 change-agent-tool、call-external），不要只写 code-change：那样凡是改这一层的任务都会选中它。词表缺值时先在 `spec/profile.json` 里加（写清 when），再用。完整取值和含义只在词表里维护（`wskill rules --vocab`），这里不再另列一份——以前这里列的 merge-request、database、user-data 等值词表里没有，照抄会写出选不中的规则。

## 正文六节

```markdown
# <规则名>

## Scope
- 什么改动适用（一两行）。

## Required practices
- 必须做到什么；可验证的约束。

## Forbidden practices
- 不许做什么。

## Verification
- 要覆盖哪些场景、给出什么证据。

## Tool handoff
- 需要哪个 Skill 或命令去执行/查询。

## Exceptions
无；例外必须说明依据、风险、回滚方式并取得人工确认。
```

## must 还是 should

- **must**：违反会造成资产破坏、安全问题、关键事实漏查或绕过门禁。和用户对话里的要求冲突时，以 must 为准——所以必须写清**违反的后果**和**Agent 能自己判断的触发条件**。
- **should**：默认这么做；用户另有要求时听用户的。一般的行为偏好都属于这一级。

能做成自动检查的规则，优先做成 `.wskill/gate.json` 里的一条检查，Rule 里只写为什么和怎么修。
