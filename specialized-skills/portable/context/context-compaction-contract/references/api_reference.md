# 压缩前后的关键事实守恒 · 数据约定

required 为精确保留事实 ID；before/after 为 scope、revision、facts 字符串映射、pending 调用编号列表。tokens 六字段均为相同分词器计数；before/after 仅计替换范围，fixed 含其余消息和工具定义，output、margin 为预留。只在同一个压缩瞬间比较，实际已完成的调用应先更新源状态。不自动验证计数、存储、授权或自然语言语义。

## 自检记录

以下断言采用合成样例，变体仅替换列出的顶层字段。`期望` 是返回对象中必须匹配的字段，不代表完整输出。

### 否决弱化

替换：`{}`

期望：`{"accept": false, "changed": ["ban"], "lost_pending": ["call1"]}`

### 完整保留

替换：`{"after": {"scope": "task1", "revision": "v2", "facts": {"ban": "不要使用方案A", "target": "只改测试环境"}, "pending": ["call1"]}}`

期望：`{"accept": true}`

### 总窗口超限

替换：`{"tokens": {"before": 1000, "after": 200, "fixed": 100, "output": 100, "margin": 50, "window": 400}}`

期望：`{"within_budget": false}`

### 没有缩小

替换：`{"tokens": {"before": 200, "after": 200, "fixed": 0, "output": 0, "margin": 0, "window": 500}}`

期望：`{"shrinks": false}`

### 只丢字段

替换：`{"after": {"scope": "task1", "revision": "v2", "facts": {"ban": "不要使用方案A"}, "pending": ["call1"]}}`

期望：`{"missing": ["target"]}`

## 接入新项目

从项目已有导出或手写测试夹具生成最小数据，不在技能里硬编码域名、账号、私有服务名或访问路径。核实排序、单位、缺失值、去重键后再处理真实样本。检测逻辑只读，不承担权限校验、业务写入或发布。
