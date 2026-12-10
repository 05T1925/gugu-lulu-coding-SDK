"""project-context v1：只读项目探测与显式任务契约。

detected 是文件事实，declared 是项目明确写出的内容，inferred 是保守推断；
无法确定的命令、优先级和契约字段放进 unknown，不用语言习惯猜默认值。
扫描不导入项目模块、不执行依赖安装/构建/测试/脚本。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from wskill.common import Diagnostic

SCHEMA_VERSION = 1
CONTRACT_ARRAYS = ("scope", "nonGoals", "acceptanceCommands", "forbiddenOperations", "humanApprovals")
CONTRACT_FIELDS = ("schemaVersion", "goal", *CONTRACT_ARRAYS)
OVERRIDE_FIELDS = (*CONTRACT_ARRAYS, "goal")
INSTRUCTION_NAMES = {"AGENTS.md", "AGENTS.local.md", "AGENTS.override.md", "CLAUDE.md", "CLAUDE.local.md",
                     "GEMINI.md", ".cursorrules"}
MANIFEST_NAMES = {"package.json", "pyproject.toml", "requirements.txt", "pom.xml", "build.gradle",
                  "build.gradle.kts", "go.mod", "Cargo.toml", "Package.swift", "Podfile"}
TEST_CONFIG_NAMES = {"pytest.ini", "tox.ini", "jest.config.js", "jest.config.ts", "vitest.config.ts",
                     "playwright.config.ts"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "build", "target", ".idea", ".vscode"}


def _error(path: str, code: str, message: str) -> Diagnostic:
    return Diagnostic(path, code, message)


def _inside(root: Path, value: Path, label: str, diags: list[Diagnostic]) -> Path | None:
    resolved = value.resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        diags.append(_error(label, "PROJECT_CONTEXT_PATH_ESCAPE", "契约与覆盖文件必须位于项目根目录内"))
        return None
    return resolved


def _read(root: Path, path: Path) -> str:
    try:
        path.resolve().relative_to(root)
        if not path.is_file() or path.stat().st_size > 1_000_000:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _contract(raw: Any, where: str, diags: list[Diagnostic]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        diags.append(_error(where, "TASK_CONTRACT_FIELD_INVALID", "任务契约必须是 JSON 对象"))
        raw = {}
    for key in raw:
        if key not in CONTRACT_FIELDS:
            diags.append(_error(f"{where}.{key}", "TASK_CONTRACT_UNKNOWN_FIELD", "契约没有声明这个字段"))
    if raw.get("schemaVersion") != SCHEMA_VERSION:
        diags.append(_error(f"{where}.schemaVersion", "TASK_CONTRACT_SCHEMA_UNSUPPORTED",
                            "任务契约只支持 schemaVersion=1"))
    result: dict[str, Any] = {"schemaVersion": SCHEMA_VERSION}
    unknown: list[str] = []
    if "goal" not in raw or raw["goal"] is None:
        result["goal"] = None
        unknown.append("goal")
    elif not isinstance(raw["goal"], str) or not raw["goal"].strip():
        result["goal"] = None
        diags.append(_error(f"{where}.goal", "TASK_CONTRACT_FIELD_INVALID", "goal 必须是非空字符串或 null"))
    else:
        result["goal"] = raw["goal"]
    for key in CONTRACT_ARRAYS:
        if key not in raw or raw[key] is None:
            result[key] = []
            unknown.append(key)
            continue
        value = raw[key]
        if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
            result[key] = []
            diags.append(_error(f"{where}.{key}", "TASK_CONTRACT_FIELD_INVALID",
                                f"{key} 必须是非空字符串数组或 null"))
        else:
            result[key] = value
    result["unknown"] = unknown
    return result


def _load_json(path: Path, where: str, diags: list[Diagnostic]) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        diags.append(_error(where, "PROJECT_CONTEXT_FILE_MISSING", "显式指定的文件不存在"))
    except (OSError, ValueError) as error:
        diags.append(_error(where, "PROJECT_CONTEXT_INVALID_JSON", f"无法读取 JSON：{error}"))
    return None


def _apply_overrides(effective: dict[str, Any], raw: Any, where: str,
                     diags: list[Diagnostic]) -> list[dict[str, Any]]:
    if raw is None:
        return []
    if not isinstance(raw, dict) or raw.get("schemaVersion") != 1 or not isinstance(raw.get("overrides"), list):
        diags.append(_error(where, "TASK_OVERRIDE_INVALID", "覆盖文件需要 schemaVersion=1 和 overrides 数组"))
        return []
    applied = []
    for index, item in enumerate(raw["overrides"]):
        path = f"{where}.overrides[{index}]"
        if not isinstance(item, dict) or set(item) != {"path", "value", "reason", "source"}:
            diags.append(_error(path, "TASK_OVERRIDE_INVALID", "每项必须有 path/value/reason/source"))
            continue
        key = item["path"].removeprefix("taskContract.") if isinstance(item["path"], str) else ""
        if item.get("path") != f"taskContract.{key}" or key not in OVERRIDE_FIELDS:
            diags.append(_error(path, "TASK_OVERRIDE_INVALID", "只允许覆盖 taskContract 的已声明字段"))
            continue
        if not isinstance(item["reason"], str) or not item["reason"].strip() \
                or not isinstance(item["source"], str) or not item["source"].strip():
            diags.append(_error(path, "TASK_OVERRIDE_INVALID", "覆盖必须写非空 reason 与 source"))
            continue
        candidate = dict(effective)
        candidate[key] = item["value"]
        before = len(diags)
        checked = _contract({"schemaVersion": 1, **{k: candidate[k] for k in ("goal", *CONTRACT_ARRAYS)}},
                            path, diags)
        if len(diags) != before or key in checked["unknown"]:
            if key in checked["unknown"]:
                diags.append(_error(path, "TASK_OVERRIDE_INVALID", "覆盖值不能是 null"))
            continue
        effective[key] = item["value"]
        effective["unknown"] = [name for name in effective["unknown"] if name != key]
        applied.append(dict(item))
    return applied


def build_project_context(root: Path, contract_path: Path | None = None,
                          overrides_path: Path | None = None) -> tuple[dict[str, Any], list[Diagnostic]]:
    """只读生成 project-context JSON；返回 (数据, 诊断)。"""
    diags: list[Diagnostic] = []
    root = Path(root).resolve()
    if not root.is_dir():
        return {}, [_error(str(root), "PROJECT_CONTEXT_ROOT_INVALID", "项目根目录不存在或不是目录")]
    if contract_path is not None and _inside(root, Path(contract_path), "contract", diags) is None:
        return {}, diags
    if overrides_path is not None and _inside(root, Path(overrides_path), "overrides", diags) is None:
        return {}, diags
    contract_file = Path(contract_path).resolve() if contract_path else root / ".agent" / "task-contract.json"
    override_file = Path(overrides_path).resolve() if overrides_path else root / ".agent" / "overrides.json"

    instructions: list[str] = []
    manifests: list[str] = []
    test_configs: list[str] = []
    ci_files: list[str] = []
    hook_files: list[str] = []
    suffixes: set[str] = set()
    for current, dirs, files in os.walk(root):
        current_path = Path(current)
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith(".git"))
        try:
            depth = len(current_path.relative_to(root).parts)
        except ValueError:
            continue
        if depth >= 5:
            dirs[:] = []
        for name in sorted(files):
            path = current_path / name
            rel = path.relative_to(root).as_posix()
            suffixes.add(path.suffix.lower())
            if name in INSTRUCTION_NAMES and depth <= 4:
                instructions.append(rel)
            if name in MANIFEST_NAMES and depth <= 3:
                manifests.append(rel)
            if name in TEST_CONFIG_NAMES or (name == "pyproject.toml" and "[tool.pytest" in _read(root, path)):
                test_configs.append(rel)
            if rel.startswith(".github/workflows/") and path.suffix in (".yml", ".yaml"):
                ci_files.append(rel)
            if rel.startswith(".githooks/") or rel.startswith(".husky/"):
                hook_files.append(rel)

    package_json = root / "package.json"
    package_data: dict[str, Any] = {}
    if package_json.is_file():
        try:
            loaded = json.loads(_read(root, package_json) or "{}")
            if isinstance(loaded, dict):
                package_data = loaded
        except ValueError as error:
            diags.append(_error("package.json", "PROJECT_CONTEXT_INVALID_JSON", str(error)))
    scripts = package_data.get("scripts") if isinstance(package_data.get("scripts"), dict) else {}
    test_scripts = {key: value for key, value in scripts.items()
                    if key in ("test", "build") and isinstance(value, str)}
    if "test" in test_scripts:
        test_configs.append("package.json")

    languages: set[str] = set()
    if package_json.is_file() or {".js", ".mjs", ".cjs"} & suffixes:
        languages.add("javascript")
    if (root / "pyproject.toml").is_file() or (root / "requirements.txt").is_file() or ".py" in suffixes:
        languages.add("python")
    if (root / "pom.xml").is_file():
        languages.add("java")
    if (root / "go.mod").is_file():
        languages.add("go")
    if (root / "Cargo.toml").is_file():
        languages.add("rust")
    package_managers: list[str] = []
    for marker, manager in (("package-lock.json", "npm"), ("yarn.lock", "yarn"), ("pnpm-lock.yaml", "pnpm"),
                            ("uv.lock", "uv")):
        if (root / marker).is_file():
            package_managers.append(manager)
    declared_pm = package_data.get("packageManager")
    if isinstance(declared_pm, str) and declared_pm and not package_managers:
        package_managers.append(declared_pm.split("@", 1)[0])
    inferred_tests: list[str] = []
    inferred_build: list[str] = []
    if package_managers and package_managers[0] in ("npm", "yarn", "pnpm"):
        manager = package_managers[0]
        if "test" in test_scripts:
            inferred_tests.append(f"{manager} test")
        if "build" in test_scripts:
            inferred_build.append(f"{manager} run build")

    declared_contract = None
    if contract_file.is_file():
        raw = _load_json(contract_file, "taskContract", diags)
        declared_contract = _contract(raw, "taskContract", diags)
    elif contract_path is not None:
        _load_json(contract_file, "taskContract", diags)
    effective = dict(declared_contract) if declared_contract else _contract({}, "taskContract", [])
    if declared_contract:
        effective["unknown"] = list(declared_contract["unknown"])
    override_raw = None
    if override_file.is_file():
        override_raw = _load_json(override_file, "overrides", diags)
    elif overrides_path is not None:
        _load_json(override_file, "overrides", diags)
    overrides = _apply_overrides(effective, override_raw, "overrides", diags)

    unknown = [f"taskContract.{key}" for key in effective["unknown"]]
    if not instructions:
        unknown.append("instructions")
    families = {name for name in ("AGENTS.md", "CLAUDE.md", "GEMINI.md") if name in instructions}
    if len(families) > 1:
        unknown.append("instructionPrecedence")
    if not inferred_tests and not effective["acceptanceCommands"]:
        unknown.append("testCommands")
    if not inferred_build:
        unknown.append("buildCommands")
    instruction_order = []
    if "AGENTS.local.md" in instructions or "AGENTS.override.md" in instructions:
        instruction_order = [name for name in ("AGENTS.local.md", "AGENTS.override.md", "AGENTS.md")
                             if name in instructions]
    data = {
        "schemaVersion": SCHEMA_VERSION,
        "projectRoot": str(root),
        "detected": {
            "instructionFiles": sorted(instructions), "dependencyFiles": sorted(manifests),
            "testConfigFiles": sorted(set(test_configs)), "ciFiles": sorted(ci_files),
            "hookFiles": sorted(hook_files),
        },
        "declared": {
            "instructionFiles": sorted(instructions), "testScripts": test_scripts,
            "taskContract": declared_contract,
        },
        "inferred": {
            "languages": sorted(languages), "packageManagers": package_managers,
            "testCommands": inferred_tests, "buildCommands": inferred_build,
            "instructionOrder": instruction_order,
        },
        "unknown": sorted(set(unknown)),
        "overrides": overrides,
        "taskContract": effective,
    }
    return data, diags
