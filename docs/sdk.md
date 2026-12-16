# wskill SDK 参考

零依赖，Python 3.9+。命令行用 `bin/wskill`（或 `wskill install --bin` 后的 `wskill`），库用 `import wskill.xxx`（仓库根加进 `PYTHONPATH`）。

## 输出约定（所有命令）

- `--json`：只打印一行 JSON；`--root <目录>`：从这个目录往上找仓库根
- `ok`：有没有 error 级诊断；`diagnostics`：每条有 `path`、`code`、`message`、`level`，有的带 `line`
- 退出码：0 = ok；1 = 检查没通过；2 = 用法或环境错误
- **只看退出码不够**：带 `diagnostics` 的结果是「执行了，但有几项没做成」，要看一眼

## 模块一览

| 模块 | 职责 |
|---|---|
| `frontmatter` | 解析 Markdown 头部（受限 YAML 子集，报错带行号） |
| `materials` | 扫描包与物料；检查头部、六维标签、链接、重名、偏好声明 |
| `config` | 两层选择合并、偏好读写、场景 |
| `projection` | 投影 `.agents/skills` 与 `*.gen.md`、指纹 |
| `rules` | 按任务画像选规则 |
| `scan` | 敏感信息、本机路径、自定义敏感词、大文件 |
| `gate` | 按改动路径选检查并执行 |
| `evidence` | plan / execute / resume、计划指纹、六态证据、脱敏 |
| `claims` | 证据声明台账：层级（事实 / 意图 / 发现）、归属（本人 / 他人 / 外部参考）、独立性推导 |
| `runresult` | 版本化 loom 运行结果校验、结果 hash、JSON / Markdown 交付摘要 |
| `projectcontext` | 只读项目探测、任务契约、人工覆盖与显式 unknown |
| `delivery` / `flow` | 交付记录；阶段状态机与决策账本 |
| `records` | 交付、决策、门禁记录写在哪（别人的仓库里默认写到仓库外） |
| `infer` / `signals` | 从 diff 反推任务画像；画像信号表 |
| `lessons` | 经验卡片 |
| `init` / `install` | 给项目铺骨架；把投影软链到各宿主 |

## 物料与安装

```bash
wskill check [路径...]                 # 包、物料、偏好、经验卡片
wskill list [--all] [--kind skill|rule|doc|agents-md]
wskill search 词... [--tag 维=值]... [--ignore-include]
wskill tags [维度] [值]
wskill apply [--if-changed | --check] [--target 目录]
wskill config get
echo '{"harness": {...}}' | wskill config set      # 整体替换个人层 harness，随后自动投影
wskill pref list | get 包/名 | set 包/名 值
wskill scene list | apply 标识 [--dry-run|--yes] | save 标识 --name 名 [--force] | delete 标识
```

检查项（error 拦，warning 只提示）：

