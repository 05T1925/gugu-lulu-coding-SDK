"""扫描新增文本行里不该进 Git 的东西：本机绝对路径、固定格式的密钥、自定义敏感词。

四种取行方式：
- ``staged``：暂存区相对 HEAD 新增的行（pre-commit 用）
- ``worktree``：未提交改动（暂存 + 未暂存）新增的行，加上未跟踪文件的全部行（交付前自查用）
- ``since``：``<ref>..HEAD`` 范围内**每个提交**各自新增的行，加上每个提交的说明（提 MR / push 前用）。
  推上去的是每一个提交，不只是最终的净改动：中间提交加进来、后面又删掉的敏感词，历史里照样能看到
- ``all``：所有被 Git 跟踪的文件的全部行（第一次接入时用）
- ``push``：pre-push hook 用，从 stdin 读 Git 交给 hook 的「本地引用 本地提交 远端引用 远端提交」，
  逐提交扫这次要推上去的每个提交（远端已有的不扫；新分支扫所有远端分支都没有的提交）

命中只报文件、行号、类型和长度，**不打印命中的原文**，免得报告本身再泄露一次。
某一行确实需要保留时，在行尾加注释 ``wskill-scan: ignore``。

自定义敏感词（项目代号、私有系统名、真实姓名等）放在 ``.wskill/denylist.local.txt``，
一行一个，不区分大小写，``#`` 开头是注释。这个文件应被 .gitignore 忽略。
"""

from __future__ import annotations

import fnmatch
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

from wskill.common import Diagnostic, run_git

IGNORE_MARK = "wskill-scan: ignore"
PLACEHOLDER_USERS = {
    "test", "tests", "example", "examples", "user", "username", "runner", "me", "you",
    "xxx", "foo", "bar", "shared", "someone", "yourname", "name", "admin", "root", "ubuntu",
}

_HOME_RE = re.compile(r"(?:/Users/|/home/|[A-Za-z]:\\\\?Users\\\\?)([A-Za-z0-9._-]+)")

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY-----")),
    ("aws-access-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{40,}\b")),
    ("gitlab-token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b")),
    ("openai-key", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{32,}\b")),
    ("slack-token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("assigned-secret", re.compile(
        r"(?i)\b(?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|password|passwd)"
        r"\s*[:=]\s*['\"]([^'\"\s]{12,})['\"]")),
)

BINARY_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".tgz", ".jar",
    ".class", ".so", ".dylib", ".dll", ".exe", ".bin", ".mp3", ".mp4", ".mov", ".woff", ".woff2",
    ".ttf", ".otf", ".xlsx", ".docx", ".pptx", ".pyc", ".sqlite", ".db",
}


@dataclass
class AddedLine:
    path: str
    line: int
    text: str
    commit: str = ""  # since 模式下这一行是哪个提交带进来的（短号）

    @property
    def where(self) -> str:
        return f"{self.path}@{self.commit}" if self.commit else self.path


COMMIT_MESSAGE_PATH = ":提交说明"


def load_denylist(root: Path, extra: Iterable[str] = ()) -> list[str]:
    words = [word.strip() for word in extra if word.strip()]
    path = root / ".wskill" / "denylist.local.txt"
    if path.is_file():
        for raw in path.read_text(encoding="utf-8").splitlines():
            word = raw.strip()
            if word and not word.startswith("#"):
                words.append(word)
    seen: set[str] = set()
    unique = []
    for word in words:
        lowered = word.lower()
        if lowered not in seen:
            seen.add(lowered)
            unique.append(word)
    return unique


def scan_line(text: str, denylist: list[str]) -> list[tuple[str, int]]:
    """返回这一行命中的 (类型, 命中长度)；同一类型只报一次。"""
    if IGNORE_MARK in text:
        return []
    hits: list[tuple[str, int]] = []
    for match in _HOME_RE.finditer(text):
        if match.group(1).lower() not in PLACEHOLDER_USERS:
            hits.append(("local-path", len(match.group(0))))
            break
    for kind, pattern in SECRET_PATTERNS:
        match = pattern.search(text)
        if match:
            hits.append((kind, len(match.group(match.lastindex or 0))))
    for word in denylist:
        if denylist_hit(text, word):
            hits.append(("denylist", len(word)))
            break
    return hits


