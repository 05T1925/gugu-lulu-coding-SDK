# 经验卡片

一条经验一个文件：`L<编号>-<英文短名>.md`，编号连续不重置。

```bash
wskill lesson new --title "..." --kind pitfall --tags git,worktree
wskill lesson list [关键词] [--kind pattern|pitfall|rule|tool|decision]
```

写法见 `skills/experience-capture/SKILL.md`。**只写方法，不写非公开信息**；提交前 `wskill scan --worktree` 必须 0 命中。
