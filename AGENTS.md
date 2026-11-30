# wentao-skill · Agent 指令

本仓是个人的 AI 编程方法库：按包组织的 Skill、Rule、Doc，两层 SDK——过程层 `wskill`（Python）与运行时层 `runtime/`（Node），以及文档和经验卡片。

## 项目事实

- 技术栈：过程层 Python 3.9+ 标准库；运行时层 Node ≥18 ESM（`.mjs`）；两层都零第三方依赖；Markdown；JSON
- 目录：
  - `packages/<包>/`：物料源文件（`package-info.json`、`AGENTS.md`、`preferences.json`、`skills/`、`rules/`、`docs/`）
  - `spec/`：`tags.json`（标签词表）、`workflows.json`（阶段定义）
  - `wskill/`：过程层 SDK 与 CLI（入口 `wskill/cli.py`，启动脚本 `bin/wskill`）
  - `runtime/`：运行时层 SDK（入口 `runtime/src/index.mjs`，类型 `runtime/types/index.d.ts`，测试 `runtime/test/`）
  - `notes/lessons/`：经验卡片；`docs/`：方法论与使用文档；`tests/`：unittest
  - 生成物（不进 Git）：`.agents/skills/`、`AGENTS.gen.md`、`RULES.gen.md`、`DOCS.gen.md`
- 事实源：
  - 物料格式以 `wskill/materials.py` 的检查为准；标签取值以 `spec/tags.json` 为准
  - 选择合并规则以 `wskill/config.py` 的 docstring 为准；投影安全规则以 `wskill/projection.py` 的 docstring 为准
  - 门禁配置以 `wskill/gate.py` 的 docstring 和 Skill `verify-gate` 的 references 为准
  - 运行时行为以 `runtime/test/` 为准；公开契约以 `runtime/types/index.d.ts` 为准

## 工作方式

- 开始前读 `AGENTS.gen.md`；跟任务有关的规则见 `RULES.gen.md`（没有就先 `bin/wskill apply`）。进 `runtime/` 时先读 `runtime/AGENTS.md`。
- 本仓公开：**不出现任何组织名、项目代号、私有系统名、私有域名、他人姓名、业务数据、本机绝对路径**。经验只写成通用方法。运行时层同理。
- 只改 `packages/` 下的源文件；不改生成物。改物料遵循 Skill `skill-authoring`；SKILL.md 控制在 200 行以内。
- 改 SDK 先写或改测试；过程层测试用 `tests/fixture.py` 现造物料，不读本仓 `packages/` 的真实内容。保持零依赖、兼容 Python 3.9（不用 `match`、运行时 `X | Y` 类型、3.10+ 标准库 API）。
- 运行时层：只用 `node:` 内置模块；依赖方向单向（`core` → 无、`flow` → 不依赖 `core`、`research` → 组合层）；新增导出同步改 `src/index.mjs` 与 `types/index.d.ts`；所有上限要有测试证明生效。
- 同一事实只在一处写全（规则 `single-source-of-truth`）。

## 验证

```bash
bin/wskill gate --all
```

或分开跑：`python3 -m unittest discover -s tests -t . -q`、`bin/wskill check`、`bin/wskill apply`、`bin/wskill scan --worktree`、`(cd runtime && npm test)`。

## 交付

- commit 标题：`<type>(<scope>): <中文摘要>`
- 新增 Skill 后提醒用户重新运行 `bin/wskill install --apply`