IDENTIFIER_WORD_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
IDENTIFIER_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")


def denylist_hit(text: str, word: str) -> bool:
    """标识符样式的敏感词（ASCII 字母开头的字母数字串）要求边界，否则长类名会被误伤：

    - 前面紧贴字母/数字/下划线 → 它是某个长标识符的尾部片段（``ProfileClqTest`` 里的 ``qTest``），不算；
    - 后面紧贴小写字母/数字/下划线 → 它是某个长单词的开头片段，不算；
    - 后面是大写字母 → 驼峰里的新词，说明这个名字真被用了（``qTestClient``），算；
    - 独立出现、在字符串或注释里，算。一行里多处出现时逐处判断，不能因为第一处是片段就放过整行。
    非标识符样式的词（中文、带符号）保持原来的子串匹配。
    """
    lowered, target = text.lower(), word.lower()
    if target not in lowered:
        return False
    if not IDENTIFIER_WORD_RE.match(word):
        return True
    start = 0
    while True:
        index = lowered.find(target, start)
        if index < 0:
            return False
        before = text[index - 1] if index > 0 else ""
        after_index = index + len(target)
        after = text[after_index] if after_index < len(text) else ""
        if before in IDENTIFIER_CHARS or (after and (after.islower() or after.isdigit() or after == "_")):
            start = index + 1
            continue
        return True


def _excluded(path: str, patterns: Iterable[str]) -> bool:
    return any(fnmatch.fnmatch(path, pattern) for pattern in patterns)


def _parse_diff(diff: str) -> Iterator[AddedLine]:
    path = None
    lineno = 0
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            target = raw[4:].strip()
            path = None if target == "/dev/null" else (target[2:] if target.startswith("b/") else target)
            continue
        if raw.startswith("@@"):
            match = re.search(r"\+(\d+)(?:,(\d+))?", raw)
            lineno = int(match.group(1)) if match else 0
            continue
        if path is None:
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            yield AddedLine(path, lineno, raw[1:])
            lineno += 1
        elif raw.startswith(" "):
            lineno += 1


def added_lines(root: Path, mode: str, ref: str | None = None,
                ranges: list[list[str]] | None = None) -> Iterator[AddedLine]:
    if mode == "push":
        seen: set[str] = set()
        for revs in ranges or []:
            for item in revs_lines(root, revs):
                key = f"{item.commit}:{item.path}:{item.line}"
                if key not in seen:  # 同一个提交出现在两个推送引用里，只报一次
                    seen.add(key)
                    yield item
    elif mode == "staged":
        diff = run_git(root, ["diff", "--cached", "--unified=0", "--no-color", "--no-ext-diff", "--text"])
        yield from _parse_diff(diff)
    elif mode == "since":
        if not ref:
            raise ValueError("since 模式需要 ref")
        yield from commit_lines(root, ref)
    elif mode == "worktree":
        diff = run_git(root, ["diff", "HEAD", "--unified=0", "--no-color", "--no-ext-diff", "--text"], check=False)
        if not diff:
            diff = run_git(root, ["diff", "--cached", "--unified=0", "--no-color", "--no-ext-diff", "--text"])
        yield from _parse_diff(diff)
        for rel in run_git(root, ["ls-files", "--others", "--exclude-standard", "-z"]).split("\0"):
            if rel:
                yield from file_lines(root, rel)
    elif mode == "all":
        for rel in run_git(root, ["ls-files", "-z"]).split("\0"):
            if rel:
                yield from file_lines(root, rel)
    else:
        raise ValueError(f"未知模式：{mode}")


ZERO_SHA_RE = re.compile(r"^0+$")