| 级别 | 检查 |
|---|---|
| error | 头部能否解析；Skill name 格式且与目录同名；description 必填且 ≤1024 字；metadata 六维齐全、取值在词表里、any 单独写、purpose 不用 any、general 单独写；Rule 的 id/level/when 格式；defaultVisibility 取值；相对链接存在；正文提到的经验卡编号、Rule `id`、Skill `name` 都存在（`DANGLING_REF`，「由原 L0xxx 并入」这类溯源标记和代码块不算）；Skill 名 / Rule id 全局唯一；Rule 的 `when` 维度只能是任务画像有的六个（`RULE_WHEN_KEY_UNKNOWN`，拼错的维度会让规则永远停在 unresolved）；`when` 的取值不能写 `any` / `none`（`RULE_WHEN_PLACEHOLDER`）、只能是画像词表 `spec/profile.json` 里的正式值（`RULE_WHEN_VALUE`：写别名或拼错，规则会永远选不中）；must 级 Rule 必须能被 `wskill rules` 选中，即有 `when`、`always: true` 或被别的规则 `requires`（`RULE_NEVER_SELECTED`）；经验卡正文按 背景 / 要点 / 证据 / 怎么用 四节、按顺序、不为空（`LESSON_SECTIONS`），不留 `wskill lesson new` 的模板占位（`LESSON_PLACEHOLDER`）；写着「由原 Lxxxx 并入」的卡不能还在（`MERGED_CARD_PRESENT`，合并后两处并存）；package-info 字段；偏好声明（boolean/enum，enum ≥2 个选项且 default 是选项之一）；`wskill.config.json` 的选择格式 |
| warning | description 少于 20 字；正文超过 500 行；SKILL.md 超过 16384 字节（`SKILL_TOO_LARGE`，有的宿主加载器按字节截断或拒载）；跨出 Skill 目录或跨包的 `../` 链接；只许手动调用却没有 `agents/openai.yaml`；包说明超过 60 行；配置里引用了不存在的包；Rule 头部有不认识的字段（`RULE_FIELD_UNKNOWN`）；should 级 Rule 永远选不中（`RULE_NEVER_SELECTED`）；must 级 Rule 没写 `verification`（`RULE_VERIFICATION_MISSING`，被选中时不会提示要验什么）；经验卡「怎么用」里只有「要注意」「要重视」这类态度、没有动作（`LESSON_VAGUE_ADVICE`）；一个文件的「由原 Lxxxx 并入」标记吸收了 4 张及以上的卡（`MERGE_TARGET_HEAVY`，提示回看独有信息是否都在、是否该拆回） |

个人层位置：`$WSKILL_HOME/personal.json`，默认 `~/.wskill/personal.json`（权限 0600）。

## 规则选择

```bash
wskill rules --vocab [operations]           # 写画像前看受控词表
echo '{"operations":["code-change","call-external"],"languages":["java"],"surfaces":["http"]}' \
  | wskill rules --profile - [--ignore-include]
```

画像和 Rule 的 `when` 只能用同一份受控词表 `spec/profile.json`（六个维度：operations、languages、surfaces、effects、platforms、phase；每个正式值写了「什么时候选」，另有别名）。写画像前先看 `wskill rules --vocab [维度]`。`operations` 分两类：通用动作（code-change、fix-bug、add-feature、design、verify……）和专项动作（change-storage-format、call-external、change-agent-tool……）；通用动作只说明「会动代码」，专项规则靠专项动作选中，这次真碰到了就写上。

- 画像里的别名自动换成正式值并在输出里说明（`mapped`），比如 bugfix→fix-bug、backend→server、client→frontend+mobile、`effects` 的 none→空列表；词表里没有的取值报 `PROFILE_VALUE_UNKNOWN`（error，退出码 1），给出近似的正式值（`unknownProfileValues`）——它不会报运行错误，只会让该选中的规则静默落选。
- Rule 的 `when` 只能写正式值：写别名或拼错报 `RULE_WHEN_VALUE`（error），写 `any` / `none` 报 `RULE_WHEN_PLACEHOLDER`（error）。`any`、`none` 不是通配符，不限这一维就不写这个维度。
- 输出 `required`（必须读：always、画像命中、被依赖）、`unresolved`（画像缺维度）、`missingDimensions`、`verification`（verify 阶段要逐项给证据）。
- 默认只从已启用的包里选；没启用的包里也命中的规则默认按包列出（`outsideSelection`，「本次命中，但所在包未启用：N 条」），要用就启用该包，或这次加 `--ignore-include` 一起选。
- `nearMisses`：其他维度都命中、只差 operations 的规则，按缺的动作分组（只列出至少有一个落点维度——层、语言或端——也命中的规则；只靠 effects 命中的不列，user-facing、data 太常见，列出来全是噪声）。多半是画像只写了通用动作。输出按动作分组：动作 + 词表里的 `when` 解释全文 + 加上后会选中哪些规则。
- 不想手写专项动作时用 `wskill profile --diff` 从改动反推（见下一节）。
- 回归线：`tests/selection_cases/*.json` 存真实任务的画像、必须选中和必须不选中的规则，`tests/test_selection_regression.py` 用本仓全部规则跑它们；改选择逻辑、词表或任何 Rule 的 `when` 时跑全部单测。

