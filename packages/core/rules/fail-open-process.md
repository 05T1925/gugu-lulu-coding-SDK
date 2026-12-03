---
id: fail-open-process
level: should
description: 流程性检查、门禁、偏好配置或辅助工具出错、读不到、给不出明确结果时适用：什么时候继续、什么时候停，问题怎么记录和汇报。
defaultVisibility: visible
when:
  operations: [code-change, commit, verify]
phases: [verify, release]
verification: [findings-reported]
metadata:
  activity: [any]
  platform: [any]
  stack: [any]
  concern: [any]
  env: [any]
  purpose: [general]
---

# 过程不拦人，结论不放水

- 流程性检查跑不起来、工具缺失、偏好读不到、结果不明确，**都不是停下用户任务的理由**：用安全的默认值继续，把问题记成 `FINDING`。
- `FINDING` 在交付时集中说明：发现了什么、影响什么、建议怎么修。
- 这条**不放宽**两件事：
  1. 资产安全（见 `protect-others-work`、`no-secrets-in-git`）：不能为了继续而破坏别人的东西或泄密。
  2. 完成结论（见 `evidence-before-done`）：过程可以继续，但没拿到证据的部分不能说成通过。
- 写工具和 hook 时同理：hook 出错要放行，不能挡住用户手上的事；热路径不联网、不弹登录。
- 边界：钩子或门禁跑起来并给出了「失败」，不属于这里说的「出错」，不能跳过钩子继续；失败可能来自运行环境（工具链版本、PATH、系统属性和项目钉的不一致），先对齐环境再解读（见经验卡 L0147）。
