# 用例顺序依赖与夹具隔离证据 · 数据约定

condition由调用方核对代码/断言/夹具/运行器后分配稳定代号，不是时间戳。baseline每行[用例ID,全新夹具中的结果标签]；runs每项为id、condition和sequence，sequence每行[同一用例ID,可比较的行为结果标签或null]。不收集正文。基线用例ID唯一，运行中不允许未知或重复ID。至少两个不同完整排列才能报告观测范围内未见漂移；即使两组都通过也不是所有顺序证明。漂移与顺序因果不同，环境变化和异步竞争都可能解释。

## 自检记录

以下断言采用合成样例，变体仅替换列出的顶层字段。`期望` 是返回对象中必须匹配的字段，不代表完整输出。

### 顺序变化

替换：`{}`

期望：`{"state": "drift_observed", "drifts": [["ab", "B"]], "distinct_orders": 2}`

### 同结果不同顺序

替换：`{"runs": [{"id": "ab", "condition": "env1", "sequence": [["A", "ok"], ["B", "ok"]]}, {"id": "ba", "condition": "env1", "sequence": [["B", "ok"], ["A", "ok"]]}]}`

期望：`{"state": "no_drift_in_observed_orders"}`

### 未复现不等于无问题

替换：`{"runs": []}`

期望：`{"state": "insufficient"}`

### 单一顺序

替换：`{"runs": [{"id": "x", "condition": "env1", "sequence": [["A", "ok"], ["B", "ok"]]}]}`

期望：`{"state": "insufficient"}`

### 环境不同

替换：`{"runs": [{"id": "x", "condition": "env2", "sequence": [["A", "ok"], ["B", "ok"]]}]}`

期望：`{"incomparable": ["x"], "state": "insufficient"}`

### 缺测

替换：`{"runs": [{"id": "x", "condition": "env1", "sequence": [["A", null], ["B", "ok"]]}]}`

期望：`{"incomplete": ["x"]}`

## 接入新项目

从项目已有导出或手写测试夹具生成最小数据，不在技能里硬编码域名、账号、私有服务名或访问路径。核实排序、单位、缺失值、去重键后再处理真实样本。检测逻辑只读，不承担权限校验、业务写入或发布。
