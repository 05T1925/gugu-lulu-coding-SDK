# 经验沉淀流程：从一次经历到 Skill

实习中的思考与整理总结，靠的是一套固定流程：先随手记，再提炼成通用卡片，最后升级成 Rule、Skill 或门禁。

## 原则：只沉淀方法，不带走具体资产

| 可以沉淀 | 不要写进来 |
|---|---|
| 做事的步骤、判断条件、检查清单 | 源码、配置、脚本原文 |
| 通用的架构模式和工程原则 | 私有系统名、私有域名、仓库地址 |
| 工具的公开用法 | 业务逻辑、业务数据、指标数值、实验结果 |
| 自己踩坑的现象和根因（脱敏后） | 他人姓名、组织架构、截图 |
| 对公开技术的理解 | 任何凭证、私有链接、未公开的产品信息 |

拿不准就不写，也要遵守自己签过的保密约定。

## 流程

### 1. 准备敏感词清单（只在本机）

```bash
cat > .wskill/denylist.local.txt <<'EOF'
# 不想公开的名字：项目代号、私有系统名、私有域名片段、人名，一行一个
EOF
```

这个文件被 .gitignore 忽略。`wskill scan` 和 pre-commit hook 会用它。

### 2. 随手记原始素材（不进本仓）

在自己的私人笔记里记：哪个仓库、哪条规则、哪次踩坑，带着原始上下文。

### 3. 提炼成通用卡片

```bash
wskill lesson new --title "<通用说法的标题>" --kind pattern --tags <标签> --source "实习中的思考与整理"
```

改写技巧：
- 系统名 → 角色名：「配置中心」「代码托管平台」「服务注册」
- 具体业务 → 抽象场景：「某个 C 端接口的流式响应」「多端共享的会话历史」
- 数字 → 量级或去掉：「几百个 Skill」「上百个仓库」
- 每张卡片都问一句：**换一个项目、换一个技术栈，这条还成立吗？** 不成立就再抽象一层，或者不记

### 4. 提交前检查

```bash
wskill scan --worktree      # 0 命中
wskill check                # 格式通过
git diff --cached           # 自己再读一遍
```

### 5. 升级

- 一张卡片被引用两三次 → 写成 Rule（`packages/<包>/rules/`）
- 一套多步做法 → 写成 Skill（`packages/<包>/skills/<name>/`）
- 能自动检查 → 加进 `.wskill/gate.json` 或 `wskill` 子命令

## 已经整理出来的内容

- `docs/methodology.md`：4 个立场、16 条规则
- `docs/harness-model.md`：包、选择、投影、场景、偏好
- `docs/practice-patterns.md`：十几个规则仓库与一个开源 Agent 框架的做法整理
- `docs/patterns.md`：9 个工程模式
- `notes/lessons/`：经验卡片
- 6 个包（core、methods、harness-dev、backend、frontend、llm-agent）里的 Skill、Rule、Doc，以及 `wskill` SDK 本身
