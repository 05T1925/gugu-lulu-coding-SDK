---
id: fix-at-root
level: should
description: 写崩溃、异常、线上 bug 的修复方案或让 Agent 自动修 bug 时读：判空、try-catch、状态校验这类止血手段不能伪装成根治，必须标明「不消除根因」；修复位置对应根因而不是抛出点；写明修复生效依赖的前提，未验证的标出来；改线程、共享状态、方法语义、生命周期回调前查全部调用方；先找已有的安全方法再加新防御代码。
defaultVisibility: visible
when:
  operations: [code-change, fix-bug]
  surfaces: [any]
phases: [implement, review]
verification: [stopgap-labeled, fix-at-root-location, preconditions-stated, callers-checked]
metadata:
  activity: [troubleshoot, implement, review]
  platform: [server, android, ios, web]
  stack: [java, python, node, typescript, native-mobile, react-native]
  concern: [stability, code-quality]
  env: [any]
  purpose: [general]
---

# fix-at-root：止血不能伪装成根治

**为什么**：一份自动分析并修复崩溃的 Skill 规范，把它最常见的错误写成了规则：
AI 最爱给出的方案是在崩溃那一行加判空或 try-catch——崩溃消失了，缺陷还在，
而且往往换个地方以更难排查的方式出现。

## Scope
- 崩溃、异常、线上 bug 的修复方案和代码；人写或 Agent 写都适用。

## Required practices

**有效性**
1. **止血要标明**：判空、try-catch、状态校验只能在根因不明或没有更好的解时使用，
   方案里必须写「此方案不消除根因」，并说明根因仍在会有什么影响。
2. **修在根因处**：改动位置是根因所在或它的直接上游；崩溃抛出点常常不是缺陷所在。
3. **覆盖全部触发路径**：列出能走到这个缺陷的路径，说明每条都被修复覆盖。
4. **写明生效前提**：修复依赖的运行时条件（调用路径可达、对象必然存在、时序与并发约束）；
   没验证的写「有效性依赖未验证假设 X」及残留风险。
5. **先复用再新增**：新加防御代码前，先找同一对象/服务已有的安全方法、守卫、短路或清理机制。

**不引入新问题**
- 切换线程（主线程 ↔ 子线程）前检查所有上游调用路径。
- 改被多线程访问的字段、集合前评估并发安全；不新增未加保护的共享写。
- 改方法的返回语义、异常行为、参数含义、调用时机前查全部调用方；影响调用方就列出联动修改，或改为新增方法。
- 改生命周期回调要验证时序；对象销毁后的异步回调里不再访问它。
- 新增的 catch 要让程序回到正确状态，不能吞掉异常继续在错误状态下运行。

## Forbidden practices
- 只在崩溃那一行加判空或 try-catch，并称之为「修复」。
- 修复描述里不写前提，用「可选方案覆盖边缘路径」暗示已经全覆盖。
- 为修一个问题改了公共方法的语义而不查调用方。

## Verification
- 方案能回答：根因在哪一行、为什么；修复覆盖哪些路径；依赖哪些前提，哪些已验证。
- 复现用例在修复后通过；相邻路径的回归用例通过。

## Tool handoff
- 根因调查：Skill `systematic-debugging`、Skill `debug-investigate`。
- 新增状态/校验/重试前的必要性检查：Rule `minimal-necessary-change`。
- 线上问题的闭环：Rule `issue-closure`。

## Exceptions
- 线上紧急止损可以先上止血方案，但要同时建一条跟进根治的待办，并在问题台账里标「已止损，未修复」。
