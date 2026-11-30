# 个人开发怎么用这套东西

## 一次性配置

```bash
cd <wentao-skill 所在目录>
bin/wskill apply                                              # 按默认选择投影出 .agents/skills 和 *.gen.md
bin/wskill install --bin --host claude,codex,agents           # 看计划
bin/wskill install --bin --host claude,codex,agents --apply   # 软链 wskill 命令和投影出的 Skill
```

- `~/.local/bin` 加进 PATH
- 想在 WorkBuddy 里也用：`--host workbuddy`（和那里已有的同名 Skill 冲突时自动跳过）
- 按技术栈加装包：

```bash
wskill config get                         # 先看个人层现在是什么
echo '{"harness":{"packages":{"backend":{"include":true},"llm-agent":{"include":true}}}}' | wskill config set
wskill install --apply                    # 新投影出来的 Skill 也链出去
```

## 按任务切换场景

```bash
wskill scene save backend-day --name 后端日常     # 把当前选择存起来
wskill scene apply zero --dry-run                 # 想让 Agent 安静一点：Skill 只能手动调用、不注入索引
wskill scene apply zero --yes
wskill scene apply backend-day --yes              # 切回来
```

## 偏好

```bash
wskill pref list
wskill pref set core/git.autoPush false           # 不自动推送
wskill pref set core/workflow.confirmDesign risky # 只有高风险改动先确认方案
wskill pref set core/verify.tdd bugfix            # 修 bug 必须先有失败测试
```

## 新项目 / 接手项目

```bash
cd my-project
git init                     # 如果还不是仓库
wskill init --apply --claude
```

然后花 10 分钟补 AGENTS.md 的「项目事实」三行：目录、事实源、禁区。这是收益最高的 10 分钟。

想让这个项目的 Agent 直接看到方法库的规则索引：在方法库里 `wskill apply --target <项目目录>`。

## 日常一个任务

| 阶段 | 你说 / 你做 | Agent 做 |
|---|---|---|
| 想法不清 | 「我想做 X」 | `brainstorm`：一次一个问题，给 2～3 个方案 |
| 开工 | 「做 X」 | `dev-loop` 核实现场；`wskill rules` 选规则；`wskill delivery create` + `wskill flow start` |
| 计划 | 复杂任务说「先写计划」 | `write-plan`：不留占位的任务清单 |
| 实现 | 看它的边界说明，有异议就提 | `tdd` 红-绿-重构，最小改动 |
| 修 bug | 「修一下 X」 | `systematic-debugging` 先根因，再 `tdd` |
| 验证 | 「验证一下」 | `verify-gate`：`wskill gate`；`acceptance-matrix` |
| 自审 | 「review 一下」 | `self-review`；高风险 `dual-review`；结论 `wskill decide` |
| 提交 | 「提交」 | `git-hygiene`：只 add 本任务文件，`wskill scan --staged` |
| 收尾 | 「收口」/「记一下」 | `wskill flow advance` 走完 → `wskill delivery close`；`experience-capture` |

## 有副作用的事

发版、部署、删数据、批量改文件之前，说一句「按 safe-ops 来」，或直接用 `wskill.evidence` 写脚本。

## 每周 15 分钟

```bash
wskill delivery list                      # 这周做了什么
wskill lesson list --kind pitfall         # 最近踩的坑
```

- 同类坑出现两三次 → 写成 Rule（带 `when` 让它能被自动选中），或者加一条门禁检查
- 一套做法反复用 → 写成 Skill（`skill-authoring`）
- 用不上的规则 → 删掉或改成 searchable

## 给 Agent 的提示语模板

```text
按 dev-loop 来：先核实现场并写出入口/owner/改动/验证切片；
用 wskill rules 按画像选规则并读完 required；等我确认后再改；
改完跑 wskill gate，交付说明按「改了什么/怎么验证/没验证的/风险」四段写。
```
