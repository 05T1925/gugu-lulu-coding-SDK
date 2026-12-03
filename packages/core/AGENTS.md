# 核心工作流

- 编码任务从 `dev-loop` 进入：先核实现场（仓库、分支、HEAD、真实入口），说清入口 / owner / 改动文件 / 调用方向 / 验证切片，再动手。
- 动手前按任务画像选规则：先 `wskill rules --vocab` 挑词写画像（operations 除了通用动作，把这次真碰到的专项动作也写上），再 `wskill rules --profile <画像.json>`；`required` 里的规则打开原文并遵守；有 `unresolved` 先补画像；「所在包未启用」的命中和「只差 operations」的提示要看一眼再决定。
- 完成以证据为准（规则 `evidence-before-done`）：跑过 `wskill gate` 或仓库规定的命令，没验的写明范围与原因；解读验证结果前先证明跑的是新进程、新产物、新配置。
- 用户要的是分析、定位、复盘时默认只读（规则 `protect-others-work`），等明确的修改指令再动手。
- 过程不拦人、底线不让步（规则 `fail-open-process`）：流程问题记 FINDING 继续；不覆盖别人的工作、不泄密、不越权写远端。
- 加状态、校验、重试、调试代码之前，先过规则 `minimal-necessary-change`：列出复用位置与必要新增项，「实现方便」不算「业务必需」。
- 有副作用的操作走 `safe-ops`：先 plan，确认后最多写一次，结果不确定先查不重试；会自动周期删除数据的维护任务走 `safe-batch-cleanup`。
- 改了服务端接口要自测时走 `diff-driven-self-test`：固定两端 commit，预期来自规格而不是实现，由独立验证者判定。
- 写 bug 修复方案按规则 `fix-at-root`：止血（判空、try-catch）要标明不消除根因，修在根因处而不是抛出点。
- 跟进线上问题按规则 `issue-closure`：止损、修复上线、独立验收、根因确认分开记，发版只是触发器不是根因。
- 成型的工作建交付记录（`delivery-log`），关键取舍记进决策账本（`wskill decide`），学到的东西用 `experience-capture` 沉淀。