def push_ranges(root: Path, text: str) -> list[list[str]]:
    """把 pre-push 的 stdin 变成要扫的提交范围（``git log`` / ``rev-list`` 的参数）。

    每行是「本地引用 本地提交 远端引用 远端提交」。删除远端分支（本地提交全 0）不扫；
    新分支（远端提交全 0）或远端提交本机没有时，扫所有远端分支都没有的提交。
    """
    ranges: list[list[str]] = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) != 4:
            continue
        _, local_sha, _, remote_sha = parts
        if ZERO_SHA_RE.match(local_sha):
            continue
        known = not ZERO_SHA_RE.match(remote_sha) and bool(
            run_git(root, ["rev-parse", "--verify", "--quiet", f"{remote_sha}^{{commit}}"], check=False).strip())
        ranges.append([f"{remote_sha}..{local_sha}"] if known else [local_sha, "--not", "--remotes"])
    return ranges


def commit_lines(root: Path, ref: str) -> Iterator[AddedLine]:
    """``ref..HEAD`` 里逐个提交取：提交说明的每一行、该提交相对父提交新增的每一行。"""
    yield from revs_lines(root, [f"{ref}..HEAD"])


def revs_lines(root: Path, revs: list[str]) -> Iterator[AddedLine]:
    """给定提交范围里逐个提交取：提交说明的每一行、该提交相对父提交新增的每一行。

    不用净 diff：A 提交加进来、B 提交又删掉的行，净 diff 里看不到，推上去后历史里照样在。
    合并提交只取说明（默认不展开合并的 diff，改动已在被合并的提交里扫过）。
    """
    log = run_git(root, ["log", "--reverse", "-p", "--unified=0", "--no-color", "--no-ext-diff", "--text",
                         "--format=%x1e%h%x1f%B%x1d", *revs])
    for chunk in log.split("\x1e"):
        if not chunk.strip():
            continue
        header, _, diff = chunk.partition("\x1d")
        short, _, message = header.partition("\x1f")
        for index, text in enumerate(message.strip("\n").splitlines(), start=1):
            yield AddedLine(COMMIT_MESSAGE_PATH, index, text, short)
        for item in _parse_diff(diff):
            item.commit = short
            yield item


def file_lines(root: Path, rel: str) -> Iterator[AddedLine]:
    path = root / rel
    if path.suffix.lower() in BINARY_SUFFIXES or not path.is_file():
        return
    try:
        data = path.read_bytes()
    except OSError:
        return
    if b"\0" in data[:8192]:
        return
    text = data.decode("utf-8", errors="replace")
    for index, line in enumerate(text.splitlines(), start=1):
        yield AddedLine(rel, index, line)


LARGE_FILE_LIMIT = 10 * 1024 * 1024


def large_files(root: Path, mode: str, ref: str | None = None, limit: int = LARGE_FILE_LIMIT,
                ranges: list[list[str]] | None = None) -> list[Diagnostic]:
    """大文件进了 Git 历史就删不掉：since 模式查范围内**每个提交**带进来的 blob，后面删掉也照报。

    LFS 指针只有几百字节，不会被报。staged / worktree 模式查待提交文件的大小。
    """
    diags: list[Diagnostic] = []
    if mode == "since" and ref:
        return _large_blobs(root, [f"{ref}..HEAD"], limit)
    if mode == "push":
        found: dict[str, Diagnostic] = {}
        for revs in ranges or []:
            for diag in _large_blobs(root, revs, limit):
                found.setdefault(diag.path, diag)
        return list(found.values())
    if mode in ("staged", "worktree"):
        names = run_git(root, ["diff", "--cached", "--name-only", "--diff-filter=AM"]).splitlines()
        if mode == "worktree":
            names += run_git(root, ["diff", "--name-only", "--diff-filter=AM"], check=False).splitlines()
            names += run_git(root, ["ls-files", "--others", "--exclude-standard"]).splitlines()
        for name in sorted(set(filter(None, names))):
            path = root / name
            if path.is_file() and not path.is_symlink() and path.stat().st_size > limit:
                diags.append(Diagnostic(name, "large-file", f"{path.stat().st_size / 1048576:.1f}MB，超过 "
                                        f"{limit // 1048576}MB；进了历史就删不掉，改用 Git LFS 或外部存储"))
    return diags


