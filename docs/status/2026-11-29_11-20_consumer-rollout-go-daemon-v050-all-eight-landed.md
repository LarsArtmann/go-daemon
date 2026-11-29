# Consumer rollout of go-daemon v0.5.0: all eight repositories landed on master

> **Scope line.** Written 2026-11-29 11:20 CET, go-daemon @ `ae8e8ab`. It
> replaces the 05:54 draft of the same rollout. VERIFIED this session, by
> command output quoted below: the consumer set (`go list -m` in all 16
> repositories the dependency graph named, plus a fleet-wide scan of
> `flake.lock`, `flake.nix` and `go.mod`), the PMA daemon's live config,
> and for every landed commit the post-change gates named in its row (Go
> build, vet, `-race` tests; `nix build` and `nix flake check` where the
> repository has a flake). NOT verified: anything on a CI runner (six
> repositories are unpushed), CV and profileagent (not touched), and the
> SystemNix lock (not touched).

## What this session was about

The owner pasted `project-dependency-graph who-uses github.com/larsartmann/go-daemon
--direct-only=false` (16 consumers) and asked to break it down, execute and
verify. Read as: roll go-daemon v0.5.0 out to the consumers and end the
`git+ssh` flake inputs that were only needed while the module was private.

## Findings that change the picture

| Finding                                                                                                                                                                                                                                                                                                                                                                                                                                    | Evidence                                                                                                                                                                   |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| The dependency graph over-reports indirect consumers. Six of its eight "indirect" entries do not resolve go-daemon at all: Code-To-CV-Agent, overview, projects-management-automation (they pin `project-discovery-daemon v0.1.1`, which requires only v0.4.0) and BuildFlow, library-policy, md-go-validator (they pin `go-compliance v0.2.0`, whose root module does not require it).                                                    | `go list -m github.com/LarsArtmann/go-daemon` answers "not a known dependency" in all six. The tool reads the local checkouts' current `go.mod`, not the required version. |
| The real consumer set is 10, not 16: 8 direct (bank-sync, go-compliance hub, go-credentials-store, journal, media-atlas, nextd, PapDashboard, project-discovery-daemon) and 2 indirect (CV and profileagent, both `go-daemon v0.4.0` via `go-credentials-store v0.4.3`).                                                                                                                                                                   | `go list -m` per repository.                                                                                                                                               |
| The bump is additive for every direct consumer. All already pin go-codec v0.3.3 and go-flightrecorder v0.2.1, so no transitive version moves except the prometheus modules in journal. The json/v2 wire-shape change of v0.5.0 already applied to them.                                                                                                                                                                                    | `rg` over each `go.mod`; the go.mod diffs after `go get` (one require line each).                                                                                          |
| **overview's old binary did not resolve go-daemon from the proxy.** Its `git+ssh` go-daemon input fed a `./_local_deps/go-daemon (devel)` replace, so the binary ran a master snapshot 39 commits past v0.4.0 (`6b9ee1d`, 2026-11-23, including the notify.go changes). Its pinned `project-discovery-daemon` rev (`0bcea93`, 2026-11-24) requires `go-daemon v0.4.0`, so without the input the binary now carries the v0.4.0 release tag. | `go version -m` on both store outputs; `git show 0bcea93:go.mod` in project-discovery-daemon.                                                                              |
| Advancing overview's `project-discovery-daemon` input to current master (which requires v0.5.0) makes its nix build fail: `fixed-output derivations must not reference store paths` on the `go-modules` derivation. That bump pulls 141 changed files of mid-flight work into overview and was reverted.                                                                                                                                   | `nix flake update project-discovery-daemon`, then three `nix build .#default` runs; reverted with the commit restored from HEAD.                                           |
| Code-To-CV-Agent's binary is behavior-neutral: old and new outputs differ in 36 bytes (the embedded commit hash); `go version -m` is identical and lists no go-daemon. Its vendorHash still changes because the vendor derivation copies the input tree.                                                                                                                                                                                   | `cmp -l`, `go version -m` diff.                                                                                                                                            |
| The auto-commit daemon does not push. `/etc/projects-management-automation/service.yaml` has `auto_push: false`; it commits every visible change about every two minutes.                                                                                                                                                                                                                                                                  | Config file read.                                                                                                                                                          |
| The deploy key row has a false premise. SystemNix has 43 `git+ssh://` inputs; its six nested go-daemon nodes come from six of them. Removing go-daemon's inputs does not make that key unnecessary.                                                                                                                                                                                                                                        | `rg -c 'git+ssh://' SystemNix/flake.nix`; lock-node mapping.                                                                                                               |

