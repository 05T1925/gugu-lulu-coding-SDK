# 专项技能库

这是显式选用的参考与离线诊断集合，不属于 `wskill install` 默认包，不会自动安装到任何 Agent。和 `packages/` 中维护的通用方法分开，避免同名抢触发。

## 使用

- 按场景打开下面对应的 `SKILL.md`，一次只选当前问题需要的技能。
- 每个独立版都有 `scripts/example.py`、`references/api_reference.md` 和合成夹具（见各技能的 `assets/`），可单独复制目录。
- 在技能根运行 `python3 -B scripts/example.py --test` 自检，去掉 `--test` 查看合成样例；使用 `-` 从标准输入读取按规范投影的数据。
- 数据检查器纯离线，Python 3.9+ 标准库；夹具隔离的配套实验及完整专项校验另需 Node 22+。分析不代表执行，协议合法不代表任务正确，也不代表真实服务已验收。
- 从仓库根执行 `python3 -B specialized-skills/tools/verify.py` 可核对本版清单和自测；`node specialized-skills/tools/loom-smoke.mjs` 验证注册表与模拟流接入。
- 五份公开上游只做参考，保留原许可和固定版本。未运行上游脚本，未安装其依赖；使用前逐项审查外部操作。

## 独立离线版（33 项）

| 场景 | 技能入口 | 检查边界 |
|---|---|---|
| 续跑清单 | [run-manifest-guard](portable/runtime/run-manifest-guard/SKILL.md) | 对照检查点、依赖声明和当前授权版本 |
| 追踪对账 | [trace-completeness-audit](portable/observability/trace-completeness-audit/SKILL.md) | 区分遥测缺失与业务失败 |
| 夹具隔离 | [fixture-order-audit](portable/testing/fixture-order-audit/SKILL.md) | 独跑与不同排列对照，漂移不自动等于根因；附Node 22+隔离实验 |
| JSON保真 | [json-parse-fidelity](portable/sdk/json-parse-fidelity/SKILL.md) | 严格解析、重复键与语义变化路径 |
| Schema能力 | [schema-keyword-audit](portable/sdk/schema-keyword-audit/SKILL.md) | 关键字覆盖不等于完整兼容，附显式语义检查器 |
| 结构化终态 | [structured-output-gate](portable/sdk/structured-output-gate/SKILL.md) | 终态、业务证据与总请求预算分别核验 |
| 压缩守恒 | [context-compaction-contract](portable/context/context-compaction-contract/SKILL.md) | 显式关键事实与待回执保留，总窗口预留 |
| 返回值投影 | [tool-result-window](portable/context/tool-result-window/SKILL.md) | 完整JSON、字节预算、分页与原件别名 |
| 工具定义快照 | [deferred-tool-snapshot](portable/sdk/deferred-tool-snapshot/SKILL.md) | 目录、发现、加载版本与授权分离 |
| 取消传播 | [cancel-propagation-audit](portable/sdk/cancel-propagation-audit/SKILL.md) | 等待结束与远端终止分开 |
| 检查点复用 | [checkpoint-scope-audit](portable/sdk/checkpoint-scope-audit/SKILL.md) | 输入、代码、工具和对象身份 |
| 审批恢复 | [approval-resume-binding](portable/sdk/approval-resume-binding/SKILL.md) | 参数绑定、未知回执及原子认领 |
| 唯一写入者 | [handoff-ownership-check](portable/delivery/handoff-ownership-check/SKILL.md) | 送达不等于接班，声明不等于锁 |
| 队列预算 | [queue-budget-audit](portable/sdk/queue-budget-audit/SKILL.md) | 同资源层、半开区间和总期限 |
| 请求边界 | [request-mode-boundary](portable/sdk/request-mode-boundary/SKILL.md) | 模式互斥、修订和授权状态 |
| 记忆时效与冲突 | [memory-time-audit](portable/context/memory-time-audit/SKILL.md) | 生效时刻、当时可知、召回与使用分开 |
| 检索停止条件 | [retrieval-stop-check](portable/context/retrieval-stop-check/SKILL.md) | 预算、无新增、服务不可用不同 |
| 代码影响 | [impact-paths](portable/delivery/impact-paths/SKILL.md) | 仅在已提供的图上求路径，不解析源码 |
| 任务交接 | [plan-handoff-check](portable/delivery/plan-handoff-check/SKILL.md) | 依赖环、验收归属与共享写入 |
| 证据覆盖图 | [source-proof-map](portable/delivery/source-proof-map/SKILL.md) | 已读证据、未认领与未验证分别列出 |
| 首个动作差异 | [agent-turn-diff](portable/diagnostics/agent-turn-diff/SKILL.md) | 首偏差不是自动根因判定 |
| 并发耗时 | [trace-waterfall](portable/diagnostics/trace-waterfall/SKILL.md) | 区间并集、缺终态与空档 |
| 语音首响 | [voice-first-audio](portable/diagnostics/voice-first-audio/SKILL.md) | 首字、音频包、播放与打断 |
| 样本分组 | [benchmark-split-check](portable/evaluation/benchmark-split-check/SKILL.md) | 按已标注题族防跨集泄漏 |
| 性能对照 | [latency-pair-guard](portable/evaluation/latency-pair-guard/SKILL.md) | 功能不通过不能靠变快抵消 |
| 同题改版回归 | [paired-release-eval](portable/evaluation/paired-release-eval/SKILL.md) | 旧评分、缺测与关键退化 |
| 技能误触漏触 | [skill-trigger-matrix](portable/evaluation/skill-trigger-matrix/SKILL.md) | 缺采集不等于正确拒绝 |
| 有限动作选择 | [action-choice-check](portable/sdk/action-choice-check/SKILL.md) | 观察版本、授权、回执分离 |
| 模型适配协议 | [provider-contract-probe](portable/sdk/provider-contract-probe/SKILL.md) | 只校验声明的最小事件子集 |
| 流式回放 | [replay-cursor-audit](portable/sdk/replay-cursor-audit/SKILL.md) | 缺帧、重复和内容冲突 |
| 调用结算 | [tool-receipt-ledger](portable/sdk/tool-receipt-ledger/SKILL.md) | 等待超时不代表远端终止 |
| 单测修复证据 | [regression-evidence](portable/testing/regression-evidence/SKILL.md) | 环境失败不能冒充复现 |
| 跨宿主验证 | [surface-parity](portable/testing/surface-parity/SKILL.md) | 构建、实际加载与数据版本 |

