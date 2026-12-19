# 跨 Agent 接班与唯一写入者 · 数据约定

revision 为期望版本，loaded_revision 是实际加载；writers 为当前写入者，claim 是权威认领者，receipt 指任务层回执。这里只检查声明的数据，不提供锁或身份验证。

## 自检记录

以下断言采用合成样例，变体仅替换列出的顶层字段。`期望` 是返回对象中必须匹配的字段，不代表完整输出。

### 双写

替换：`{}`

期望：`{"ready": false}`

### 明确接班

替换：`{"writers": ["B"], "receipt": "claimed"}`

期望：`{"ready": true}`

### 旧版本

替换：`{"loaded_revision": "v1"}`

期望：`{"issues": ["revision", "multiple_writers", "owner", "not_claimed"]}`

## 接入新项目

从项目已有导出或手写测试夹具生成最小数据，不在技能里硬编码域名、账号、私有服务名或访问路径。核实排序、单位、缺失值、去重键后再处理真实样本。检测逻辑只读，不承担权限校验、业务写入或发布。
