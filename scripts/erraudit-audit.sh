#!/usr/bin/env bash
# erraudit in audit mode, pinned, diffed against the dismissed baseline.
#
# erraudit has two modes, and they answer different questions:
#
#   lint mode   `erraudit lint ./... --type-aware`
#               The everyday check. It honors //nolint directives and the
#               false-positive heuristics, so it reports what a contributor
#               must act on.
#
#   audit mode  this script
#               --no-suppress plus every --enforce-* flag. It lists the
#               findings the lint mode hides, including the patterns this
#               repository uses on purpose (stdlib error constructors, `_ =`
#               best-effort cleanup, bare `error` returns). That list is only
#               useful against a baseline, so the output is compared with
#               scripts/erraudit-baseline.txt: one row per finding group with
#               the reason it is dismissed. A finding outside the baseline is
#               new; a baseline row without findings is stale.
#
# Run the audit after a Go toolchain bump, after bumping erraudit_version, and
# before calling an error-handling change complete. A new finding is either
# fixed or dismissed with a written reason in the baseline (--write adds the
# row with a TODO reason; the plain run stays red until it is replaced).
# Changing the stdlib-only error policy itself is a cross-repo owner decision
# (AGENTS.md, Conventions).
#
# Exit 0 = the audit matches the baseline. Exit 1 = it does not; the report
# names what is new, stale, or dismissed without a reason. Exit 2 = the tool
# could not run. --write rewrites the baseline counts and exits 0.
#
# The tool is pinned by tag and fetched with `go run`, so no system-wide
# erraudit is needed and two machines audit with the same rules. Its module is
# private, so this needs the Go toolchain to reach github.com/larsartmann/*
# (GOPRIVATE plus git access) and is deliberately not a CI gate.
#
# Run from the repo root: scripts/erraudit-audit.sh [--write]
set -euo pipefail

erraudit_module="github.com/larsartmann/erraudit/cmd/erraudit"
erraudit_version="v0.8.0"
baseline="scripts/erraudit-baseline.txt"

[ -f go.mod ] && [ -f scripts/erraudit-baseline.py ] || {
	echo "erraudit-audit: run from the root of the go-daemon checkout (go.mod or scripts/erraudit-baseline.py not found in $(pwd))" >&2
	exit 2
}

mode="check"
case "${1:-}" in
"") ;;
--write) mode="write" ;;
*)
	echo "usage: scripts/erraudit-audit.sh [--write]" >&2
	exit 2
	;;
esac

command -v go >/dev/null 2>&1 || {
	echo "erraudit-audit: go not found" >&2
	exit 2
}
command -v python3 >/dev/null 2>&1 || {
	echo "erraudit-audit: python3 not found" >&2
	exit 2
}

work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT

# Audit mode, each flag exactly once: --no-suppress bypasses //nolint and the
# false-positive heuristics, the --enforce-* flags turn every known anti-pattern
# into a finding, and --disable-extensions keeps third-party analyzers out so
# the baseline does not depend on what a machine has installed. GOFLAGS is
# cleared because `pkg@version` runs outside the main module and an inherited
# -mod=vendor or -modfile would only get in the way. The exit status is not
# inspected: "violations found" is the expected outcome here, so the report
# itself decides (JSON or not).
env -u GOFLAGS go run "${erraudit_module}@${erraudit_version}" ./... \
	--type-aware \
	--enforce-go-error-family \
	--enforce-samber-oops \
	--enforce-generic-return \
	--enforce-coded-errors \
	--enforce-deferred-close \
	--disable-extensions \
	--explain \
	--no-suppress \
	--format json >"$work/findings.json" 2>"$work/stderr.txt" || true

if ! python3 -c 'import json, sys; json.load(open(sys.argv[1]))' "$work/findings.json" 2>/dev/null; then
	tail -n 20 "$work/stderr.txt" >&2
	echo "erraudit-audit: erraudit ${erraudit_version} produced no report (see above). Its module is private: check GOPRIVATE and git access to github.com/larsartmann/erraudit." >&2
	exit 2
fi

python3 scripts/erraudit-baseline.py "$mode" "$work/findings.json" "$baseline"
