"""collector.py - Orchestrate a complete repository census."""

from collections.abc import Callable, Iterator, Sequence
from datetime import UTC, datetime, timedelta
from fnmatch import fnmatchcase
from typing import Protocol

import httpx

from .github import GitHubError
from .models import Commit, PullRequestResult, Repository, TrafficResult, utc_text
from .persistence import CensusStore


class GitHubReader(Protocol):
    """Protocol for GitHub API reader."""

    def verify_identity(self) -> str:
        """Verify and return the authenticated GitHub account."""

    def configured_owners(self) -> tuple[str, ...]:
        """Return the configured repository owners."""

    def repositories_for_owner(self, owner: str) -> list[Repository]:
        """List repositories for the given owner."""

    def commits(self, repository: Repository, *, since: datetime) -> Iterator[Commit]:
        """List commits for the given repository since the specified date."""

    def traffic(self, repository: Repository, kind: str) -> TrafficResult:
        """Get traffic statistics for the given repository and kind."""

    def open_pull_requests(self, repository: Repository) -> PullRequestResult:
        """List open pull requests for the given repository."""


class Collector:
    """Orchestrate a complete repository census."""

    def __init__(
        self,
        github: GitHubReader,
        store: CensusStore,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        """Initialize the repository census collector."""
        self.github = github
        self.store = store
        self.clock = clock

    def collect(
        self,
        *,
        lookback_days: int = 365,
        owners: Sequence[str] | None = None,
        repo_pattern: str | None = None,
    ) -> int:
        """Collect repository census data."""
        login = self.github.verify_identity()

        if owners is None:
            owners = self.github.configured_owners()

        started = self.clock()
        run_id = self.store.start_run(
            utc_text(started), login, lookback_days, repo_pattern
        )
        baseline = self.store.last_successful_started_at(
            owners or self.github.configured_owners()
        )
        since = started - timedelta(days=lookback_days)
        if baseline is not None:
            since = max(since, baseline - timedelta(days=1))
        partial = False
        try:
            for owner in owners or self.github.configured_owners():
                try:
                    repositories = self.github.repositories_for_owner(owner)
                except (
                    GitHubError,
                    httpx.HTTPError,
                    KeyError,
                    TypeError,
                    ValueError,
                ) as exc:
                    partial = True
                    with self.store.transaction():
                        self.store.record_owner(run_id, owner, "error", error=str(exc))
                    continue
                if repo_pattern is not None:
                    repositories = [
                        repository
                        for repository in repositories
                        if fnmatchcase(repository.name, repo_pattern)
                    ]
                with self.store.transaction():
                    self.store.record_owner(
                        run_id, owner, "successful", len(repositories)
                    )
                for repository in repositories:
                    observed_at = utc_text(self.clock())
                    with self.store.transaction():
                        self.store.record_repository(run_id, observed_at, repository)
                    try:
                        commits = self.github.commits(repository, since=since)
                        with self.store.transaction():
                            self.store.record_commits(
                                run_id, repository.github_id, commits
                            )
                            self.store.set_commit_result(
                                run_id, repository.github_id, "available"
                            )
                    except (
                        GitHubError,
                        httpx.HTTPError,
                        KeyError,
                        TypeError,
                        ValueError,
                    ) as exc:
                        partial = True
                        with self.store.transaction():
                            self.store.set_commit_result(
                                run_id, repository.github_id, "error", str(exc)
                            )
                    try:
                        pull_requests = self.github.open_pull_requests(repository)
                    except (
                        GitHubError,
                        httpx.HTTPError,
                        KeyError,
                        TypeError,
                        ValueError,
                    ) as exc:
                        pull_requests = PullRequestResult("error", error=str(exc))
                    # WHY: Pull requests that the owner turned off are not a failure.
                    if (
                        pull_requests.status != "available"
                        and repository.has_pull_requests
                    ):
                        partial = True
                    with self.store.transaction():
                        self.store.record_pull_requests(
                            run_id, repository, observed_at, pull_requests
                        )
                    for kind in ("views", "clones"):
                        result = self.github.traffic(repository, kind)
                        if result.status == "error":
                            partial = True
                        with self.store.transaction():
                            self.store.record_traffic(
                                run_id, repository.github_id, kind, observed_at, result
                            )
            self.store.finish_run(
                run_id, utc_text(self.clock()), "partial" if partial else "successful"
            )
        except Exception as exc:
            self.store.finish_run(run_id, utc_text(self.clock()), "failed", str(exc))
            raise
        return run_id
