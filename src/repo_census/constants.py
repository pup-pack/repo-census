"""constants.py -Project-wide census configuration."""

from dataclasses import dataclass
from pathlib import Path
import re
import tomllib

__all__ = ["CensusConfig", "load_config"]


@dataclass(frozen=True)
class CensusConfig:
    """Expected authenticated owner and explicitly configured organizations."""

    owner: str | None = None
    organizations: tuple[str, ...] = ()

    def owners(self, login: str) -> tuple[str, ...]:
        """Return configured owners, preserving order and removing duplicates."""
        unique: dict[str, str] = {}
        for owner in (login, *self.organizations):
            unique.setdefault(owner.casefold(), owner)
        return tuple(unique.values())


def load_config(path: Path | None = None) -> CensusConfig:
    """Read a TOML configuration, or use only the authenticated account."""
    if path is None:
        return CensusConfig()

    with path.expanduser().open("rb") as file:
        data = tomllib.load(file)

    collection = data.get("collection")
    if not isinstance(collection, dict):
        raise TypeError("census configuration requires a [collection] table")

    owner = collection.get("owner")
    organizations = collection.get("organizations", [])

    if not isinstance(organizations, list):
        raise TypeError("collection.organizations must be an array")

    return CensusConfig(
        owner=_owner_name(owner) if owner is not None else None,
        organizations=tuple(_owner_name(org) for org in organizations),
    )


def _owner_name(value: object) -> str:
    """Validate a GitHub owner name before using it in API paths."""
    if not isinstance(value, str) or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9-]*", value
    ):
        raise ValueError(f"Invalid GitHub owner name: {value!r}")
    return value
