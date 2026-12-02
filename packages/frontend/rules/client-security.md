---
id: client-security
level: must
description: 改原生桥、WebView 与窗口间消息、页面跳转/深链、域名白名单、本地存储、证书与权限回调或渲染动态内容（HTML、Markdown、远程配置）时读：放行依据取每条消息自带的来源，白名单按标准解析结果精确匹配且逐条审，回调不拼接调用方给的代码，证书与权限回调不无条件放行，不存敏感数据，结论在正式产物上验证。
defaultVisibility: searchable
when:
  operations: [change-bridge, change-navigation, change-storage, render-dynamic-content]
phases: [design, verify]
verification: [input-validation, source-validation, allowlist-bypass-cases, callback-not-concatenated, release-artifact-checked, storage-cleanup]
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
- 原生桥、WebView 与窗口间消息（`postMessage`、WebView `onMessage`）、页面跳转与深链、域名白名单、本地存储、证书与设备权限回调、动态内容渲染。
- 安全问题怎么判级见经验卡 L0144；服务端的配置开关见 Rule `config-and-flags`，客户端新能力的线上开关见 Rule `client-release-safety`。

## Required practices

**来源与白名单**
- 桥方法、窗口间消息的放行依据取平台随这一条消息交付的来源（iOS `frameInfo` 的主 frame 与 `securityOrigin`、网页的 `event.origin`、Android `WebMessageListener` 的 `sourceOrigin`），不用「当前页地址」「上次记录的地址」代替；能做到时按 origin 注入能力，让不可信页面拿不到对象。默认只认主 frame（见经验卡 L0142）。
- 发送带敏感数据的窗口间消息时，`targetOrigin` 写确切的 origin。
- 域名与跳转地址用平台 URL API 解析后再匹配：host 精确相等，或带点号边界的子域；校验与加载用同一个解析结果；公网回调和可注入能力的页面只允许 HTTPS。
- 白名单逐条审「谁能在这个 origin 下发布可执行内容」：能托管用户内容的域、测试域、通配符、HTTP 域不进可注入能力的名单；所有能打开特权页面的入口走同一个校验函数；名单为空或拿不到时拒绝（见经验卡 L0143）。
- 跳转和深链参数校验来源和白名单；外部 URL 打开前校验协议和域名。

**原生能力**
- 原生桥入参做类型和范围校验；桥调用失败有降级。
- 原生向页面回传结果时用固定的分发函数，回调标识只作数据键；不拼接调用方传来的回调名或参数文本去执行。必须拼接时，回调名先按标识符格式（`^[A-Za-z_$][A-Za-z0-9_$]*$`）校验。
- WebView 的证书错误回调不放行；设备权限（相机、麦克风、定位）请求回调交给系统询问用户，或只对精确匹配的可信来源放行；文件选择回调返回的路径规范化后再校验。

**运行时加载的代码**
- 热更新、动态化包：签名覆盖要执行的字节，每次加载都重验（不只下载时），版本序号只升且不能被外部输入调低，新版本先试运行、没走到健康点就自动退回（见经验卡 L0145）。

**存储与渲染**
- 本地存储不放 token 明文和个人敏感信息，凭证放系统安全存储；退出登录、切换账号时清理。
- 渲染 HTML/Markdown 等动态内容时做转义或白名单过滤。

**能关掉安全校验的开关**
- 能关闭安全校验或扩大白名单的开关（远程配置、本地开关）本身是攻击面：默认值取最严格的一侧，拿不到配置时不放行；修复稳定后下线该开关；需要保留的要有审批与变更审计。存在本地的开关值可能被其他漏洞改写，不作为唯一防线。

## Forbidden practices
- 不在本地存储或日志里写凭证和个人隐私。
- 不 `eval` 或直接注入远程内容；不用 `evaluateJavascript`、`injectJavaScript`、`loadUrl("javascript:...")` 执行拼进了不可信文本的脚本。
- 不对完整 URL 做 `contains`、`startsWith`、不带点号的 `endsWith` 匹配，不把域名配置当正则执行。
- 不按全局单例缓存与账号相关的配置（换账号后会读到旧账号的数据）。
- 不凭调试构建的配置给正式包下安全结论。

## Verification
- 覆盖：非法参数、恶意 URL、换账号后的数据隔离、存储清理。
- 白名单校验函数的单测包含经验卡 L0143「怎么用」里的绕过样例，全部被拒；名单为空时全部被拒。
- 每个桥方法、消息入口都能说出放行依据取自哪里；可信页内嵌的其他 origin 的 iframe 调高危方法被拒。
- 搜一遍脚本执行接口（`evaluateJavascript`、`injectJavaScript`、`javascript:`），确认没有拼接调用方提供的文本。
- 在正式变体或归档安装包上确认：可调试标记、明文流量、调试菜单与开发服务器入口都已关闭。

## Tool handoff
- 高风险改动用 `dual-review`；安全结论按经验卡 L0144 的四段写。

## Exceptions
- 只在本地预览、不随正式包发布的调试宿主，可以放宽来源校验，但要在代码里写明，并保证不会进入正式构建。
