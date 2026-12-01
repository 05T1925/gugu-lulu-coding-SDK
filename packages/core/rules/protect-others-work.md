---
id: protect-others-work
level: must
description: 执行任何会改动、移动、删除文件或 Git 状态的操作（stash、reset、clean、checkout、rebase、force push、批量删除、覆盖文件），或要杀进程、重启服务前适用：哪些动作不能自动做，遇到不属于本任务的改动怎么办，动进程前怎么确认归属，用户只要分析时不改代码。
defaultVisibility: visible
metadata:
  activity: [implement, submit, setup]
  platform: [any]
  stack: [any]
  concern: [stability]
  env: [local]
  purpose: [general]
---

# 不丢失、不覆盖不属于你的工作

**违反的后果**：用户或其他 Agent 的未提交改动、别人的分支、个人文件一旦被覆盖或删除，往往无法恢复。

- 不自动执行 `git stash`、`reset --hard`、`clean -fd`、`checkout -- <path>`、`rebase`、`push --force`。
- 不删除 Git 锁文件；先判断是活跃进程、权限问题还是陈旧锁，报告给用户。
- 遇到不属于本任务的未提交改动：不回滚、不纳入提交；需要隔离就新建 worktree 或分支，在新现场继续。
- 不批量删除（`rm -rf`、`find -delete`、`xargs rm`）。确需删除时一次一个明确路径；个人目录下的文件先移到废纸篓。
- 写文件前确认目标路径没有别人的内容；已存在就跳过或换路径，不覆盖。
- 用户要的是分析、定位、复盘、评估（「看看为什么」「分析一下」「先不要改」）时默认只读：不改代码和配置，不留临时日志或调试代码，不顺手修笔误；先给结论、证据和建议，等明确的修改指令（见经验卡 L0115）。
- 杀进程、重启服务、清理临时文件前，先按锁文件或登记表确认它属于本任务（所有者、PID、启动参数），不按进程名模糊匹配，不取「最后一个」。会话回退、上下文压缩或换会话之后，对机器状态的记忆不可信，动手前重读锁和日志（见经验卡 L0129）。
- 选不到「不破坏」的路时，停下来问，不赌。
