/* ci-lint browser engine — mirrors ci_lint.py using the same rules.json definitions.
   Pure, deterministic, zero dependencies. */
(function (root) {
  "use strict";

  const FALLBACK = {
    lockfiles: ["package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml"],
    deprecated_v3_actions: [
      "actions/checkout", "actions/setup-node", "actions/setup-python",
      "actions/upload-artifact", "actions/download-artifact", "actions/cache",
      "actions/setup-go", "actions/setup-java", "actions/cache/restore", "actions/cache/save",
    ],
    stdlib_packages: ["sqlite3", "os", "sys", "typing", "datetime", "json", "re", "math", "pathlib", "subprocess", "urllib", "hashlib", "socket", "threading", "asyncio", "unittest", "logging", "csv", "io", "time", "random", "collections", "functools", "itertools", "enum", "dataclasses", "argparse", "shutil", "tempfile", "glob", "stat", "queue", "concurrent", "secrets", "base64", "zipfile", "tarfile", "gzip", "hmac", "uuid", "venv", "warnings", "weakref", "xml", "http", "html", "email", "decimal", "fractions", "difflib", "copy", "pickle", "platform", "pprint", "signal", "string", "timeit", "traceback", "inspect", "importlib", "contextlib", "configparser", "fnmatch", "heapq", "ipaddress", "mimetypes", "multiprocessing", "operator", "shlex", "textwrap"],
    rules: [
      { id: "cache-npm-without-lock", severity: "error", title: "Cache npm without a lockfile", fix: "Remove `cache: npm` or commit package-lock.json / yarn.lock / pnpm-lock.yaml." },
      { id: "npm-ci-without-lock", severity: "error", title: "npm ci without a lockfile", fix: "Use `npm install`, or commit a lockfile and keep `npm ci`." },
      { id: "deprecated-action-v3", severity: "error", title: "Deprecated actions/*@v3", fix: "Upgrade to @v4 or newer (v3 runs on deprecated Node 16)." },
      { id: "setup-python-no-version", severity: "error", title: "setup-python without python-version", fix: "Add `python-version: \"3.12\"` under the `with:` block." },
      { id: "stdlib-in-requirements", severity: "error", title: "Python stdlib in requirements.txt", fix: "Remove the module from requirements.txt — pip cannot install it." },
      { id: "missing-timeout", severity: "warning", title: "Job has no timeout-minutes", fix: "Add `timeout-minutes: 10` to prevent stuck jobs." },
      { id: "missing-gitignore", severity: "warning", title: "Missing .gitignore", fix: "Add .gitignore so .env, caches and build output stay out of commits." },
      { id: "missing-license", severity: "warning", title: "Missing LICENSE", fix: "Add a LICENSE file (MIT, Apache-2.0, etc.)." },
    ],
  };

  let rules = FALLBACK;

  async function initRules() {
    try {
      const res = await fetch("./rules.json", { cache: "no-cache" });
      if (res.ok) rules = await res.json();
    } catch (e) { /* file:// fallback uses FALLBACK */ }
    return rules;
  }

  function meta(ruleId) {
    return (rules.rules || []).find((r) => r.id === ruleId) || { severity: "error", fix: "" };
  }
  function issue(path, line, rule, message) {
    const m = meta(rule);
    return { path, line, rule, severity: m.severity, message, fix: m.fix, title: m.title || rule };
  }
  function add(out, path, line, rule, message) { out.push(issue(path, line, rule, message)); }

  function checkWorkflow(text, rel, hasLock, out) {
    const lines = text.split(/\r?\n/);
    if (!/^\s*timeout-minutes\s*:/m.test(text)) {
      add(out, rel, 1, "missing-timeout", "Set `timeout-minutes` on the job so a stuck step cannot run for hours.");
    }
    let setupPythonLine = null;
    lines.forEach((raw, i) => {
      const lineNo = i + 1;
      const s = raw.trim();
      if (s.startsWith("#")) return;
      const used = s.match(/uses:\s*([A-Za-z0-9_./-]+)@(v[0-9]+|[0-9a-f]{40})/);
      if (used) {
        if (rules.deprecated_v3_actions.includes(used[1]) && used[2] === "v3") {
          add(out, rel, lineNo, "deprecated-action-v3",
            used[1] + "@v3 targets deprecated Node 16; upgrade to @v4 or newer.");
        }
        if (used[1] === "actions/setup-python") setupPythonLine = lineNo;
      }
      if (/cache:\s*['"]?npm['"]?\s*$/.test(s) && !hasLock) {
        add(out, rel, lineNo, "cache-npm-without-lock",
          "`cache: npm` fails without package-lock.json / yarn.lock / pnpm-lock.yaml.");
      }
      if (/(^|\s)npm ci(\s|$)/.test(s) && !hasLock) {
        add(out, rel, lineNo, "npm-ci-without-lock",
          "`npm ci` requires a lockfile; use `npm install` or commit the lockfile.");
      }
    });
    if (setupPythonLine !== null) {
      const window = lines.slice(setupPythonLine - 1, setupPythonLine + 3).join("\n");
      if (!/python-version\s*:/.test(window)) {
        add(out, rel, setupPythonLine, "setup-python-no-version",
          "actions/setup-python without `python-version:` fails on GitHub runners.");
      }
    }
  }

  function checkRequirements(text, rel, out) {
    const stdlib = new Set(rules.stdlib_packages);
    text.split(/\r?\n/).forEach((raw, i) => {
      const line = raw.trim();
      if (!line || line.startsWith("#") || line.startsWith("-")) return;
      const name = line.split(/[=<>~!;\[\s]/)[0].trim().toLowerCase();
      if (stdlib.has(name)) {
        add(out, rel, i + 1, "stdlib-in-requirements",
          "`" + name + "` is part of the Python standard library; remove it from requirements.txt.");
      }
    });
  }

  function lintFiles(files, hasLock) {
    const names = new Set(Object.keys(files));
    const lock = hasLock === undefined ? rules.lockfiles.some((l) => names.has(l)) : !!hasLock;
    const out = [];
    for (const rel of Array.from(names).sort()) {
      const text = files[rel] || "";
      if (/^\.github\/workflows\/[^/]+\.ya?ml$/.test(rel)) checkWorkflow(text, rel, lock, out);
      else if (rel === "requirements.txt") checkRequirements(text, rel, out);
    }
    if (!names.has(".gitignore")) {
      add(out, ".gitignore", 1, "missing-gitignore",
        "Add .gitignore to keep .env, caches and build output out of commits.");
    }
    if (!names.has("LICENSE")) {
      add(out, "LICENSE", 1, "missing-license", "Add a LICENSE file for a public repository.");
    }
    return out.sort((a, b) => a.path.localeCompare(b.path) || a.line - b.line || a.rule.localeCompare(b.rule));
  }

  root.CILint = { initRules, lintFiles, getRules: () => rules };
})(typeof globalThis !== "undefined" ? globalThis : this);
