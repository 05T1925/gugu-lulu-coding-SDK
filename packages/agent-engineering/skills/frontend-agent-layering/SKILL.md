---
name: frontend-agent-layering
description: 拆或审查一个前端（RN/Web）AI 页面的分层时使用：五层架构（model/store/controller/adapter/ui）、UI 只消费 binding 不碰 store/bridge、Entry 是受保护的 Composition Root、越界靠 AST + ESLint + pre-commit 挡；做 AI 对话 UI、RN 分层、UI 角色生码、agent 前端治理时读。
defaultVisibility: visible
metadata:
  activity: [design, implement, review]
  platform: [android, ios, web]
  stack: [react-native, typescript]
  concern: [code-quality]
  env: [local]
  purpose: [general]
---

# frontend-agent-layering：UI 五层与绑定

## 五层责任表

| 层 | Owner | 可以做什么 | 不可以做什么 |
|---|---|---|---|
| `model` | 研发 | 只读 state/actions 类型、纯决策 | React Native、Store、API、Bridge、副作用 |
| `store` | 研发 | 从真实 store 选择/转换 model 状态 | 第二事实源、直接向 UI 暴露 slice/setter |
| `controller` | 研发 | 组合 state、语义 action、生命周期、业务编排 | JSX、StyleSheet、把业务协议暴露给 UI |
| `adapter` | 研发 | API/Bridge/Native/埋点集成边界 | 依赖 UI/controller、保存业务事实源 |
| `ui` | UI 为主 | JSX、StyleSheet、视觉资源、展示分支、已有 action 绑定 | Store/API/Bridge/adapter、业务 state、副作用、伪造契约 |

依赖方向：`model ← store ← controller ← adapter`，`ui` 只依赖 `controller` 的 binding。

## UI 层三件不能做的事

```
✗ import store / slice / API / bridge
✗ 用 useState / useReducer 建立业务事实源
✗ 调用 setXState 等 controller 内部实现
```

UI 只做三件事：布局/样式、展示分支、`onPress={actions.onX}` 绑定已有 action。

## Entry 是受保护的 Composition Root

Entry/Container 只连接 context、controller binding 和 UI Root，不包含业务逻辑。
它不对 UI 角色开放写入——UI 需要新能力时，找研发补契约，不自己改 Entry。

## 约束靠工程手段

| 手段 | 挡什么 |
|---|---|
| TypeScript AST import 边界 | UI 直接 import store/API/bridge |
| ESLint overrides | `no-restricted-imports` 按路径限制 |
| pre-commit 路径校验 | UI 修改受保护文件 |
| `governance:scan` | 全量扫描越界 import |

检查的是**实际 import 和调用**，不是目录名或类名——`Service` / `Util` 命名不代表职责正确。

## 角色判定

```
LOCAL_DESIGN_UI_ACCOUNTS 包含当前账号 → UI 角色
否则且账号可识别 → 研发角色
无法取得账号 → unknown（不自动假定 UI 权限）
```

角色由账号判定，不由 cwd/worktree/目录名判定。UI 角色进入任何目录仍是 UI 角色，
只有进入正向白名单的路径才可写。

## 验证切片

```
UI 组件无 import store/slice/API/bridge
UI 组件无 useState 存业务状态
新能力先找到正确 owner 层
修改受保护文件被 pre-commit 阻断
governance:scan 0 命中
```

## 反模式

- 为了"快速实现"让 UI 直连 bridge → 协议细节泄漏到视图
- 把业务逻辑写在 controller 的 JSX 里 → 职责又混了
- 靠 Code Review 查分层而不靠门禁 → 漏检率随规模上升
