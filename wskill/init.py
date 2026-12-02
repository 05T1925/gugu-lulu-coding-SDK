"""给一个项目铺 Agent 工作台骨架：AGENTS.md、.wskill/gate.json、提交前与推送前扫描 hook、.gitignore 条目。

原则：
- 先计划后执行：默认 ``--dry-run`` 只列出会做什么；``--apply`` 才写。
- 只新增不覆盖：已存在的文件一律跳过并报告，不改用户已有内容；.gitignore 只追加缺的行。
- 不抢已有的 hook：项目已经设了别的 ``core.hooksPath``（比如 husky）时不改，记一条 finding。
- 识别技术栈只看事实文件（package.json、pyproject.toml、pom.xml…），识别不出就留空让人填。
"""

from __future__ import annotations

import json
import stat
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from wskill.common import ensure_dir, package_root

GITIGNORE_LINES = (
    "# wentao-skill：个人本地文件不进 Git",
    "AGENTS.local.md",
    ".wskill/denylist.local.txt",
    ".wskill/*.local.json",
    "deliveries/",
)


@dataclass
class Plan:
    root: Path
    stacks: list[str] = field(default_factory=list)
    actions: list[dict[str, str]] = field(default_factory=list)
    findings: list[str] = field(default_factory=list)

    def add(self, kind: str, path: str, note: str = "") -> None:
        self.actions.append({"action": kind, "path": path, "note": note})

    def to_dict(self) -> dict[str, Any]:
        return {"root": str(self.root), "stacks": self.stacks, "actions": self.actions, "findings": self.findings}


def _read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def detect(root: Path) -> tuple[list[str], list[dict[str, Any]]]:
    """返回 (技术栈, 建议的门禁检查)。"""
    stacks: list[str] = []
    checks: list[dict[str, Any]] = []

    package_json = root / "package.json"
    if package_json.is_file():
        stacks.append("node")
        scripts = _read_json(package_json).get("scripts", {})
        runner = "pnpm" if (root / "pnpm-lock.yaml").exists() else "yarn" if (root / "yarn.lock").exists() else "npm"
        run = "npm run" if runner == "npm" else runner
        js_paths = ["*.ts", "*.tsx", "*.js", "*.jsx", "*.mjs", "*.cjs", "package.json", "tsconfig*.json"]
        for script, kind, name in (("typecheck", "static", "类型检查"), ("lint", "static", "Lint"),
                                   ("test", "unit", "单元测试")):
            if script in scripts:
                checks.append({"name": name, "kind": kind, "command": f"{run} {script}", "paths": js_paths})

    if any((root / name).exists() for name in ("pyproject.toml", "setup.py", "setup.cfg", "requirements.txt")):
        stacks.append("python")
        manifest = ""
        for name in ("pyproject.toml", "requirements.txt", "requirements-dev.txt", "setup.cfg"):
            if (root / name).is_file():
                manifest += (root / name).read_text(encoding="utf-8", errors="ignore")
        command = "python3 -m pytest -q" if "pytest" in manifest else "python3 -m unittest discover -q"
        checks.append({"name": "Python 测试", "kind": "unit", "command": command,
                       "paths": ["*.py", "pyproject.toml", "requirements*.txt", "setup.cfg"]})

    if (root / "pom.xml").is_file():
        stacks.append("maven")
        checks.append({"name": "Maven 测试", "kind": "unit", "command": "mvn -q test",
                       "paths": ["src/**", "pom.xml"], "timeout": 1800})
    if (root / "build.gradle").exists() or (root / "build.gradle.kts").exists():
        stacks.append("gradle")
        gradle = "./gradlew" if (root / "gradlew").exists() else "gradle"
        checks.append({"name": "Gradle 测试", "kind": "unit", "command": f"{gradle} test",
                       "paths": ["src/**", "*.gradle", "*.gradle.kts"], "timeout": 1800})
    if (root / "go.mod").is_file():
        stacks.append("go")
        checks.append({"name": "Go 测试", "kind": "unit", "command": "go test ./...", "paths": ["*.go", "go.mod", "go.sum"]})
    if (root / "Cargo.toml").is_file():
        stacks.append("rust")
        checks.append({"name": "Cargo 测试", "kind": "unit", "command": "cargo test -q", "paths": ["*.rs", "Cargo.toml"]})

    checks.extend([
        {"name": "敏感信息扫描（未提交）", "kind": "metric", "command": "wskill scan --worktree",
         "desc": "未提交改动里不能有本机绝对路径、密钥和自定义敏感词"},
        {"name": "敏感信息扫描（相对 base）", "kind": "metric", "command": "wskill scan --since {base}",
         "needs_base": True, "desc": "本分支相对 base 新增的行"},
        {"name": "空白检查", "kind": "static",
         "command": "if git rev-parse --verify --quiet HEAD >/dev/null; then git diff --check HEAD; "
                    "else git diff --cached --check; fi"},
    ])
    return stacks, checks


