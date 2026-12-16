# run-result JSON 契约（schemaVersion=1）

这份契约用于交付已执行的结果；执行前的声明见 [项目上下文](project-context.md)。当前只有本仓实现与示例，标记为 **experimental**；新增版本必须显式递增 `schemaVersion`，读取方不得把未知版本当 v1。

## 字段

| 字段 | 类型 | 含义 |
|---|---|---|
| `schemaVersion` | integer，固定 1 | 契约版本 |
| `runId` | 非空字符串 | 一次本地运行 ID，不依赖 Git |
| `task` | `{id,title}` | 虚构或真实任务的稳定标识与简短说明 |
| `status` | `success/failed/partial` | 执行状态；不是上线状态 |
| `commands` | 非空数组 `{command,exitCode}` | 实际执行的命令与真实退出码 |
| `tests` | 四个非负整数 | `collected=passed+skipped+failed` |
| `artifacts` | 数组 `{path,note?}` | 产物定位，可以是空数组 |
| `verification` | `{status,evidence}` | 核验状态与证据定位 |
| `limitations` | 字符串数组 | 人工作业限制、未验证范围；没有就显式空数组 |

`verification.status` 只能是 `verified/failed/skipped/unknown`。`evidence` 每项是 `{locator,note?}`；locator 对核心只是不透明字符串，由本地路径、HTTP URL 或未来 adapter 解析。

## 多命令生产方如何映射到 v1

`commands` 不加状态字段，继续只写实际取得的整数退出码。`*.events.json` 中的 `acceptance_step` 按顺序记录所有计划项，含未执行项；用 `runId` 和事件 `seq` 定位，`index` 从 0 开始。未通过项同时写入 `limitations`。

- `passed`：测试有可靠总数、至少一例通过、无失败且退出 0；或声明为普通检查且退出 0。后者不增加测试数。
- `failed`：非零退出或识别到测试失败。默认停，`--continue-on-failure` 仅用于彼此独立且已授权的后续项，不能改变失败结论。
- `skipped`：整套跳过仍有真实退出码，不能使必需项通过；或调用者预先明确豁免可选项（`waived`，无退出码）。没有必需项不能 verified。
- `not_run`：前项未通过、授权不一致或审批未结，未派发；`unknown`：启动失败、信号退出、统计缺失/歧义等，不能确认通过。二者都不是成功。
- 合计为各套件本次执行次数之和，不按测试名去重。普通检查只说明退出状态；测试计数解析仅覆盖单套标准 unittest 摘要、单套 Node TAP 汇总，不支持混合报告、TODO、取消等口径。

只要有真实退出码即产出 v1；全部必需项通过才 verified。无任何真实退出码时仅保留事件和批次结论，拒绝制造 `exitCode` 或空的 v1。`--require verified` 读取的是已报告的结论，不会从任意第三方 v1 反推出原计划是否完整。

## 一致性规则

- 任一命令 `exitCode!=0`，顶层不能是 `success`。
- `tests.failed!=0`，顶层不能是 `success`，verification 也不能是 `verified`。
- `verification.status=failed` 时，顶层不能是 `success`。
- `verified` 必须有至少一条 evidence，且命令全部成功、failed 为 0。
- skipped 独立统计，绝不算 passed。
- 未声明字段、缺失字段、错误类型、负数计数都拒绝。
- `--require verified` 额外要求 `status=success` 且 `verification.status=verified`，供门禁使用。

## 最小合法示例

```json
{
  "schemaVersion": 1,
  "runId": "local-run-001",
  "task": {"id": "demo", "title": "验证虚构任务"},
  "status": "success",
  "commands": [{"command": "node --test example.test.mjs", "exitCode": 0}],
  "tests": {"collected": 3, "passed": 2, "skipped": 1, "failed": 0},
  "artifacts": [{"path": "src/example.mjs"}],
  "verification": {
    "status": "verified",
    "evidence": [{"locator": "test/example.test.mjs"}]
  },
  "limitations": ["未验证外部服务"]
}
```

## 运行凭据与 hash

`runId` 回答“属于哪次运行”；wskill 对完整 JSON 规范化后计算 `resultHash=sha256:...`，回答“这份结果内容是否变化”。二者都不依赖 commit。工程台账仍可能需要 commit/MR 来证明代码改动可追溯，不能用本地运行 ID 冒充代码评审或合入。

## adapter 扩展点

- **Producer adapter**：其他语言/Agent 按本契约写 JSON；核心不依赖其运行时。
- **Locator adapter**：把不透明 locator 解析成文件、日志或外部产物；核心不内置任何内部平台。
- **Gate adapter**：把 `wskill run-result --require verified` 接进现有 CI 或 `.wskill/gate.json`。
- **Ledger adapter（未来）**：若要接受 `runId+resultHash` 作为工程台账凭据，需要单独做版本化迁移与兼容校验；本轮未开放该入口。
