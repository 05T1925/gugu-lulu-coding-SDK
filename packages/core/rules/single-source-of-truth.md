---
id: single-source-of-truth
level: should
description: 写文档、配置、规则、注释或要在多处表达同一个事实（协议字段、开关含义、命令、流程）时适用：同一事实只在一处写全，冲突时以谁为准。
defaultVisibility: visible
when:
  operations: [code-change, write-config, change-contract, write-postmortem]
phases: [design, implement, review]
verification: [one-authoritative-location]
metadata:
  activity: [document, implement]
  platform: [any]
  stack: [any]
  concern: [code-quality]
  env: [any]
  purpose: [general]
---

# 一个事实只有一个权威位置

- 同一事实只在一处写全；其他地方只写适用条件和一句精确的指向（文件路径 + 小节），不复制内容。
- 不写「自行搜索」「参考相关文档」「见本目录」这类没有指向的话。
- 代码、配置、生成物、文档冲突时：以**实际运行的代码和配置**为准，其次是标为事实源的文档；发现冲突就修文档，并在交付里说明。
- 生成的文件（`*.gen.*`、构建产物、投影出来的副本）不手改，去改源头。
- 废弃的东西删掉；保留「已废弃但还在」的脚本和文档，迟早会被误用。