def _large_blobs(root: Path, revs: list[str], limit: int) -> list[Diagnostic]:
    """范围内每个提交带进来的 blob 里，超过 ``limit`` 的。"""
    out = run_git(root, ["rev-list", "--objects", *revs])
    seen: set[str] = set()
    objects = []
    for line in out.splitlines():
        parts = line.split(" ", 1)
        if len(parts) == 2 and parts[0] not in seen:
            seen.add(parts[0])
            objects.append(parts)
    if not objects:
        return []
    payload = "\n".join(sha for sha, _ in objects) + "\n"
    completed = subprocess.run(["git", "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"],
                               cwd=root, input=payload, capture_output=True, text=True, check=False)
    sizes = {}
    for line in completed.stdout.splitlines():
        sha, kind, size = (line.split() + ["", "", ""])[:3]
        if kind == "blob" and size.isdigit():
            sizes[sha] = int(size)
    return [Diagnostic(path, "large-file", f"有提交带进了 {sizes[sha] / 1048576:.1f}MB 的文件；"
                       "只加一个删除提交不够，历史里还在。改用 Git LFS 或外部存储，并重写本分支未推送的提交")
            for sha, path in objects if sizes.get(sha, 0) > limit]


def scan(lines: Iterable[AddedLine], denylist: list[str], exclude: Iterable[str] = ()) -> tuple[list[Diagnostic], int]:
    """返回 (诊断, 扫过的行数)。"""
    patterns = list(exclude)
    diags: list[Diagnostic] = []
    count = 0
    for item in lines:
        if Path(item.path).suffix.lower() in BINARY_SUFFIXES or _excluded(item.path, patterns):
            continue
        count += 1
        for kind, length in scan_line(item.text, denylist):
            diags.append(Diagnostic(item.where, kind, f"命中 {kind}（长度 {length}），原文不打印", line=item.line))
    return diags, count


# ---------------------------------------------------------------- 词表 / 规则对拍

def compare_rulesets(root: Path, old_words: list[str], new_words: list[str],
                     legacy_old: bool = False, paths: Iterable[str] | None = None) -> dict:
    """在指定文件范围（默认全仓跟踪 + 未跟踪文件）上逐行对比两套敏感词规则。

    - ``eliminated``：旧规则命中、新规则不命中。可能是误伤被消除，也可能是漏判——脚本只列不判，逐条人工确认。
    - ``introduced``：新规则命中、旧规则不命中。必须为空才算通过。
    只输出 路径:行号，不打印原文（命中内容本身可能就是敏感词）。
    ``legacy_old=True`` 时旧侧用第 22 轮之前的纯子串匹配，用于复现那次规则变更的对拍。
    """
    if paths is None:
        names = run_git(root, ["ls-files"]).splitlines()
        names += run_git(root, ["ls-files", "--others", "--exclude-standard"], check=False).splitlines()
        paths = sorted(set(filter(None, names)))
    eliminated: list[dict] = []
    introduced: list[dict] = []
    lines = 0
    for rel in paths:
        for item in file_lines(root, rel):
            if IGNORE_MARK in item.text:
                continue
            lines += 1
            lowered = item.text.lower()
            old = any((w.lower() in lowered) if legacy_old else denylist_hit(item.text, w) for w in old_words)
            new = any(denylist_hit(item.text, w) for w in new_words)
            record = {"path": rel, "line": item.line}
            if old and not new:
                eliminated.append(record)
            elif new and not old:
                introduced.append(record)
    return {"files": len(list(paths)), "lines": lines, "eliminated": eliminated, "introduced": introduced,
            "ok": not introduced, "legacyOld": legacy_old,
            "note": "eliminated 只列不判：逐条确认是误伤还是漏判；introduced 必须为空"}


def read_word_list(path: Path) -> list[str]:
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")]
