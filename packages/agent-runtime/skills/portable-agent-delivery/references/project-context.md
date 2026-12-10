# project-context / task-contract JSON 契约（schemaVersion=1）

只读扫描任意本地项目根目录。扫描器只读取通用指令、清单、测试/CI/钩子配置和任务契约；不导入项目模块，不运行依赖安装、构建、测试或脚本。

## project-context

| 字段 | 含义 |
|---|---|
| `schemaVersion` | 固定 1 |
| `projectRoot` | 本次本地项目根；运行期字段，不用于公开 fixture |
| `detected` | 实际发现的指令、依赖、测试配置、CI、钩子文件 |
| `declared` | 项目明确声明的指令文件、package scripts 与原始任务契约 |
| `inferred` | 保守推断的语言、包管理器、测试/构建命令、指令顺序 |
| `unknown` | 无法确定的测试/构建命令、指令优先级、契约字段 |
| `overrides` | 人工覆盖原样记录：path/value/reason/source |
| `taskContract` | 应用人工覆盖后的有效契约；不覆盖原始 declared |

推断规则有意保守：语言可由清单和源码后缀推断；Node 包管理器可由 lockfile 推断；只有项目存在 `scripts.test` 且包管理器已确定时才推断测试命令。Python 项目没有显式验收命令时保持 unknown，不自动写 `pytest` 或 `unittest`。

多个指令体系同时出现且项目未声明优先级时，`instructionPrecedence=unknown`。本地覆盖文件可以形成推断顺序，但不能把其他宿主的指令体系强行排进同一优先级。

## task-contract

默认读取项目内 `.agent/task-contract.json`：

```json
{
  "schemaVersion": 1,
  "goal": "验证虚构任务",
  "scope": ["src/example.py"],
  "nonGoals": ["网络访问"],
  "acceptanceCommands": ["python3 -m unittest discover -s tests -v"],
  "forbiddenOperations": ["dependency-install"],
  "humanApprovals": ["任何外部写入都需要人工确认"]
}
```

字段：`goal` 为目标；`scope` 为范围；`nonGoals` 为非目标；`acceptanceCommands` 为项目明确声明的验收命令；`forbiddenOperations` 为禁止操作；`humanApprovals` 为人工审批点。

缺失或 null 字段进入 `unknown`，空数组表示项目明确声明“没有”。非法类型、未知字段和其他 schemaVersion 都报错。契约与覆盖文件必须位于项目根内，拒绝 `../` 或 symlink 越界读取。

## 人工覆盖

默认读取 `.agent/overrides.json`：

```json
{
  "schemaVersion": 1,
  "overrides": [
    {"path": "taskContract.goal", "value": "人工确认目标", "reason": "评审确认", "source": "review-001"}
  ]
}
```

只允许覆盖 task-contract 已声明字段。原始 `declared.taskContract` 不变，有效 `taskContract` 更新，覆盖来源保留在 `overrides`。覆盖不能写成项目声明。

## 与 run-result 的边界

project-context 不执行验收命令。Agent/人审查有效契约后，示例 `run-task.mjs` 才在虚构项目中执行第一条验收命令，并仍用既有 run-result v1 产出结果。没有验收命令时停止并保持 unknown，不猜命令、不伪造 verified。
