---
id: ui-logic-layering
level: should
description: 写或改前端/RN 页面和组件时读：UI 只做展示和事件绑定，状态与副作用收在 binding/controller 层，组件不直接调 store、API 或原生桥，以及缺能力时用契约交接。
defaultVisibility: searchable
when:
  operations: [code-change]
  surfaces: [frontend, mobile]
phases: [design, implement, review]
verification: [no-direct-io-in-ui, typecheck]
metadata:
  activity: [design, implement, review]
  platform: [web, android, ios]
  stack: [typescript, react-native]
  concern: [code-quality, ui]
  env: [any]
  purpose: [general]
---

# UI 与逻辑分层

## Scope
- 前端、React Native、移动端界面层的新增和修改。

## Required practices
- 分层（可按项目裁剪）：model（只读状态和语义动作的类型）→ store（从真实数据源选择、转换）→ controller/hooks（对外只暴露 `useXxxBinding()` 返回 `{ state, actions }`）→ adapter/services（网络、原生桥、存储）→ ui（布局、样式、展示分支、事件绑定）。
- actions 用事件语义命名（`onConfirm`、`onRetry`），不暴露 `setLoading` 这类实现细节。
- 子组件只通过 props 接收数据和事件；只有根组件取 binding。
- 同一问题要在同一组件加第二个 guard，或同时涉及滚动、分页、异步、生命周期中两个以上边界时，先抽纯函数决策模型或统一 owner。
- UI 缺少需要的状态或动作时，按「待补充契约」交接：名称、类型、使用场景、默认值与边界、触发后的预期。
- render、`useMemo`、reducer 保持纯净；请求、桥调用、存储、计时器只由事件或受控 Effect 触发。
- 交互请求从事件回调发起；展示后才需要的请求或订阅放 Effect。Effect 回调本身不写成 `async`，
  在内部跑异步逻辑；需要清理时返回同步清理函数。卸载或依赖变化时清理监听、订阅、定时器，
  取消未完成任务或忽略其结果，避免卸载后回写状态。
- 交互节点声明稳定、按行为命名的 `testID` 和正确的无障碍角色；一个 ID 对应一个动作，不挂在包含多个按钮的父容器上。

## Forbidden practices
- 组件和页面不直接 import store/slice、API 客户端、原生桥或 adapter 内部文件。
- UI 不用 `useState`/`useReducer` 维护**业务**事实（纯展示态如展开收起可以）。
- 不用 `eslint-disable` 绕过分层检查。

## Verification
- 用 lint 的 `no-restricted-imports` 按目录强制；全量类型检查零错误（「错误不在本次 diff」不是放行理由）。
- 成功、失败、空态、请求竞态、卸载清理都要有实际验证；测试断言用户可见行为和业务结果，不绑定组件内部实现。
- 静态检查、Web 预览、本地打包、真实宿主、业务验收分别报告，不用前一层的通过代替后一层。

## Tool handoff
- 项目里把这些检查加进 `.wskill/gate.json`（见 `project-harness`）。

## Exceptions
无；例外说明依据。
