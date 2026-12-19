# 取消与超时传播审计 · 数据约定

时刻都是同一单调时钟的整数或 null；remote_cancel 只表示底层明确确认取消。该检查不能判定业务是否回滚。

## 自检记录

以下断言采用合成样例，变体仅替换列出的顶层字段。`期望` 是返回对象中必须匹配的字段，不代表完整输出。

### 预取消仍启动

替换：`{}`

期望：`{"started_after_cancel": true, "late_completion": true}`

### 未启动

替换：`{"start_at": null, "settled_at": null}`

期望：`{"must_reconcile": false}`

### 底层确认

替换：`{"remote_cancel": true}`

期望：`{"termination_proven": true, "must_reconcile": false}`

## 接入新项目

从项目已有导出或手写测试夹具生成最小数据，不在技能里硬编码域名、账号、私有服务名或访问路径。核实排序、单位、缺失值、去重键后再处理真实样本。检测逻辑只读，不承担权限校验、业务写入或发布。
