# Repository Census

[![PyPI](https://img.shields.io/pypi/v/repo-census?logo=pypi&label=pypi)](https://pypi.org/project/repo-census/)
[![Docs Site](https://img.shields.io/badge/docs-site-blue?logo=github)](https://pup-pack.github.io/repo-census/)
[![Repo](https://img.shields.io/badge/repo-GitHub-black?logo=github)](https://github.com/pup-pack/repo-census)
[![Python 3.15](https://img.shields.io/badge/python-3.15%2B-blue?logo=python)](https://github.com/pup-pack/repo-census/blob/main/pyproject.toml)
[![uv managed](https://img.shields.io/badge/uv-managed-DE5FE9)](https://docs.astral.sh/uv/)
[![ty type checked](https://img.shields.io/badge/ty-type_checked-2F80ED)](https://docs.astral.sh/ty/)
[![Zensical docs](https://img.shields.io/badge/Zensical-docs-purple)](https://zensical.org/)
[![MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](https://github.com/pup-pack/repo-census/blob/main/LICENSE)

[![CI](https://github.com/pup-pack/repo-census/actions/workflows/ci-python-zensical.yml/badge.svg?branch=main)](https://github.com/pup-pack/repo-census/actions/workflows/ci-python-zensical.yml)
[![Docs-Deploy](https://github.com/pup-pack/repo-census/actions/workflows/deploy-zensical.yml/badge.svg?branch=main)](https://github.com/pup-pack/repo-census/actions/workflows/deploy-zensical.yml)
[![Pre-Release](https://github.com/pup-pack/repo-census/actions/workflows/pre-release.yml/badge.svg?branch=main)](https://github.com/pup-pack/repo-census/actions/workflows/pre-release.yml)
[![Release](https://github.com/pup-pack/repo-census/actions/workflows/release-pypi.yml/badge.svg)](https://github.com/pup-pack/repo-census/actions/workflows/release-pypi.yml)
[![Links](https://github.com/pup-pack/repo-census/actions/workflows/links.yml/badge.svg?branch=main)](https://github.com/pup-pack/repo-census/actions/workflows/links.yml)
[![Dependabot](https://img.shields.io/badge/Dependabot-enabled-brightgreen.svg)](https://github.com/pup-pack/repo-census/security)

<img
src="https://raw.githubusercontent.com/pup-pack/repo-census/main/docs/images/pup.png"
alt="pup logo"
width="110">

> Observe Git repositories and collect historical GitHub repository data.

Part of the PUP Pack (Professional Upkeep of Projects).

## Purpose

- Discover and observe local Git repositories.
- Collect repository activity, traffic statistics, and open pull requests.
- Preserve historical observations.
- Generate deterministic Markdown and JSON reports.
- Support periodic collection using GitHub Actions.
- Never clone or modify monitored repositories.

## Take a Census

```shell
# observe the current repository
uvx repo-census@latest

# discover and observe repositories recursively
uvx repo-census@latest --recursive

# specify a search root and save a report
uvx repo-census@latest --root C:\Repos --recursive --output census.md

# view available commands
uvx repo-census@latest --help

# show the version
uvx repo-census@latest --version
```

Local observation does not require GitHub authentication.

## Collect Historical Observations

Historical collection requires a GitHub token with repository read access.
GitHub traffic endpoints require additional repository permissions.

Set `GITHUB_TOKEN` before collecting:

```powershell
$env:GITHUB_TOKEN = "..."
uvx repo-census@latest collect
uvx repo-census@latest report --format markdown --output reports/census.md
```

Collection defaults to repositories owned by the authenticated GitHub user.
Provide a TOML configuration to include additional organizations:

```shell
uvx repo-census@latest collect --config census.toml
```

The default historical database is `data/census.sqlite3`.

## Example Data Collection

- Repository visibility, permissions, and latest push timestamps.
- Maintainer commits over 30-, 90-, and 365-day windows.
- Repository views and clone counts with observation timestamps.
- GitHub aggregate unique counts without summing daily unique values.
- Open pull request counts, Dependabot counts, and age of oldest open PR.
- Individual pull request titles, authors, and creation timestamps.
- Direct links to repositories and individual pull requests.
- Explicit reporting of partial collection runs and unavailable observations.

## Annotations

[.annotations/annotations.md](https://github.com/pup-pack/repo-census/blob/main/.annotations/annotations.md)

## Changelog

[CHANGELOG.md](https://github.com/pup-pack/repo-census/blob/main/CHANGELOG.md)

## Citation

[CITATION.cff](https://github.com/pup-pack/repo-census/blob/main/CITATION.cff)

## Contributing

[CONTRIBUTING.md](https://github.com/pup-pack/repo-census/blob/main/CONTRIBUTING.md)

## Documentation

- [Documentation](https://pup-pack.github.io/repo-census/)
- [Usage](https://pup-pack.github.io/repo-census/usage/)
- [Architecture](https://pup-pack.github.io/repo-census/architecture/)
- [API](https://pup-pack.github.io/repo-census/api/)
- [GitHub Repository](https://github.com/pup-pack/repo-census)

## License

[MIT](https://github.com/pup-pack/repo-census/blob/main/LICENSE)

## PUP Pack

This command-line tool is part of the
[Professional Upkeep of Projects (PUP) tools](https://github.com/pup-pack).
