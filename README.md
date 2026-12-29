# ci-lint

[![CI](https://github.com/Gzeu/ci-lint/actions/workflows/ci.yml/badge.svg)](https://github.com/Gzeu/ci-lint/actions)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776ab)](https://www.python.org/)
[![Dependencies: stdlib only](https://img.shields.io/badge/Dependencies-stdlib%20only-059669)](#quick-start)
[![License: MIT](https://img.shields.io/badge/License-MIT-4f46e5)](LICENSE)

**Catch CI failures before GitHub does.** A zero-dependency Python linter for GitHub Actions workflows and repository hygiene, plus an interactive browser linter that runs the exact same rules.

![Interactive linter](assets/screenshot-desktop.png)

## Quick start

```bash
python ci_lint.py .            # human-readable report, exit 1 on errors
python ci_lint.py . --strict   # fail on warnings too
python ci_lint.py . --json     # machine-readable report
```

The browser linter is a standalone page: open `index.html` locally, or enable GitHub Pages on `main` to serve it at `https://gzeu.github.io/ci-lint/`.

Python 3.9+, standard library only. Keep `ci_lint.py` and `rules.json` together.

## Rules

All rule metadata, lockfile names, deprecated action versions and Python stdlib module names live in a single **`rules.json`**, shared by the Python CLI and `assets/ci-lint-engine.js`.

| Rule | Severity | Checks |
| --- | --- | --- |
| `cache-npm-without-lock` | error | `cache: npm` without `package-lock.json` / `yarn.lock` / `pnpm-lock.yaml` |
| `npm-ci-without-lock` | error | `npm ci` without a lockfile |
| `deprecated-action-v3` | error | `actions/*@v3` (deprecated Node 16) |
| `setup-python-no-version` | error | `actions/setup-python` without `python-version:` |
| `stdlib-in-requirements` | error | Python stdlib module listed in `requirements.txt` |
| `missing-timeout` | warning | Job missing `timeout-minutes` |
| `missing-gitignore` | warning | Missing `.gitignore` |
| `missing-license` | warning | Missing `LICENSE` |

Checks use targeted line patterns instead of a strict YAML parser, so workflows containing `${{ ... }}` expressions are handled cleanly.

## Python API

```python
from ci_lint import lint_repo, lint_text_map

issues = lint_repo(".")                     # inspect a directory
issues = lint_text_map({"requirements.txt": "sqlite3\n"})  # pure in-memory check
```

Each issue is a dict with `path`, `line`, `rule`, `severity`, `message` and `fix`.

## Screenshots

Captured from the interactive browser linter with the broken-workflow example loaded.

| Desktop | Mobile |
| --- | --- |
| ![Desktop linter](assets/screenshot-desktop.png) | ![Mobile linter](assets/screenshot-mobile.png) |

## Testing

```bash
python -m unittest discover -s tests -v
python ci_lint.py . --strict
```

## Privacy

Both the CLI and the browser linter run entirely locally. The browser demo fetches `rules.json` from the same static host and sends nothing anywhere.

## License

MIT — see [LICENSE](LICENSE).
