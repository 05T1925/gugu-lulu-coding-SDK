---
name: project-harness
description: 接手陌生项目、定位模块边界和验证入口，或经授权为项目搭工作台时使用。先做只读接手卡，不自动安装、构建或执行发现的脚本。需求拆解用 write-plan，执行验收用 portable-agent-delivery。
defaultVisibility: visible
metadata:
  activity: [setup, document]
  platform: [any]
  stack: [any]
  concern: [code-quality]
  env: [local]
  purpose: [general]
---

# project-harness：让仓库自己告诉 Agent 怎么干活

## 目标

Agent 进入仓库时，不靠你每次口头交代，就能知道：

1. 这是什么项目、主要模块各管什么（**事实**）
2. 哪些文件是「以它为准」的事实源（**权威位置**）
3. 改代码时哪些边界不能越（**分层和禁区**）
4. 怎么证明改对了（**验证命令**）

## 陌生项目：先读再决定是否接入

输入：项目根、用户要改变的一个行为、允许读取的模块。缺根目录先问，不用当前工作目录代替。只读请求在交接卡处结束；不是给多个仓库做安装或同步。

1. 从工具包根调用 `bin/wskill project-context "$P" --json`。检查实际根、根指令、目标模块指令、依赖与构建清单。`detected` 是看到的文件，`declared` 是明文，`inferred` 只引导定位；`overrides` 要读来源和理由。
2. 只跟一条触发链：入口 → 状态所有者 → 调用方 → 对应断言，再看相邻失败分支。找不到入口就回到调用者或测试，不能按目录猜实现。只有契约变化时才扩大到其他消费者。
3. 输出 `接手卡：行为 | 必读文件及理由 | 项目声明 | 推断 | 未知/冲突 | 禁区 | 下一个验证`。命令未知就问维护者；规则冲突先按项目明示优先级，无法裁决就暂停该部分。不要把候选命令当授权。

**虚构例**：接手 `examples/project-context-python`，查零宽花坛。读 `AGENTS.md` 与 `.agent/task-contract.json` 定范围；`pyproject.toml` 说明环境，`src/garden_math.py` 的 `bed_area` 决定行为，`tests/test_garden_math.py` 的零值断言给预期。接手卡：宽为零应得零，负数另有拒绝路径；声明单测及编译检查，构建未知，小数未验。只读到此结束，禁止安装、外写；要改需求转 `write-plan`。

## 一键铺骨架（仅在明确要求写入时）

```bash
wskill init            # 先看计划：识别技术栈，列出会新建的文件
wskill init --apply    # 写入；已有文件一律跳过，不覆盖
wskill init --apply --claude   # 同时生成只含 @AGENTS.md 的 CLAUDE.md
```

会生成：
- `AGENTS.md`：按模板填好项目名、技术栈和验证命令，其余小节留给你补
- `.wskill/gate.json`：按技术栈生成的门禁（测试、类型检查、敏感信息扫描、空白检查）
- `.githooks/pre-commit`：提交前扫描暂存区（项目已经有 husky 之类的 hook 时不动，只提示）
- `.gitignore` 追加：`AGENTS.local.md`、`.wskill/denylist.local.txt`、`deliveries/`

## 把方法库的物料投影进项目（可选）

想让这个项目的 Agent 直接看到某几个包的 Skill 和规则索引，在方法库里投影到项目目录：

```bash
cd <wentao-skill 目录>
wskill apply --target <项目目录>      # 生成 <项目>/.agents/skills/、RULES.gen.md、DOCS.gen.md、AGENTS.gen.md
```

然后在项目 AGENTS.md 里加一句：「开始前读 AGENTS.gen.md；与任务相关的规则见 RULES.gen.md，打开原文并遵守」。
生成物带标记、不覆盖已有文件；记得把它们加进项目的 `.gitignore`（或者决定提交它们）。

## 项目自己的规则选择

规则多了以后不要全量塞进上下文。照方法库的做法给规则写 `when`，任务开始时写一份画像让 Agent 只读相关的：

```bash
echo '{"operations":["code-change","call-external"],"languages":["python"]}' | wskill rules --profile -
```

## 写 AGENTS.md 的原则

- **短**：每次会话都会读它。只写本仓特有的事实和约束，通用做法交给 Skill
- **写事实源索引**：「聊天协议类型：`src/types/chat.ts`」「Store 唯一入口：`src/store/index.ts`」。冲突时以它们为准
- **写升级规则**：比如「同一组件要加第二个 guard 时先抽决策模型」
- **写验证命令**：要能直接复制运行；提交前至少跑哪几条
- **写禁区**：只写真实发生过、或后果严重的（不许 UI 直接调 API、不许改生成文件……）。每条写清违反的后果
- **层级**：根 `AGENTS.md` 写全局，模块目录放自己的 `AGENTS.md` 写局部规则。冲突时按项目明示的加载顺序处理；没有明示时先确认
- **个人偏好**放 `AGENTS.local.md`（不进 Git）
- **写「不要模仿」的代码**：历史 demo、废弃页面、实验目录明确写出来，不作为新功能或代码风格的参考，否则 AI 会照着旧写法抄
- **写运行时版本上限**：运行时是某个框架的旧版本或改造版时，写清版本上限和已知不可用的 API；AI 默认按最新文档写，能过类型检查但运行时崩
- **多模块仓写角色声明**：改某个模块前先声明在哪个模块干活，没声明的模块只读；跨模块要联合声明。配一个结构检查，漂移时失败

## 分层边界怎么落地

光写在 AGENTS.md 里不够，能自动检查的就做成检查：

| 约束 | 可以怎么查 |
|---|---|
| UI 层不能 import store/api | ESLint `no-restricted-imports` 按目录配 overrides |
| 只能从模块根入口 import | ESLint `import/no-internal-modules` 或自写脚本 |
| 某目录禁止新增文件 | `git diff --name-status --diff-filter=A` 检查 |
| 开关只能从一个 Provider 读 | grep 脚本检查新增行（见 `docs/` 里的门禁示例） |
| 全量类型检查零错误 | pre-push hook 跑 `tsc --noEmit` |

把这些命令加进 `.wskill/gate.json`。

## 多端/多模块协作的契约格式

当一层要等另一层补能力时（UI 等研发、前端等后端），用固定格式交接，避免「我以为你会做」：

```text
待补充契约
State：名称 / 类型 / 使用场景 / 默认值与边界
Action：名称 / 参数 / 触发位置 / 触发后预期

已交付契约
Binding/接口：xxx
State / Actions：...
验证：<已运行的命令>
```

## 维护

- 文档和代码冲突时以代码为准，并顺手修文档
- 废弃的脚本和文档要删掉，不留「已弃用但还在」的陷阱
- 每加一条规则，说得出它挡的是哪个真实问题；挡不住任何问题的规则删掉
- 踩坑记录只收**有可核验依据**的条目（现象、根因、解法、日期）；没验证的经验、记忆、推测不写进去
- 模块级交接文档（如 `DEVELOPMENT.md`）：最新状态放前面；写职责边界、关键入口、重要决策和原因、配置依赖（只写名称和用途）、实际验证、未完成事项；区分「已实现、已测试、已上线」；过时结论标成历史，不和新结论互相矛盾
