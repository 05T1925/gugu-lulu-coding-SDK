# todo-api · Agent 指令

一个示例：个人项目的 AGENTS.md 填好后大概长这样。

## 项目事实

- 技术栈：Python 3.11、FastAPI、SQLAlchemy、PostgreSQL；前端 React + TypeScript（`web/`）
- 目录：
  - `src/app/api/`：路由，只做参数校验和调用 service
  - `src/app/services/`：用例，每个用例一个函数，事务边界在这里
  - `src/app/domain/`：纯业务规则，不 import FastAPI 和 SQLAlchemy
  - `src/app/db/`：Repository 和模型
- 事实源：
  - 接口协议：`src/app/api/schemas.py`
  - 配置项：`src/app/settings.py`（全部从环境变量读，`.env.example` 列出所有键）
  - 功能开关：只从 `src/app/flags.py` 读

## 工作方式

- 动手前先说清：入口路由 → service → 改哪些文件 → 跑哪些测试
- 依赖方向：api → services → domain；services → db。反过来的 import 不允许
- 新开关默认关闭；新接口字段只加不删，删字段先标 deprecated 一个版本
- 同一个 bug 要在两处以上加判断时，先停下来讨论是不是 domain 规则缺了

## 边界

- 不提交 `.env`、数据库导出、真实用户数据
- 不改 `migrations/` 里已经合入主分支的迁移文件，只新增
- 不在 domain 里做 IO

## 验证

- `ruff check . && mypy src`
- `pytest -q -m 'not integration'`
- 改了 `api/` 或 `db/` 时：`docker compose up -d db && pytest -q -m integration`
- 一次跑完：`wskill gate`

## 交付

- commit：`<type>(<scope>): <摘要>`
- 交付说明四段：改了什么 / 怎么验证 / 没验证的 / 风险
