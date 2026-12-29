#!/usr/bin/env python3
"""ci-lint — auditor static pentru workflow-uri GitHub Actions și igienă de repo.

Fără dependențe externe (doar biblioteca standard Python 3.9+).
Rulează: python ci_lint.py . [--json] [--strict]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

STDLIB_PACKAGES = frozenset({
    "argparse", "asyncio", "base64", "csv", "collections", "concurrent", "configparser",
    "contextlib", "copy", "dataclasses", "datetime", "decimal", "difflib", "email",
    "enum", "faulthandler", "fnmatch", "fractions", "functools", "glob", "gzip",
    "hashlib", "heapq", "hmac", "html", "http", "importlib", "inspect", "io", "ipaddress",
    "itertools", "json", "logging", "math", "mimetypes", "multiprocessing", "operator",
    "os", "pathlib", "pickle", "platform", "pprint", "queue", "random", "re", "secrets",
    "shlex", "shutil", "signal", "socket", "sqlite3", "stat", "string", "subprocess",
    "sys", "tarfile", "tempfile", "textwrap", "threading", "time", "timeit", "traceback",
    "typing", "unittest", "urllib", "uuid", "venv", "warnings", "weakref", "xml", "zipfile",
})

DEPRECATED_V3 = frozenset({
    "actions/checkout", "actions/setup-node", "actions/setup-python",
    "actions/upload-artifact", "actions/download-artifact", "actions/cache",
    "actions/setup-go", "actions/setup-java", "actions/cache/restore", "actions/cache/save",
})

LOCKFILES = ("package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml")


def _issue(path: str, line: int, rule: str, severity: str, message: str) -> dict:
    return {"path": path, "line": line, "rule": rule, "severity": severity, "message": message}


def _has_lock(root: Path) -> bool:
    return any((root / name).exists() or (root / ".." / name).exists() for name in LOCKFILES)


def _check_workflow(path: Path, root: Path, issues: list[dict]) -> None:
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    rel = path.relative_to(root).as_posix()
    has_lock = _has_lock(root)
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
                issues.append(_issue(rel, idx, "deprecated-action-v3", "error",
                                     f"{action}@v3 folosește Node 16 (depreciat); actualizează la @v4."))
            if action == "actions/setup-python":
                setup_python_line = idx

        if re.search(r"cache:\s*['\"]?npm['\"]?\s*$", stripped) and not has_lock:
            issues.append(_issue(rel, idx, "cache-npm-without-lock", "error",
                                 "`cache: npm` fără package-lock.json / yarn.lock / pnpm-lock.yaml eșuează în CI."))
        if re.search(r"(^|\s)npm ci(\s|$)", stripped) and not has_lock:
            issues.append(_issue(rel, idx, "npm-ci-without-lock", "error",
                                 "`npm ci` cere un lockfile; folosește `npm install` sau adaugă lockfile-ul."))

    if setup_python_line is not None:
        window = "\n".join(lines[setup_python_line - 1:setup_python_line + 4])
        if not re.search(r"python-version\s*:", window):
            issues.append(_issue(rel, setup_python_line, "setup-python-no-version", "error",
                                 "actions/setup-python fără `python-version:` eșuează pe runner-ii GitHub."))
    if not has_timeout:
        issues.append(_issue(rel, 1, "missing-timeout", "warning",
                             "Adaugă `timeout-minutes` în job pentru a evita blocarea la infinit."))


def _check_requirements(path: Path, root: Path, issues: list[dict]) -> None:
    rel = path.relative_to(root).as_posix()
    for idx, raw in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        name = re.split(r"[=<>~!;\[\s]", line, maxsplit=1)[0].strip().lower()
        if name in STDLIB_PACKAGES:
            issues.append(_issue(rel, idx, "stdlib-in-requirements", "error",
                                 f"`{name}` e modul din biblioteca standard Python; elimină-l din requirements.txt."))


def lint_repo(root: str | Path) -> list[dict]:
    """Verifică un director și returnează lista de probleme găsite."""
    root = Path(root).resolve()
    issues: list[dict] = []

    wf_dir = root / ".github" / "workflows"
    if wf_dir.is_dir():
        for wf in sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml"))):
            _check_workflow(wf, root, issues)
    req = root / "requirements.txt"
    if req.is_file():
        _check_requirements(req, root, issues)

    for name, rule, msg in (
        (".gitignore", "missing-gitignore", "Lipsește .gitignore (risc de a comite .env / node_modules)."),
        ("LICENSE", "missing-license", "Lipsește LICENSE pentru un proiect public."),
    ):
        if not (root / name).exists():
            issues.append(_issue(name, 1, rule, "warning", msg))
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Auditează CI-ul și igiena unui repo local.")
    parser.add_argument("path", nargs="?", default=".", help="Directorul de verificat (implicit: .)")
    parser.add_argument("--json", action="store_true", help="Ieșire JSON")
    parser.add_argument("--strict", action="store_true", help="Eșuează și la avertismente")
    args = parser.parse_args(argv)

    issues = lint_repo(args.path)
    errors = [i for i in issues if i["severity"] == "error"]
    warnings = [i for i in issues if i["severity"] == "warning"]

    if args.json:
        print(json.dumps({"errors": len(errors), "warnings": len(warnings), "issues": issues},
                         ensure_ascii=False, indent=2))
    else:
        if not issues:
            print("OK: nicio problemă găsită.")
        for i in issues:
            print(f"[{i['severity'].upper()}] {i['path']}:{i['line']} {i['rule']} — {i['message']}")
        print(f"\n{len(errors)} erori, {len(warnings)} avertismente")

    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