## 公开上游（5 项）

| 入口 | 公开来源 | 许可 |
|---|---|---|
| [skill-creator](upstream/skill-design/skill-creator/SKILL.md) | anthropics/skills | Apache-2.0 |
| [mcp-builder](upstream/agent-tools/mcp-builder/SKILL.md) | anthropics/skills | Apache-2.0 |
| [webapp-testing](upstream/web-qa/webapp-testing/SKILL.md) | anthropics/skills | Apache-2.0 |
| [agent-browser](upstream/web-qa/agent-browser/SKILL.md) | vercel-labs/agent-browser | Apache-2.0 |
| [find-skills](upstream/skill-design/find-skills/SKILL.md) | vercel-labs/skills | MIT |

精确版本、来源地址与逐文件 SHA-256 见 [manifest.json](manifest.json)。33 个离线工具为独立编写的合成数据检查器，不是任何私有工具的完整复刻；没有访问凭据或私有 SDK 依赖。发布复检仅清除 `skill-creator/scripts/improve_description.py`、`skill-creator/scripts/quick_validate.py` 和 `webapp-testing/SKILL.md` 各一行的尾随空白，并在各修改文件注明日期与改动；清单指纹记录本地发布版，不冒充上游原始字节。许可只约束相应上游目录，不代表为本集合其它文件另行授予相同许可。
