---
name: experience-capture
description: 沉淀经验：完成一件事后复盘、踩了坑、学到一个好做法或工具用法、做了一次技术选型，或用户说「记下来」「沉淀一下」时使用。把经验写成脱敏、有证据、可搜索的卡片，并判断是否该升级成 Rule 或 Skill。
defaultVisibility: visible
metadata:
  activity: [document]
  platform: [any]
  stack: [any]
  concern: [any]
  env: [any]
  purpose: [general]
---

# experience-capture：把一次经验变成以后的默认做法

## 什么时候记

- 踩坑：花了超过 30 分钟才找到原因
- 好做法：在实习项目、开源项目或别人的代码里看到值得照搬的设计
- 工具：一条命令、一个参数省了你很多时间
- 决策：做了一次技术选型或取舍
- 规则：同一件事已经第二次提醒自己

## 怎么记

```bash
wskill lesson new --title "worktree 只隔离工作目录，hooks 和 config 是共享的" \
  --kind pitfall --tags git,worktree --source "实习中的思考与整理"
```

生成 `notes/lessons/L000N-<slug>.md`，按模板填四节：

```markdown
## 背景      在什么场景遇到（脱敏）
## 要点      一到三条，能直接照做
## 证据      可复核的出处；没验证过的标【待验证】
## 怎么用    下次遇到 ___ 时，先 ___
```

`kind` 只有五种：`pattern`（做法）、`pitfall`（坑）、`rule`（规则）、`tool`（工具）、`decision`（决策）。

## 脱敏（必须）

实习和项目里学到的东西，**只沉淀方法，不带走具体资产**：

- 不写：组织名、项目代号、私有系统名、私有域名、仓库路径、他人姓名、业务数据、指标数值、截图
- 不写：任何凭证、私有链接、未公开的产品信息
- 改写成通用说法：「配置中心」「代码托管平台」「某个 C 端 BFF 服务」
- 自定义敏感词放进 `.wskill/denylist.local.txt`（不进 Git），提交前 `wskill scan --staged` 会拦下

## 升级路径

```text
经验卡片 ──(同类出现第 2～3 次)──> Rule（packages/<包>/rules/<id>.md，写清触发条件和后果）
         ──(变成一套多步做法)────> Skill（packages/<包>/skills/<name>/，见 skill-authoring）
         ──(能自动检查)──────────> 门禁（.wskill/gate.json 里加一条检查）
```

能自动检查的，就不要只靠记忆。

## 查

```bash
wskill lesson list                 # 全部
wskill lesson list worktree        # 关键词
wskill lesson list --kind pitfall
```