库函数：`vocab.Vocabulary`（load / check_when / normalize / suggest）、`rules.select`、`rules.near_misses`。

## profile：从 diff 反推画像

```bash
wskill profile --diff                      # 未提交改动（含未跟踪文件）
wskill profile --diff HEAD~1..HEAD          # 两个提交之间；范围原样交给 git diff
wskill profile --diff 6f82d6f..ed94b74 --profile task.json   # 在已有画像上补
wskill profile --profile task.json          # 不看 diff，只列「只差 operations」的建议
```

解决的是：画像只写了 `code-change` 这类通用动作，专项规则（`schema-migration`、`change-bridge`……）因此落选。**不做**「通用动作继承所有具体动作」——那等于把专项规则全部打开，选择器就退化了。

信号表在 `spec/profile-signals.json`，和词表一样受控：`wskill check` 校验每条信号的 operations 必须是 `spec/profile.json` 的正式值（`SIGNAL_OPERATION_UNKNOWN`）、正则能编译、每条都带正反例（`SIGNAL_EXAMPLE_MISSING` / `SIGNAL_SPEC_INVALID`）。

- **路径信号**：迁移脚本目录与 `V*__*.sql`、`schema.sql`、proto、OpenAPI、桥接目录与 `*BridgeModule*`、prompt 目录与 `*.prompt`、评测目录、配置文件、CI 配置、DAO/Mapper（只推 query-data，**动了 DAO 不等于改表结构**）、告警、客户端工程文件。
- **内容信号**：DDL（`ALTER TABLE` 同时推 schema-migration 与 change-storage-format）、持久化实体的列注解、Mapper SQL、依赖声明、重试框架、HTTP 客户端构造、显式锁与乐观锁、消息监听与发送、定时任务、对外写接口路由、缓存与本地存储、HTML/Markdown 渲染、工具定义注册、环境变量读取，以及「赋值 → 变量放进对象 → 序列化落库」的持久化内容变更。
- **两级置信**：`certain` 直接并进输出的画像；`suggest` 只列进「建议画像补丁」，附证据和词表解释，由人决定。**命令不写画像文件**，所以不需要交互式确认——打印出来就是给人看的。
- **证据**：每个推断都带文件、行号、信号名和后续证据的位置（例如「变量被放进对象 @ 129；序列化后写进持久化字段 @ 135；DAO 写入 @ 142」）。
- **词表兜底**：推出词表外的取值报 `PROFILE_VALUE_UNKNOWN` 并丢弃，不会混进画像。
- **输出**：`profile`（已有画像 + 确定项）、`patch`（建议项，JSON 补丁）、`findings`（全部证据）、`nearMisses`（只差 operations 但 diff 没证据的动作，不进补丁）、`wouldSelectWithPatch`（接受补丁后会新选中哪些规则）。
- **保守是特性**：纯文档、纯 JSON 改动推不出任何动作；同一张照片已有确定项时不再重复给建议；信号表自身（`excludeFiles`）不参与内容匹配——dogfood 时它里面的正则样例会被误认成模型/评测改动。

**已知局限（设计分工，不是漏报，别再当 bug 提）**：

- **推断不出「为什么改」**：`fix-bug`、`refactor`、`add-feature`、`design`、`review`、`troubleshoot` 是意图层动作，diff 里只有「改了什么」没有「为什么」。第二十一轮第三个独立场景里，人工会给那次修复写 `fix-bug`，反推器不推——这是分工，不是缺陷。
- **不推 `effects`**：用户可见、花钱、动生产数据取决于业务语义，不由代码形状决定。
- **只认通用模式**：某个项目特有的目录或写法不往里加；确属通用写法才在信号表里补，并带正反例。
- **建议项需要人看一眼**：建议级信号故意宽松（如 DAO 路径、重试参数名），接受前对照证据判断。
- 测试：`tests/test_profile_infer.py` 跑每条信号的正反例、DAO 无 DDL 不推 schema-migration、落库附近加日志不算存储格式变更、两轮真实改动的反推回归。仓内 `tests/profile_cases/*.diff` 是与真实改动同形状的合成夹具；真实 diff 含业务代码只存本机，设 `WSKILL_PROFILE_REAL_DIFFS=<目录>` 后同一组断言会跑在真实 diff 上。

