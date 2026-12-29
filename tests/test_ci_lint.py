import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ci_lint  # noqa: E402


class CiLintTests(unittest.TestCase):
    def make_repo(self, workflow="", requirements="", lockfile=False, extras=()):
        tmp = tempfile.TemporaryDirectory()
        root = Path(tmp.name)
        (root / ".github" / "workflows").mkdir(parents=True)
        (root / ".github" / "workflows" / "ci.yml").write_text(workflow, encoding="utf-8")
        if requirements is not None:
            (root / "requirements.txt").write_text(requirements, encoding="utf-8")
        if lockfile:
            (root / "package-lock.json").write_text("{}", encoding="utf-8")
        for name in extras:
            (root / name).write_text("", encoding="utf-8")
        self.addCleanup(tmp.cleanup)
        return root

    def test_cache_npm_without_lockfile(self):
        root = self.make_repo("jobs:\n  build:\n    steps:\n      - uses: actions/setup-node@v4\n        with:\n          cache: npm\n")
        rules = {i["rule"] for i in ci_lint.lint_repo(root)}
        self.assertIn("cache-npm-without-lock", rules)
        self.assertIn("missing-timeout", rules)

    def test_lockfile_allows_cache(self):
        root = self.make_repo("jobs:\n  build:\n    timeout-minutes: 10\n    steps:\n      - uses: actions/setup-node@v4\n        with:\n          cache: npm\n      - run: npm ci\n",
                              requirements="", lockfile=True, extras=(".gitignore", "LICENSE"))
        self.assertEqual(ci_lint.lint_repo(root), [])

    def test_deprecated_v3_and_stdlib(self):
        root = self.make_repo("- uses: actions/checkout@v3\n", requirements="requests==2.31.0\nsqlite3\n")
        rules = {i["rule"] for i in ci_lint.lint_repo(root)}
        self.assertIn("deprecated-action-v3", rules)
        self.assertIn("stdlib-in-requirements", rules)

    def test_setup_python_requires_version(self):
        root = self.make_repo("jobs:\n  test:\n    timeout-minutes: 10\n    steps:\n      - uses: actions/setup-python@v5\n",
                              extras=(".gitignore", "LICENSE"))
        rules = {i["rule"] for i in ci_lint.lint_repo(root)}
        self.assertIn("setup-python-no-version", rules)

    def test_rules_json_is_consistent(self):
        data = json.loads((ROOT / "rules.json").read_text(encoding="utf-8"))
        self.assertEqual(ci_lint.RULES, data)
        ids = {r["id"] for r in data["rules"]}
        self.assertEqual(ids, {
            "cache-npm-without-lock", "npm-ci-without-lock", "deprecated-action-v3",
            "setup-python-no-version", "stdlib-in-requirements", "missing-timeout",
            "missing-gitignore", "missing-license",
        })
        for rule in data["rules"]:
            self.assertTrue(rule["fix"])
            self.assertIn(rule["severity"], ("error", "warning"))

    def test_lint_text_map_matches_lint_repo(self):
        wf = "jobs:\n  build:\n    steps:\n      - uses: actions/checkout@v3\n"
        root = self.make_repo(wf, requirements="sqlite3\n", extras=(".gitignore", "LICENSE"))
        disk = ci_lint.lint_repo(root)
        mem = ci_lint.lint_text_map({
            ".github/workflows/ci.yml": wf,
            "requirements.txt": "sqlite3\n",
            ".gitignore": "",
            "LICENSE": "",
        })
        self.assertEqual(disk, mem)

    def test_cli_json_and_exit_code(self):
        proc = subprocess.run([sys.executable, str(ROOT / "ci_lint.py"), ".", "--json", "--strict"],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["errors"], 0)


if __name__ == "__main__":
    unittest.main()