## a) Fully done

| Item                                                                                                                                                                                                                                               | Evidence                                                                                                                                                                                                 |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **journal**: v0.5.0, flake input removed, `publicDeps`, lock pruned, vendorHash re-derived, TODO row closed, review doc and CHANGELOG. Master `a7b0654`, on origin.                                                                                | build, vet, `-race`, `go mod verify` rc=0; `nix build` rc=0; `nix flake check` all checks passed.                                                                                                        |
| **go-credentials-store**: v0.5.0, input and `deps` removed, `publicDeps`, AGENTS.md corrected, CHANGELOG, vendorHash.nix. Master `f2f6737`, on origin.                                                                                             | `nix run .#test` ok, `.#lint` 0 issues, `nix flake check` passed, Go gate rc=0.                                                                                                                          |
| **go-compliance**: hub v0.5.0; input, `privateDeps`, prepared-source wiring and CI `FLAKE_PAT` gating removed; STACK, README, AGENTS, review doc, CHANGELOG; hub vendorHash re-derived. Master `7253429`.                                          | hub and core build, vet, `-race` rc=0; `nix flake check --all-systems` all checks passed; `nix build` of the hub package rc=0.                                                                           |
| **PapDashboard**: v0.5.0 tag instead of a master-tip pseudo-version; input and `deps` removed; `publicDeps`; the go-daemon checker retired from `scripts/pin-sweep.sh`; docs and CHANGELOG; one import-order lint finding fixed. Master `23e790c`. | `go test -race -tags fts5 ./...` rc=0, `golangci-lint run` 0 issues, `cqrs-lint-gate` GREEN, `scripts/smoke.sh` passed, `nix build .#server` rc=0, `nix flake check` passed.                             |
| **media-atlas**: v0.5.0 plus `go mod vendor`, review note, CHANGELOG. Master `e78ec3e`.                                                                                                                                                            | build, vet, `-race`, `go mod verify` clean; `nix build .#atlas` rc=0; `scripts/docs-check.sh` 0 findings.                                                                                                |
| **bank-sync**: v0.5.0; input and `deps` removed; `publicDeps`; `check-dep-alignment.sh` skips it as public; AGENTS mentions; CHANGELOG. Masters `32e8f7e1` + `af792bfb`.                                                                           | build, vet, `go mod verify` rc=0; the only failing test is the pre-existing `TestEveryRaisedCodeHasTemplate`; `nix run .#update-vendor-hash` rc=0; `nix build .#default` rc=0; `nix flake check` passed. |
| **overview**: input and `deps` removed, AGENTS.md input-scheme line, vendorHash.nix. Master `adbde7fb`.                                                                                                                                            | `nix build .#default` rc=0; `nix flake check` passed; `nix run .#test` rc=0 (5 packages ok). Binary now carries go-daemon v0.4.0 (see findings).                                                         |
| **Code-To-CV-Agent**: input, `deps` entry and `deps` comment removed, AGENTS.md gotcha corrected, vendorHash.nix. Master `dfa3f96`.                                                                                                                | `nix build .#default` rc=0; old and new binaries have identical module metadata.                                                                                                                         |
| The rollout worktrees, branches and logs under `/home/lars/worktrees/go-daemon-rollout/` are gone.                                                                                                                                                 | `git worktree list` in each repository; directory trashed.                                                                                                                                               |

## b) Partially done

| Repository   | Change done                                                                  | Verified                | Still missing                                                                                                      |
| ------------ | ---------------------------------------------------------------------------- | ----------------------- | ------------------------------------------------------------------------------------------------------------------ |
| CV           | Nothing. Real indirect consumer with a `git+ssh` go-daemon input.            | Audit only.             | Its main checkout had 160 uncommitted files from another session; remove the input in a worktree once it is quiet. |
| profileagent | Nothing. Indirect through `go-credentials-store v0.4.3`; no go-daemon input. | Audit only.             | Needs a go-credentials-store release that carries go-daemon v0.5.0.                                                |
| SystemNix    | Nothing.                                                                     | Lock-node mapping only. | Float the six consumer inputs once their commits are pushed.                                                       |

## c) Not started

