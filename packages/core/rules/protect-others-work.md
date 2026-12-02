---
id: protect-others-work
level: must
description: 执行任何会改动、移动、删除文件或 Git 状态的操作（stash、reset、clean、checkout、rebase、force push、批量删除、覆盖文件），或要杀进程、重启服务前适用：哪些动作不能自动做，遇到不属于本任务的改动怎么办，动进程或回收生成物前怎么确认归属，用户只要分析时不改代码。
defaultVisibility: visible
when:
  operations: [code-change, commit, delete-data, batch-operation, troubleshoot, incident]
phases: [implement, troubleshoot, release]
verification: [unrelated-changes-untouched, ownership-confirmed-before-kill]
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
- 用户要的是分析、定位、复盘、评估（「看看为什么」「分析一下」「先不要改」）时默认只读：不改代码和配置，不留临时日志或调试代码，不顺手修笔误；先给结论、证据和建议，等明确的修改指令；拿不准是分析还是修改时按只读处理，并问一句。平台已经负责的事（谁起服务、谁部署）和禁止的动作要显式写进上下文，缺了的事实 Agent 会用行动补位（由原 L0115 并入）。
- 杀进程、重启服务、清理临时文件前，先按锁文件或登记表确认它属于本任务（所有者、PID、启动参数），不按进程名模糊匹配，不取「最后一个」，不用 `pkill -f` 这类模糊匹配批量杀；集群操作显式指定命名空间或范围。会话回退、上下文压缩或换会话之后，对机器状态的记忆不可信，动手前重读锁和日志；归因「是谁干的」先查自己的命令和工具调用记录（由原 L0129 并入；依据：一次杀错下载进程的事故记录、一个部署工具库的流程规则、一次节点丢失排查中锁心跳阻止重复写入）。
- 自己启动的长任务（下载、训练、批处理）启动时写锁文件：PID、主机、参数、开始时间、所有者（所有者参数必填）；锁还活着就拒绝重复启动。锁里带心跳，靠心跳判断存活，不靠能不能枚举到进程。
- 工具往用户目录生成或回收文件时同理：生成物写固定标记（例如首行注释），只更新、删除带标记的；软链只删指向本工具所管源的那些；没有标记的（用户自己放的、Git 跟踪的）跳过并报诊断（由原 L0018 并入；本仓 `wskill` 的投影、安装、`init` 按此实现）。
- 选不到「不破坏」的路时，停下来问，不赌。