库函数：`signals.SignalTable`、`infer.parse_diff` / `load_diff` / `analyze` / `merge` / `check_values`。

## scan

```bash
wskill scan --staged | --worktree | --since REF | --all | --push  [--deny 词] [--exclude 通配] [--no-size]
```

查四类：本机绝对路径（test/example 等占位名除外）、固定格式密钥、`.wskill/denylist.local.txt` 里的敏感词、超过 10MB 的文件。只报位置和类型，不打印原文；行尾加 `wskill-scan: ignore` 可豁免。敏感词匹配对 **ASCII 标识符样式的词**要求边界：前面紧贴字母/数字/下划线（长标识符的尾部片段，如 `ProfileClqTest` 里的 `qTest`）、或后面紧贴小写字母/数字/下划线（长单词的开头片段）时不算命中；独立出现、在字符串或注释里、作为驼峰前缀（`qTestClient`）仍算。一行多处出现逐处判断。中文等非标识符词保持子串匹配。库函数：`scan.denylist_hit`。

`--push` 给 pre-push hook 用：从 stdin 读 Git 交给 hook 的「本地引用 本地提交 远端引用 远端提交」，逐提交扫这次要推上去的提交（远端已有的不扫；新分支或远端提交本机没有时，扫所有远端分支都没有的提交；删除远端分支不扫）。

`--since REF` 逐个提交扫 `REF..HEAD`：每个提交相对父提交新增的行、每个提交的说明、每个提交带进的 blob 大小。推上去的是每一个提交，不只是最终的净改动——中间提交加进来、后面又删掉的敏感词，净 diff 里看不到，历史里照样在。命中位置写成 `路径@短提交号:行`，提交说明写成 `:提交说明@短提交号:行`；合并提交只扫说明。

对拍入口：`wskill scan-compare --old 旧清单 --new 新清单 [--legacy-old] [--paths a.py,b.py]`。默认扫全仓跟踪与未跟踪文件，逐行对比两套规则，输出「消除的命中」（只列不判，逐条人工确认是误伤还是漏判）和「新增的命中」（必须为空，否则退出码 1）。`--legacy-old` 让旧侧用纯子串匹配，用于验证「改匹配规则」而不是改词表的场景。库函数：`scan.compare_rulesets`、`scan.read_word_list`。

## gate

```bash
wskill gate [--base REF] [--all] [--only 名]... [--dry-run] [--config 路径]
```

配置与选择规则见 `packages/core/skills/verify-gate/references/gate-config.md`。

完整执行（非 `--dry-run`、非 `--only`）后，结论和它验证的快照（用临时索引把整个工作区——含未跟踪文件——写成 Git 树后的树哈希；门禁记录和 `deliveries/` 不计入，不动真实暂存区）写到门禁记录：wskill 管理的项目里是 `.wskill/last-gate.local.json`（不进 Git），别人的仓库里默认在仓库外（见下一节「记录写在哪」）。`wskill gate --fresh` 不跑检查，只报证据状态：`none`（没跑过）、`failed`、`stale`（验证之后内容又改了：修改、新增或删除文件；把验证过的内容原样提交不算改动）、`fresh`，只有 `fresh` 退出码为 0。`wskill delivery close` 遇到 `failed` 或 `stale` 拒绝收口；没有记录时照常收口，并在交付记录里写一条 finding。库函数：`gate.worktree_snapshot`、`gate.record`、`gate.freshness`。

## 交付、阶段、决策

