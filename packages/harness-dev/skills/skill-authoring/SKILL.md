---
name: skill-authoring
description: 写或改 Agent Skill、Rule、Doc、包说明这类给 AI 读的物料时使用：包括新建 Skill、把一套做法沉淀成 Skill 或 Rule、Skill 不触发或触发错、内容太长要拆分、新建一个包。给出包结构、头部字段、写法和 wskill check / apply 校验流程。
defaultVisibility: visible
metadata:
  activity: [document, design]
  platform: [any]
  stack: [any]
  concern: [code-quality]
  env: [local]
  purpose: [general]
---

# skill-authoring：写给 Agent 看的物料

## 先搜，再写

```bash
wskill search --ignore-include <关键词>
```

已经有讲同一件事的物料就改那一份。同一个事实只在一处写全，别处只放一句话加精确指向。

## 选类型、选包

| 类型 | 放什么 | 位置 |
|---|---|---|
| Skill | 一类任务的做法：步骤、判断条件、命令 | `packages/<包>/skills/<name>/SKILL.md` |
| Rule | 一条约束（must / should），可按任务画像自动选中 | `packages/<包>/rules/<id>.md` |
| Doc | 背景资料、模板、参考 | `packages/<包>/docs/<名>.md` 或 `docs/<主题>/index.md` |
| 包说明 | 装了这个包的每个会话都读的几条约定（要短） | `packages/<包>/AGENTS.md` |
| 偏好 | 因人而异的行为开关（boolean / enum） | `packages/<包>/preferences.json` |
| 经验卡片 | 一次具体经验（不属于任何包、不投影） | `notes/lessons/` |

包 = 一个领域（职能或技术栈）。新建包要有 `package-info.json`（name、description、maintainers）。

## Skill 的结构

```text
packages/<包>/skills/<name>/
├── SKILL.md            # 入口：触发条件、核心步骤、路由表，控制在 200 行以内
├── references/         # 按需读取的细节，每份一个主题
├── scripts/            # 确定性的操作做成脚本，Skill 里只写怎么调用
└── agents/openai.yaml  # 只在需要禁止 Codex 自动触发时放
```

## 头部

```yaml
---
name: my-skill                 # Skill：小写字母数字连字符，和目录名一致；Rule 用 id
description: 做什么；在什么情况下用（列出触发信号）。≤1024 字
defaultVisibility: visible     # visible 进入口和索引；searchable 只能搜到（默认）；hidden 都不出现
# disable-model-invocation: true   # 只允许用户手动调用
metadata:                      # 六维都要写，取值见 wskill tags <维度>
  activity: [...]
  platform: [...]              # 真不限就单独写 [any]
  stack: [...]
  concern: [...]
  env: [...]
  purpose: [general]           # 不用 any；普通物料写 general
---
```

Rule 的额外字段（`level`、`when`、`requires`、`verification`）和正文六节模板见 Doc `rule-template`（`packages/harness-dev/docs/rule-template.md`）。

## description 决定会不会被触发

Agent 只看 description 决定要不要加载，所以：

- **先说能做什么，再列触发信号**：「…时使用」，把用户可能说的话、可能遇到的场景写进去
- 写清**边界**：哪些相似任务不归它管，该去哪。多个 Skill 竞争同一意图时，「不处理什么」比「能处理什么」更影响命中——写完正向部分，专门花几分钟列近义误触发场景
- 用用户的原话当触发短语，不堆同义动词（「查询、搜索、检索、获取」会同时命中好几个 Skill）
- 上线后看触发数据：漏触发就把用户原话补进触发信号，误触发就补排除条件；每次调整跑一轮触发准确性测试
- 不写「强大的」「全面的」这类空话

## 正文的写法

- **路由优先**：入口放一张「我要做 X → 读 Y」的表，细节放 references，按需读
- **写判断条件，不写口号**：「同一处要加第二个 if 时停下」比「保持代码整洁」有用
- **硬约束**只用于四类：资产破坏、安全边界、关键事实漏查、门禁绕过；写清违反的后果和 Agent 能自己判断的触发条件
- **命令要能直接复制运行**；**给输出模板**
- 中文为主；命令、路径、字段名、专有名词保留原文
- 不写「自行搜索」「参考相关文档」这类没有指向的话
- **关键约束前置**：会改变结论或动作的约束放在正文和 references 的前部；长 reference 在开头写「执行 X 之前必须读到第几节」，
  并给出可核对的末尾标记——Agent 常常只读前几段就动手（见 Rule `evidence-before-done` 第 7 条）

## 脚本：确定性的事不让模型现场写

- 能用 API 就用 API，封装进 `scripts/` 下的预置脚本；不在正文里贴代码让模型「推理出脚本再保存再运行」——三轮调用干一件事、每次生成的都不一样、没法测试
- 不让模型靠浏览器点页面完成本该调接口的事：慢、占资源、不稳定，还可能误操作线上
- 用 Python/TS 写，并用带依赖隔离的方式运行（锁版本）；必须用 shell 时开头加 `set -euo pipefail`
- 参数错误时输出合法取值和明确的退出码，告诉模型怎么改；不可恢复的错误写明「停止，告知用户」
- 在一份全局错误处理说明里写清：禁止不改参数重复调用、禁止改脚本绕过错误、禁止换工具绕过脚本、重试上限
- 脚本只返回模型需要的字段，大结果写文件只回路径

