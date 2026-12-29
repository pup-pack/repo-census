"""observe.py - Read-only observations of local Git repositories."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

from pup_core.base.errors import PupCoreError
from pup_core.inspect.discover import (
    RepositoryDiscovery,
    detect_git_repository,
    discover_repositories,
)
from pup_core.inspect.git import inspect_github_origin
from pup_core.paths.traverse import PathIssue

from .models import utc_text

__all__ = ["observe_repositories", "render_markdown"]


def observe_repositories(
    root: Path | None = None, *, recursive: bool = False
) -> dict[str, Any]:
    """Observe verified local working trees without modifying them."""
    start = Path.cwd() if root is None else root.expanduser().absolute()
    discovery = discover_repositories(start) if recursive else _discover_one(start)

    repositories: list[dict[str, Any]] = []
    errors: list[PathIssue] = []

    for repository in discovery.repositories:
        try:
            owner, name = inspect_github_origin(repository.root)
            github_repository = f"{owner}/{name}" if owner and name else None
            github_url = (
                f"https://github.com/{quote(owner, safe='')}/{quote(name, safe='')}"
                if github_repository
                else None
            )
            repositories.append(
                {
                    "root": str(repository.root),
                    "is_worktree": repository.is_worktree,
                    "github_repository": github_repository,
                    "github_url": github_url,
                }
            )
        except (PupCoreError, OSError, ValueError) as exc:
            errors.append(PathIssue(repository.root, str(exc)))

    github_count = sum(item["github_repository"] is not None for item in repositories)

    return {
        "root": str(discovery.root),
        "recursive": recursive,
        "observed_at": utc_text(datetime.now(UTC)),
        "github_api": "not_collected",
        "summary": {
            "repositories_found": len(discovery.repositories),
            "repositories_observed": len(repositories),
            "github_origins_observed": github_count,
            "github_origins_not_observed": len(repositories) - github_count,
            "worktrees": sum(item["is_worktree"] for item in repositories),
            "discovery_errors": len(discovery.errors),
            "inspection_errors": len(errors),
            "linked_entries_skipped": len(discovery.skipped),
        },
        "repositories": repositories,
        "discovery_errors": [_issue(item) for item in discovery.errors],
        "inspection_errors": [_issue(item) for item in errors],
        "skipped": [_issue(item) for item in discovery.skipped],
    }


def _discover_one(root: Path) -> RepositoryDiscovery:
    """Use the same structured discovery result for single-repository mode."""
    try:
        repository = detect_git_repository(root)
    except (PupCoreError, OSError, ValueError) as exc:
        return RepositoryDiscovery(root, (), (PathIssue(root, str(exc)),), ())

    return RepositoryDiscovery(repository.root, (repository,), (), ())


def _issue(issue: PathIssue) -> dict[str, str]:
    """Convert a core path issue into a report record."""
    return {"path": str(issue.path), "reason": issue.reason}


def _table_cell(value: str) -> str:
    """Keep paths and repository names inside one Markdown table cell."""
    return value.replace("|", r"\|").replace("\r", " ").replace("\n", " ")


def render_markdown(report: dict[str, Any]) -> str:
    """Render the current local census as a consolidated Markdown report."""
    mode = "recursive" if report["recursive"] else "single repository"
    lines = [
        "# Repository Census",
        "",
        f"Search root: `{report['root']}`",
        f"Mode: {mode}",
        f"Observed at: {report['observed_at']}",
        "",
        "## Summary",
        "",
    ]

    for name, count in report["summary"].items():
        lines.append(f"- {name.replace('_', ' ').capitalize()}: {count}")

    lines.extend(
        [
            "",
            "GitHub origins are read from local Git configuration.",
            "Remote availability and workflow health are not checked.",
            "",
            "## Repositories",
            "",
            "| Working tree | GitHub repository | Linked worktree |",
            "| --- | --- | --- |",
        ]
    )

    for item in report["repositories"]:
        github = "not observed"
        if item["github_url"]:
            github = f"[{_table_cell(item['github_repository'])}]({item['github_url']})"
        worktree = "yes" if item["is_worktree"] else "no"
        lines.append(f"| {_table_cell(item['root'])} | {github} | {worktree} |")

    for heading, key in (
        ("Discovery errors", "discovery_errors"),
        ("Inspection errors", "inspection_errors"),
        ("Skipped links", "skipped"),
    ):
        if report[key]:
            lines.extend(["", f"## {heading}", ""])
            for issue in report[key]:
                lines.append(f"- `{issue['path']}`: {issue['reason']}")

    return "\n".join(lines).rstrip() + "\n"