```bash
wskill delivery list|show|create|update|close ...
wskill flow start 名字 --workflow feature|bugfix|refactor|research|incident
wskill flow status 名字
wskill flow advance 名字                     # 阶段文件还有「（待填写）」就拒绝
wskill flow advance 名字 --approved-by 用户  # 人工门禁阶段必须带放行人
echo '{"type":"review","subject":"...","action":"pass","reason":"...","evidence":[...]}' | wskill decide 名字
wskill decisions 名字
```

经验卡：

```bash
wskill lesson new --title "..." --kind pitfall --tags a,b
wskill lesson list [关键词] [--kind 类型]
wskill lesson churn [--worktree] [--record [--note 说明]]   # 存量审计：每轮删卡数与停止条件；--record 登记本轮
```

`lesson churn` 从 Git 历史逐提交统计经验卡目录的删除、新增和拆回（删后又恢复的号；同号改文件名不算删）。有轮次台账 `notes/lessons/audit-rounds.json` 时按台账分轮，0 张的轮次也占一轮；Git 里删了却没登记的卡算作本轮；台账记了而 Git 里没删过的报 `LEDGER_MISMATCH`（error），台账格式不对或轮次号不递增报 `LEDGER_INVALID`。`--record [--added N]` 把本轮追加进台账（没有台账时新建）；`added` 是本轮新增卡数，缺省按未提交的新卡数算，本轮早些时候已提交的要自己补上。另有显式的转方向判定：连续 3 轮「新增 0 张且未删卡」报 `LESSON_DIRECTION_SHIFT`（error），强制下一轮转方向——不再靠「同比是否递减」自证健康；`added` 缺字段的轮次按未知处理，不拿来凑零新增；`kind: engineering`（有工程或真实任务产出）的轮次会打断停滞计数。库函数 `lessons.direction_shift`。没有台账时退回旧做法：只把删过卡的提交当作审计轮次，输出每轮删卡数、上一轮的数、是否递减，以及审计记录里必须原样抄的一行「本轮合并数量 X，相比上一轮（Y 张）是否递减：是/否」。`--worktree` 把未提交的改动算作本轮。连续两轮删卡数没有递减（`lessons.AUDIT_STOP_STREAK`；0 张的轮次不计入）报 `LESSON_AUDIT_STOP` 并以 1 退出：必须停止存量审计。记录模板见 `packages/core/skills/experience-capture/references/audit-record-template.md`。库函数：`lessons.churn`、`lessons.audit_verdict`、`lessons.load_ledger`、`lessons.ledger_verdict`、`lessons.record_round`、`lessons.verdict_line`。

### 记录写在哪

`delivery`、`flow`、`decide`、`decisions`、`gate` 会写记录（交付记录、决策账本、阶段文件、门禁记录）。在别人的仓库里用 wskill 时，这些路径既不属于对方、也没被 Git 忽略，写进去会出现在对方的 `git status` 里，一次 `git add -A` 就提交上去了。所以按下面的顺序决定位置（`records.locate`）：

1. `--records 目录`，其次环境变量 `WSKILL_RECORDS_DIR`：写到指定目录。
2. 不是 Git 仓库：写在根目录。
3. wskill 管理的项目（有 `.wskill/gate.json` 或 `wskill.config.json`），或 `deliveries/` 与 `.wskill/last-gate.local.json` 在这个仓库里都会被 Git 忽略（比如自己在 `.git/info/exclude` 里加了）：写仓库内，和以前一样。
4. 其他情况：写到仓库外 `$WSKILL_HOME/state/<仓库名>-<哈希>/`（默认 `~/.wskill/state/`）。交付记录按仓库放 `deliveries/`，同一仓库的多个 worktree 共用；门禁记录按 worktree 放 `gates/<目录名>-<哈希>.local.json`。仓库里没有 `.wskill/gate.json` 时，`wskill gate` 用这个目录下的 `gate.json` 当门禁配置。

