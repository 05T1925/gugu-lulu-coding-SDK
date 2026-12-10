# Agent 运行时与调研

- 先分两个问题：**过程**怎么保证（`wskill` 那套）和**运行**怎么保证（本包）。两者都不靠提示词，靠执行路径上的代码。
- 动手写循环前先定三件事：状态的唯一位置（事件日志）、一步完成的判定（工具结果 / 结构化输出）、上限（轮数、超时、并发、预算）。没有这三项的循环不要交付。
- 编排优先写成代码而不是配置文件：需要有数据依赖的扇出、按结果重试、子流程隔离时，YAML 表达不了。
- 结构化输出只走一条路：一个 schema、一个指令格式化函数、一个校验器、最多一次修复轮。
- 任何「声明」——schema、超时、并发、权限、需要人确认——都要有在执行路径上读它的代码，和一条证明它生效的测试。
- 做调研或需要证据的结论时用 `deep-research`：先定问题和来源，再搜、读、核验，最后写报告；每条结论带出处，区分事实、推断、未知。

速查：

| 要做什么 | 用哪个 |
|---|---|
| 写或改 Agent 主循环、工具调用、结构化输出 | Skill `agent-runtime-loop`，Rule `schema-at-boundary`、`bounded-execution` |
| 串联多步、并行扇出、断点续跑 | Skill `workflow-as-code`，Rule `bounded-execution` |
| 需要恢复、审计、断线重连、多消费者 | Rule `event-log-as-truth` |
| 需要人工确认、阻断等待、审批 | Rule `human-in-the-loop` |
| 把能力做成可复用包并控制上下文 | Skill `progressive-skill-disclosure` |
| 要一份有出处的调研结论 | Skill `deep-research` |
| 把 Agent 运行结果交给 wskill 校验并生成交付摘要 | Skill `portable-agent-delivery` |
| 长期运行、自动响应外部事件的研发 Agent / 团队 Agent | 文档 `packages/agent-runtime/docs/long-running-dev-agent.md` |
