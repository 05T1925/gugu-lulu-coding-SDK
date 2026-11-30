# loom · Agent 指令

本目录是仓库里的 Agent 运行时 SDK。它和根目录的 `wskill`（Python）是两层，互不 import。

## 项目事实

- 技术栈：Node ≥18，ESM（`.mjs`），零第三方依赖，测试用 `node:test`
- 入口：`src/index.mjs`（只做 re-export）；类型：`types/index.d.ts`
- 依赖方向：`core` 之间只有 `tools→schema`、`agent→provider/tools/schema`；`flow` 不 import `core`（runner 由调用方注入）；`research` 是唯一组合层；`observe` 只通过钩子接入
- 事实源：行为以 `test/` 为准；契约以 `types/index.d.ts` 为准

## 工作方式

- 改行为先改或先加测试，`npm test` 必须全绿；新增导出同步改 `types/index.d.ts` 和 `src/index.mjs`
- 保持零依赖：只用 `node:` 内置模块；不引第三方包
- 所有上限（轮数、超时、并发、深度、条数）必须有测试证明它真的生效，不能只写在参数里
- 不在本目录写任何组织名、项目代号、私有系统名、私有域名、本机绝对路径；示例只用通用占位
- 新增模块时保持单向依赖，不允许 `core` 反向依赖 `flow`/`research`

## 验证

```bash
cd runtime
npm test
node examples/quickstart.mjs
node examples/flow-research.mjs
```

在仓库根目录用 `bin/wskill gate` 时会自动带上运行时单测（需要本机有 `node`）。
