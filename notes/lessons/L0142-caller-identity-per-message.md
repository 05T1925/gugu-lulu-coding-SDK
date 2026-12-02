---
id: L0142
title: 跨上下文调用的授权依据是这条消息自带的来源，不是容器当前的地址
date: "2026-12-02"
kind: pitfall
tags: [security, client, webview, authorization, race-condition]
source: 实习中的思考与整理（一个 Hybrid 容器原生桥的修复提交、一个前端安全扫描 Skill 的 WebView 与 RN 检查清单、三篇讲桥接鉴权绕过的技术文章）
---

## 背景

一个 Hybrid 容器给网页暴露原生桥，桥方法按「调用方域名是否在可信名单里」放行。最早拿「WebView 当前页面地址」当调用方域名，但这个值和「这次调用是谁发的」是两件事：

- 原生代码发起导航（`loadUrl`）时，`getUrl()` 立即返回即将加载的新地址，旧页面的脚本还活着，可以在这个窗口里调桥。在导航回调（`shouldOverrideUrlLoading`、`onPageStarted`）里记「待校验地址」也有同样的时间差：后退、错误页、外部唤起复用同一个实例，都能制造窗口。
- 桥对象对页面里所有 frame 可见，可信页面里嵌的第三方 iframe 也能调。

容器后来改为取「本次调用所在 frame 的地址」，放在开关后灰度。但同一个桥对象在 frame 之间传递的是引用，内核记的「最近一次调用的 frame 地址」会随调用漂移，仍然不是调用者身份的强证明。

## 要点

- 授权依据必须是平台随**这一条消息**交付的来源：iOS 的 `WKScriptMessage.frameInfo`（`isMainFrame` 加 `securityOrigin` 的协议、host、端口）、网页 `message` 事件的 `event.origin`、AndroidX `WebMessageListener` 回调里的 `sourceOrigin`。不用另一个随导航、随时间更新的变量（当前页地址、上次记录的地址）代替。
- 能力按来源注入，而不是先全部注入、调用时再查：只对允许的 origin 暴露对象（`allowedOriginRules`、按页面 origin 增删 handler、注入脚本只进主 frame）。不可信页面根本拿不到对象，就不存在竞态。
- 默认只认主 frame；确实要给 iframe 用的方法单独列出。
- 窗口间消息同理：接收方只比 `event.source` 不够，它只说明「哪个窗口」，不说明「窗口里现在是谁」，要再精确比较 `event.origin`；发送方带敏感数据时 `targetOrigin` 写确切的 origin，不写 `'*'`。
- 平台拿不到每条消息的来源时（老版本内核），按「调用者身份无法证明」处理：高危方法不开放，不退回当前页地址。

## 证据

- 一个 Hybrid 容器原生桥的修复提交（代码已核）：桥鉴权的地址从「WebView 当前页面地址」改为「本次调用所在 frame 的地址」，放在开关后灰度，同一文件仍保留旧路径。
- 一个前端安全扫描 Skill 的检查清单（文档已核，另一个团队）：Android 要按当前页面 origin 增删桥对象，并注意子 frame 同样可见；iOS 要校验 `frameInfo.isMainFrame` 和 `securityOrigin`、精确判定 host，用户脚本默认注入所有 frame；RN WebView 的 `onMessage` 要核对来源页面；网页消息接收方精确比较 `event.origin`，发送方 `targetOrigin` 为 `'*'` 且带敏感数据要报。
- 三篇技术文章（二手，只作索引）：几种「待校验地址与实际调用者不一致」的竞态模式；`getUrl()` 在原生发起导航时返回待加载地址的机制；同一桥对象跨 frame 传递后「最近调用 frame 地址」漂移的内核分析。修复思路都收敛到「消息自带来源」或「不可信页面拿不到对象」。
- 一个 RN 页面的网页预览运行时（代码已核）：只比 `event.source === window.parent`，发送用 `'*'`。只用于本地预览可以接受，进正式页面就不行。
- 反方向的提醒：另一份移动安全参考仍建议「通过 `WebView.getUrl()` 验证调用方域名」，恰好是上面几份材料指出不可靠的做法。引用安全清单时，先核对它用的身份来源。

## 怎么用

- 新增或审查原生桥方法、`postMessage` 通道、WebView 消息处理时，对每个入口写一行「放行依据取自 ___」。答案是平台随消息交付的来源，通过；是「当前页地址」「上次记录的地址」，改。
- 加三条测试：可信页面里嵌的其他 origin 的 iframe 调高危方法被拒；调用过程中触发一次原生导航到可信地址，旧页面发出的调用被拒；其他 origin 的窗口发来的消息被丢弃。
- 能动架构时优先「按 origin 注入」：不可信页面拿不到对象，比调用时再判更难绕过。
- 相关：L0143（白名单本身的条目与匹配）、Rule `client-security`。