def _render(template: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    return template


def _git(root: Path, *args: str) -> tuple[int, str]:
    completed = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    return completed.returncode, completed.stdout.strip()


def build_plan(root: Path, hooks: bool, claude: bool) -> tuple[Plan, dict[str, str]]:
    root = root.resolve()
    plan = Plan(root)
    stacks, checks = detect(root)
    plan.stacks = stacks
    templates = package_root() / "wskill" / "templates"
    contents: dict[str, str] = {}

    verify_lines = "\n".join(f"- {item['name']}：`{item['command']}`" for item in checks
                             if "{base}" not in item["command"]) or "- （识别不出技术栈，手动补上）"
    agents = _render((templates / "AGENTS.md.tmpl").read_text(encoding="utf-8"), {
        "project_name": root.name,
        "stacks": "、".join(stacks) or "（待填写）",
        "verify_commands": verify_lines,
    })
    gate = json.dumps({
        "version": 1,
        "checks": checks,
        "unchecked": [{"paths": ["*.md", "docs/**", "LICENSE"], "why": "纯文档，不影响运行"}],
    }, ensure_ascii=False, indent=2) + "\n"

    for rel, text in (("AGENTS.md", agents), (".wskill/gate.json", gate)):
        if (root / rel).exists():
            plan.add("skip", rel, "已存在，不覆盖")
        else:
            plan.add("create", rel)
            contents[rel] = text
    if claude:
        if (root / "CLAUDE.md").exists():
            plan.add("skip", "CLAUDE.md", "已存在；确认里面有一行 @AGENTS.md")
        else:
            plan.add("create", "CLAUDE.md", "只含 @AGENTS.md，让 Claude Code 读同一份指令")
            contents["CLAUDE.md"] = "@AGENTS.md\n"

    gitignore = root / ".gitignore"
    existing = set(gitignore.read_text(encoding="utf-8").splitlines()) if gitignore.is_file() else set()
    missing = [line for line in GITIGNORE_LINES if line not in existing]
    if [line for line in missing if not line.startswith("#")]:
        plan.add("append", ".gitignore", "追加：" + "、".join(line for line in missing if not line.startswith("#")))
        contents[".gitignore"] = "\n".join(missing) + "\n"

    if hooks:
        code, inside = _git(root, "rev-parse", "--is-inside-work-tree")
        if code != 0 or inside != "true":
            plan.findings.append("不是 Git 仓库，跳过 hook 安装")
        else:
            _, current = _git(root, "config", "--get", "core.hooksPath")
            if current and current.rstrip("/") != ".githooks":
                plan.findings.append(f"项目已设 core.hooksPath={current}，不改；可把 `wskill scan --staged` 加进现有 "
                                     "pre-commit、`wskill scan --push` 加进现有 pre-push")
            else:
                for name, note in (("pre-commit", "提交前扫描暂存区新增行"),
                                   ("pre-push", "推送前逐提交扫描要推上去的提交（新增行、提交说明、大文件）")):
                    hook_rel = f".githooks/{name}"
                    if (root / hook_rel).exists():
                        plan.add("skip", hook_rel, "已存在，不覆盖")
                    else:
                        plan.add("create", hook_rel, note)
                        contents[hook_rel] = (templates / f"{name}.tmpl").read_text(encoding="utf-8")
                if not current:
                    plan.add("git-config", "core.hooksPath", ".githooks")
    if not stacks:
        plan.findings.append("没识别出技术栈：在 .wskill/gate.json 里手动补测试和静态检查命令")
    return plan, contents


def apply(plan: Plan, contents: dict[str, str]) -> None:
    for action in plan.actions:
        rel = action["path"]
        if action["action"] == "create":
            target = plan.root / rel
            ensure_dir(target.parent)
            with open(target, "x", encoding="utf-8") as handle:
                handle.write(contents[rel])
            if rel.startswith(".githooks/"):
                target.chmod(target.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        elif action["action"] == "append":
            target = plan.root / rel
            prefix = ""
            if target.is_file():
                text = target.read_text(encoding="utf-8")
                prefix = "" if not text or text.endswith("\n") else "\n"
                prefix += "\n" if text.strip() else ""
            with open(target, "a", encoding="utf-8") as handle:
                handle.write(prefix + contents[rel])
        elif action["action"] == "git-config":
            code, _ = _git(plan.root, "config", "core.hooksPath", action["note"])
            if code != 0:
                plan.findings.append("设置 core.hooksPath 失败")
