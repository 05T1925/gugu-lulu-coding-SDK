# 经验卡片

一条经验一个文件：`L<编号>-<英文短名>.md`，编号只增不复用。卡片的内容已完整写进 Rule、Skill 或另一张卡时，独有细节并进去后删卡，并在目标里留「由原 Lxxxx 并入」；这些号不再分配，`wskill lesson new` 会跳过它们。

```bash
wskill lesson new --title "..." --kind pitfall --tags git,worktree
wskill lesson list [关键词] [--kind pattern|pitfall|rule|tool|decision]
```

写法见 `skills/experience-capture/SKILL.md`。`wskill check` 会拦下四节不全、留着模板占位、或已标「由原 Lxxxx 并入」却没删的卡。**只写方法，不写非公开信息**；提交前 `wskill scan --worktree` 必须 0 命中。
