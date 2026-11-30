# 用 `wskill.evidence` 写一个安全的发版脚本

```python
import sys
sys.path.insert(0, "<wentao-skill 仓库路径>")  # 或者把仓库加进 PYTHONPATH

from wskill.evidence import Operation, plan, execute, resume, Rejected, Ambiguous

op = Operation(
    action="create-release",
    target={"repo": "me/demo", "tag": "v1.2.0"},
    parameters={"notes": "修复登录超时"},
    actor="me",
)

def read_remote():
    # 只读：查当前最新 release，计划和执行前各读一次，变了就会 blocked
    return {"latest": api.latest_release("me/demo")}

checks = {
    "工作区干净": lambda: git_clean() or "有未提交改动",
    "测试通过": lambda: tests_green(),
}

# 1) plan：零写入
ev, planned = plan(op, read_remote, checks)
print(ev.to_dict())            # status=ready 时把 planned 给人看
fingerprint = ev.plan_fingerprint

# 2) 人确认后 execute：重核 → 比指纹 → 最多写一次 → 回验
def write():
    try:
        release = api.create_release("me/demo", "v1.2.0", "修复登录超时")
    except api.Conflict as e:
        raise Rejected(str(e))     # 远端明确拒绝 → failed
    except api.Timeout as e:
        raise Ambiguous(str(e))    # 结果不确定 → uncertain，不会重试
    return {"id": release.id, "url": release.url}

def verify(resource):
    state = api.get_release(resource["id"])
    return {"method": "json-text", "state": state.status} if state.published else None

authorization = {"source": "user", "scope": {"action": op.action, "target": op.target}}
ev = execute(op, fingerprint, authorization, write, read_remote, checks, verify)
print(ev.to_dict())

# 3) 之前是 submitted/uncertain，稍后只读查询
ev = resume(op.action, op.target, ["<上次的资源 ID>"], lambda rid: {"state": api.state(rid)})
```

要点：

- `plan` 和 `execute` 用同一个 `read_remote`，远端状态变了指纹就对不上，`execute` 会在写入前 `blocked`。
- `Operation.elevated`：动作名里有 production / force / cancel / retry / delete 时为真，授权必须带 `"elevated": True` 且 `scope.parameters` 与参数完全一致。
- `Evidence.to_dict()` 自动脱敏。
- 只想算指纹：`echo '<plan json>' | wskill fingerprint`。
