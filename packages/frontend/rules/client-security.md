---
id: client-security
level: must
description: 改原生桥调用、页面跳转/深链、本地存储或渲染动态内容（HTML、Markdown、远程配置）时读：输入和来源校验、不存敏感数据、防注入。
defaultVisibility: searchable
when:
  operations: [change-bridge, change-navigation, change-storage, render-dynamic-content]
phases: [design, verify]
verification: [input-validation, source-validation, storage-cleanup]
metadata:
  activity: [design, implement, verify]
  platform: [web, android, ios]
  stack: [typescript, react-native, native-mobile]
  concern: [security]
  env: [any]
  purpose: [general]
---

# 客户端安全

## Scope
- 原生桥、页面跳转与深链、本地存储、动态内容渲染。

## Required practices
- 跳转和深链参数校验来源和白名单；外部 URL 打开前校验协议和域名。
- 原生桥入参做类型和范围校验；桥调用失败有降级。
- 本地存储不放 token 明文、个人敏感信息；退出登录/切换账号时清理。
- 渲染 HTML/Markdown 等动态内容时做转义或白名单过滤。

## Forbidden practices
- 不在本地存储或日志里写凭证和个人隐私。
- 不 `eval` 或直接注入远程内容。
- 不按全局单例缓存与账号相关的配置（换账号后会读到旧账号的数据）。

## Verification
- 覆盖：非法参数、恶意 URL、换账号后的数据隔离、存储清理。

## Tool handoff
- 高风险改动用 `dual-review`。

## Exceptions
无。
