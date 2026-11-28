# TODO List

> Short-term, actionable, bounded work items, verified against the actual
> code. Completed work lives in [CHANGELOG.md](CHANGELOG.md); long-term ideas
> live in [ROADMAP.md](ROADMAP.md). Items are ranked by impact; status is
> verified, not assumed.
>
> **Last harvested 2026-11-28** from
> `docs/status/2026-11-27_16-49_docs-health-audit-corpus-archive-and-living-doc-rebuild.md`,
> `docs/status/2026-11-28_11-35_plan-execution-consumer-rollout-release-gate-and-deferrable-ready.md`
> and the 89 open items the `docs-gates` `audit-all` replay found across the
> archived reports; each carries an inline verdict there (done, decided, or
> routed here or to [ROADMAP.md](ROADMAP.md)). Every row landed by the
> 2026-11-28 sessions is removed (both consumer bumps, the release gate, Go
> 1.27.4 in the flake, the script and docs gates, the nightly and security
> workflows, the erraudit baseline, the consumer smoke test); they live in
> [CHANGELOG.md](CHANGELOG.md). Every row was checked against the code before
> it landed. Cross-repo items carry a `(repo: …)` tag and route through
> [ROADMAP.md](ROADMAP.md) theme 3. What is left waits on an owner decision
> or on another repository.

## Status legend

| Status           | Meaning                                                 |
| ---------------- | ------------------------------------------------------- |
| 🔴 `TODO`        | Not started. Needs doing.                               |
| 🟡 `IN_PROGRESS` | Actively being worked on.                               |
| 🔵 `BLOCKED`     | External dependency or decision needed before it moves. |

## Release follow-ups

| Task                                                                                                                                                      | Status       | Impact        | Effort | Evidence                                                                                                                                                                                                                |
| --------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ | ------------- | ------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Cut the next release: tag `vX.Y.Z` on the `master` commit that carries `DeferReady`, the nil-codec fix and the wire-shape tests, then bump both consumers | 🔵 `BLOCKED` | release trust | S      | the owner picks the version and the release presentation policy (ROADMAP theme 4); the `v*` trigger is proven (a non-release probe tag ran CI green on 2026-11-28) and the tag run checks the version through the proxy |

## Consumer adoption (DiscordSync)

| Task                                                                                                                         | Status       | Impact            | Effort | Evidence                                                                                                                                                                      |
| ---------------------------------------------------------------------------------------------------------------------------- | ------------ | ----------------- | ------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Adopt `Lifecycle.DeferReady` + `Server.MarkReady` in DiscordSync and delete `cmd/discordsync/systemd.go` (repo: DiscordSync) | 🔵 `BLOCKED` | consumer adoption | S      | blocked on the release above: `DeferReady` exists only on `master` and DiscordSync resolves this module through the proxy; both adoption blockers (F1, F3) are otherwise gone |

## Repository and security operations

| Task                                                                                                                                                                                                                   | Status       | Impact    | Effort | Evidence                                                                                                                                                                                                                                                 |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ | --------- | ------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Delete the `systemnix-ci-readonly` deploy key once no CI job fetches go-daemon over `ssh://` any more (repo: SystemNix)                                                                                                | 🔵 `BLOCKED` | security  | XS     | 2026-11-28: SystemNix's lock still carries three `ssh://` go-daemon nodes, and nine other repositories' locks name the same scheme (CV, bank-sync, overview, journal, ...), so which CI jobs use this key is unknown; the owner confirms before deletion |
| Enable CodeQL default setup and the non-provider secret-scanning patterns (owner: the `gh` token lacks the scope; both come back unchanged through the API)                                                            | 🔵 `BLOCKED` | security  | XS     | 2026-11-28: `gh api .../code-scanning/default-setup` answers 404 and the secret-pattern toggle stays `disabled`; secret scanning, push protection and Dependabot alerts are on                                                                           |
| Decide on branch/tag protection for `master`: it would also block the auto-commit daemon, which pushes straight to `master` (repo: owner)                                                                              | 🔵 `BLOCKED` | security  | XS     | `docs/status/2026-11-27_16-16` §f20; no protection today (`branches/master/protection` answers 404)                                                                                                                                                      |
| Float SystemNix's lock so the nested private-scheme go-daemon input disappears (repo: SystemNix)                                                                                                                       | 🔵 `BLOCKED` | coherence | S      | `docs/status/2026-11-27_16-16` §f5; on 2026-11-28 SystemNix received an auto-commit every few minutes from other sessions and sat 22 commits ahead of its remote, so its `flake.lock` was not touched                                                    |
| Decide the public store front: repository homepage, an announcement, a docs site (repo: owner)                                                                                                                         | 🔵 `BLOCKED` | adoption  | XS     | `docs/status/2026-11-27_16-16` §g3; README badges landed 2026-11-27, the rest is an owner taste call                                                                                                                                                     |
| Confirm the first post-flip Dependabot run opened the two pending direct updates (go-codec v0.3.4, go-flightrecorder v0.2.2) as one grouped PR; if nothing appears, read the Dependabot log in the repository settings | 🔴 `TODO`    | deps      | XS     | `docs/status/2026-11-27_16-49` #32; 2026-11-28: config valid (it opened PRs #1 to #3 before the flip), 0 open alerts, no run since the 2026-11-27 flip; re-check after 2026-12-04                                                                        |
| Decide the branching-flow adopt/reject question; it gates four archived review rows (repo: owner)                                                                                                                      | 🔵 `BLOCKED` | quality   | S      | `docs/status/archived/2026-10-05_12-28` #3, #6-#8; the owner's call: feature branches with pull requests, or direct pushes to `master` by the auto-commit daemon                                                                                         |
