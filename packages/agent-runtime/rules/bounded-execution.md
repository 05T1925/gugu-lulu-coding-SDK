---
id: bounded-execution
level: must
description: 写 Agent 循环、工具调用、编排流程、批处理或任何有「循环/递归/并发」的运行时代码时读：所有上限（轮数、超时、并发、深度、预算）必须显式写在代码里，每个上限都有测试断言它真的生效。
defaultVisibility: visible
when:
  operations: [code-change]
  surfaces: [llm, cli]
  effects: [cpu, money]
phases: [design, implement, verify]
verification: [maxTurns-enforced, timeout-enforced, concurrency-enforced]
metadata:
  activity: [design, implement, verify]
  platform: [server, cli]
  stack: [llm-agent, node, python]
  concern: [stability, performance]
  env: [any]
  purpose: [general]
---

# bounded-execution：没有上限的循环不要交付

**根因**：Agent 应用的两个常见坏局：① 模型陷入工具调用循环，账单线性增长直到超时；② 编排流程用 `Promise.all` 对几百条数据并发，把下游打爆。这两种都属于「写代码时没想上限」。

## Scope
- Agent turn 循环、工具执行、编排 `parallel`/`map`、递归子流程、批处理。

## Required practices

**turn 循环**：
- `maxTurns` 显式传（不要靠供应商的隐含上限）；到达上限以「达到上限」结束，不假装完成。
- 单个 turn 有超时；超时后以当前状态结束，不重试这一轮。
- **上限分「总时长」与「无进展」两类**：长任务、流式调用这类「反馈很快、总量很长」的场景，用无进展超时（空闲、心跳、进展看门狗）判定卡死；总墙钟上限只作保险丝，不设成会打断正常长任务的值。反过来说，纯无进展看门狗挡不住「一直有输出但永远不结束」，所以上限与看门狗都要写，不能只留一个（事实层依据：一个优化运行时的启动参数解析忽略总时长参数，另一处把运行、非流式、保险丝三个默认超时常量直接改为 null，由流式空闲超时与进展看门狗兜底）。

**工具执行**：
- 每个工具有 `timeoutMs`；用 `Promise.race(execute, timeout)` 而不是把超时权交给工具本身——工具可能忽略 signal。（一次实例：工具监听了 signal，但某个分支忘了检查，3 秒的超时卡了 20 秒。signal 用来让工具尽快停，race 才是兜底。）
- 请求有总预算（deadline）；单工具超时从总预算里扣，不单独延长总预算。
- **预算成链**：模型单次尝试 < 单轮预算 < 工具层预算 < 总期限；人工确认窗口、引擎单次执行也小于工具层预算，工具层预算按「装得下最长的合法内层」加余量算。最外层期限只设一次，子 Agent 按剩余时间申请，不各自拿完整总期限。超时是单次尝试的超时、位于重试内部；最大尝试次数为 1 时不指望重试兜底。
- 改超时前先找到真实的掐断点（长连接可能本来无超时、靠心跳）；放宽预算不改变任何安全判定分支，没有线上证据的层不跟着放宽。
- 并发工具调用时有信号量上限。

**编排**：
- `parallel([...])` 和 `map(items, fn)` 都接受显式 `concurrency`；默认值不大于 4，不写 `Infinity`。
- 子流程（`subflow`）有深度上限；超出时报 `FlowError`，不静默截断。

**批处理**：
- `items` 大时分批处理，每批大小显式，不一次性 `Promise.all`。
- 有总条数上限；处理完后如实报告「处理了 N 条，跳过 M 条，原因…」。

**纠正动作的闭环**（由原 L0128 并入；依据：一次扩缩容控制器反复挂起又恢复的事故复盘、一份审批 SDK「同一决策被反复读到」的缺陷记录、几个 Agent 宿主 Stop hook 的防循环字段对比）：
- 撤销、回滚、重试、强制继续（例如 Stop hook 把 Agent 拦回去）、审批后重新挂起，这类动作的输出会再次触发它自己。每个都要有次数上限、冷却时间，以及「刚做过」的记忆（标志位、代次号或已消费记录）。
- 纠正动作不拿最高优先级压住正常决策；连续触发到上限就停下并报告，不无限反转。
- 「取走」类接口读到即删除或标记已消费，下一轮不再命中同一条。
- 写之前先问：动作做完，触发它的条件会消失吗？不会，就一定会循环。撤销的验证窗口要长于动作生效所需的时间，否则还没生效就被判失败、又撤销一次。

**预算感知**：
- 在 Skill 或工具声明里写 `timeout_ms` / `concurrency` 后，调用器**必须读这些字段并执行**（见 Rule `schema-at-boundary`）。
- 长流程要有 checkpoint：半途断掉后重跑，不从头重新付费。

## Forbidden practices
- `while (true)` 或 `loop until done` 而没有外层轮数上限。
- `Promise.all(bigArray)` 且 `bigArray` 大小不可预测。
- `setTimeout(() => reject(), ms)` 但工具还在跑（Promise 没有被竞争，只是设置了超时标志）。
- 在 frontmatter / 注释里写 `timeout_ms: 3000`，调用器里没有读它。

## Verification
- `maxTurns=2` 时第三轮不发起模型调用；`timeoutMs` 后工具被 Promise.race 切断（哪怕工具忽略 signal）；`concurrency=2` 时第三个任务等前两个之一完成。
- 子流程超过深度上限时 `FlowError`；`parallel([])` 返回 `[]` 不报错。
- 构造「指标始终不变好」或「同一决策反复可读」的场景，断言纠正动作的触发次数不超过上限。

## Exceptions
- 读取已知数量的本地文件时，`Promise.all` 是合法的，前提是文件数量在设计时已知且有上限。
