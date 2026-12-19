# 工具返回的结构化裁剪与回查 · 数据约定

rows 是当前已取得的一页，fields 为本次必需字段；自动追加 id，逐行必须存在。total=null 表示未知；next_cursor 和 raw_ref 只填脱敏别名。max_bytes 限制 payload 的紧凑 UTF-8 JSON，不限制诊断包装层、更不等于 token。保留原分页状态，样例最多 max_rows 行，不按样例统计全量异常。error 原状态保留但细节需 raw_ref 回查。

## 自检记录

以下断言采用合成样例，变体仅替换列出的顶层字段。`期望` 是返回对象中必须匹配的字段，不代表完整输出。

### 保留分页

替换：`{}`

期望：`{"state": "projected", "shown": 1}`

### 元数据超额

替换：`{"max_bytes": 1}`

期望：`{"state": "metadata_over_budget", "payload": null}`

### 空结果

替换：`{"rows": [], "next_cursor": null, "total": 0, "status": "ok"}`

期望：`{"shown": 0}`

### 全部展示

替换：`{"max_rows": 9}`

期望：`{"shown": 3}`

### 多字节

替换：`{"rows": [{"id": "中文", "state": "失败"}], "total": 1}`

期望：`{"shown": 1}`

## 接入新项目

从项目已有导出或手写测试夹具生成最小数据，不在技能里硬编码域名、账号、私有服务名或访问路径。核实排序、单位、缺失值、去重键后再处理真实样本。检测逻辑只读，不承担权限校验、业务写入或发布。
