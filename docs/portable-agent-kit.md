# 可移植 Agent 开发套件：来源、边界与端到端 MVP

本文服务一条可运行链路：loom/Node 产生版本化运行结果 → wskill/Python 校验并要求核验 → gate 执行 → 输出 JSON 与 Markdown 摘要。完整字段契约见 `packages/agent-runtime/skills/portable-agent-delivery/references/run-result.md`。

## 1. 来源清单（第 33 轮基线，已被第 34 轮覆盖更新）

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

### 第 34 轮覆盖更新

第 34 轮把参考目录内嵌工作树也纳入：共 **63 个 Git 工作树，全部可访问并有固定 HEAD**；关键源码深读 5、流程深读 2、结构阅读 56。P1–P6、B1–B15 与 R1–R3 内 42 个嵌套工作树全部覆盖，D1 仅作发现层。逐仓路径、HEAD、模块与来源映射保存在本机私有状态区，不进入公开仓。

知识平台执行两组精准查询：资料库均 0 命中，知识库/云文档/网盘/会议来源均返回 `exchange_failed`，采用文档 0；内部代码搜索 CLI 不存在，未重试。公开校准深读三个固定 revision：

- Codex `0f2f1d2c848b00d98373915bbeed986f4df56438`：本地覆盖优先、默认回退及错误恢复测试。
- Gemini CLI `35ffa2f5c33482848418bda71b8e3585b93d2d6b`：分层记忆发现、文件身份去重和异常路径测试。
- spec-kit `27e16416ee39fe55ab38310044b47a137490c47b`：独立验收场景、显式 NEEDS CLARIFICATION 和任务范围。

三个公开参考分别为 Apache-2.0、Apache-2.0、MIT；公开产物只保留抽象原则和自写实现。

**五条共性**：① 指令分层且本地覆盖要有明确顺序；② 项目声明的命令优先，未知不猜；③ 本地验证、真实外部执行与发布状态分开；④ 失败、跳过、未知必须显式；⑤ 契约、实现、验证和交付记录需要同一事实源。

**三条分歧**：① 根/模块/本地/宿主指令优先级没有统一顺序；② 测试入口有统一脚本与语言原生命令两类；③ 长任务恢复从内存 checkpoint 到持久化事件差异很大，v1 不抹平。

**三条不适用**：内部部署/评审/交付平台流程不进核心；README 或目录中的规划不能当实现；不得按语言猜测试命令，也不得在上下文扫描时执行项目脚本。

## 2. 能力矩阵

| 一般能力 | 具体依据 | 独立来源数 | 反例与边界 | 状态 | 落点 |
|---|---|---:|---|---|---|
| 指令发现、分层与本地覆盖 | 多个项目的根/模块指令、公开 CLI 覆盖与回退测试 | 5 | 不同宿主优先级冲突时保持 unknown | stable | 核心 detected/declared + Skill |
| 技术栈、依赖与测试入口识别 | 清单、lockfile、测试配置、显式 NEEDS CLARIFICATION | 6 | README 规划不是实现；无声明命令不猜 | stable（探测）/experimental（命令推断） | 核心 |
| 目标、范围、非目标、验收与禁止事项 | 任务模板、验收场景、显式外部执行开关 | 4 | 未填写字段保持 unknown，不自动补测试 | stable | 核心 task-contract |
| 验证状态、失败分类与人工限制 | gate、run-result、合成/真实验收分离 | 4 | skipped 不是 passed；合法契约不等于已核验 | stable | 核心 run-result + gate |
| 长任务恢复、事件与交接 | 事件日志、checkpoint、显式运行记录 | 3 | v1 不统一内存与持久化恢复语义 | experimental | Skill；不做完整恢复框架 |
| Skill 发现、加载与使用 | 物料投影、区域路由、公开 CLI 记忆发现 | 5 | 不宣称兼容所有 Agent/IDE | stable | Skill |
| 本地运行 ID 与结果 hash | 本仓运行结果与内容 hash | 1 | 不替代代码评审、MR 或合入状态 | experimental | 核心 run-result |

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

第 34 轮上游闭环多了 project-context 与任务契约，run-result v1 不变：

```bash
TMP=$(mktemp -d)
for PROJECT in project-context-python project-context-node; do
  bin/wskill project-context "examples/$PROJECT" \
    --output "$TMP/$PROJECT.context.json" --json
  node examples/portable-agent-demo/run-task.mjs \
    --context "$TMP/$PROJECT.context.json" \
    --output "$TMP/$PROJECT.result.json"
  bin/wskill run-result "$TMP/$PROJECT.result.json" \
    --require verified --markdown-out "$TMP/$PROJECT.md" --json
done
```

完整 project-context/task-contract 契约见 `packages/agent-runtime/skills/portable-agent-delivery/references/project-context.md`。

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

实际新增公共接口：Node `RUN_RESULT_SCHEMA_VERSION/createRunResult/finalizeRunResult`；Python run-result `validate_result/result_hash/build_summary/render_markdown`；Python project-context `build_project_context`；CLI `wskill run-result` 与 `wskill project-context`。它们都被示例或测试实际使用。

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
