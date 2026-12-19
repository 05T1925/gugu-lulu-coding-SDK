# 候选动作与回执判定 · 数据约定

observed 为当前快照，selected_at 为作出选择的快照。options 是候选及 read/write 类别；receipt 为同一次动作的回执，不能把历史成功误当当前。none=未发送；unknown=可能已发送；confirmed=有成功回执；failed=明确失败。

## 自检记录

以下断言采用合成样例，变体仅替换列出的顶层字段。`期望` 是返回对象中必须匹配的字段，不代表完整输出。

### 未知优先

替换：`{}`

期望：`{"next": "reconcile", "execute": false}`

### 过期快照

替换：`{"receipt": "none", "selected_at": "r1"}`

期望：`{"next": "observe_again"}`

### 写动作

替换：`{"receipt": "none"}`

期望：`{"next": "approval_needed"}`

### 不存在

替换：`{"receipt": "none", "choice": "other"}`

期望：`{"next": "invalid_choice"}`

## 接入新项目

从项目已有导出或手写测试夹具生成最小数据，不在技能里硬编码域名、账号、私有服务名或访问路径。核实排序、单位、缺失值、去重键后再处理真实样本。检测逻辑只读，不承担权限校验、业务写入或发布。
