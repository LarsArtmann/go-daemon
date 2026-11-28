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
> [ROADMAP.md](ROADMAP.md) theme 3. What is left is four session
> follow-ups plus work that waits on an owner decision or on another
> repository.

## Status legend

| Status           | Meaning                                                 |
| ---------------- | ------------------------------------------------------- |
| 🔴 `TODO`        | Not started. Needs doing.                               |
| 🟡 `IN_PROGRESS` | Actively being worked on.                               |
| 🔵 `BLOCKED`     | External dependency or decision needed before it moves. |

## Session follow-ups

| Task                                                                                                                                                                   | Status    | Impact        | Effort | Evidence                                                                                                                                                                      |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------- | ------------- | ------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Run `ci.yml` on demand (`gh workflow run ci.yml --ref master`) so the consumer smoke executes on a runner against the newest tag                                       | 🔴 `TODO` | release trust | XS     | `scripts/consumer-smoke.sh` ran only locally so far; its CI step needs a first run on a runner                                                                                |
| Prove the `v*` tag trigger with a non-release probe tag (a `v*` name that is not a semantic version), then delete the tag                                              | 🔴 `TODO` | release trust | XS     | no tag was pushed since the trigger was added; the module proxy ignores a tag that is not a semantic version                                                                  |
| Verify the nix store cache hit on the next CI run and compare the nix job time with the 2m51s of run 46149285996; remove the cache step if the job stays slower        | 🔴 `TODO` | CI            | XS     | cold in runs 46160022446 and 46161102674 (nix job 4m17s and 5m08s); the save ran only at the end of the second                                                                |
| Re-run the `v0.5.0` tag workflow on demand now that billing is back (`gh workflow run ci.yml --ref v0.5.0`); if it fails, fix forward in v0.5.1 and never move the tag | 🔴 `TODO` | release trust | XS     | `docs/status/2026-11-27_15-32` #11 asked for it while every run died on Actions billing; the workflow file at the tag has no tag trigger, so only the on-demand run can do it |
| Add a negative test for `scripts/pre-publish-audit.sh`: a planted private key is reported by rule and path and never printed                                           | 🔴 `TODO` | security      | S      | a grep option-parsing bug silenced the private-key rule for two local runs on 2026-11-28; only shellcheck covers the script                                                   |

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
