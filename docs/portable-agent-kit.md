# 从陌生项目到可复核的本地交付

想知道“这次改动验了什么，还有什么没验”，先建立任务范围，再收集每项结果。`wskill` 只读发现项目、核对交付结果；`loom` 运行已授权的命令；Skill 告诉 Agent 何时问人、何时停。它不是审批平台、隔离环境或自动发布工具。

## 1. 在项目外接入

需要 POSIX shell、Python 3.9+、Node（示例验证使用 22），播放列表示例另需 npm；无需模型账号或第三方依赖安装。使用解压后的工具包或已检出的仓库，从工具包根开始。下面先复制一个虚构项目，工具包和项目可以放在不同目录。真实项目将 `P` 指向自己的目录，跳过复制；未经授权只执行发现步骤。

```sh
KIT="$PWD"
OUT=$(mktemp -d)
P="$OUT/my playlist"
cp -R examples/project-context-node "$P"
"$KIT/bin/wskill" search --ignore-include portable-agent-delivery
"$KIT/bin/wskill" project-context "$P" --output "$OUT/context.json" --json
```

**让 Agent 发现流程。** 也可按名称搜索 `project-harness`、`write-plan`。打开返回路径的 `SKILL.md`，按需加载它的 references。`--ignore-include` 包含未启用项，找到不等于已安装。无需修改工具包或让宿主全局安装。只读接手时可直接要求：“按 project-harness 找到空列表的消费者和回归断言，列出未知，先不执行。”

**写项目约定。** 根 `AGENTS.md` 写权威入口、允许修改的目录、不可触碰的生成物、模块规则优先级。用 `.agent/task-contract.json` 描述这次任务，六项见 [项目契约](../packages/agent-runtime/skills/portable-agent-delivery/references/project-context.md)。可通过项目根内其他文件和 `--contract`、`--overrides` 替换，保留覆盖理由与来源。原声明、有效契约和启动授权不是同一件事。上下文含本机路径，仅留本地。

**先做计划。** 此例的目标是空列表显示零。① 从 `src/playlist.mjs` 到 `test/playlist.test.mjs`，验证空列表与累加；未定义的转场单独记跳过。② 仅在①通过后构建，读取 `dist/playlist.mjs` 核对导出。禁止联网、安装和发布。其他项目需重新核对脚本、生命周期钩子、目标目录、依赖及审批；未知的关键约束先问人。

## 2. 执行明确授权的命令

以下仅授权上述虚构副本。独立传入 `--root` 及与任务契约完全同序的每一项，不能把扫描结果自动转成授权。使用刚生成的上下文和新输出目录。运行项目脚本与从终端直接执行具有相同权限；只在受信目录内使用。不要把秘密放入命令参数。

```sh
node "$KIT/examples/portable-agent-demo/run-task.mjs" --context "$OUT/context.json" --root "$P" --output "$OUT/result.json" --tap 'npm test' --check 'npm run build'
"$KIT/bin/wskill" run-result "$OUT/result.json" --markdown-out "$OUT/delivery.md" --json
"$KIT/bin/wskill" run-result "$OUT/result.json" --require verified --json
```

预期：测试 3 收集、2 通过、1 跳过；构建退出 0，未增加测试计数。事件是逐条事实，Markdown 是展示，最后一条命令才要求交付通过。若第一步返回 1，仍可生成失败摘要；返回 2 时先检查本次是否生成结果，绝不要复用旧文件。

| 参数 | 适用与停止条件 |
|---|---|
| `--unittest` / `--tap` | 一条命令对应一份标准测试汇总；统计不可靠时 unknown，全跳过不是通过 |
| `--check` | 构建、编译、静态检查，只认进程退出码；不要把测试降格为普通检查 |
| `--skip-optional` | 按原位置写出获准豁免的可选命令；记录 skipped，不运行，不顶替必需项 |
| `--continue-on-failure` | 仅在后续项不依赖失败产物时启用；失败仍然保留 |

