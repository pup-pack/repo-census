"""Tests for external census configuration."""

from pathlib import Path

import pytest

from repo_census.constants import load_config


def test_default_configuration() -> None:
    assert load_config().owners("example-user") == ("example-user",)


def test_load_configuration(tmp_path: Path) -> None:
    path = tmp_path / "census.toml"
    path.write_text(
        '[collection]\nowner = "example-user"\norganizations = ["example-org"]\n',
        encoding="utf-8",
    )

    config = load_config(path)

    assert config.owner == "example-user"
    assert config.owners("example-user") == ("example-user", "example-org")


def test_invalid_organization(tmp_path: Path) -> None:
    path = tmp_path / "census.toml"
    path.write_text(
        '[collection]\norganizations = ["invalid/name"]\n',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Invalid GitHub owner name"):
        load_config(path)
