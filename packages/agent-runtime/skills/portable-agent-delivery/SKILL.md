---
name: portable-agent-delivery
description: 把通用 Agent 或 loom 任务做成可验证、可移植交付时使用：理解项目上下文、限定执行范围、产生版本化运行结果、校验命令与测试证据、经过门禁并生成 JSON/Markdown 摘要。适合本地 Agent、CLI 工作流和跨语言 SDK；不处理内部平台发布、权限审批或业务上线。
defaultVisibility: visible
metadata:
  activity: [design, implement, verify]
  platform: [cli]
  stack: [llm-agent, node, python]
  concern: [stability]
  env: [local, test-env]
  purpose: [general]
---

# portable-agent-delivery：从运行到交付的一条证据链

## 路由

| 要做的事 | 入口 |
|---|---|
| 跑通虚构示例 | 下方 quickstart |
| 读懂 run-result 字段与失败条件 | [references/run-result.md](references/run-result.md) |
| 只读发现项目上下文与任务契约 | [references/project-context.md](references/project-context.md) |
| 来源、能力边界与 adapter 扩展点 | `docs/portable-agent-kit.md` |
| 写 loom 流程 | Skill `workflow-as-code` |
| 判断完成证据是否足够 | Rule `evidence-before-done` |

## 使用流程

1. **理解上下文**：读项目 `AGENTS.md`、测试命令和目录边界；再运行 `wskill project-context . --output project-context.json`。区分 detected/declared/inferred/unknown，已有规则系统时先按任务画像选规则，不把本 Skill 当成替代项目规范的万能模板。
2. **计划**：读取有效 `taskContract`，写清目标、范围、非目标、验收命令、禁止操作和人工审批点。所有 unknown 显式带入计划；只有单次本地任务才走这条轻量流程，需要长任务恢复时先加持久化事件与 checkpoint。
3. **执行**：确认契约已经人/Agent 审查后才执行验收命令；project-context 扫描本身绝不执行项目脚本。用 `createRunResult` 建立 `schemaVersion=1` 结果，用 `EventLog` / `runFlow` 记录实际事件；每条命令保存真实 `exitCode`，测试保存 `collected/passed/skipped/failed`。
4. **验证**：把结果交给独立进程 `wskill run-result`。门禁使用 `--require verified`，避免格式正确但失败或未核验的结果被放行。
5. **交付**：输出机器可读 JSON 与 Markdown 摘要；已实现、已验证、跳过、未知分开写。校验通过不证明证据语义、业务效果或外部系统状态。

## quickstart

从仓库根运行：

```bash
node examples/portable-agent-demo/run.mjs \
  --output examples/portable-agent-demo/run-result.json
bin/wskill run-result examples/portable-agent-demo/run-result.json \
  --require verified \
  --markdown-out examples/portable-agent-demo/delivery.md --json
bin/wskill gate --root examples/portable-agent-demo --all
```

示例只包含虚构问候函数，不调用模型、网络或外部服务。`run-result.json`、`*.events.json` 和 `delivery.md` 都是生成物。

上游 project-context → task contract → run-result 的两个离线示例：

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

`run-task.mjs` 只执行契约里已审查的第一条验收命令；没有命令就停止，不猜默认测试。

## 失败时怎么做

- `RUN_RESULT_SCHEMA_UNSUPPORTED`：固定到已支持的契约版本，不在读取方静默猜测。
- `RUN_RESULT_STATUS_INCONSISTENT`：检查失败命令或失败测试，不把顶层状态改成 success。
- `RUN_RESULT_TEST_COUNTS`：从测试运行器重新采集；skipped 不计入 passed。
- `RUN_RESULT_EVIDENCE_EMPTY`：补真实 locator，或把 verification 改成 skipped/unknown。
- `RUN_RESULT_NOT_VERIFIED`：完成验证后再过门禁；不要为放行删除限制或失败记录。

## 通用工程价值

运行结果是跨语言边界：Node、Python 或其他 Agent 只要写同一 JSON，就能复用同一套校验与交付格式。它不绑定模型供应商、IDE、托管平台或内部交付系统。
