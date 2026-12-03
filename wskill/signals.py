"""画像信号表（``spec/profile-signals.json``）的加载与自检。

和词表一样受控：每条信号的 operations 必须是 ``spec/profile.json`` 里的正式值，
内容信号的正则要能编译，每条信号都必须带一个正例和一个反例（单测逐条跑）。
"""

from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path
from typing import Any

from wskill.common import Diagnostic, package_root

PATH = Path("spec") / "profile-signals.json"
KINDS = ("path", "content")
CONFIDENCE = ("certain", "suggest")


class Signal:
    def __init__(self, raw: dict[str, Any]):
        self.raw = raw
        self.id = raw["id"]
        self.kind = raw["kind"]
        self.confidence = raw["confidence"]
        self.operations: list[str] = list(raw.get("operations") or [])
        self.why = raw.get("why", "")
        self.globs: list[str] = list(raw.get("globs") or [])
        self.files: list[str] = list(raw.get("files") or [])
        self.skip_tests = bool(raw.get("skipTests"))
        self.on = raw.get("on", "added")
        self.flags = re.I if "i" in (raw.get("flags") or []) else 0
        self.match = raw.get("match", "")
        self.window = int(raw.get("window", 0) or 0)
        self.near = list(raw.get("near") or [])
        self.require_assignment_reuse = bool(raw.get("requireAssignmentReuse"))

    def matches_path(self, path: str) -> bool:
        return any(match_glob(path, g) for g in self.globs)


class SignalTable:
    def __init__(self, raw: dict[str, Any], source: str = ""):
        self.raw = raw
        self.source = source
        self.languages: dict[str, str] = dict(raw.get("languages") or {})
        self.code_extensions: list[str] = list(raw.get("codeExtensions") or [])
        self.test_files: list[str] = list(raw.get("testFiles") or [])
        self.exclude_files: list[str] = list(raw.get("excludeFiles") or [])
        self.signals = [Signal(s) for s in raw.get("signals") or []]

    @property
    def loaded(self) -> bool:
        return bool(self.signals)

    def by_id(self, sid: str) -> Signal | None:
        return next((s for s in self.signals if s.id == sid), None)

    def is_test_file(self, path: str) -> bool:
        return any(match_glob(path, g) for g in self.test_files)

    @classmethod
    def load(cls, root: Path) -> tuple["SignalTable", list[Diagnostic]]:
        for candidate in (root / PATH, package_root() / PATH):
            if candidate.is_file():
                break
        else:
            return cls({}), [Diagnostic(str(PATH), "SIGNAL_SPEC_MISSING",
                                        "没有画像信号表：wskill profile --diff 不可用", level="warning")]
        try:
            raw = json.loads(candidate.read_text(encoding="utf-8"))
            assert isinstance(raw, dict) and isinstance(raw.get("signals"), list)
        except (ValueError, AssertionError) as error:
            return cls({}), [Diagnostic(str(PATH), "SIGNAL_SPEC_INVALID", f"信号表格式不对：{error}")]
        table = cls(raw, str(candidate))
        return table, table.self_check()

    def self_check(self) -> list[Diagnostic]:
        diags: list[Diagnostic] = []
        where = str(PATH)
        seen: set[str] = set()
        for signal in self.signals:
            raw = signal.raw
            if signal.id in seen:
                diags.append(Diagnostic(where, "SIGNAL_SPEC_INVALID", f"信号 {signal.id} 重复"))
            seen.add(signal.id)
            if signal.kind not in KINDS:
                diags.append(Diagnostic(where, "SIGNAL_SPEC_INVALID", f"{signal.id} 的 kind 只能是 {KINDS}"))
            if signal.confidence not in CONFIDENCE:
                diags.append(Diagnostic(where, "SIGNAL_SPEC_INVALID", f"{signal.id} 的 confidence 只能是 {CONFIDENCE}"))
            if not signal.why.strip():
                diags.append(Diagnostic(where, "SIGNAL_SPEC_INVALID", f"{signal.id} 没写 why：每条信号都要能解释自己"))
            if signal.kind == "path" and not signal.globs:
                diags.append(Diagnostic(where, "SIGNAL_SPEC_INVALID", f"{signal.id} 是路径信号但没有 globs"))
            if signal.kind == "content":
                if not signal.match:
                    diags.append(Diagnostic(where, "SIGNAL_SPEC_INVALID", f"{signal.id} 没有 match"))
                else:
                    try:
                        re.compile(signal.match, signal.flags)
                    except re.error as error:
                        diags.append(Diagnostic(where, "SIGNAL_SPEC_INVALID", f"{signal.id} 正则编译失败：{error}"))
                for item in signal.near:
                    try:
                        re.compile(item["pattern"].replace("{var}", "x"), signal.flags)
                    except (re.error, KeyError) as error:
                        diags.append(Diagnostic(where, "SIGNAL_SPEC_INVALID", f"{signal.id} 的 near 正则不对：{error}"))
                if signal.near and not signal.window:
                    diags.append(Diagnostic(where, "SIGNAL_SPEC_INVALID", f"{signal.id} 有 near 但没写 window"))
            if "hit" not in raw or "miss" not in raw:
                diags.append(Diagnostic(where, "SIGNAL_EXAMPLE_MISSING", f"{signal.id} 缺正例或反例"))
        return diags

    def check_operations(self, vocab: Any) -> list[Diagnostic]:
        """operations 必须是词表正式值：推错了会污染选择，推词表外的值等于没推。"""
        diags: list[Diagnostic] = []
        if not vocab.loaded:
            return diags
        for signal in self.signals:
            for value in signal.operations:
                if value not in vocab.values("operations"):
                    hint = vocab.suggest("operations", value)
                    diags.append(Diagnostic(str(PATH), "SIGNAL_OPERATION_UNKNOWN",
                                            f"信号 {signal.id} 推出 {value}，不在画像词表里"
                                            + (f"；是不是 {'、'.join(hint)}" if hint else "")))
        for ext, lang in self.languages.items():
            if lang not in vocab.values("languages"):
                diags.append(Diagnostic(str(PATH), "SIGNAL_OPERATION_UNKNOWN",
                                        f"语言映射 {ext} → {lang} 不在词表里"))
        return diags


def match_glob(path: str, pattern: str) -> bool:
    """fnmatch 的 ``*`` 本来就跨目录；``**/`` 前缀额外允许匹配仓库根下的文件。"""
    if pattern.startswith("**/") and fnmatch.fnmatch(path, pattern[3:]):
        return True
    return fnmatch.fnmatch(path, pattern)
