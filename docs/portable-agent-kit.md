# 可移植 Agent 开发套件：来源、边界与端到端 MVP

本文服务一条可运行链路：loom/Node 产生版本化运行结果 → wskill/Python 校验并要求核验 → gate 执行 → 输出 JSON 与 Markdown 摘要。完整字段契约见 `packages/agent-runtime/skills/portable-agent-delivery/references/run-result.md`。

## 1. 来源清单（2026-12-10）

“可访问”只表示入口存在或命令可用，不表示已读完。只有 P1 在本轮深读；G1/G2 是既往公开源码阅读，本轮没有重新检索。业务仓仅盘点入口，未读取代码、文档或配置。

| 来源 | 可访问性与阅读深度 | 发现的工程能力 | 层级 | 可抽象原则 | 必须脱敏内容 |
|---|---|---|---|---|---|
| P1 本个人 SDK 仓 | 可访问；**本轮深读** wskill、loom、gate、claims、Skill 约定 | 规则发现、事件日志、编排、证据、门禁、CLI | 事实层 + 意图层 | 边界校验、运行与过程分层、证据驱动交付 | 经验材料中的内部来源描述不进核心 |
| P2 个人 Agent 实验仓 | 可访问；仅盘点 | 未核实 | 发现层 | 本轮不抽象 | 不复制其实现与提示词 |
| P3 个人工具仓 | 可访问；仅盘点 | 未核实 | 发现层 | 本轮不抽象 | 不复制配置与账号相关内容 |
| P4/P5 个人作品仓及备份 | 可访问；仅盘点 | 未核实 | 发现层 | 本轮不抽象 | 不复制私有素材与生成物 |
| P6 个人小工具仓 | 可访问；仅盘点 | 未核实 | 发现层 | 本轮不抽象 | 不复制个人信息 |
| R1/R2/R3 三个本地参考目录 | 目录可访问；仅盘点 | 未核实 | 发现层 | 本轮不抽象 | 不复制参考代码与目录结构 |
| D1 本地非 Git 文档集合 | 可访问；仅盘点 | 未核实 | 发现层 | 本轮不抽象 | 不复制文档原文 |
| B1/B2 两个服务端/Agent 仓 | 本地入口存在；未读 | 既往仅用于抽象超限处理与读写契约 | 既往事实层；本轮未复核 | 写入与读取规则要一致 | 仓名、代码、接口、路径、流程均不进入产物 |
| B3 Agent harness 仓 | 本地入口存在；未读 | 未核实 | 发现层 | 本轮不抽象 | 同上 |
| B4/B5 评测仓与学习检出 | 本地入口存在；未读 | 未核实 | 发现层 | 本轮不抽象 | 评测数据、脚本、业务语义 |
| B6/B7 RN 仓及 worktree | 本地入口存在；未读 | 未核实 | 发现层 | 本轮不抽象 | 代码、配置、发布流程 |
| B8/B9 Android 仓及 worktree | 本地入口存在；未读 | 未核实 | 发现层 | 本轮不抽象 | 代码、构建配置 |
| B10/B11 iOS 仓及 worktree | 本地入口存在；未读 | 未核实 | 发现层 | 本轮不抽象 | 代码、构建配置 |
| B12 构建工具仓 | 本地入口存在；未读 | 未核实 | 发现层 | 本轮不抽象 | 工具地址、凭证、内部命令 |
| B13/B14/B15 多仓工作台及两个任务检出 | 本地入口存在；未读 | 既往仅抽象规则发现与交付纪律 | 既往事实/意图层；本轮未复核 | 规则按任务发现，记录不污染业务树 | 仓名、平台名、流程名、团队配置 |
| K1 资料库搜索 | 可检索；查询 0 命中；未深读文档 | 无新增 | 发现层 | 无 | 文档标题、链接、原文 |
| K2 知识库 | 不可访问：`exchange_failed` | 无 | 不可用 | 不重试、不臆测 | 同上 |
| K3 云文档 | 不可访问：`exchange_failed` | 无 | 不可用 | 同上 | 同上 |
| K4 云网盘 | 不可访问：`exchange_failed` | 无 | 不可用 | 同上 | 同上 |
| K5 会议记录 | 不可访问：`exchange_failed` | 无 | 不可用 | 同上 | 同上 |
| S1 内部代码搜索平台 | CLI 不存在；未尝试 Web，未重试 | 无 | 不可用/发现层 | 发现层不能替代源码证据 | 平台名、地址、查询与截图不进核心 |
| G1 开源推理服务 | 公开仓可访问；既往深读，本轮未重查 | 超限默认拒绝、显式裁剪 | 外部参考/意图层 | 失败语义要显式，截断不是统一答案 | 只引用公开 permalink，不带内部语境 |
| G2 开源评测框架 | 公开仓可访问；既往深读，本轮未重查 | 召回与精确分指标 | 外部参考/意图层 | 计数口径分离，未知不冒充通过 | 同上 |
| W1 浏览器账号 | 用户授权可用；本轮未使用 | 无 | 发现层 | 需要公开资料时才使用 | 登录态、Cookie、账号永不进产物 |

