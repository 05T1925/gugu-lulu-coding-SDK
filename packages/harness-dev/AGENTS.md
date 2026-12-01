# Harness 开发

- 写或改 Skill、Rule、Doc、包说明前读 `skill-authoring`；新建前先 `wskill search --ignore-include <词>`，已有就改那一份。
- 物料头部要写 description（什么时候用、能做什么）、defaultVisibility 和 metadata 六维；取值用 `wskill tags <维度>` 查，没有合适的值先按 `spec/tags.json` 的 rules 判断要不要加。
- Rule 正文用六节模板（`packages/harness-dev/docs/rule-template.md`）；要能按任务自动选中就写 `when`。
- 改完跑 `wskill check`，再 `wskill apply` 看投影结果；只改 `packages/` 下的源文件，不改 `.agents/skills/` 和 `*.gen.md`。
- 引用别的 Skill 写名字；引用别的包里的文件写从仓库根出发的路径，不写跨出 Skill 目录的 `../`。
- 要学一个新技术栈或新仓库时用 `learning-tutor` 建档案和带优先级的大纲；要给别人长期用的 Skill 按 `skill-authoring` 的 references/skill-lifecycle.md 走准入和版本规则。
- 想知道该补哪些物料，先用 `agent-session-review` 复盘一批真实会话：按用户纠正的原话归类，再决定补知识、规则还是检查项。
