# 网关请求模式与并发修订 · 数据约定

fields 为字段名，禁止提供实际密钥。managed 只允许 template 和可选 template_version；custom 只允许 point,prompt。状态未知传 null。检查声明并不替代真实服务授权。

## 自检记录

以下断言采用合成样例，变体仅替换列出的顶层字段。`期望` 是返回对象中必须匹配的字段，不代表完整输出。

### 混传

替换：`{}`

期望：`{"unexpected": ["prompt"], "revision_conflict": true, "ready": false}`

### 可请求

替换：`{"fields": ["template"], "current": "r1", "authorized": true, "available": true}`

期望：`{"ready": true}`

### 缺参数

替换：`{"mode": "custom", "fields": ["point"]}`

期望：`{"missing": ["prompt"]}`

## 接入新项目

从项目已有导出或手写测试夹具生成最小数据，不在技能里硬编码域名、账号、私有服务名或访问路径。核实排序、单位、缺失值、去重键后再处理真实样本。检测逻辑只读，不承担权限校验、业务写入或发布。
