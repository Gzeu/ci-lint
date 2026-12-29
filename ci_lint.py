#!/usr/bin/env python3
"""ci-lint — static auditor for GitHub Actions workflows and repo hygiene.

Uses rules.json as the single source of truth shared with the browser demo.
Python 3.9+, standard library only.
Usage: python ci_lint.py . [--json] [--strict]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RULES_FILE = Path(__file__).resolve().parent / "rules.json"


def load_rules() -> dict:
    with RULES_FILE.open("r", encoding="utf-8") as fh:
        return json.load(fh)


RULES = load_rules()
STDLIB_PACKAGES = frozenset(RULES["stdlib_packages"])
DEPRECATED_V3 = frozenset(RULES["deprecated_v3_actions"])
LOCKFILES = tuple(RULES["lockfiles"])


def _issue(path: str, line: int, rule: str, severity: str, message: str, fix: str) -> dict:
    return {"path": path, "line": line, "rule": rule, "severity": severity,
            "message": message, "fix": fix}


def _meta(rule_id: str) -> dict:
    return next((r for r in RULES["rules"] if r["id"] == rule_id), {"severity": "error", "fix": ""})


def _add(issues: list[dict], path: str, line: int, rule: str, message: str) -> None:
    m = _meta(rule)
    issues.append(_issue(path, line, rule, m["severity"], message, m["fix"]))


def _has_lock(root: Path) -> bool:
    return any((root / name).exists() for name in LOCKFILES)


def _check_workflow_text(text: str, rel: str, has_lock: bool, issues: list[dict]) -> None:
    lines = text.splitlines()
    has_timeout = bool(re.search(r"^\s*timeout-minutes\s*:", text, re.M))
    setup_python_line = None

    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("#"):
            continue

        m = re.search(r"uses:\s*([A-Za-z0-9_./-]+)@(v[0-9]+|[0-9a-f]{40})", stripped)
        if m:
            action, ref = m.group(1), m.group(2)
            if action in DEPRECATED_V3 and ref == "v3":
                _add(issues, rel, idx, "deprecated-action-v3",
                     f"{action}@v3 targets deprecated Node 16; upgrade to @v4 or newer.")
            if action == "actions/setup-python":
                setup_python_line = idx

        if re.search(r"cache:\s*['\"]?npm['\"]?\s*$", stripped) and not has_lock:
            _add(issues, rel, idx, "cache-npm-without-lock",
                 "`cache: npm` fails without package-lock.json / yarn.lock / pnpm-lock.yaml.")
        if re.search(r"(^|\s)npm ci(\s|$)", stripped) and not has_lock:
            _add(issues, rel, idx, "npm-ci-without-lock",
                 "`npm ci` requires a lockfile; use `npm install` or commit the lockfile.")

    if setup_python_line is not None:
        window = "\n".join(lines[setup_python_line - 1:setup_python_line + 4])
        if not re.search(r"python-version\s*:", window):
            _add(issues, rel, setup_python_line, "setup-python-no-version",
                 "actions/setup-python without `python-version:` fails on GitHub runners.")
    if not has_timeout:
        _add(issues, rel, 1, "missing-timeout",
             "Set `timeout-minutes` on the job so a stuck step cannot run for hours.")


def _check_requirements_text(text: str, rel: str, issues: list[dict]) -> None:
    for idx, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        name = re.split(r"[=<>~!;\[\s]", line, maxsplit=1)[0].strip().lower()
        if name in STDLIB_PACKAGES:
            _add(issues, rel, idx, "stdlib-in-requirements",
                 f"`{name}` is part of the Python standard library; remove it from requirements.txt.")


def lint_text_map(files: dict[str, str], has_lock: bool | None = None) -> list[dict]:
    """Pure function: lint an in-memory map of {relative_path: text_content}.
    Shared contract with the browser demo's lintFiles()."""
    issues: list[dict] = []
    names = set(files)
    if has_lock is None:
        has_lock = any(lock in names for lock in LOCKFILES)
    for rel, text in sorted(files.items()):
        if re.match(r"^\.github/workflows/[^/]+\.ya?ml$", rel):
            _check_workflow_text(text, rel, has_lock, issues)
        elif rel == "requirements.txt":
            _check_requirements_text(text, rel, issues)
    for name, rule, msg in (
        (".gitignore", "missing-gitignore", "Add .gitignore to keep .env, caches and build output out of commits."),
        ("LICENSE", "missing-license", "Add a LICENSE file for a public repository."),
    ):
        if name not in names:
            _add(issues, name, 1, rule, msg)
    return sorted(issues, key=lambda i: (i["path"], i["line"], i["rule"]))


def lint_repo(root: str | Path) -> list[dict]:
    """Inspect a repository on disk and return a sorted list of findings."""
    root = Path(root).resolve()
    files: dict[str, str] = {}
    has_lock = _has_lock(root)
    wf_dir = root / ".github" / "workflows"
    if wf_dir.is_dir():
        for wf in sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml"))):
            files[wf.relative_to(root).as_posix()] = wf.read_text(encoding="utf-8", errors="replace")
    req = root / "requirements.txt"
    if req.is_file():
        files["requirements.txt"] = req.read_text(encoding="utf-8", errors="replace")
    for name in LOCKFILES + (".gitignore", "LICENSE"):
        if (root / name).exists():
            files[name] = ""  # presence marker for lint_text_map
    return lint_text_map(files, has_lock=has_lock)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit GitHub Actions CI and repo hygiene.")
    parser.add_argument("path", nargs="?", default=".", help="Directory to check (default: .)")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    parser.add_argument("--strict", action="store_true", help="Fail on warnings as well as errors")
    args = parser.parse_args(argv)

    issues = lint_repo(args.path)
    errors = [i for i in issues if i["severity"] == "error"]
    warnings = [i for i in issues if i["severity"] == "warning"]

    if args.json:
        print(json.dumps({"errors": len(errors), "warnings": len(warnings), "issues": issues},
                         ensure_ascii=False, indent=2))
    else:
        if not issues:
            print("OK: no issues found.")
        for i in issues:
            print(f"[{i['severity'].upper()}] {i['path']}:{i['line']} {i['rule']} — {i['message']}")
            if i["fix"]:
                print(f"    Fix: {i['fix']}")
        print(f"\n{len(errors)} errors, {len(warnings)} warnings")

    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
