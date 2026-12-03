"""任务画像受控词表（``spec/profile.json``）：画像和 Rule 的 ``when`` 只能用同一份词。

两头各管一件事：

- ``wskill check``：Rule 的 ``when`` 取值必须是词表里的正式值；写了别名或拼错就报错——
  这类规则不会报运行错误，只会永远选不中。
- ``wskill rules``：画像里的别名自动换成正式值并提示；词表里没有的取值报错——
  它会让该选中的规则静默落选。
"""

from __future__ import annotations

import difflib
import json
from pathlib import Path
from typing import Any

from wskill.common import Diagnostic, package_root

PATH = Path("spec") / "profile.json"
DIMENSIONS = ("operations", "languages", "surfaces", "effects", "platforms", "phase")


class Vocabulary:
    def __init__(self, dims: dict[str, dict[str, Any]], source: str = ""):
        self.dims = dims
        self.source = source

    # ------------------------------------------------------------ 加载与自检
    @classmethod
    def load(cls, root: Path) -> tuple["Vocabulary", list[Diagnostic]]:
        for candidate in (root / PATH, package_root() / PATH):
            if candidate.is_file():
                break
        else:
            return cls({}), [Diagnostic(str(PATH), "PROFILE_VOCAB_MISSING",
                                        "没有画像词表：when 与画像的取值不做检查", level="warning")]
        try:
            data = json.loads(candidate.read_text(encoding="utf-8"))
            dims = data["dimensions"]
            assert isinstance(dims, dict)
        except (ValueError, KeyError, AssertionError) as error:
            return cls({}), [Diagnostic(str(PATH), "PROFILE_VOCAB_INVALID", f"词表格式不对：{error}")]
        vocab = cls(dims, str(candidate))
        return vocab, vocab._self_check()

    def _self_check(self) -> list[Diagnostic]:
        diags: list[Diagnostic] = []
        where = str(PATH)
        for dim in DIMENSIONS:
            if dim not in self.dims:
                diags.append(Diagnostic(where, "PROFILE_VOCAB_INVALID", f"缺维度 {dim}"))
        for dim, spec in self.dims.items():
            if dim not in DIMENSIONS:
                diags.append(Diagnostic(where, "PROFILE_VOCAB_INVALID", f"多出维度 {dim}：画像只有 {list(DIMENSIONS)}"))
            values = spec.get("values") or {}
            for value, meta in values.items():
                if value in ("any", "none"):
                    diags.append(Diagnostic(where, "PROFILE_VOCAB_INVALID", f"{dim} 不能把 {value} 登记成正式值"))
                if not isinstance(meta, dict) or not str(meta.get("when", "")).strip():
                    diags.append(Diagnostic(where, "PROFILE_VOCAB_INVALID", f"{dim}.{value} 没写 when"))
            for alias, targets in (spec.get("aliases") or {}).items():
                if alias in values:
                    diags.append(Diagnostic(where, "PROFILE_VOCAB_INVALID", f"{dim} 的别名 {alias} 和正式值重名"))
                bad = [t for t in targets if t not in values]
                if bad:
                    diags.append(Diagnostic(where, "PROFILE_VOCAB_INVALID", f"{dim} 的别名 {alias} 指向不存在的值 {bad}"))
        return diags

    # ------------------------------------------------------------ 查询
    @property
    def loaded(self) -> bool:
        return bool(self.dims)

    def values(self, dim: str) -> dict[str, Any]:
        return (self.dims.get(dim) or {}).get("values") or {}

    def aliases(self, dim: str) -> dict[str, list[str]]:
        return (self.dims.get(dim) or {}).get("aliases") or {}

    def suggest(self, dim: str, value: str) -> list[str]:
        if value in self.aliases(dim):
            return list(self.aliases(dim)[value])
        pool = list(self.values(dim)) + list(self.aliases(dim))
        close = difflib.get_close_matches(value, pool, n=3, cutoff=0.6)
        out: list[str] = []
        for item in close:
            for target in self.aliases(dim).get(item, [item]):
                if target not in out:
                    out.append(target)
        return out

    # ------------------------------------------------------------ Rule 一侧
    def check_when(self, when: dict[str, Any], rel: str, diags: list[Diagnostic]) -> None:
        """when 的每个取值都必须是正式值。any / none 由 RULE_WHEN_PLACEHOLDER 单独报，这里跳过。"""
        if not self.loaded:
            return
        for dim, raw in when.items():
            if dim not in self.dims:
                continue  # 维度名错误由 RULE_WHEN_KEY_UNKNOWN 报
            for value in (raw if isinstance(raw, list) else [raw]):
                value = str(value)
                if value in ("any", "none") or value in self.values(dim):
                    continue
                if value in self.aliases(dim):
                    target = self.aliases(dim)[value]
                    diags.append(Diagnostic(rel, "RULE_WHEN_VALUE",
                                            f"when.{dim} 写了别名 {value}：Rule 里要写正式值 {target}"
                                            "（别名只给画像用）"))
                    continue
                hint = self.suggest(dim, value)
                diags.append(Diagnostic(rel, "RULE_WHEN_VALUE",
                                        f"when.{dim} 的 {value} 不在画像词表 {PATH} 里：画像永远不会写它，这一项等于没写"
                                        + (f"；是不是 {'、'.join(hint)}" if hint else "；确实缺就先在词表里加")))

    # ------------------------------------------------------------ 画像一侧
    def normalize(self, profile: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, list[str]]]:
        """别名换成正式值；返回 (规范后的画像, 换了哪些, 词表里没有的取值)。不认识的维度原样保留。"""
        if not self.loaded:
            return dict(profile), [], {}
        out: dict[str, Any] = {}
        mapped: list[dict[str, Any]] = []
        unknown: dict[str, list[str]] = {}
        for dim, raw in profile.items():
            if dim not in self.dims:
                out[dim] = raw
                continue
            single = isinstance(raw, str)
            result: list[str] = []
            for value in ([raw] if single else list(raw or [])):
                value = str(value)
                if value in self.values(dim):
                    targets = [value]
                elif value in self.aliases(dim):
                    targets = list(self.aliases(dim)[value])
                    mapped.append({"dimension": dim, "given": value, "as": targets})
                else:
                    unknown.setdefault(dim, []).append(value)
                    targets = [value]  # 留着：不命中任何规则，但输出里能看到
                result += [t for t in targets if t not in result]
            out[dim] = (result[0] if result else "") if single else result
        return out, mapped, unknown
