# 门禁配置 `.wskill/gate.json`

```json
{
  "version": 1,
  "checks": [
    {"name": "类型检查", "kind": "static", "command": "npm run typecheck",
     "paths": ["*.ts", "*.tsx", "tsconfig*.json"]},
    {"name": "单元测试", "kind": "unit", "command": "npm test -- --silent",
     "paths": ["src/**", "test/**", "package.json"], "timeout": 900},
    {"name": "敏感信息扫描", "kind": "metric", "command": "wskill scan --since {base}",
     "needs_base": true},
    {"name": "E2E", "kind": "e2e", "command": "npm run e2e", "paths": ["src/api/**"],
     "skip_if_failed": true}
  ],
  "unchecked": [
    {"paths": ["*.md", "docs/**"], "why": "纯文档"}
  ]
}
```

## 字段

| 字段 | 含义 |
|---|---|
| `name` | 报告里的名字，唯一 |
| `kind` | unit / e2e / metric / static / soft，只用于分类展示 |
| `command` | 在仓库根用 shell 跑；`{base}` 换成比较基线，环境变量 `WSKILL_BASE` 同值 |
| `paths` | 触发路径；不写就每次都跑。gitignore 风格：`*.py` 匹配任意层级，`src/**` 跨目录，`!` 开头排除 |
| `timeout` | 秒，默认 600 |
| `needs_base` | 没有 base（不在 Git、没有上游）时跳过并说明 |
| `skip_if_failed` | 前面已有失败时跳过（贵的检查用），整次仍失败 |
| `unchecked` | 确定不需要任何检查的路径，必须写 `why` |

## 选择规则

1. 改动文件 = `base...HEAD` 的 diff + 未提交改动 + 未跟踪文件。
2. 每个改动文件要么命中某个检查的包含规则，要么登记在 `unchecked`，否则算「没判过」→ **全跑**并点名。
3. 没有 base 时全跑。决定跑什么的配置（`.wskill/gate.json`）自己变了时用 `--all` 全跑，不要把它登记进 `unchecked`。base 默认取上游分支，其次 `origin/HEAD`，可用 `--base` 指定。

## 四类检查怎么定拦不拦

| 类 | 例子 | 建议 |
|---|---|---|
| unit | 单测 | 受影响的每次都跑，失败就拦 |
| static | 类型检查、lint、`git diff --check` | 每次都跑，失败就拦 |
| metric | 敏感信息命中 0、包体积、耗时上限 | 阈值写死在命令里，失败就拦；改阈值要单独决定 |
| e2e | 真实链路 | 只放核心路径，贵的加 `skip_if_failed` |
| soft | AI 审查、截图对比 | 结果给人看，拦不拦由负责人定 |

## 好习惯

- 检查逻辑写在仓库里，CI 平台只留一行入口（`wskill gate --base origin/main`），否则平台上的改动没人审。平台入口在跑仓库脚本前先清掉密钥环境变量：脚本来自 MR，谁都能改（由原 L0005 并入）。
- 新加检查先说清它挡的是哪个真实发生过的问题。
- 门禁变慢了先找原因，不靠删检查提速。