- Pushing: go-compliance, PapDashboard, media-atlas, bank-sync, overview and Code-To-CV-Agent are 1 to 4 commits ahead of their origins with the rollout on master.
- pbx-artmann's orphan `go-daemon` lock node; the dependency-graph false-positive issue; the previous report's four session follow-ups.

## d) Totally fucked up

- **Nothing broken on any master.** Every landed commit passed its gates after its final rebase.
- A bank-sync window of about two minutes: the rollout commit landed without its vendorHash line (the hash tool does not stage, and the amend missed it), so master's nix build failed until `af792bfb` landed.
- PapDashboard: another session had switched the go-daemon input to a public `github:` URL on master (`6bccd6c`) and left an uncommitted `vendorHash.nix` edit from 09:13 in the checkout. The edit was parked as `stash@{0}` ("foreign vendorHash edit 09:13 ..."), not deleted; its hash cannot be right for the input-less tree (the landed one is the one that builds).
- Pre-existing, found and not fixed: bank-sync fails `TestEveryRaisedCodeHasTemplate`; PapDashboard's `pin-sweep.sh` reports a go-cqrs-lite split brain; go-compliance CI was red on `dprint + actionlint` and the docs gates before this change; journal's kernel-teardown tests are load-sensitive.
- Session mistakes: a `--all-systems` flake check was run on bank-sync, whose flake lists an unsupported system (the plain check is its CI form); the stray go-compliance diff cost a detour before it turned out to be the session's own vendorHash fix; the overview pdd-input experiment above.

## e) What we should improve

1. `project-dependency-graph who-uses` should resolve indirect consumers from the required version, not the local checkout; today it reports 6 false positives out of 16.
2. A flake input that is also a `replace` target makes the nix binary run different code than `go build`; overview is the live example. The fleet convention "input pinned in lockstep with go.mod" is the standing hazard.
3. VendorHash tools should stage their result (`update-vendor-hash` in bank-sync does not; `vendorhash.sh` in PapDashboard does).
4. `AGENTS.md` files across the fleet carry "go-daemon is PRIVATE" statements that are now false; CV and profileagent are unchecked.
5. Pre-commit hooks that fail on pre-existing findings teach sessions to use `--no-verify`.
6. Load-sensitive and known-failing tests in journal, bank-sync and PapDashboard make every bump verification noisy.

## f) Next

1. Push the six unpushed repositories and watch each CI run (owner's call).
2. overview: advance its `project-discovery-daemon` input to a rev that requires go-daemon v0.5.0, and fix the `go-modules` derivation that then fails with "must not reference store paths".
3. CV: remove the go-daemon input in a worktree once its main checkout is quiet.
4. Release go-credentials-store with go-daemon v0.5.0, then bump CV and profileagent.
5. File the dependency-graph false-positive as an issue in `project-dependency-graph`.
6. SystemNix: float the six consumer inputs once their commits are pushed.
7. pbx-artmann: `nix flake lock` to drop the orphan node when its tree is quiet.
8. PapDashboard: resolve the go-cqrs-lite split brain `pin-sweep.sh` reports.
9. journal: stabilize the two kernel-teardown tests.
10. bank-sync: fix `TestEveryRaisedCodeHasTemplate`.
11. go-compliance: confirm on the first CI run that hub build, lint and flake check pass without the token.
12. go-compliance: fix its red `dprint + actionlint` and docs-gates jobs.
13. profileagent and CV: correct any "go-daemon is private" statements.
14. Remaining pinned public inputs (journal's go-codec and peers, bank-sync's go-codec, overview's) could move to `publicDeps` the same way.
15. BuildFlow pre-commit findings (file-size, binary-check, docs gates) in PapDashboard and Code-To-CV-Agent.
16. Decide a fleet policy for `go` directive patch floors (tonight's flip and revert in five repositories).
17. SystemNix deploy key: decide its fate; go-daemon is no longer a reason to keep it.
18. Re-run the previous report's still-open follow-ups (on-demand `ci.yml` run, cache-hit check, `v0.5.0` workflow re-run, audit negative test).

## g) Questions

1. May I push the six consumer repositories whose rollout commits are on master, or do you push yourself?
2. In go-compliance the CI token gating is removed so the hub build, lint and flake check run on every host. Keep that, or restore the gating until a runner has proved it?
3. Should CV and profileagent wait for a go-credentials-store release, or may they require go-daemon v0.5.0 directly?
