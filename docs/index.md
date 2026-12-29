# Repository Census

<img
src="./images/pup.png"
alt="pup logo"
width="110">

`repo-census` collects, preserves, and reports observations about Git repositories.
It is part of PUP Pack (Professional Upkeep of Projects).

## Purpose

- Discover and observe local repositories.
- Collect GitHub repository activity, traffic, and open pull-request data.
- Preserve historical observations.
- Generate deterministic Markdown and JSON reports.

Collection is read-only with respect to monitored repositories.

## Take a Census

```shell
uvx repo-census
uvx repo-census --recursive
```

Specify a search root and save a consolidated report:

```shell
uvx repo-census --root C:\Repos --recursive --output census.md
```

Local observation does not require GitHub authentication.

## Collect Historical Observations

Authenticated GitHub collection supports configurable repository fleets
and preserves observations in SQLite.

```shell
uvx repo-census collect --config census.toml
uvx repo-census report
```

## See Also

- [Usage](usage.md)
- [Architecture](architecture.md)
- [API](api.md)
- [GitHub Repository](https://github.com/pup-pack/repo-census)
