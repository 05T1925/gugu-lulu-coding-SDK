# wentao-skill · Agent 指令

本仓是个人的 AI 编程方法库：按包组织的 Skill、Rule、Doc，Python SDK（`wskill/`），文档和经验卡片。

## 项目事实

- 技术栈：Python 3.9+ 标准库，零第三方依赖；Markdown；JSON
- 目录：
  - `packages/<包>/`：物料源文件（`package-info.json`、`AGENTS.md`、`preferences.json`、`skills/`、`rules/`、`docs/`）
  - `spec/`：`tags.json`（标签词表）、`workflows.json`（阶段定义）
  - `wskill/`：SDK 与 CLI（入口 `wskill/cli.py`，启动脚本 `bin/wskill`）
  - `notes/lessons/`：经验卡片；`docs/`：方法论与使用文档；`tests/`：unittest
  - 生成物（不进 Git）：`.agents/skills/`、`AGENTS.gen.md`、`RULES.gen.md`、`DOCS.gen.md`
- 事实源：
  - 物料格式以 `wskill/materials.py` 的检查为准；标签取值以 `spec/tags.json` 为准
  - 选择合并规则以 `wskill/config.py` 的 docstring 为准；投影安全规则以 `wskill/projection.py` 的 docstring 为准
  - 门禁配置以 `wskill/gate.py` 的 docstring 和 Skill `verify-gate` 的 references 为准

## 工作方式

- 开始前读 `AGENTS.gen.md`；跟任务有关的规则见 `RULES.gen.md`（没有就先 `bin/wskill apply`）。
- 本仓公开：**不出现任何组织名、项目代号、私有系统名、私有域名、他人姓名、业务数据、本机绝对路径**。经验只写成通用方法。
- 只改 `packages/` 下的源文件；不改生成物。改物料遵循 Skill `skill-authoring`；SKILL.md 控制在 200 行以内。
- 改 SDK 先写或改测试；测试用 `tests/fixture.py` 现造物料，不读本仓 `packages/` 的真实内容。保持零依赖、兼容 Python 3.9（不用 `match`、运行时 `X | Y` 类型、3.10+ 标准库 API）。
- 同一事实只在一处写全（规则 `single-source-of-truth`）。

## 验证

```bash
bin/wskill gate --all
```

或分开跑：`python3 -m unittest discover -s tests -t . -q`、`bin/wskill check`、`bin/wskill apply`、`bin/wskill scan --worktree`。

## 交付

- commit 标题：`<type>(<scope>): <中文摘要>`
- 新增 Skill 后提醒用户重新运行 `bin/wskill install --apply`
