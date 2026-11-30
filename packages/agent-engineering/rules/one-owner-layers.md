---
id: one-owner-layers
level: should
description: 拆或审查前端/客户端分层时读：每个能力只有一个 owner 层，UI 只消费 binding 不碰 store/bridge，越界由 AST + ESLint + 门禁挡而不是靠命名；做 RN/前端 AI 页面分层、UI 生码治理时适用。
defaultVisibility: visible
when:
  operations: [code-change, design]
  surfaces: [ui, client]
  effects: [none]
phases: [design, implement, review]
verification: [ui-no-store-import, owner-mapped, gate-enforced]
metadata:
  activity: [design, implement, review]
  platform: [android, ios, web]
  stack: [react-native, typescript]
  concern: [code-quality]
  env: [local]
  purpose: [general]
---

# one-owner-layers：一层一个 owner

**根因**：前端随业务迭代常出现「UI 直接 import Store/调 Bridge/写业务状态」，导致调试难、UI 生码越界、副作用耦合进视图。根因不是开发者不守规矩，而是没有一个可被机器检查的 owner 边界。

## Scope
- RN/Web/客户端 AI 页面的分层、UI 与研发协作、角色化生码治理。

## Required practices

**确定 owner**：
- 新增能力先回答「它属于哪一层」：决策类型→model，状态转换→store，语义 action/编排→controller，协议/副作用→adapter，呈现→ui。
- 能力不存在时先建契约（model 公开 state/actions），不让 UI 越界去补。

**UI 只消费 binding**：
- UI 只做布局/样式/展示分支/`onPress={actions.onX}`。
- UI 不 import store/slice/API/bridge；不用 useState 存业务状态；不调用 setXState。

**受保护入口**：
- Entry/Container 是 Composition Root，只连 context + binding + UI Root，不写入业务逻辑。

**机器执行**：
- AST import 边界 + ESLint restrictions + pre-commit 路径校验 + governance scan。
- 核实际 import 和调用，不靠目录名/类名/`Spec presence`。

**角色判定**：
- 角色由账号白名单判定，不由 cwd/worktree/目录名判定。

## Forbidden practices
- UI 直连 Bridge 把 Native 协议细节泄漏到视图。
- 用 `Service` / `Util` 命名暗示职责正确。
- 靠 Code Review 查分层而不靠门禁。
- 为了快速实现跳过契约，让 UI 先写业务状态。

## Verification
- UI 源文件 grep 不到 store/API/bridge import。
- 修改受保护文件被 pre-commit 阻断。
- 新能力能在某一层找到唯一 owner。

## Exceptions
- 一次性原型或用后即弃的页面可以不严格分层，但不要把它演进成正式代码。
