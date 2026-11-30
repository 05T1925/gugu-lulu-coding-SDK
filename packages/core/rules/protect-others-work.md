---
id: protect-others-work
level: must
description: 执行任何会改动、移动、删除文件或 Git 状态的操作（stash、reset、clean、checkout、rebase、force push、批量删除、覆盖文件）前适用：哪些动作不能自动做，遇到不属于本任务的改动怎么办。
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
- 选不到「不破坏」的路时，停下来问，不赌。
