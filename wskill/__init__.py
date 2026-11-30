"""wentao-skill SDK：把「AI 编程的工程纪律」做成可执行的命令和可复用的库。

零第三方依赖，兼容 Python 3.9+。模块一览：

- frontmatter：解析 SKILL.md / Rule / Lesson 的 frontmatter（受限 YAML 子集）
- skills：检查和列出 Skill、Rule
- scan：扫描新增行里的本机绝对路径、密钥和自定义敏感词
- gate：按改动路径选择并执行验证门禁，输出结构化报告
- evidence：有副作用操作的 plan / execute / resume 模型、计划指纹、六态证据、脱敏
- delivery：轻量交付记录（开工先搜再建、事实出现就补、确认后收口）
- lessons：经验笔记的新建、列出和搜索
- init：给一个项目铺 Agent 工作台骨架（AGENTS.md、gate.json、hook 等）
- install：把本仓 Skill 以软链安装到各 Agent 宿主
"""

__version__ = "0.1.0"
