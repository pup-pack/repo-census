"""cli.py -Command-line interface for repository census."""

import argparse
from importlib.metadata import version
import os
from pathlib import Path
import sys
from typing import TextIO

import httpx

from .collector import Collector
from .constants import load_config
from .github import GitHubClient, GitHubError
from .observe import observe_repositories
from .observe import render_markdown as render_local_markdown
from .persistence import CensusStore
from .reporting import build_report, render_json, render_markdown


def parser() -> argparse.ArgumentParser:
    """Build the census argument parser."""
    result = argparse.ArgumentParser(
        prog="repo-census",
        description="Observe Git repositories and collect historical GitHub census data.",
    )

    result.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version('repo-census')}",
    )
    result.add_argument(
        "--root",
        type=Path,
        help=(
            "Repository root (defaults to the nearest enclosing Git repository). "
            "With --recursive, defaults to the current directory."
        ),
    )
    result.add_argument(
        "--recursive",
        action="store_true",
        help="Discover and observe Git repositories recursively.",
    )
    result.add_argument(
        "--format",
        dest="observation_format",
        choices=("markdown", "json"),
        help="Local observation report format (default: markdown).",
    )
    result.add_argument(
        "--output",
        dest="observation_output",
        type=Path,
        help="Write the local observation report to this path.",
    )

    commands = result.add_subparsers(dest="command")

    collect = commands.add_parser("collect", help="collect a read-only GitHub census")
    collect.add_argument(
        "--config",
        type=Path,
        help="TOML census configuration.",
    )
    collect.add_argument("--database", type=Path, default=Path("data/census.sqlite3"))
    collect.add_argument("--lookback-days", type=int, default=365)
    collect.add_argument(
        "--repo-pattern",
        help="collect repositories whose names match this shell-style pattern",
    )
    collect.add_argument(
        "--owner",
        action="append",
        help="collect only a configured owner; repeat for multiple owners",
    )

    report = commands.add_parser("report", help="render the collected census")
    report.add_argument("--database", type=Path, default=Path("data/census.sqlite3"))
    report.add_argument("--format", choices=("markdown", "json"), default="markdown")
    report.add_argument("--output", type=Path)

    return result


def main(argv: list[str] | None = None, *, stdout: TextIO = sys.stdout) -> int:
    """Run local observation or the existing historical census commands."""
    cli = parser()
    args = cli.parse_args(argv)

    if args.command is None:
        return _observe(args, stdout)

    if (
        args.root is not None
        or args.recursive
        or args.observation_format is not None
        or args.observation_output is not None
    ):
        cli.error("local observation options require no subcommand")

    if args.command == "collect":
        return _collect(args, cli, stdout)

    # WHY: Opening a missing database would create an empty one.
    if not args.database.is_file():
        print(
            f"error: census database not found: {args.database} "
            "(run repo-census collect first)",
            file=sys.stderr,
        )
        return 1

    try:
        with CensusStore(args.database) as store:
            report = build_report(store)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    rendered = render_json(report) if args.format == "json" else render_markdown(report)
    _write_report(rendered, args.output, stdout)
    return 0


def _observe(args: argparse.Namespace, stdout: TextIO) -> int:
    """Observe local repositories and report discovery and inspection results."""
    report = observe_repositories(root=args.root, recursive=args.recursive)
    rendered = (
        render_json(report)
        if args.observation_format == "json"
        else render_local_markdown(report)
    )
    _write_report(rendered, args.observation_output, stdout)

    summary = report["summary"]
    if (
        not summary["repositories_found"]
        or summary["discovery_errors"]
        or summary["inspection_errors"]
    ):
        return 1

    return 0


def _collect(
    args: argparse.Namespace, cli: argparse.ArgumentParser, stdout: TextIO
) -> int:
    """Run the existing historical GitHub census."""
    if args.lookback_days < 1:
        cli.error("--lookback-days must be positive")

    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("error: GITHUB_TOKEN is required", file=sys.stderr)
        return 2

    try:
        config = load_config(args.config)
    except (OSError, TypeError, ValueError) as exc:
        cli.error(str(exc))

    with GitHubClient(token, config=config) as github:
        try:
            allowed = {owner.casefold(): owner for owner in github.configured_owners()}
        except (GitHubError, httpx.HTTPError, ValueError) as exc:
            cli.error(str(exc))

        selected: list[str] = []
        for owner in args.owner or allowed.values():
            if owner.casefold() not in allowed:
                cli.error(f"owner is not configured: {owner}")
            selected.append(allowed[owner.casefold()])

        with CensusStore(args.database) as store:
            run_id = Collector(github, store).collect(
                lookback_days=args.lookback_days,
                owners=tuple(dict.fromkeys(selected)),
                repo_pattern=args.repo_pattern,
            )

    print(f"collection run {run_id} completed", file=stdout)
    return 0


def _write_report(rendered: str, output: Path | None, stdout: TextIO) -> None:
    """Write an explicitly requested report or print it to standard output."""
    if output is None:
        print(rendered, end="", file=stdout)
        return

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(rendered, encoding="utf-8")
