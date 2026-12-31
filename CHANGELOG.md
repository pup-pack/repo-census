# Changelog

<!-- markdownlint-disable MD013 (long line) -->
<!-- markdownlint-disable MD024 (repeated sections) -->

All notable changes to this project will be documented in this file.

The format is based on **[Keep a Changelog](https://keepachangelog.com/en/1.1.0/)**
and this project adheres to **[Semantic Versioning](https://semver.org/spec/v2.0.0.html)**.

---

## [Unreleased]

### Changed

- Streamlined CHANGELOG.md.

---

## [0.3.0] - 2026-12-30

### Added

- `--version` option.

### Changed

- Updated to pup-core v0.7.2.
- Corrected README.md, docs/index.md, docs/usage.md, and docs/architecture.md.
- Expanded CONTRIBUTING.md and linked it from README.md.
- Updated `sit.ps1` and `sit.sh` to stop on type errors.

### Fixed

- `collect` explains a configuration file with the wrong structure
  instead of showing a traceback.
- `report` explains a missing or empty census database instead of showing a traceback,
  and no longer creates an empty database.
- sbom action provides inspectable artifacts

---

## [0.2.0] - 2026-12-29

### Added

- Reports start with a summary: key numbers, pull requests not from Dependabot,
  the most active and most cloned repositories, and totals for each owner.
  JSON reports include the same data under `summary`.

---

## [0.1.2] - 2026-12-29

### Fixed

- A run limited with `--owner` or `--repo-pattern` no longer causes later full runs
  to skip commits in the other repositories.
- After an owner is added, the next full run uses the full lookback.

---

## [0.1.1] - 2026-12-29

### Fixed

- Maintainer commits include those made with GitHub's `ID+login` noreply email address.
  GitHub's `author` filter left them out. The next collection adds the missing commits
  since the last successful run.
- A repository with pull requests turned off in its settings no longer makes a run partial.
  The report gives the reason.

---

## [0.1.0] - 2026-12-29

### Added

- Initial release.

---

## Notes on Versioning and Releases

- We use **SemVer**:
  - **MAJOR** - breaking changes
  - **MINOR** - backward-compatible additions
  - **PATCH** - fixes, documentation, tooling
- Versions are driven by git tags.
- Tag `vX.Y.Z` to release.

## Release Procedure

Follow these steps when creating a new release.

### Task 1. Update release metadata

1. Update `CITATION.cff`: change `version` and `date-released`
2. Update `CHANGELOG.md`: move from unreleased, add entry, update links
3. Update `pyproject.toml`: update `[tool.hatch.version] fallback-version`

### Task 2. Set Up & Validate

NOTE: These commands will update key project support
files to those maintained by the PUP pack projects
and get the project situated for pushing or releasing.
Informational and suppressed security findings are fine.
To run steps one at a time,
see [CONTRIBUTING.md](./CONTRIBUTING.md).

```shell
# Optional - helps with frequent uvx calls.
$env:GITHUB_TOKEN = gh auth token

# Update supporting files.
uvx pup-up@latest --write

# Get project situated for pushing.
uvx pup-sit@latest

# Test the CUSTOM built package.
uvx --from (Get-Item dist/*.whl).FullName repo-census --version
```

If `pup-sit` stops, fix the problem it shows and run it again.
Optional: Check the docs (CTRL+C to quit).

```shell
uv run python -m zensical serve
```

### Task 3. Commit, push, tag

```shell
git add .
git commit -m "Prepare X.Y.Z"
git push -u origin main
```

Verify actions run on GitHub. After success
the following commands are the equivalent of:

```shell
# git tag vX.Y.Z -m "X.Y.Z"
# git push origin vX.Y.Z
```

```shell
uvx pup-check@latest
if ($LASTEXITCODE -ne 0) { throw "Repository validation failed" }

$version = uv run --no-sync python -c "import tomllib; print(tomllib.load(open('pyproject.toml', 'rb'))['tool']['hatch']['version']['fallback-version'])"
if ($LASTEXITCODE -ne 0 -or -not $version) { throw "Cannot read project version" }

$tag = "v$version"

git tag -a $tag -m $version
if ($LASTEXITCODE -ne 0) { throw "Tag creation failed" }

git push origin $tag
```

### Task 4. Verify Publication

Verify that the GitHub Release and PyPI publication succeeded.
Confirm that PyPI serves the new version.

```shell
uvx repo-census@latest --version
```

## Delete an Incorrect Tag (Only As Needed)

Use only to correct an erroneous tag, not to retry a failed workflow.
Do not reuse versions already published to PyPI or archived by Zenodo.
Do not delete a tag after its version is on PyPI.
Release a new version instead.

```shell
git tag -d vX.Y.Z
git push origin :refs/tags/vX.Y.Z
```

## Links

[Unreleased]: https://github.com/pup-pack/repo-census/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/pup-pack/repo-census/releases/tag/v0.3.0
[0.2.0]: https://github.com/pup-pack/repo-census/releases/tag/v0.2.0
[0.1.2]: https://github.com/pup-pack/repo-census/releases/tag/v0.1.2
[0.1.1]: https://github.com/pup-pack/repo-census/releases/tag/v0.1.1
[0.1.0]: https://github.com/pup-pack/repo-census/releases/tag/v0.1.0

<!-- markdownlint-enable MD013 (long line) -->
<!-- markdownlint-enable MD024 (repeated sections) --> -->
