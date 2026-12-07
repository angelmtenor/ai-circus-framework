# 01 — Python projects done right - Lab

Source: AI Open Training, module 01-python-tooling (v1.0.0): https://github.com/angelmtenor/ai-open-training/blob/v1.0.0/modules/01-python-tooling/README.md

```bash
git switch -c feat/risk-column
git commit -am "feat: show risk band in health command"
git switch main && git merge feat/risk-column
```

**Commit messages.** The `feat:` prefix above is a [Conventional Commit](https://www.conventionalcommits.org/):
a type (`feat`, `fix`, `docs`, `test`, `refactor`…), a colon, then what the change does. The history
then reads like a list of features and fixes, and writing release notes from it is easy.

**Versions and releases.** When the project is ready to share, give it a version and a tag. Use
[Semantic Versioning](https://semver.org/): `MAJOR.MINOR.PATCH`. A fix bumps PATCH, a new feature
bumps MINOR, and a change that breaks the people who use your project bumps MAJOR. Before 1.0.0,
anything may still change. Write what changed for people, not for git, in a `CHANGELOG.md`:

```markdown
