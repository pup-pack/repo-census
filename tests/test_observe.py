"""Tests for local repository observation."""

import io
import json
from pathlib import Path
import subprocess

from repo_census.cli import main
from repo_census.observe import observe_repositories


def _repository(root: Path, origin: str | None = None) -> None:
    """Create a local Git repository without accessing the network."""
    root.mkdir(parents=True)
    subprocess.run(
        ["git", "init", "--quiet"],
        cwd=root,
        check=True,
    )

    if origin is not None:
        subprocess.run(
            ["git", "remote", "add", "origin", origin],
            cwd=root,
            check=True,
        )


def test_single_repository(tmp_path: Path) -> None:
    root = tmp_path.resolve() / "example"
    _repository(root, "https://github.com/pup-pack/example.git")

    child = root / "docs"
    child.mkdir()

    report = observe_repositories(child)

    assert report["summary"]["repositories_found"] == 1
    assert report["repositories"][0]["github_repository"] == "pup-pack/example"
    assert report["github_api"] == "not_collected"


def test_recursive_discovery(tmp_path: Path) -> None:
    root = tmp_path.resolve()

    _repository(root / "a")
    _repository(root / "nested" / "b", "git@github.com:pup-pack/example.git")
    _repository(root / "nested" / "b" / "excluded")

    output = io.StringIO()
    assert (
        main(
            ["--root", str(root), "--recursive", "--format", "json"],
            stdout=output,
        )
        == 0
    )

    report = json.loads(output.getvalue())

    assert report["summary"]["repositories_found"] == 2
    assert report["summary"]["github_origins_observed"] == 1
    assert report["summary"]["github_origins_not_observed"] == 1
    assert not (root / "data").exists()


def test_recursive_continues_after_discovery_error(tmp_path: Path) -> None:
    root = tmp_path.resolve()
    _repository(root / "good")
    (root / "broken" / ".git").mkdir(parents=True)

    output = io.StringIO()
    assert (
        main(
            ["--root", str(root), "--recursive", "--format", "json"],
            stdout=output,
        )
        == 1
    )

    report = json.loads(output.getvalue())

    assert report["summary"]["repositories_found"] == 1
    assert report["summary"]["discovery_errors"] == 1


def test_empty_search(tmp_path: Path) -> None:
    assert (
        main(
            ["--root", str(tmp_path.resolve()), "--recursive"],
            stdout=io.StringIO(),
        )
        == 1
    )