## 判断归模型，状态归机器

每条规范先问：它锚在哪个**执行点**（违反即被工具拒绝）或**检测点**（违反必然可见）？
都锚不上的，降级去知识文档或记忆，不进 Skill 正文。

| 区 | 归谁 | 例子 | Skill 里怎么写 |
|---|---|---|---|
| 自由区 | 模型 | 需求引导、方案设计、故障分析、取舍 | 写红线和目标，不写逐步剧本 |
| 约束区 | 机器 | 版本基线、寻址、依赖排序、写链路、确认链 | 由脚本执行或拒绝，不靠文字提醒 |
| 边界区 | 模型写、机器验、人批 | 需求→蓝图、执行意图 | 写产物格式和校验命令 |

拥有真引擎的产品级 Skill 可以拆成三部分：`SKILL.md`（短，纯路由）、`cli/`（机器契约，慢变更、必过测试）、
`solution/`（方法论、手册、决策记录，快变更）。普通 Skill 用 `scripts/` + `references/` 即可。

## 引用规则（投影后不能断）

宿主读的是投影到 `.agents/skills/<name>/` 下的副本，所以：

- 指别的 Skill：**写 Skill 名**（「见 `tdd`」），不写路径
- 指别的 Rule：写 id
- 指别的包里的文件：写**从仓库根出发的路径**（`packages/<包>/docs/x.md`）
- Skill 里不写跨出本 Skill 目录的 `../`；Skill 跑起来离不开的内容放进自己的目录

`wskill check` 会对跨目录的 `../` 给 warning（CROSS_PATH），对不存在的相对链接报 error。

## 校验与生效

```bash
wskill check                 # 头部、标签、链接、重名、偏好声明
wskill apply                 # 按选择投影 .agents/skills 和 RULES/DOCS/AGENTS.gen.md
wskill list --all            # 看每份物料装没装、可见性
```

新物料默认不选中：包已整包选中时自动生效；否则在 `wskill.config.json`（仓库默认）或个人选择里写 include。要让全局各 Agent 也能用：`wskill install --apply`。

## 发布到多个入口

同一个 Skill 常被装到几个地方（个人目录、项目目录、机器人执行器）：
- 只有一份源码；各入口装的都是**同一个已验证的产物**，逐入口核对文件清单和哈希，
  而不是看 commit 号或某段文字相同。`wskill install` 遇到同名副本会报告内容是否与本仓一致。
- 入口之间的差异用运行配置表达，不复制一份 Prompt 改出永久变体。
- 「没检查」「还没同步」不能写成「已冻结」；有意不升级的入口登记固定版本和原因。
- 「开发完成」「已安装试用」「已合入主线」「各入口已同步」是不同状态，汇报时分开说。
- 改 Skill 调用的命令名、参数或输出前，先查哪些 Skill/Agent 在调用它；改完至少跑一次正常调用和一次错误输入。

## 演进

- 先手动和 Agent 一起把事情完整做通一遍，再沉淀成 Skill；没跑通过的流程写成 Skill 只是在固化猜测。
  要给别人长期用的 Skill，按 [references/skill-lifecycle.md](references/skill-lifecycle.md) 的准入、五段自检、四阶段和版本规则走
- 不触发：改 description，补触发信号
- 触发错了：在 description 里写清边界
- 太长：拆进 references；两份讲同一件事就合并。**按字节算**：有的宿主加载器有约 16 KiB 上限，
  中文一字 3 字节，几百行就会超；`wskill check` 超过时给出 `SKILL_TOO_LARGE` 提示
- 上线后看效果：加载次数、工具调用、意图命中率、任务完成率、token 消耗
- 只为弥补当下模型短板加的步骤，写成能整块删掉的样子
- 能自动检查的约束，做成 `.wskill/gate.json` 里的一条检查，而不是只写在文字里

## Skill 是独立资产，不是 Agent 的配置项

团队级 Skill 平台的经验：把 Skill 绑死在某个 Agent 的配置页里，会同时带来复用难、权限糊、回滚难三个问题。可移植的做法是把 Skill 当成**独立资产**：

| 维度 | 做法 |
|---|---|
| 生命周期 | 草稿 → 评审 → 发布 → 可回滚 → 可下架；每一步有状态，不靠"改完就算上线" |
| 归属 | 一个 Skill 一个 owner；多个 Agent 引用同一份，不复制 |
| 权限 | **用、看、管三件事分开**：能用 ≠ 能看到（市场可见）≠ 能改/发布/回滚 |
| 版本 | 发布时给不可变版本号；运行中的 Agent 锁定版本，回滚只换指针 |
| 创建入口 | 在对话里由 `skill-creator` 引导创建，比让人去配置页填表单更容易产出好 Skill |

对应到本仓：`packages/<包>/skills/<名>/` 是唯一实现，`.agents/skills/<名>` 只是软链；版本用 Git 提交与包版本表达；`wskill list --all` 看可见性，`wskill apply` 决定谁能用。

如果你的项目还没有平台，最小实现是：一个目录 + 一份 `SKILL.md` + Git 历史和发布标签。不要为"资产化"先造一个平台。

审查别人的 Skill 体系时先问两句：「改坏了怎么回滚」「谁能改」，答不上来就记为 finding（由原 L0028 并入；依据：一个 Agent 平台把 Skill 从 Agent 配置页拆成独立资产的设计文档）。
