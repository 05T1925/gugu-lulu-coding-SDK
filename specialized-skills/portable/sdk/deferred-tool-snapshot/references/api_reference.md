# 工具发现、定义加载与版本快照 · 数据约定

catalog 为当前可信目录中的全限定工具ID到 version/authorized 的映射，snapshot 是发出选择时所见目录修订；loaded 只记完整定义实际到达模型的版本，不能用宿主曾下载过代替。所有信息是输入声明，脚本不能证明平台授权或真实模型可见性。

## 自检记录

以下断言采用合成样例，变体仅替换列出的顶层字段。`期望` 是返回对象中必须匹配的字段，不代表完整输出。

### 先刷新目录

替换：`{}`

期望：`{"next": "refresh_catalog"}`

### 旧定义

替换：`{"snapshot": "catalog2"}`

期望：`{"next": "reload_schema"}`

### 未加载

替换：`{"snapshot": "catalog2", "loaded": {}}`

期望：`{"next": "load_schema"}`

### 最新定义

替换：`{"snapshot": "catalog2", "loaded": {"app.lookup": "v2"}}`

期望：`{"next": "validate_arguments", "execute": false}`

### 权限变化

替换：`{"catalog": {"app.lookup": {"version": "v2", "authorized": false}}}`

期望：`{"next": "denied"}`

### 未发现

替换：`{"snapshot": "catalog2", "discovered": []}`

期望：`{"next": "discover"}`

## 接入新项目

从项目已有导出或手写测试夹具生成最小数据，不在技能里硬编码域名、账号、私有服务名或访问路径。核实排序、单位、缺失值、去重键后再处理真实样本。检测逻辑只读，不承担权限校验、业务写入或发布。
