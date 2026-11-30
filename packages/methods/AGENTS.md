# 研发方法论

- 从想法到代码：`brainstorm`（澄清 + 2～3 个方案）→ `write-plan`（不留占位的任务清单）→ `tdd`（红-绿-重构）→ `core` 包的 `verify-gate` 与 `self-review`。
- 修 bug 先用 `systematic-debugging` 找到根因，再用 `tdd` 写复现测试修复；连续 3 次修复失败就质疑架构，停下来问。
- 高风险改动用 `dual-review` 做两个独立审查，都通过才放行。
- 识别「这次能不能跳过」的念头：它就是要按流程走的信号。
