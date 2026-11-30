# wentao-skill

实习中对 AI 编程的思考与整理总结：一套**不依赖特定环境**、个人项目也能直接用的 Skill、SDK 和文档。

```text
现场核实 → 选规则 → 定边界 → 测试先行的最小改动 → 分层验证 → 留痕交付
    ↑                                                        │
    └──────────── FINDING / 决策账本 / 经验卡片回流 ←──────────┘
```

## 里面有什么

| 目录 | 内容 |
|---|---|
| `packages/` | 6 个包，每个包是一组 Skill、Rule、Doc，可以按需安装 |
| `spec/` | 标签词表 `tags.json`、工作流阶段 `workflows.json` |
| `wskill/` | Python SDK 和 `wskill` 命令，零依赖，Python 3.9+ |
| `docs/` | 方法论、Harness 模型、实践做法整理、工程模式、SDK 参考、个人工作流、经验沉淀流程 |
| `notes/lessons/` | 经验卡片 |
| `examples/` | 门禁配置、AGENTS.md 示例 |
| `tests/` | SDK 单测（现造物料，不依赖本仓 packages） |

### 包

| 包 | 内容 | 默认 |
|---|---|---|
| `core` | `dev-loop` 总入口、`verify-gate`、`git-hygiene`、`safe-ops`、`self-review`、`debug-investigate`、`acceptance-matrix`、`delivery-log`、`experience-capture`；规则：红线、用证据说完成、不覆盖他人工作、不外泄、单一事实源、过程不拦人；防御性模式 | 装 |
| `methods` | `brainstorm`、`write-plan`、`tdd`、`systematic-debugging`、`dual-review`、`find-simplifications` | 装 |
| `harness-dev` | `skill-authoring`、`project-harness`、`agent-note`；规则模板、知识时效 | 装 |
| `backend` | 按画像选中的规则：外部调用、状态与幂等、异步一致性、数据库变更、配置与开关、可观测、数据与隐私、Java 服务 | 按需 |
| `frontend` | UI 与逻辑分层、请求与不确定状态、客户端安全 | 按需 |
| `llm-agent` | 工具契约必须执行、Prompt 资产、模型可见即可回放；`llm-evaluation` | 按需 |

### `wskill` 命令

| 类 | 命令 |
|---|---|
| 物料与安装 | `check`、`list`、`search`、`tags`、`apply`、`config`、`pref`、`scene`、`install` |
| 开发纪律 | `rules`（按任务画像选规则）、`scan`（密钥/本机路径/敏感词/大文件）、`gate`（按改动选检查）、`init` |
| 留痕 | `delivery`、`flow`（阶段状态机）、`decide` / `decisions`（决策账本）、`lesson` |
| 工具 | `fingerprint`、`redact` |

每个命令都支持 `--json`。退出码：0 ok，1 检查没通过，2 用法或环境错误。

## 快速开始

```bash
cd wentao-skill

# 1. 自检
bin/wskill check && python3 -m unittest discover -s tests -t . -q

# 2. 投影 + 装到本机各 Agent（install 默认只打印计划，加 --apply 才执行）
bin/wskill apply
bin/wskill install --bin --host claude,codex,agents --apply

# 3. 按技术栈加装包
echo '{"harness":{"packages":{"backend":{"include":true}}}}' | wskill config set
wskill install --apply

# 4. 给任意一个个人项目接入
cd ~/code/my-project
wskill init --apply            # 只新增，不覆盖已有文件
wskill gate --dry-run
```

`~/.local/bin` 需要在 PATH 里。

## 设计原则

1. **事实优先**：只认代码、Git 和真实运行结果；一个事实只在一处写全。
2. **边界优先**：每块代码有唯一 owner，依赖单向；有副作用的操作分级授权。
3. **证据定义完成**：每层证据只证明它那一层，没验的要说没验；阶段产物没写不推进。
4. **过程不拦人，底线不让步**：流程问题记成 FINDING 继续做；不覆盖别人的工作、不泄密、不越权。
5. **上下文是预算**：没装的不进上下文；规则按任务画像惰性选择。
6. **约束靠工程手段**：schema + 命令 + 门禁，不靠提示词临场提醒。
7. **只建必要的工程**：每条规则都要说得出挡的是哪个真实问题；能整块删掉。

详见 [docs/methodology.md](docs/methodology.md)、[docs/harness-model.md](docs/harness-model.md)、[docs/practice-patterns.md](docs/practice-patterns.md)。

## 经验怎么沉淀进来

**只沉淀方法，不带走具体资产。** 流程见 [docs/experience-to-skill.md](docs/experience-to-skill.md)：

1. 在 `.wskill/denylist.local.txt` 里写上不想公开的名字（项目代号、私有系统名、人名等，这个文件不进 Git）
2. 用 `wskill lesson new` 记下经验，写成通用说法
3. `wskill scan --worktree` 0 命中后再提交
4. 同类经验出现两三次，就升级成 Rule、Skill 或门禁检查

## 致谢与出处

- `methods` 包的 `brainstorm`、`write-plan`、`tdd`、`systematic-debugging` 参照开源方法论 [Superpowers](https://github.com/obra/superpowers)（MIT）的思路用中文重写，并按本仓的规则做了调整。
- 防御性模式、决策记录格式、「模型可见即可回放」等工程规则参照了一个开源 Agent 框架的贡献规范，均已改写为通用说法。
- 其余内容是实习中的思考与整理总结。

## 维护本仓

```bash
wskill gate --all    # 两个 Python 版本的单测、物料检查、投影可用、敏感信息与大文件扫描、空白检查
```

改 SDK 先补测试；改物料后跑 `wskill check` 和 `wskill apply`；新增 Skill 后重新 `wskill install --apply`。
