---
id: evidence-before-done
level: must
description: 准备宣称「完成」「修好了」「验证过了」，或写交付说明、提交说明、MR 描述时适用：完成要用哪一层的证据说明，没验的怎么写。
defaultVisibility: visible
metadata:
  activity: [verify, submit]
  platform: [any]
  stack: [any]
  concern: [code-quality]
  env: [any]
  purpose: [general]
---

# 用证据说「完成」

**违反的后果**：把没验证的说成通过，问题会在别人那里、在线上爆出来，而且会让之后所有的「已验证」都不可信。

1. 宣称完成前，必须跑过仓库规定的验证（`wskill gate` 或 `AGENTS.md` 里的命令），并引用**最后一次实际运行**的结果。
2. 结论只能覆盖证据那一层：单测通过不能说「功能正常」，部署成功不能说「接口验证通过」，一端验证不能说「需求完成」。
3. 没跑的验证必须写出来：范围 + 原因。不把「没跑」写成「通过」，也不省略。
4. 验证失败时继续修或报告阻塞，不宣称完成；不删测试、不弱化断言、不跳过失败用例来让它通过。
5. 既有失败（改动前就失败）要有证据（在基线上同样失败），写进 FINDING，不能当放行理由。
