# ci-lint

Auditor static, fără dependențe, pentru workflow-urile GitHub Actions și igiena unui repo. Prinde exact greșelile care blochează CI-ul pe repo-urile cu mai multe limbaje: `cache: npm` / `npm ci` fără lockfile, acțiuni `@v3` depreciate, `actions/setup-python` fără versiune, module stdlib în `requirements.txt`, job fără `timeout-minutes`, `.gitignore` sau `LICENSE` lipsă.

## Folosire

```bash
python ci_lint.py .            # afișează problemele; exit 1 la erori
python ci_lint.py . --strict   # exit 1 și la avertismente
python ci_lint.py . --json     # raport structurat pentru scripturi/CI
```

Se poate importa și din Python: `from ci_lint import lint_repo; issues = lint_repo(".")`.

## Reguli

| Regulă | Severitate | Descriere |
| --- | --- | --- |
| `cache-npm-without-lock` | error | `cache: npm` fără `package-lock.json` / `yarn.lock` / `pnpm-lock.yaml` |
| `npm-ci-without-lock` | error | `npm ci` fără lockfile |
| `deprecated-action-v3` | error | `actions/*@v3` rulează pe Node 16 depreciat |
| `setup-python-no-version` | error | `actions/setup-python` fără `python-version:` |
| `stdlib-in-requirements` | error | Modul Python standard pus în `requirements.txt` |
| `missing-timeout` | warning | Job-ul nu are `timeout-minutes` |
| `missing-gitignore` / `missing-license` | warning | Fișiere de bază absente |

Analiza e bazată pe reguli textuale (fără parser YAML), deci funcționează și pe workflow-uri cu expresii `${{ ... }}` pe care un parser strict le-ar respinge.

## Teste

```bash
python -m unittest discover -s tests -v
```

## Confidențialitate

Rulează complet local, fără rețea și fără a trimite fișierele tale nicăieri.

## Licență

MIT — vezi `LICENSE`.