## 2. 能力矩阵

| 一般能力 | 抽象来源 | 证据层级 | 适用边界/反例 | 进入 MVP |
|---|---|---|---|---|
| 项目上下文与规则发现 | P1 materials/config/rules + Skill 约定 | 事实层 | 字面词表与包选择会漏选；项目规范仍优先 | Skill 步骤，不改选择器 |
| 任务拆解、范围与停止条件 | P1 dev-loop、runFlow phase/script | 事实 + 意图层 | 轻量结果不替代长任务持久化与人工审批 | Skill + 示例 phase |
| 测试、静态检查、门禁、失败分类 | P1 gate + node:test | 事实层 | 跳过不是通过；契约合法不等于任务成功 | 是 |
| 证据声明、归属、运行结果、交付摘要 | P1 claims + 新 run-result | 事实层 | 不判断证据语义、相关性与业务价值 | 是 |
| 跨语言运行时、结构化事件、钩子 | P1 EventLog/runFlow + pre-commit/gate | 事实层 | Node≥18、Python≥3.9；v1 目前 experimental | 是 |
| Skill 发现、加载与使用 | P1 物料投影 + SkillRegistry | 事实层 | 不声称兼容所有 Agent/IDE | 新增一个 Skill |
| 本地运行 ID 与结果 hash | 本轮单一实现 | **experimental** | 不能替代代码评审、MR 或合入状态 | 是 |

## 3. 产品边界

| 层 | 负责 | 不负责 |
|---|---|---|
| wskill | 配置、规则/证据模型、运行结果校验、gate、交付摘要 | 执行 Agent 主循环、判断业务语义 |
| loom | 执行、结构化事件、命令/测试采集、生成 run-result | 读取 wskill 内部实现、决定门禁放行 |
| Skill | 引导“上下文→计划→执行→验证→交付” | 绑定内部平台、替代项目规范 |

核心只有本地文件、CLI 和 JSON。内部平台能力若未来需要，只能做 producer/locator/gate/ledger adapter，不进入默认依赖或示例。

## 4. quickstart

从仓库根运行：

```bash
node examples/portable-agent-demo/run.mjs \
  --output examples/portable-agent-demo/run-result.json
bin/wskill run-result examples/portable-agent-demo/run-result.json \
  --require verified \
  --markdown-out examples/portable-agent-demo/delivery.md --json
bin/wskill gate --root examples/portable-agent-demo --all
```

第一条命令由 loom 执行虚构测试并写 `run-result.json` 与结构化事件；第二条由 wskill 校验并写 JSON/Markdown 摘要；第三条通过示例项目自己的 `.wskill/gate.json` 再执行同一校验，作为交付门禁。

## 5. CLI / SDK 示例

```js
import { createRunResult, finalizeRunResult } from './runtime/src/index.mjs';
const result = createRunResult({ runId: 'local-1', task: { id: 'demo', title: '虚构任务' } });
const final = finalizeRunResult(result, {
  commands: [{ command: 'node --test demo.test.mjs', exitCode: 0 }],
  tests: { collected: 1, passed: 1, skipped: 0, failed: 0 },
  verification: { status: 'verified', evidence: [{ locator: 'demo.test.mjs' }] },
  limitations: ['未验证外部服务'],
});
```

```python
from wskill.runresult import render_markdown, validate_result
errors = validate_result(data)
if not errors:
    markdown = render_markdown(data)
```

实际新增公共接口只有：Node `RUN_RESULT_SCHEMA_VERSION/createRunResult/finalizeRunResult`；Python `validate_result/result_hash/build_summary/render_markdown`；CLI `wskill run-result`。它们都被示例或测试实际使用。

## 6. 离线可移植验证

提交后可用只含公开产物的归档验证，不需要业务仓、内网或本机凭证：

```bash
TMP=$(mktemp -d)
git archive HEAD | tar -x -C "$TMP"
mkdir -p "$TMP/home"
cd "$TMP"
env -i PATH="$PATH" HOME="$TMP/home" \
  node examples/portable-agent-demo/run.mjs \
  --output examples/portable-agent-demo/run-result.json
env -i PATH="$PATH" HOME="$TMP/home" \
  bin/wskill gate --root examples/portable-agent-demo --all
```

## 7. engineering 台账的循环依赖

当前 `lesson churn --record --round-kind engineering` 要求已有 MR 号或 commit hash；若台账又要进入同一个工程提交，就产生“先有 hash 还是先有提交”的循环。本轮保持兼容：工程改动先提交，收尾提交再登记该工程 hash，不把台账提交本身冒充工程产出。

run-result 已提供一般的 `runId + resultHash`，可证明一次本地运行及其内容边界。未来若让台账接受这类凭据，需要版本化迁移：旧 `commit/MR` 继续有效，新凭据必须能解析到保留的运行结果，且工程代码仍要有可追溯版本。**本轮未改台账模型，未用运行 ID 替代工程 commit。**
