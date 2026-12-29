# Release notes — Gzeu/ci-lint

Suggested bump from commit messages: **patch** (major = breaking changes, minor = new features, patch = fixes).
Suggested tag: check locally with `git tag --sort=-v:refname | head -5` and choose the next version; for a first release start with v1.0.0.

## Changes
- Base files and CI fixes
- Code, tests and CI for ci-lint
- Zero-dependency static auditor for GitHub Actions workflows and repo hygiene (lockfiles, @v3 actions, stdlib, timeouts).
