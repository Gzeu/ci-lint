# Note de release — Gzeu/ci-lint

Bump sugerat din mesajele de commit: **patch** (major = schimbări incompatibile, minor = funcționalități noi, patch = corecții).
Tag sugerat: verifică local cu `git tag --sort=-v:refname | head -5` și alege următoarea versiune; dacă e primul release, începe cu v1.0.0.

## 🔧 Altele
- fișiere de bază + corecții CI
- cod, teste și CI pentru ci-lint
- Auditor static fără dependențe pentru workflow-uri GitHub Actions și igienă de repo (lockfile, acțiuni @v3, stdlib, timeout).

