---
id: client-release-safety
level: must
description: 写客户端（Android / iOS / 鸿蒙原生，以及 RN、动态化 Bundle、跨端共享层）功能或改客户端与服务端契约时读：发出去收不回来，新能力必须带线上开关并写清谁能关；多版本长期共存，契约字段只增不删、新字段可缺省、新枚举值老版本有兜底；三端封版节奏不同要算时间账；模拟器通过不等于真机通过；动态化能独立发布但影响全量，灰度纪律同原生。
defaultVisibility: visible
when:
  operations: [code-change, change-contract, gray-release]
  surfaces: [client, mobile, frontend]
phases: [design, implement, review, release]
verification: [kill-switch-owner, additive-contract, unknown-enum-fallback, release-calendar, real-device]
metadata:
  activity: [design, implement, release, review]
  platform: [android, ios, web]
  stack: [native-mobile, react-native, typescript]
  concern: [stability, api-contract]
  env: [device, production]
  purpose: [general]
---

# client-release-safety：客户端代码装在用户手机上，改不了

**为什么**：一份客户端跨端学习指引把客户端交付和前后端的差别归成四条。
从后端转过来的人最容易按服务端的习惯来：出问题就回滚——但客户端回滚不了。

| 差别 | 服务端 / 前端 | 客户端 |
|---|---|---|
| 能否收回 | 回滚版本、重新发静态资源 | 代码已在用户设备上，收不回 |
| 线上版本数 | 通常一个 | 大量历史版本长期共存，长尾很长 |
| 发布节奏 | 按需发布 | 赶版本车次，各端封版日不同 |
| 运行环境 | 可控 | 系统版本、机型档位、屏幕形态组合，还有商店审核与隐私合规 |

## Scope
- 原生客户端、RN/动态化 Bundle、跨端共享逻辑层的功能开发。
- 服务端为客户端新增或修改接口字段、枚举、协议。

## Required practices

**按宿主的运行时版本写代码**
- 宿主运行时是某个框架的旧版本或改造版时（例如从某个旧版 React Native 改出来的宿主），以它的版本上限为准：
  新版本才有的组件、样式属性、Hook、架构特性，能过类型检查，运行时可能崩或表现不一致。
- 清单外的 API 先查该版本的官方文档、宿主说明或仓库里已有的用法；确认不了就不用，在方案或注释里写明待确认项。

**开关先行**
- 任何新增能力都带线上开关，异常时能关闭或降级。上线前写清「谁能关这个开关、怎么关」。

**契约兼容**
- 跨端契约字段只增不删；新字段必须能缺省（老版本不传、新版本收不到都能工作）。
- 枚举新增值时，老版本客户端要有兜底分支（展示默认态或忽略），不能崩溃或白屏。
- 改协议前评估存量版本的表现：按版本分布看还有多少用户在用老版本。

**节奏**
- 排期第一件事查发版日历；跨端需求算「各端集成 + 各端封版」的时间账，
  并设计各端不同时上线时的兼容方案。
- 共享层（跨端逻辑层）的问题会随各端发布复制多份，而且各端现象可能不同；
  定位时先确认是否来自共享层，再分端排查。

**验证**
- 模拟器/预览器结构性缺失（真实宿主能力、性能、权限），关键路径必须真机验证，并覆盖低端机。
- 真机验收的证据是「目标页面在真实容器里用选定数据稳定渲染出目标状态」；日志里的「数据加载成功」、配置同步成功、Agent 回执「已启动」都不算。同一用例预览正常、真机异常时，先认差异来自哪一层（布局引擎与单位换算、兼容层、入口参数），再改代码，不在两端之间来回试。
- 新增权限、SDK、AI 生成能力走合规评审。

**动态化**
- 动态化 Bundle 没有封版车次，可以独立发布，但单个 Bundle 的影响面是全量用户。
  动态化只缩短「改错 → 止血」的时间，不降低「改错」的代价，灰度纪律与原生相同。
- 原生能力（拍照、定位、存储）只能走桥；桥接口在线上宿主的可用版本要去平台查，不能凭印象或让模型猜。

## Forbidden practices
- 没有开关的新功能直接全量。
- 删除或改名一个老版本还在读的字段。
- 用「模拟器跑通了」作为客户端验收结论。
- 动态化 Bundle 跳过灰度直接全量，理由是「随时能再发一版」。

## Verification
- 评审清单：开关名与负责人、新字段缺省行为、新枚举在老版本的兜底、目标发版车次、真机机型清单。
- 用老版本客户端（或模拟老版本请求）回归一次新服务端。

## Tool handoff
- 前端/RN 分层：Rule `ui-logic-layering`。
- 请求与不确定状态：Rule `request-and-uncertain-state`。
- 服务端配置与开关：Rule `config-and-flags`（backend 包）。

## Exceptions
- 纯内部调试页面、不随正式包发布的工具可以不带线上开关。