记录写到仓库外时，`delivery create` 和 `gate` 的输出会给出绝对路径；`--json` 输出带 `records`（mode / records / gateRecord）。`delivery close` 按代码所在仓库算快照、按对应的门禁记录判断证据是否新鲜。

工作流定义在 `spec/workflows.json`；`human_gates` 列出的阶段是人工门禁（默认：feature 的 design/verify、bugfix 的 fix、refactor 的 design、agent-build 的 contract/verify），推进时没有 `--approved-by` 就报 `HUMAN_GATE`。放行人必须是明确同意的用户，Agent 不得自己填。每次推进追加到交付目录的 `flow-history.jsonl`。决策 type：design / review / test-judgment / root-cause / scope / authorize / risk-accept / other；action：accept / reject / rollback / skip / pass / block / fix / defer / escalate。

## init / install

```bash
wskill init [目录] [--apply] [--no-hooks] [--claude]
wskill install [--host claude,codex,agents,workbuddy] [--only 名]... [--bin] [--apply] [--uninstall]
```

init 在 Git 仓库里装两个 hook（`.githooks/`，并设 `core.hooksPath`；项目已设别的 hooksPath 时不改，记 finding）：pre-commit 跑 `wskill scan --staged`，pre-push 跑 `wskill scan --push`。没装 wskill 时两个 hook 都只提示、不拦。

install 把本仓**投影出来的** `.agents/skills/*` 软链到各宿主目录；取消选择后再 `install --apply` 会清掉不再投影的、指向本仓的软链。宿主目录可用 `WSKILL_HOST_CLAUDE` 等环境变量覆盖。

宿主里已有同名 Skill 时报 `conflict` 并跳过，不覆盖；同时按目录内容指纹（相对路径 + 逐文件 SHA-256，忽略点文件）给出 `same_content`：`true` 表示副本与本仓一致，可删掉改用软链；`false` 多半是旧版或别人的同名 Skill。库函数 `install.tree_digest(目录)` 可单独用来核对多个安装入口是否为同一产物。

## evidence（库）

```python
from wskill.evidence import Operation, plan, execute, resume, redact, plan_fingerprint, Rejected, Ambiguous
```

| API | 作用 |
|---|---|
| `Operation(action, target, parameters, actor)` | 描述一次写操作；动作名含 production/force/cancel/retry/delete 时 `elevated` 为真 |
| `plan(op, read_remote, checks)` | 只读规划 → `(Evidence(ready\|blocked), planned_dict)` |
| `execute(op, fingerprint, authorization, write, read_remote, checks, verify)` | 授权 → 重核 → 比指纹 → 最多写一次 → 回验 |
| `resume(action, target, ids, read)` | 只读查询已有资源 |
| `redact(obj)` | 递归脱敏 |

六种状态：ready / verified / submitted / uncertain / blocked / failed。示例见 `packages/core/skills/safe-ops/references/sdk-example.md`。

## claims：证据声明台账

```bash
wskill claims notes/claims.json     # 缺省或 - 表示从 stdin 读
```

把「这条结论靠什么成立」写成数据，替人记住第五问的口径：

- 声明写 `layer`（`fact` / `intent`）与 `resume`（是否进「本人可直接用于简历」的集合）。
- 证据写 `source_layer`（`fact` / `intent` / `discovery`）、`ownership`（`mine` / `others` / `external_reference`）、`independence`、`locator`、`revision`，意图层再写 `origin`；反例用 `stance: counterexample` 照常登记。
- 独立性由程序推导：两边都有 `origin` 时看 origin 是否不同；否则看 `revision`——版本不同算独立，版本相同且一条是测试文件而另一条不是算同一处（同一次提交里的实现 + 它自己的单测），版本相同但路径不同且都不是测试算独立（同一次提交里的另一处实现）。
- 会被拦下的：截图、缺 locator、事实层缺 revision、混进事实 / 意图主张的发现层证据、声明的独立性与推导不符、事实层没有实现或没有独立佐证、意图层不足两个独立来源、`resume: true` 却没有本人实现。
- 证据不足一律是错误：待补的结论不登记进台账，只在文档里写「还缺什么」。反例用 `stance: counterexample` 照常登记，不参与支撑计数，也不会因为「没支持本人结论」被误报（但同样要可定位）。
- **自动校验发生在哪一步**：`.wskill/gate.json` 里的「证据声明台账」检查（`kind: static`、不写 `paths`），所以 pre-commit 的 quick gate 与完整 `bin/wskill gate` 每次都会跑；台账文件缺失也算失败。纯本地，不联网、不查内部仓库。
- **仍需人工审核**：证据内容是否真实、locator 指向的东西是否真支持这条结论、来源真伪、成果归属（谁写的、谁提交的）。程序只检查已经表达出来的证据关系，校验通过不等于经验内容为真。

