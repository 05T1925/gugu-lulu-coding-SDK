"""有副作用操作的安全执行模型：plan / execute / resume + 计划指纹 + 六态证据 + 脱敏。

适用于任何「会改远端状态」的动作：发版、建 MR、调第三方 API 写数据、改云资源、删数据……

三种模式：

- ``plan``：只读。核对前置条件、读远端状态，生成计划和 ``plan_fingerprint``，
  返回 ``ready`` 或 ``blocked``，**零写入**。拿计划去找人确认。
- ``execute``：从一份 plan 出发。先核对授权，再**重新生成计划**并比对指纹，任何漂移都 ``blocked``；
  一致才**最多写一次**，再做只读回验。
- ``resume``：只拿之前证据里的稳定资源 ID 去**读**状态，绝不重提交、重试或取消。

六种状态（只有这六种）：

==========  ==========================================================
ready       计划与所有只读检查都通过，没有发生写入
verified    写入成功，且拿到了稳定的回验证据
submitted   拿到了稳定的资源 ID，但还没有可验证的终态
uncertain   写入可能已经到达远端，但响应超时、格式不对或没有资源 ID
blocked     写入前，某个前置条件不满足
failed      远端明确拒绝，或资源进入了失败终态
==========  ==========================================================

授权：只读不需要授权；普通写入需要用户（或范围完全一致的上级）授权；
``production / force / cancel / retry / delete`` 是**提升操作**，不继承普通写授权，
每次都要针对这次操作、目标和参数的新鲜授权。``uncertain`` 之后**不自动重试**，
先用 resume 查资源是否已经存在。
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from wskill.scan import SECRET_PATTERNS

CONTRACT_VERSION = 1
STATUSES = ("ready", "verified", "submitted", "uncertain", "blocked", "failed")
VERIFICATION_METHODS = ("schema-json", "json-text", "local-effect", "manual")
ELEVATED_ACTIONS = ("production", "force", "cancel", "retry", "delete")
REDACTED = "***"

_SENSITIVE_KEY = re.compile(
    r"(?i)(pass(word|wd)?|secret|token|cookie|authorization|api[_-]?key|private[_-]?key|credential|session[_-]?id|ticket)"
)


class Rejected(Exception):
    """远端明确拒绝时由 write/verify 回调抛出，对应 failed。"""


class Ambiguous(Exception):
    """写入结果不确定时由 write 回调抛出（超时、断连、响应坏掉），对应 uncertain。"""


def canonical(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def plan_fingerprint(plan: dict[str, Any]) -> str:
    """对规范化后的计划算 sha256。计划里应包含契约版本、动作、执行者、目标、关键参数和授权范围。"""
    return "sha256:" + hashlib.sha256(canonical(plan).encode("utf-8")).hexdigest()


def redact(value: Any) -> Any:
    """递归脱敏：敏感键的值整体替换，字符串里命中密钥格式的片段替换。"""
    if isinstance(value, dict):
        return {key: (REDACTED if _SENSITIVE_KEY.search(str(key)) and value[key] not in (None, "")
                      else redact(value[key])) for key in value}
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    if isinstance(value, str):
        text = value
        for _, pattern in SECRET_PATTERNS:
            text = pattern.sub(REDACTED, text)
        return text
    return value


@dataclass
class Operation:
    """一次有副作用的操作。``action`` 写动词（create-mr、deploy、delete…），``elevated`` 由动作推出。"""

    action: str
    target: dict[str, Any]
    parameters: dict[str, Any] = field(default_factory=dict)
    actor: str = ""
    elevated_kinds: tuple[str, ...] = ()

    @property
    def elevated(self) -> bool:
        return bool(self.elevated_kinds) or any(kind in self.action for kind in ELEVATED_ACTIONS)

    def plan(self, remote_state: Any = None) -> dict[str, Any]:
        """规范化计划。指纹绑定动作、执行者、目标、参数、远端状态和所需授权级别；
        授权本身在 execute 时单独核对（必须与动作、目标、参数一致），所以不进指纹。"""
        return {
            "contractVersion": CONTRACT_VERSION,
            "action": self.action,
            "actor": self.actor,
            "target": self.target,
            "parameters": self.parameters,
            "remoteState": remote_state,
            "authorizationRequired": "elevated" if self.elevated else "write",
        }


@dataclass
class Evidence:
    action: str
    status: str
    target: dict[str, Any]
    plan_fingerprint: str = ""
    resources: list[dict[str, Any]] = field(default_factory=list)
    verification: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    reason: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))

    def __post_init__(self) -> None:
        if self.status not in STATUSES:
            raise ValueError(f"status 只能是 {STATUSES}，收到 {self.status}")
        method = self.verification.get("method")
        if method is not None and method not in VERIFICATION_METHODS:
            raise ValueError(f"verification.method 只能是 {VERIFICATION_METHODS}")
        if self.status == "verified" and not self.verification:
            raise ValueError("没有回验证据不能标 verified")

    def to_dict(self) -> dict[str, Any]:
        return redact({
            "contractVersion": CONTRACT_VERSION,
            "action": self.action,
            "status": self.status,
            "target": self.target,
            "planFingerprint": self.plan_fingerprint,
            "resources": self.resources,
            "verification": self.verification,
            "warnings": self.warnings,
            "reason": self.reason,
            "timestamp": self.timestamp,
        })


Probe = Callable[[], Any]


def authorize(op: Operation, authorization: dict[str, Any] | None) -> str:
    """返回空串表示授权足够，否则返回 blocked 的原因。"""
    if not authorization:
        return "写操作缺少授权"
    if authorization.get("source") not in ("user", "parent"):
        return "授权来源只能是 user 或 parent"
    scope = authorization.get("scope") or {}
    if scope.get("action") != op.action or scope.get("target") != op.target:
        return "授权范围和本次操作的动作或目标不一致"
    if op.elevated:
        if authorization.get("source") != "user" or not authorization.get("elevated"):
            return f"{op.action} 是提升操作，需要用户针对这一次的新鲜授权（elevated: true）"
        if scope.get("parameters") != op.parameters:
            return "提升操作的授权必须精确绑定参数"
    return ""


def plan(op: Operation, read_remote: Probe | None = None,
         checks: dict[str, Probe] | None = None) -> tuple[Evidence, dict[str, Any]]:
    """只读规划。

    checks 里每个探针：返回 True / None / 其他非字符串真值算通过；返回 False 算失败；
    返回非空字符串表示失败原因；抛异常也算失败。任一失败都是 blocked，且不读远端、不生成指纹。
    """
    for name, probe in (checks or {}).items():
        try:
            outcome = probe()
        except Exception as error:  # noqa: BLE001 - 探针失败一律转 blocked
            return Evidence(op.action, "blocked", op.target, reason=f"{name} 检查出错：{error}"), {}
        if isinstance(outcome, str) and outcome:
            return Evidence(op.action, "blocked", op.target, reason=f"{name} 不满足：{outcome}"), {}
        if outcome is False or outcome == "":
            return Evidence(op.action, "blocked", op.target, reason=f"{name} 不满足"), {}
    try:
        remote = read_remote() if read_remote else None
    except Exception as error:  # noqa: BLE001
        return Evidence(op.action, "blocked", op.target, reason=f"读取远端状态失败：{error}"), {}
    planned = op.plan(remote)
    fingerprint = plan_fingerprint(planned)
    return Evidence(op.action, "ready", op.target, fingerprint), planned


def execute(op: Operation, prior_fingerprint: str, authorization: dict[str, Any] | None,
            write: Callable[[], dict[str, Any] | None], read_remote: Probe | None = None,
            checks: dict[str, Probe] | None = None,
            verify: Callable[[dict[str, Any]], dict[str, Any] | None] | None = None) -> Evidence:
    """重核 → 比指纹 → 最多写一次 → 只读回验。

    - write 返回 ``{"id": ..., ...}`` 表示拿到稳定资源；返回 None 视为没有资源 ID（uncertain）。
    - write 抛 Rejected → failed；抛 Ambiguous 或其他异常 → uncertain（不重试）。
    - verify 返回 ``{"method": ..., ...}`` → verified；返回 None → submitted；抛 Rejected → failed。
    """
    reason = authorize(op, authorization)
    if reason:
        return Evidence(op.action, "blocked", op.target, prior_fingerprint, reason=reason)
    fresh, _ = plan(op, read_remote, checks)
    if fresh.status != "ready":
        fresh.plan_fingerprint = prior_fingerprint
        return fresh
    if fresh.plan_fingerprint != prior_fingerprint:
        return Evidence(op.action, "blocked", op.target, prior_fingerprint,
                        reason="计划已漂移（身份、目标、远端状态、参数或授权变了），请重新 plan 并确认")
    try:
        resource = write()
    except Rejected as error:
        return Evidence(op.action, "failed", op.target, prior_fingerprint, reason=f"远端拒绝：{error}")
    except Exception as error:  # noqa: BLE001 - 其余一律视为结果不确定
        return Evidence(op.action, "uncertain", op.target, prior_fingerprint,
                        reason=f"写入结果不确定：{error}；不要自动重试，先用 resume 查资源是否已存在")
    if not resource or not resource.get("id"):
        return Evidence(op.action, "uncertain", op.target, prior_fingerprint,
                        reason="写入后没拿到稳定资源 ID；不要自动重试")
    if verify is None:
        return Evidence(op.action, "submitted", op.target, prior_fingerprint, [resource])
    try:
        proof = verify(resource)
    except Rejected as error:
        return Evidence(op.action, "failed", op.target, prior_fingerprint, [resource], reason=f"回验失败：{error}")
    except Exception as error:  # noqa: BLE001
        return Evidence(op.action, "submitted", op.target, prior_fingerprint, [resource],
                        warnings=[f"回验出错，状态未知：{error}"])
    if not proof:
        return Evidence(op.action, "submitted", op.target, prior_fingerprint, [resource])
    return Evidence(op.action, "verified", op.target, prior_fingerprint, [resource], verification=proof)


def resume(action: str, target: dict[str, Any], resource_ids: list[str],
           read: Callable[[str], dict[str, Any]]) -> Evidence:
    """只读查询已有资源。read 返回 ``{"state": "succeeded|failed|running", ...}``。"""
    if not resource_ids:
        return Evidence(action, "blocked", target, reason="resume 只接受之前证据里的稳定资源 ID")
    resources = []
    states = []
    for resource_id in resource_ids:
        try:
            observed = read(resource_id) or {}
        except Exception as error:  # noqa: BLE001
            return Evidence(action, "uncertain", target, resources=resources, reason=f"读取 {resource_id} 失败：{error}")
        resources.append({"id": resource_id, **observed})
        states.append(observed.get("state"))
    if any(state == "failed" for state in states):
        return Evidence(action, "failed", target, resources=resources, reason="有资源处于失败终态")
    if states and all(state == "succeeded" for state in states):
        return Evidence(action, "verified", target, resources=resources,
                        verification={"method": "json-text", "observed": states})
    return Evidence(action, "submitted", target, resources=resources)
