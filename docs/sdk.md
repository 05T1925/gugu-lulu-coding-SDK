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
| `delivery` / `flow` | 交付记录；阶段状态机与决策账本 |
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
| error | 头部能否解析；Skill name 格式且与目录同名；description 必填且 ≤1024 字；metadata 六维齐全、取值在词表里、any 单独写、purpose 不用 any、general 单独写；Rule 的 id/level/when 格式；defaultVisibility 取值；相对链接存在；正文提到的经验卡编号、Rule `id`、Skill `name` 都存在（`DANGLING_REF`，「由原 L0xxx 并入」这类溯源标记和代码块不算）；Skill 名 / Rule id 全局唯一；Rule 的 `when` 维度只能是任务画像有的六个（`RULE_WHEN_KEY_UNKNOWN`，拼错的维度会让规则永远停在 unresolved）；must 级 Rule 必须能被 `wskill rules` 选中，即有 `when`、`always: true` 或被别的规则 `requires`（`RULE_NEVER_SELECTED`）；经验卡正文按 背景 / 要点 / 证据 / 怎么用 四节、按顺序、不为空（`LESSON_SECTIONS`），不留 `wskill lesson new` 的模板占位（`LESSON_PLACEHOLDER`）；写着「由原 Lxxxx 并入」的卡不能还在（`MERGED_CARD_PRESENT`，合并后两处并存）；package-info 字段；偏好声明（boolean/enum，enum ≥2 个选项且 default 是选项之一）；`wskill.config.json` 的选择格式 |
| warning | description 少于 20 字；正文超过 500 行；SKILL.md 超过 16384 字节（`SKILL_TOO_LARGE`，有的宿主加载器按字节截断或拒载）；跨出 Skill 目录或跨包的 `../` 链接；只许手动调用却没有 `agents/openai.yaml`；包说明超过 60 行；配置里引用了不存在的包；Rule 头部有不认识的字段（`RULE_FIELD_UNKNOWN`）；should 级 Rule 永远选不中（`RULE_NEVER_SELECTED`）；must 级 Rule 没写 `verification`（`RULE_VERIFICATION_MISSING`，被选中时不会提示要验什么）；经验卡「怎么用」里只有「要注意」「要重视」这类态度、没有动作（`LESSON_VAGUE_ADVICE`） |

个人层位置：`$WSKILL_HOME/personal.json`，默认 `~/.wskill/personal.json`（权限 0600）。

## 规则选择

```bash
echo '{"operations":["code-change","call-external"],"languages":["java"],"surfaces":["http"]}' \
  | wskill rules --profile - [--ignore-include]
```

输出 `required`（必须读：always、画像命中、被依赖）、`unresolved`（画像缺维度）、`missingDimensions`、`verification`（verify 阶段要逐项给证据）。默认只从已选中的规则里选。

## scan

```bash
wskill scan --staged | --worktree | --since REF | --all  [--deny 词] [--exclude 通配] [--no-size]
```

查四类：本机绝对路径（test/example 等占位名除外）、固定格式密钥、`.wskill/denylist.local.txt` 里的敏感词、超过 10MB 的文件（`--since` 模式查范围内**每个提交**带进的 blob，后面删掉也照报）。只报位置和类型，不打印原文；行尾加 `wskill-scan: ignore` 可豁免。

## gate

```bash
wskill gate [--base REF] [--all] [--only 名]... [--dry-run] [--config 路径]
```

配置与选择规则见 `packages/core/skills/verify-gate/references/gate-config.md`。

完整执行（非 `--dry-run`、非 `--only`）后，结论和它验证的快照（用临时索引把整个工作区——含未跟踪文件——写成 Git 树后的树哈希；门禁记录和 `deliveries/` 不计入，不动真实暂存区）写到 `.wskill/last-gate.local.json`（不进 Git）。`wskill gate --fresh` 不跑检查，只报证据状态：`none`（没跑过）、`failed`、`stale`（验证之后内容又改了：修改、新增或删除文件；把验证过的内容原样提交不算改动）、`fresh`，只有 `fresh` 退出码为 0。`wskill delivery close` 遇到 `failed` 或 `stale` 拒绝收口；没有记录时照常收口，并在交付记录里写一条 finding。库函数：`gate.worktree_snapshot`、`gate.record`、`gate.freshness`。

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

工作流定义在 `spec/workflows.json`；`human_gates` 列出的阶段是人工门禁（默认：feature 的 design/verify、bugfix 的 fix、refactor 的 design、agent-build 的 contract/verify），推进时没有 `--approved-by` 就报 `HUMAN_GATE`。放行人必须是明确同意的用户，Agent 不得自己填。每次推进追加到交付目录的 `flow-history.jsonl`。决策 type：design / review / test-judgment / root-cause / scope / authorize / risk-accept / other；action：accept / reject / rollback / skip / pass / block / fix / defer / escalate。

## init / install

```bash
wskill init [目录] [--apply] [--no-hooks] [--claude]
wskill install [--host claude,codex,agents,workbuddy] [--only 名]... [--bin] [--apply] [--uninstall]
```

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
