---
name: portable-agent-delivery
description: 开发后要按变更选择验证、执行多命令验收、区分失败来源或生成可追溯交付摘要时使用。只处理已授权的本地项目；不替代审批、部署或多机恢复。不确定范围先用 project-harness、write-plan。
defaultVisibility: visible
metadata:
  activity: [design, implement, verify]
  platform: [cli]
  stack: [llm-agent, node, python]
  concern: [stability]
  env: [local, test-env]
  purpose: [general]
---

# portable-agent-delivery：验收计划，不是首条命令

**输入**：工具包根、目标项目根、实际变更、[项目上下文与契约](references/project-context.md)、用户明确授权的命令和范围。仅可在可信的本地环境运行，不自动部署、安装或修改外部系统。

1. **圈定行为**：核对项目指令和有效契约，沿变更找到直接消费者。行为用单测，交接格式用跨进程验证，产物用构建后读取验证。规划、推断和脚本名不能证明已执行。
2. **审查**：按顺序列出必需项、可选项、预期、失败后能否独立继续。核对脚本及隐式前后钩子。未知范围、禁区冲突、缺授权、审批未结时不派发；缺少次要证据只降低结论。不得用覆盖、自动确认或从契约复制整批授权来放行。
3. **执行**：使用下例或 `runAcceptance`。默认首个必需项不通过即停；独立项经确认才用 `--continue-on-failure`；可选豁免须经用户同意，用 `--skip-optional` 在原位占位。计划变化重新确认。不要自动重跑写入。
4. **判因**：比较相同工具版本、依赖和输入下的失败集合。基线同样失败才记既有；基线通过且当前可复现才记本次引入；缺程序、版本不符要有环境证据；其他记未知。失败命令、采集失败和未运行分别列。全跳过不能冒充验证通过。
5. **交付**：按 [结果契约](references/run-result.md) 生成摘要。无退出记录只交事件和阻塞原因；有失败先保存现状，不能以成功生成摘要代替严格验收。只有确认失败已消除才重新跑受影响切片。

**输出**：`任务和范围 | 逐项命令、状态、exit、测试计数 | 失败归因和依据 | 事件定位 | 未验证及下一步`。工具只核对运行关系，人工核实证据相关性。

## 虚构示例：阅读时长跨语言交接

在工具包根，使用独立临时副本。计划：先验证整分钟，再从 Node 读取真实 Python 输出核对 61 秒；不联网、不安装、不外写。以下仅针对这份已审查的示例。

```sh
OUT=$(mktemp -d)
P="$OUT/reading"
cp -R examples/project-context-mixed "$P"
bin/wskill project-context "$P" --output "$OUT/context.json" --json
node examples/portable-agent-demo/run-task.mjs --context "$OUT/context.json" --root "$P" --output "$OUT/result.json" --unittest 'python3 -m unittest' --tap 'node --test --test-reporter=tap report.test.mjs'
bin/wskill run-result "$OUT/result.json" --require verified --markdown-out "$OUT/delivery.md" --json
```

预期：两项 passed，各退出 0，合计 2/2/0/0；构建入口未知，未证明任何外部服务行为。第二步失败即交付失败；第一步失败则第二步 not_run。详细接入见工具包 `docs/portable-agent-kit.md`。
