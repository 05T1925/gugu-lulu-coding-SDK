---
id: editor-state-integrity
level: should
description: 做带草稿、自动保存、发布、筛选分页或 AI 生成内容的编辑类页面时读：契约矛盾先定案再写 UI；传输枚举和展示文案分开，未知值可见兜底；自动保存用串行队列、单调序号和显式状态，切步骤前先刷完；草稿与已发布快照分开建模；权限来自后端权威字段而不是界面文案；筛选和页码放在稳定父级或 URL 并进入缓存键；AI 生成结果带令牌、过期即丢、不覆盖未保存修改；能构建不等于行为正确。
defaultVisibility: visible
when:
  operations: [code-change, change-contract, change-navigation]
  surfaces: [frontend, client, mobile]
phases: [design, implement, review]
verification: [contract-decision, enum-fallback, autosave-ordering, draft-published-split, authoritative-permission, filter-cache-key, generation-token, behavior-matrix]
metadata:
  activity: [design, implement, review]
  platform: [web, android, ios]
  stack: [typescript, react-native]
  concern: [ui, api-contract, stability]
  env: [browser, device]
  purpose: [general]
---

# editor-state-integrity：编辑类页面的状态要能扛住乱序、重复和中断

**为什么**：一个编排类前端项目在开发前做了一份踩坑研究，列出 13 条「看起来能用、其实会丢数据或显示错」的陷阱。
共同点是把某个表面现象当成了保证：防抖被当成了自动保存的顺序和持久化；图能渲染被当成了合法的执行图；
界面上写着「我的」就当成了有编辑权限；项目能构建就当成了行为验证过。
请求层的过期响应、防重复提交、结果未知，见 Rule `request-and-uncertain-state`；本规则管它上面的状态模型。

## Scope
- 有草稿、自动保存、版本或发布概念的编辑器、配置页、编排画布。
- 带筛选、排序、分页的列表；会把 AI 生成内容放进可编辑区域的页面。

## Required practices
- **契约矛盾先定案**：后端文档和接口实际行为不一致时，先变成一条确认过的契约决定，并留下可执行的请求/响应样例，再让 UI 消费；缺的字段不自己合成。
- **枚举分两层**：传输值和展示文案分开维护；入站的旧值或文案值只在接口边界归一化一次；比较状态用类型化常量，不比文案；未知值显示兜底并记录诊断，不静默丢掉记录。
- **自动保存有协调器**：每个编辑对象一个协调器——不可变的保存快照、串行的「最新者胜」队列、单调递增的客户端序号、显式的 `saving / saved / error / dirty` 状态；切换步骤或提交前先把队列刷完并等待；服务端用期望版本号挡并发覆盖。
- **草稿与已发布分开建模**：身份与生命周期显式表达（对象 ID、已发布版本、当前草稿版本、审核状态、是否有未发布修改、当前看的是哪份数据）；对外展示和调用永远用已发布快照，编辑器加载草稿。
- **权限来自权威字段**：能否编辑、删除由后端返回的能力字段或明确契约决定，服务端鉴权必须保留；权限错误在接口边界归一化，提示具体原因，失败后重新拉取，不做不可逆的乐观更新。
- **筛选与分页状态可恢复**：筛选模型放在稳定的父级或 URL 参数里，不只存在会被条件渲染卸载的子组件里；所有参与查询的参数都进入请求和缓存的键；改筛选条件时页码回到 1。
- **执行结构要校验**：画布、流程图这类可执行结构用一个纯函数校验器（节点唯一、边端点存在、起止节点唯一、无自环与环、无孤立节点），在导入、编辑、保存和发布时都跑。
- **AI 生成内容有令牌**：每次生成关联当时的上下文快照和令牌，过期结果直接丢弃；编辑区有未保存修改时，替换前要用户明确确认；推荐结果在用户接受前和已保存草稿分开存放。
- **路由刷新可恢复**：工作流身份（对象 ID、创建/编辑模式、版本）放进可恢复的路由或查询参数，页面挂载时从服务端重新拉取状态。

## Forbidden practices
- 用防抖代替保存顺序与持久化保证；在保存未完成时允许切步骤或提交。
- 用界面文案判断状态或权限。
- 把已发布详情当作可编辑草稿，或在前端补造后端没返回的详情字段。
- 「能渲染」「能构建」当作行为验证结论。

## Verification
- 每个阶段带一张契约与行为验证矩阵，即使没有测试框架：成功、业务错误、未知枚举、权限错误、
  延迟和乱序的保存、过期的列表响应、非法的执行结构、生成失败与降级、缺字段。
- 覆盖：快速连续编辑后立刻切步骤、刷新页面、两个标签页同时编辑、生成过程中手动修改。

## Tool handoff
- 组件与逻辑分层、生命周期清理见 Rule `ui-logic-layering`；客户端发版与契约兼容见 Rule `client-release-safety`。
- 让 Agent 写这些用例时，预期来自规格，见 Skill `diff-driven-self-test`。

## Exceptions
- 一次性提交、没有草稿概念的简单表单，只需要遵守请求层规则。
