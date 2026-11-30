---
name: write-plan
description: 设计已确认、要把它拆成可执行的实施计划时使用：先列文件结构，再按 2～5 分钟一步写任务，每步都有精确路径、完整代码、精确命令和预期输出，不留 TBD 和「类似上一步」这样的占位。执行者只读这一份计划就能干活。
defaultVisibility: visible
metadata:
  activity: [design]
  platform: [any]
  stack: [any]
  concern: [code-quality]
  env: [any]
  purpose: [general]
---

# write-plan：写一份不需要猜的实施计划

## 输出位置

只写一个权威任务文档（项目有 `openspec/changes/<名>/tasks.md` 就写那里，否则写交付目录的 `plan.md`）。不另起补充文件。

## 范围检查

计划覆盖多个独立子系统时，拆成多个计划，每个都是能独立运行、独立测试的增量。

## 先列文件结构

定义任务前，先列出要新建和修改哪些文件，每个文件负责什么：

- 每个文件一个清楚的责任；优先小而聚焦的文件
- 一起变化的文件放一起；按职责拆，不只按技术层拆
- 沿用现有模式；必须改的文件已经过大，可以把有针对性的拆分写进计划

文件结构决定任务拆分：每个任务都是自洽、可提交、可验证的增量。

## 任务粒度：一步一个 2～5 分钟的动作

- 写失败测试 —— 一步
- 运行测试确认失败 —— 一步
- 写最小实现让测试通过 —— 一步
- 运行测试确认通过 —— 一步
- 提交 —— 一步

## 每个任务的格式

````markdown
### Task N：<组件名>

文件：`src/x/y.py`（新建）、`tests/test_y.py`（修改）

- [ ] 写失败测试
  ```python
  def test_rejects_negative_amount():
      with pytest.raises(ValueError):
          charge(-1)
  ```
- [ ] 运行：`pytest tests/test_y.py -q` —— 预期：1 failed（ValueError 没抛出）
- [ ] 实现
  ```python
  def charge(amount: int) -> None:
      if amount < 0:
          raise ValueError("amount must be >= 0")
      ...
  ```
- [ ] 运行：`pytest tests/test_y.py -q` —— 预期：全部通过
- [ ] 提交：`git commit -m "feat(billing): 拒绝负数金额"`
````

## 禁止占位（出现就是计划失败）

- 「TBD」「TODO」「稍后实现」「补充细节」
- 「添加合适的错误处理」「处理边界情况」，但不写具体规则
- 「为上面的代码写测试」，但没有测试代码
- 「类似 Task N」—— 执行者可能只读某一个任务，必须写全
- 只说做什么、不展示怎么做；改代码的步骤必须有代码块
- 引用了在任何任务里都没定义的类型、函数或方法

## 写完自审

1. **规格覆盖**：逐条看需求，每条都能指到某个任务吗？缺的补任务。
2. **占位扫描**：搜上面列的红旗词，发现就修。
3. **类型一致**：后面任务用的函数名、签名、字段名和前面定义的一致吗？（Task 3 叫 `clear_layers()`，Task 7 叫 `clear_all_layers()`，就是计划 bug。）
4. **可独立提交**：每个任务改动范围够窄吗？
5. **验证可执行**：每条命令都有预期输出；跑不了的写明证据缺口和后续验证点。

## 交棒

计划写完给用户看；确认后按 `tdd` 逐任务执行。执行中发现计划错了，先改计划再改代码。
