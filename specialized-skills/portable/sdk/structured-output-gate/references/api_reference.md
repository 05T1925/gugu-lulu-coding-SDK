# 结构化结果的终态与修复预算 · 数据约定

terminal是适配器投影后的终态，不从输出文本猜测；四个验证状态为true/false/null。所有计数和费用单位均为非负整数，next_estimate可为null；request_cap覆盖初次与所有额外模型请求，repair_cap仅约束模型修复次数。传输重试由调用层先核对回执再进入同一总预算。不能用一次实际调用拆成多种计数逃避上限。这里只核对声明，不检查真实收费、权限或自动停止进程。

## 自检记录

以下断言采用合成样例，变体仅替换列出的顶层字段。`期望` 是返回对象中必须匹配的字段，不代表完整输出。

### 截断但JSON合法

替换：`{}`

期望：`{"next": "adjust_output_budget", "accept": false}`

### 拒答不修复

替换：`{"terminal": "refused"}`

期望：`{"next": "stop", "execute": false}`

### 调用耗尽

替换：`{"requests_used": 2}`

期望：`{"next": "budget_exhausted"}`

### 正常最后一次成功

替换：`{"terminal": "normal", "request_cap": 1}`

期望：`{"next": "validated", "accept": true}`

### 业务证据不符

替换：`{"terminal": "normal", "business_valid": false}`

期望：`{"next": "obtain_evidence", "accept": false}`

### 缺成本估计

替换：`{"next_estimate": null}`

期望：`{"next": "estimate_required"}`

### 解析尚未验证

替换：`{"terminal": "normal", "parse_valid": null}`

期望：`{"next": "parse"}`

## 接入新项目

从项目已有导出或手写测试夹具生成最小数据，不在技能里硬编码域名、账号、私有服务名或访问路径。核实排序、单位、缺失值、去重键后再处理真实样本。检测逻辑只读，不承担权限校验、业务写入或发布。
