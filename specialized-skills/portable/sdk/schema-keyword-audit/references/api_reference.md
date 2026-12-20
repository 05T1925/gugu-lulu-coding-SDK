# 按显式能力档案审计Schema关键字 · 数据约定

输入profile为档案版本，supported/annotations为显式关键字名，boolean_schemas声明是否接受独立布尔schema，schema为待检查对象或布尔值。additionalProperties/additionalItems的布尔开关不作为独立布尔schema统计。只检查关键字出现位置；不解析ref、不核实required值、不验证关键字值域、正则、供应方编译上限或实例。扫描未使用defs可能是保守候选，不等于已达调用路径。

## 自检记录

以下断言采用合成样例，变体仅替换列出的顶层字段。`期望` 是返回对象中必须匹配的字段，不代表完整输出。

### 遗漏约束

替换：`{}`

期望：`{"keyword_coverage": false, "issues": [{"path": "/properties/name/minLength", "keyword": "minLength"}]}`

### 普通字段不误报

替换：`{"schema": {"type": "object", "properties": {"minLength": {"type": "string"}}}}`

期望：`{"keyword_coverage": true}`

### 枚举值不遍历

替换：`{"schema": {"type": "string", "enum": [{"unknown": 1}]}, "supported": ["type", "enum"]}`

期望：`{"keyword_coverage": true}`

### 声明足够

替换：`{"supported": ["type", "properties", "required", "additionalProperties", "items", "minLength"]}`

期望：`{"keyword_coverage": true}`

### 布尔Schema

替换：`{"schema": false, "boolean_schemas": false}`

期望：`{"issues": [{"path": "", "keyword": "$boolean"}]}`

## 接入新项目

从项目已有导出或手写测试夹具生成最小数据，不在技能里硬编码域名、账号、私有服务名或访问路径。核实排序、单位、缺失值、去重键后再处理真实样本。检测逻辑只读，不承担权限校验、业务写入或发布。