命令直接拆成程序与简单参数，不经过 shell。路径含空格的项目用引号传 `--root`；重定向、通配符、带空格参数等应换成已审阅的项目脚本入口。SDK 和调用脚本都不是沙箱，不解析自然语言禁区。前台同步运行，无后台任务恢复；仅对有界命令使用。

## 3. 另外两种接法

- 纯 Python 项目：见 [Python 上下文与 Node SDK](sdk.md#project-context执行前的项目上下文与任务契约)。复用 `examples/project-context-python`，先单测，后语法编译；不证明类型或运行时正确性。
- 跨语言项目：见 [完整虚构示例](../packages/agent-runtime/skills/portable-agent-delivery/SKILL.md)。先验证整分钟，再由 Node 调用真实 Python 生产者，确认 61 秒显示为 2 分钟。不能用两套互不通信的 mock 代替。
- 仅消费结果：已有 CI 可以把上一节最后一条作为检查项；只对已审查的本地配置使用 `gate`。其他运行器按 [run-result v1](../packages/agent-runtime/skills/portable-agent-delivery/references/run-result.md) 输出。其他测试格式由生产方 adapter 负责解释，不猜测未知输出。消费者按 `runId` 和事件序号复核，`resultHash` 只标识结果内容，不代表代码版本、证据真实性或上线。

## 4. 故障判读

| 观察 | 下一步 |
|---|---|
| `not_authorized` / `root_mismatch` | 逐条对比顺序、目录及覆盖，重新取得授权；不自动改列表 |
| `approval_pending` / `unknown_constraints` / `missing_scope` | 停止，交给任务负责人。审批文字不是批准凭据，不用覆盖文件清空它 |
| `missing_commands` / `unsupported_argv` | 回到项目维护者确认脚本入口，不能按语言补默认命令 |
| `ENOENT` / `no_reliable_counts` | 检查运行时、工作目录及报告格式；未核实前不能归因代码回归 |
| `prior_incomplete` / `RUN_RESULT_NOT_VERIFIED` | 从第一项未满足条件的事件查起，区分非零、全跳过、未执行和采集异常；只重读已有结果，不盲目重放 |
| 结果路径已占用 | 为新运行换全新路径，旧结果保留作对照 |

## 5. Agent 决策速查

这些是使用条件，不是宿主兼容承诺。stable 仅指已在本地示例和相反用例核对的操作；experimental 需要额外项目验证。详细研究和项目映射不随产品分发。

| 场景 | 常见误判与原因 | 实际动作和复核 | 边界与落点 |
|---|---|---|---|
| Context | 清单存在被当作可运行 | 只跟目标入口、状态所有者及一个失败断言；区分发现、声明、推断和未知 | 冲突不自定顺序；接手 Skill，stable |
| Specification | 需求把假设当要求 | 写独立预期、禁区、依赖，用反例核对范围 | 核心歧义先问；计划 Skill，stable |
| Execution | 从项目读到脚本就运行 | 核对整批根与命令，改末项也应零派发 | 不提供权限隔离；SDK，stable |
| Verification | 首项成功掩盖后项失败 | 按计划逐项对照事件，保留未运行项和原退出码 | 不合并异口径统计；SDK，stable |
| Review | 只查定义漏掉旧回调 | 正反查调用者，模拟取消后迟到结果 | 不能替代真机验证；参考，experimental |
| Memory | 展示摘要丢了待办，误以为已完成 | 保留待决身份和记录引用，恢复时核对未决集合 | 无安全切点不裁；参考，experimental |
| Runtime | 把执行尝试与提交响应混计 | 拆开预算口径，用一次失败再成功核对计数 | 不移植固定阈值；参考，experimental |
| Delivery | 报告生成成功被当成交付通过 | 从同一结果重建报告，再独立要求 verified | 不重放命令，不作外部验收；SDK，stable |
| Evaluation | 对照输入变化却判回归 | 固定输入和环境，比对失败集合，分离评测器异常 | 连续会话需单列；参考，experimental |
| Portability | 开发机默认配置掩盖路径依赖 | 临时 HOME、异根副本运行并读取产物 | 清空环境不等于断网；示例，stable |
