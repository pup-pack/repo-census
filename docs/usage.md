# Repository Census Usage

## Authentication

Set `GITHUB_TOKEN` to a token for your GitHub account. The census collects for the account the
token belongs to. When the configuration file names an `owner`, the collector verifies that the
token belongs to that account before creating a collection run. The token is sent only to GitHub
and is not stored in SQLite or reports.

Each database holds the history of one account. To collect for another account, use a separate
`--database` path.

Repository metadata, commits, and open pull requests require read access. GitHub's traffic
endpoints generally require push access. A repository remains in the census when traffic or
pull-request data is forbidden or otherwise unavailable; each request receives a separate
availability result.

## Collect

```powershell
uvx repo-census@latest collect
uvx repo-census@latest collect --config census.toml
uvx repo-census@latest collect --database data/census.sqlite3 --lookback-days 365
uvx repo-census@latest collect --config census.toml --owner your-account --owner your-organization
uvx repo-census@latest collect --owner your-account --repo-pattern "project-*"
```

Without a configuration file, collection covers the repositories owned by the authenticated
account. To include organizations, list them in a TOML file and pass it with `--config`:

```toml
[collection]
owner = "your-account" # Optional: stop if the token belongs to another account.
organizations = ["your-organization"]
```

Without `--owner`, collection covers the authenticated account and every configured organization.
The option only selects from those owners; it cannot introduce an unconfigured organization.

`--repo-pattern` applies a deterministic, case-sensitive shell-style pattern to repository names
after each owner has been discovered. It does not match owner/full-name strings. Omitting the
option preserves the full-census behavior and includes every visible repository for the selected
configured owners. Scoped runs retain the pattern in collection-run metadata so reports and the
historical database show that the inventory was intentionally filtered.

The initial commit query looks back 365 days by default. Later collections begin at
the last successful collection that covered every selected owner without `--repo-pattern`, with a
one-day overlap, while still respecting the requested maximum lookback. A run limited with `--owner`
or `--repo-pattern` therefore never causes a later full run to skip commits. After an owner is added,
the next full run uses the full lookback. Commits are deduplicated by repository and SHA.

For every included repository, the census also reads all pages of GitHub's pull-request endpoint
with `state=open`. This is strictly read-only: the application cannot approve, merge, close,
comment on, review, or otherwise modify a pull request. A failure for one repository is recorded
and collection continues with the remaining repositories.

Dependabot is identified only by case-insensitive exact GitHub author login
(`dependabot[bot]` or legacy `dependabot-preview[bot]`). The title is never used for
classification, and the actual author login is retained.

"Maintainer activity" has a precise API-level meaning:

- A commit counts when GitHub's response names the authenticated account in `author.login`.
- The query is restricted to the repository's current default branch. Work that exists only on
  another branch is not included.
- The query does not use GitHub's `author` filter. That filter left out commits whose email has the
  form `ID+login@users.noreply.github.com`, although GitHub names that account as their author.
- The author counts, not the committer. A commit you authored may count even when another
  identity committed it; merely committing or merging a commit authored by someone else does not
  make you its author.
- GitHub may associate an author email with the account. Commits made with an email GitHub does
  not associate with the account may be absent.
- Reports place commits in the 30-, 90-, and 365-day windows using the commit's `committed_at`
  timestamp, not its authored timestamp.

These rules also apply to merge, squash, automated, and bot-created commits: inclusion depends on
the author that GitHub names for the commit, not who clicked merge or initiated an automation.

## Report

```powershell
uvx repo-census@latest report --format markdown
uvx repo-census@latest report --format json --output reports/census.json
```

Markdown and JSON are generated deterministically from SQLite. Reports group repositories by
owner and show maintainer commit counts over 30, 90, and 365 days, GitHub traffic, and detailed
open pull requests.

The report starts with a summary: key numbers, pull requests not from Dependabot, the ten most
active and most cloned repositories, and totals for each owner with links to its repositories.
Totals include only observed values. When nothing was observed, the summary says `not observed`
instead of zero. Unique counts are not totaled, because one person may appear in several
repositories.

A fleet-level open-PR summary appears near the top and includes only
repositories with observed open PRs. It orders repositories with Dependabot PRs first, then by
oldest open PR age descending, then by full repository name.

The latest completed collection is the report's implicit selected run. Metadata, traffic, and
pull-request observations are read only from that run. An earlier open PR is not carried into a
later report when it is absent from that run's successful response.

GitHub returns both an aggregate unique count and unique counts for individual days. These are
not additive: one person may appear on multiple days. The census stores both forms and reports
GitHub's aggregate value. It never produces a multi-day unique count by summing daily uniques.
Views and clones show continuing traffic, but GitHub does not say whether it came from external
users or the maintainer. Treat these values as evidence of continuing external use, not proof.

## Collection Statuses

- `successful`: owner and commit collection completed without execution errors. Forbidden or
  unavailable traffic was recorded normally.
- `partial`: collection continued after an owner/commit error or a traffic `error` result.
- `failed`: an unexpected error stopped a run after authentication and run creation.
- `forbidden`: GitHub returned HTTP 403 for one traffic endpoint.
- `unavailable`: GitHub returned HTTP 404 or 422 for one traffic endpoint.
- `error`: another transport, HTTP, or response-processing failure affected a traffic endpoint.

For pull requests, `available` plus a stored count distinguishes a successful zero result from
one or more open PRs. `forbidden`, `unavailable`, and `error` mean the PR inventory could not be
collected and make the run partial; they never appear as zero.

When a repository has pull requests turned off in its settings, the census does not request them.
The report shows `unavailable — turned off in the repository settings`, and the run is not partial
for that reason.

Authentication and identity verification happen before run creation, so authentication failures
do not create collection-run records.

## Limitations

- GitHub traffic covers a rolling window, currently limited by GitHub rather than this project.
- Private repositories and traffic are visible only when allowed by the token.
- The commits API associates commits with the requested GitHub author identity. Unlinked commit
  email identities may not be attributed to the account.
- The census collects only open pull requests. It does not collect issues, closed pull requests,
  reviews, comments, workflows, security alerts, releases, popular paths, or popular referrers,
  and it does not classify repository maintenance health.
