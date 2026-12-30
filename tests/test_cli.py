import io
from pathlib import Path

import pytest

from repo_census.cli import main, parser
from repo_census.models import Repository
from repo_census.persistence import CensusStore

from .test_persistence_reporting import populate


def test_collect_requires_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    assert main(["collect"]) == 2


def test_report_cli_writes_markdown(tmp_path: Path, repository: Repository) -> None:
    database = tmp_path / "census.db"
    with CensusStore(database) as store:
        populate(store, repository)
    output = io.StringIO()
    assert main(["report", "--database", str(database)], stdout=output) == 0
    assert output.getvalue().startswith("# Repository Census")
    assert "GitHub aggregate" in output.getvalue()


def test_collect_cli_accepts_repository_pattern() -> None:
    args = parser().parse_args(
        ["collect", "--owner", "denisecase", "--repo-pattern", "datafun-*"]
    )
    assert args.repo_pattern == "datafun-*"


def test_report_without_database_explains_and_creates_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    database = tmp_path / "missing.sqlite3"

    assert main(["report", "--database", str(database)]) == 1

    assert "census database not found" in capsys.readouterr().err
    assert not database.exists()


def test_report_with_empty_database_explains(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    database = tmp_path / "census.sqlite3"
    with CensusStore(database):
        pass

    assert main(["report", "--database", str(database)]) == 1
    assert "no completed collection runs" in capsys.readouterr().err


def test_collect_explains_a_config_with_the_wrong_structure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "test-only")
    config = tmp_path / "census.toml"
    config.write_text('owner = "someone"\n', encoding="utf-8")

    with pytest.raises(SystemExit) as excinfo:
        main(["collect", "--config", str(config)])

    assert excinfo.value.code == 2
    assert "requires a [collection] table" in capsys.readouterr().err
