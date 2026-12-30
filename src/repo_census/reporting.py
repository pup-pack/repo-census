"""reporting.py - Deterministic census report generation."""

from datetime import datetime, timedelta
import json
import sqlite3
from typing import Any

from .persistence import CensusStore

# WHY: Short lists keep the start of the report easy to scan.
TOP_LIMIT = 10


def build_report(store: CensusStore) -> dict[str, Any]:
    """Build a deterministic census report from the given store."""
    run = store.connection.execute(
        "SELECT * FROM collection_runs WHERE status != 'running' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if run is None:
        raise ValueError("the census database has no completed collection runs")
    reference = datetime.fromisoformat(str(run["completed_at"]))
    owner_results = [
        dict(row)
        for row in store.connection.execute(
            "SELECT owner_login, status, repository_count, error "
            "FROM owner_collection_results WHERE run_id=? ORDER BY owner_login",
            (run["id"],),
        )
    ]
    repositories: list[dict[str, Any]] = []
    rows = store.connection.execute(
        """SELECT r.github_id, o.* FROM repositories r
        JOIN repository_observations o ON o.repository_id=r.github_id
        WHERE o.run_id=?
        ORDER BY r.owner_login COLLATE NOCASE, r.name COLLATE NOCASE""",
        (run["id"],),
    )
    for row in rows:
        repository_id = int(row["github_id"])
        commit_summary = _commit_summary(store.connection, repository_id, reference)
        traffic = {
            kind: _traffic_for_run(
                store.connection, repository_id, kind, int(run["id"])
            )
            for kind in ("views", "clones")
        }
        pull_requests = _pull_requests_for_run(
            store.connection, repository_id, int(run["id"]), reference
        )
        repositories.append(
            {
                "owner": row["owner_login"],
                "name": row["name"],
                "full_name": row["full_name"],
                "url": row["html_url"],
                "visibility": row["visibility"],
                "private": bool(row["is_private"]),
                "archived": bool(row["is_archived"]),
                "disabled": bool(row["is_disabled"]),
                "fork": bool(row["is_fork"]),
                "default_branch": row["default_branch"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "pushed_at": row["pushed_at"],
                "observed_at": row["observed_at"],
                "permission_role": row["permission_role"],
                "permissions": json.loads(row["permissions_json"])
                if row["permissions_json"]
                else None,
                "commit_collection": {
                    "status": row["commit_status"],
                    "error": row["commit_error"],
                },
                "maintainer_activity": commit_summary,
                "traffic": traffic,
                "open_pull_requests": pull_requests,
            }
        )
    open_pull_request_summary = [
        {
            "owner": repository["owner"],
            "repository": repository["name"],
            "full_name": repository["full_name"],
            "url": repository["url"],
            "total_open": repository["open_pull_requests"]["total_open"],
            "dependabot_open": repository["open_pull_requests"]["dependabot_open"],
            "oldest_open_age_days": repository["open_pull_requests"][
                "oldest_open_age_days"
            ],
        }
        for repository in repositories
        if (repository["open_pull_requests"].get("total_open") or 0) > 0
    ]
    open_pull_request_summary.sort(key=_pull_request_summary_sort_key)
    return {
        "generated_from_run": {
            "id": run["id"],
            "started_at": run["started_at"],
            "completed_at": run["completed_at"],
            "status": run["status"],
            "authenticated_login": run["authenticated_login"],
            "lookback_days": run["lookback_days"],
            "repo_pattern": run["repo_pattern"],
            "error": run["error"],
        },
        "summary": _build_summary(repositories),
        "owner_collection_results": owner_results,
        "open_pull_request_summary": open_pull_request_summary,
        "repositories": repositories,
    }


def _commit_summary(
    connection: sqlite3.Connection, repository_id: int, reference: datetime
) -> dict[str, Any]:
    last = connection.execute(
        "SELECT MAX(committed_at) AS value FROM maintainer_commits WHERE repository_id=?",
        (repository_id,),
    ).fetchone()["value"]
    counts: dict[str, int] = {}
    for days in (30, 90, 365):
        threshold = (
            (reference - timedelta(days=days)).isoformat().replace("+00:00", "Z")
        )
        counts[f"commits_{days}_days"] = int(
            connection.execute(
                "SELECT COUNT(*) AS value FROM maintainer_commits "
                "WHERE repository_id=? AND committed_at>=?",
                (repository_id, threshold),
            ).fetchone()["value"]
        )
    days_since = None
    if last:
        commit_time = datetime.fromisoformat(str(last))
        days_since = max(0, (reference - commit_time).days)
    return {"last_commit_at": last, "days_since_last_commit": days_since, **counts}


def _traffic_for_run(
    connection: sqlite3.Connection, repository_id: int, kind: str, run_id: int
) -> dict[str, Any]:
    row = connection.execute(
        "SELECT * FROM traffic_collection_results "
        "WHERE repository_id=? AND kind=? AND run_id=?",
        (repository_id, kind, run_id),
    ).fetchone()
    if row is None:
        return {"status": "not_collected"}
    days = [
        dict(day)
        for day in connection.execute(
            "SELECT traffic_at AS date, count, uniques FROM traffic_observations "
            "WHERE traffic_result_id=? ORDER BY traffic_at",
            (row["id"],),
        )
    ]
    return {
        "status": row["status"],
        "observed_at": row["observed_at"],
        "aggregate_count": row["aggregate_count"],
        "aggregate_uniques": row["aggregate_uniques"],
        "error": row["error"],
        "daily": days,
    }


def _pull_requests_for_run(
    connection: sqlite3.Connection,
    repository_id: int,
    run_id: int,
    reference: datetime,
) -> dict[str, Any]:
    row = connection.execute(
        "SELECT * FROM pull_request_collection_results "
        "WHERE repository_id=? AND run_id=?",
        (repository_id, run_id),
    ).fetchone()
    if row is None:
        return {
            "status": "not_collected",
            "observed_at": None,
            "total_open": None,
            "dependabot_open": None,
            "oldest_open_age_days": None,
            "error": None,
            "pull_requests": [],
        }
    pull_requests = [
        {
            "number": item["number"],
            "title": item["title"],
            "author": item["author_login"],
            "url": item["html_url"],
            "created_at": item["created_at"],
            "updated_at": item["updated_at"],
            "draft": bool(item["is_draft"]),
            "dependabot": bool(item["is_dependabot"]),
        }
        for item in connection.execute(
            "SELECT * FROM open_pull_request_observations "
            "WHERE pull_request_result_id=? ORDER BY number",
            (row["id"],),
        )
    ]
    oldest_age = None
    if pull_requests:
        oldest_created = min(
            datetime.fromisoformat(str(item["created_at"])) for item in pull_requests
        )
        oldest_age = max(0, (reference - oldest_created).days)
    return {
        "status": row["status"],
        "observed_at": row["observed_at"],
        "total_open": row["open_count"],
        "dependabot_open": (
            sum(1 for item in pull_requests if item["dependabot"])
            if row["status"] == "available"
            else None
        ),
        "oldest_open_age_days": oldest_age,
        "error": row["error"],
        "pull_requests": pull_requests,
    }


def _build_summary(repositories: list[dict[str, Any]]) -> dict[str, Any]:
    """Return key numbers and short ranked lists for the start of the report."""
    rows = [_summary_row(repository) for repository in repositories]
    owners = [
        {"owner": owner, **_totals([row for row in rows if row["owner"] == owner])}
        for owner in dict.fromkeys(row["owner"] for row in rows)
    ]
    owners.sort(key=lambda item: (-item["commits_30_days"], item["owner"].casefold()))
    return {
        "owner_count": len(owners),
        "totals": _totals(rows),
        "owners": owners,
        "other_pull_requests": _top(rows, "other_open", limit=None),
        "most_active": _top(rows, "commits_30_days"),
        "most_cloned": _top(rows, "clones"),
    }


def _summary_row(repository: dict[str, Any]) -> dict[str, Any]:
    """Return the values of one repository that the summary uses.

    A value is None when it was not observed, so it is never reported as zero.
    """
    pull_requests = repository["open_pull_requests"]
    others = [item for item in pull_requests["pull_requests"] if not item["dependabot"]]
    observed = pull_requests["total_open"] is not None
    traffic = repository["traffic"]
    return {
        "owner": repository["owner"],
        "full_name": repository["full_name"],
        "url": repository["url"],
        "commits_30_days": repository["maintainer_activity"]["commits_30_days"],
        "last_commit_at": repository["maintainer_activity"]["last_commit_at"],
        "total_open": pull_requests["total_open"],
        "other_open": len(others) if observed else None,
        "oldest_other_created_at": min(
            (item["created_at"] for item in others), default=None
        ),
        "views": traffic["views"].get("aggregate_count"),
        "clones": traffic["clones"].get("aggregate_count"),
        "unique_clones": traffic["clones"].get("aggregate_uniques"),
    }


def _totals(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Return totals and the number of repositories behind each one.

    OBS: Unique visitors and cloners are not added up. One person may appear in
         several repositories.
    """
    totals: dict[str, Any] = {
        "repositories": len(rows),
        "active_repositories": sum(1 for row in rows if row["commits_30_days"]),
        "commits_30_days": sum(row["commits_30_days"] for row in rows),
    }
    for key in ("total_open", "other_open", "views", "clones"):
        values = [row[key] for row in rows if row[key] is not None]
        totals[key] = sum(values) if values else None
        totals[f"{key}_observed"] = len(values)
    return totals


def _top(
    rows: list[dict[str, Any]], key: str, *, limit: int | None = TOP_LIMIT
) -> list[dict[str, Any]]:
    """Return the repositories with the highest nonzero values, highest first."""
    ranked = sorted(
        (row for row in rows if row[key]),
        key=lambda row: (-row[key], row["full_name"].casefold()),
    )
    return ranked[:limit]


def _pull_request_summary_sort_key(item: dict[str, Any]) -> tuple[int, int, str]:
    return (
        -int(item["dependabot_open"] > 0),
        -int(item["oldest_open_age_days"]),
        str(item["full_name"]).casefold(),
    )


def render_json(report: dict[str, Any]) -> str:
    """Render the census report as a JSON string."""
    return json.dumps(report, indent=2, sort_keys=True) + "\n"


def render_markdown(report: dict[str, Any]) -> str:
    """Render the census report as a Markdown string."""
    run = report["generated_from_run"]
    lines = [
        "# Repository Census",
        "",
        f"Collection run: {run['id']} ({run['status']})  ",
        f"Completed: {run['completed_at']}  ",
        f"Authenticated user: `{run['authenticated_login']}`",
        "",
        "Traffic unique values below are GitHub's aggregate values; daily unique values are not summed.",
        "",
    ]
    if run["repo_pattern"] is not None:
        lines[5:5] = [f"Repository pattern: `{run['repo_pattern']}`  "]
    lines.extend(_summary_lines(report["summary"]))
    summary = report["open_pull_request_summary"]
    lines.extend(["## Open Pull Request Summary", ""])
    if summary:
        lines.extend(
            [
                "| Repository | Open PRs | Dependabot | Oldest open PR |",
                "| --- | ---: | ---: | ---: |",
            ]
        )
        for item in summary:
            lines.append(
                f"| [{item['full_name']}]({item['url']}/pulls) | "
                f"{item['total_open']} | {item['dependabot_open']} | "
                f"{item['oldest_open_age_days']} days |"
            )
        lines.append("")
    else:
        lines.extend(["No open pull requests were observed in this run.", ""])
    owner_results = report["owner_collection_results"]
    failures = [item for item in owner_results if item["status"] != "successful"]
    if failures:
        lines.extend(["## Owner collection warnings", ""])
        for item in failures:
            lines.append(
                f"- `{item['owner_login']}`: {item['status']} — {item['error']}"
            )
        lines.append("")
    current_owner: str | None = None
    for repository in report["repositories"]:
        if repository["owner"] != current_owner:
            current_owner = repository["owner"]
            lines.extend([f"## {current_owner}", ""])
        flags = [
            flag
            for flag in ("private", "archived", "disabled", "fork")
            if repository[flag]
        ]
        suffix = f"; {', '.join(flags)}" if flags else ""
        lines.extend(
            [
                f"### [{repository['name']}]({repository['url']})",
                "",
                f"- Status: {repository['visibility']}{suffix}",
                f"- Permission: {repository['permission_role'] or 'not reported'}",
                f"- Pushed: {repository['pushed_at'] or 'never'}",
                _activity_line(repository["maintainer_activity"]),
                _traffic_line("Views", repository["traffic"]["views"]),
                _traffic_line("Clones", repository["traffic"]["clones"]),
                _pull_request_line(repository["open_pull_requests"]),
            ]
        )
        pull_requests = repository["open_pull_requests"]["pull_requests"]
        if pull_requests:
            lines.extend(["", "#### Open pull requests", ""])
            for item in pull_requests:
                flags = []
                if item["draft"]:
                    flags.append("draft")
                if item["dependabot"]:
                    flags.append("Dependabot")
                suffix = f"; {', '.join(flags)}" if flags else ""
                author = item["author"] or "unknown author"
                lines.append(
                    f"- [#{item['number']}: {item['title']}]({item['url']}) — "
                    f"{author}; created {item['created_at']}{suffix}"
                )
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _summary_lines(summary: dict[str, Any]) -> list[str]:
    """Render the key numbers, section links, and short lists."""
    totals = summary["totals"]
    numbers = ("commits_30_days", "total_open", "clones", "views")
    details = [
        f"{summary['owner_count']} owners",
        f"in {totals['active_repositories']} repositories",
        f"{_number(totals['other_open'])} not from Dependabot",
        _coverage(totals, "clones"),
        _coverage(totals, "views"),
    ]
    lines = [
        "## Summary",
        "",
        "| Repositories | Commits, 30 days | Open pull requests | Recent clones | Recent views |",
        "| :---: | :---: | :---: | :---: | :---: |",
        f"| **{_number(totals['repositories'])}** | "
        + " | ".join(f"**{_number(totals[key])}**" for key in numbers)
        + " |",
        f"| {' | '.join(details)} |",
        "",
        (
            "Go to: [Pull Requests Not from Dependabot](#pull-requests-not-from-dependabot)"
            " · [Most Active Repositories](#most-active-repositories)"
            " · [Most Cloned Repositories](#most-cloned-repositories)"
            " · [Owners](#owners)"
            " · [Open Pull Request Summary](#open-pull-request-summary)"
        ),
        "",
        "### Pull Requests Not from Dependabot",
        "",
    ]
    lines += _table(
        ("Repository", "Pull requests", "Oldest"),
        [
            (
                f"[{row['full_name']}]({row['url']}/pulls)",
                _number(row["other_open"]),
                row["oldest_other_created_at"][:10],
            )
            for row in summary["other_pull_requests"]
        ],
    )
    lines += ["### Most Active Repositories", ""]
    lines += _table(
        ("Repository", "Commits, 30 days", "Latest"),
        [
            (
                f"[{row['full_name']}]({row['url']})",
                _number(row["commits_30_days"]),
                row["last_commit_at"][:10],
            )
            for row in summary["most_active"]
        ],
    )
    lines += [
        "### Most Cloned Repositories",
        "",
        "Clones include automated workflows, such as builds that download a repository.",
        "",
    ]
    lines += _table(
        ("Repository", "Clones", "Unique"),
        [
            (
                f"[{row['full_name']}]({row['url']})",
                _number(row["clones"]),
                _number(row["unique_clones"]),
            )
            for row in summary["most_cloned"]
        ],
    )
    lines += ["### Owners", "", "Select an owner to go to its repositories.", ""]
    lines += _table(
        ("Owner", "Repositories", "Commits, 30 days", "Open pull requests", "Clones"),
        [
            (
                f"[{row['owner']}](#{row['owner'].lower()})",
                _number(row["repositories"]),
                _number(row["commits_30_days"]),
                _number(row["total_open"]),
                _number(row["clones"]),
            )
            for row in summary["owners"]
        ],
    )
    return lines


def _table(header: tuple[str, ...], rows: list[tuple[str, ...]]) -> list[str]:
    """Render a table with a text column followed by number columns."""
    if not rows:
        return ["None observed in this run.", ""]
    divider = ("---", *("---:" for _ in header[1:]))
    return [*(f"| {' | '.join(row)} |" for row in (header, divider, *rows)), ""]


def _number(value: int | None) -> str:
    return "not observed" if value is None else f"{value:,}"


def _coverage(totals: dict[str, Any], key: str) -> str:
    return f"from {totals[f'{key}_observed']:,} repositories"


def _activity_line(activity: dict[str, Any]) -> str:
    return (
        f"- Maintainer commits: {activity['commits_30_days']} / "
        f"{activity['commits_90_days']} / {activity['commits_365_days']} "
        f"(30 / 90 / 365 days); latest: {activity['last_commit_at'] or 'none observed'}"
    )


def _traffic_line(label: str, traffic: dict[str, Any]) -> str:
    if traffic["status"] != "available":
        detail = f" — {traffic.get('error')}" if traffic.get("error") else ""
        return f"- {label}: {traffic['status']}{detail}"
    return (
        f"- {label}: {traffic['aggregate_count']} total, "
        f"{traffic['aggregate_uniques']} unique (GitHub aggregate; observed {traffic['observed_at']})"
    )


def _pull_request_line(result: dict[str, Any]) -> str:
    if result["status"] != "available":
        detail = f" — {result['error']}" if result.get("error") else ""
        return f"- Open pull requests: {result['status']}{detail}"
    if result["total_open"] == 0:
        return "- Open pull requests: 0"
    return (
        f"- Open pull requests: {result['total_open']} total; "
        f"{result['dependabot_open']} Dependabot; oldest: "
        f"{result['oldest_open_age_days']} days"
    )