## run-result：loom → wskill 交付闭环

```bash
OUT=$(mktemp -d)
node examples/portable-agent-demo/run.mjs --output "$OUT/run-result.json"
bin/wskill run-result "$OUT/run-result.json" --require verified --markdown-out "$OUT/delivery.md" --json
```

- `schemaVersion=1` 记录 task、status、命令退出码、测试四类计数、产物、verification evidence 与人工限制。
- 契约错误、失败冒充成功、failed 非零却 verified、skipped 计入 passed、空证据 verified、未知版本都返回非零。
- `--require verified` 供门禁使用：格式合法但 partial/failed 也不能放行。
- `runId + resultHash` 提供不依赖 Git 的运行标识与内容 hash；不替代工程 commit/MR。
- 完整契约与 adapter 边界见 `packages/agent-runtime/skills/portable-agent-delivery/references/run-result.md`，可运行示例见 `docs/portable-agent-kit.md`。

## project-context：执行前的项目上下文与任务契约

从工具包根执行以下两个独立片段。前者只读；后者仅授权在虚构花坛项目内执行列出的单测与编译检查。使用普通项目时，先读 [接入步骤](portable-agent-kit.md)，不要把自动探测的列表当授权。

```python
from pathlib import Path
from wskill.projectcontext import build_project_context

context, errors = build_project_context(Path('examples/project-context-python'))
assert not errors, errors
print(context['taskContract']['goal'], context['unknown'])
```

```sh
OUT=$(mktemp -d)
P="$OUT/garden"
cp -R examples/project-context-python "$P"
bin/wskill project-context "$P" --output "$OUT/context.json" --json
node --input-type=module - "$OUT/context.json" "$P" <<'JS'
import { readFileSync } from 'node:fs';
import { runAcceptance } from './runtime/src/index.mjs';
const context = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const result = runAcceptance(context, { root: process.argv[3], checks: [
  { kind: 'unittest', command: 'python3 -m unittest discover -s tests -v' },
  { kind: 'check', command: 'python3 -m compileall -q src' },
] });
console.log(result.steps, result.verification);
if (result.verification !== 'verified') process.exitCode = 1;
JS
```

`runAcceptance(context, {root, checks, continueOnFailure?})` 是同步本地 SDK，返回 `steps`（零基序号、原命令、类型、状态、原因、真实退出码或 null、计数或 null）、`tests`、`verification`、`reason`。只执行受信任、有限时长的前台命令。无沙箱、无自动重试，不用于常驻服务。读取方用 `verification` 判断，不用最后一个进程的退出码。汇总为 v1 的入口及完整示例见 [使用手册](portable-agent-kit.md)。

- `schemaVersion=1` 分开 detected、declared、inferred、unknown、overrides 和有效 taskContract。
- 找不到测试命令、指令优先级或契约字段时保持 unknown；人工覆盖必须有 reason/source，且不冒充项目声明。
- 只读通用指令、清单、测试/CI/钩子配置；不执行被扫描项目的依赖安装、构建、测试或脚本。
- 契约与覆盖文件必须位于项目根内；完整字段见 `packages/agent-runtime/skills/portable-agent-delivery/references/project-context.md`。
