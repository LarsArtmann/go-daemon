#!/usr/bin/env bash
# One-command shell-script gate. Runs on every scripts/*.sh (itself
# included):
#   1. bash -n              — syntax, no execution
#   2. shellcheck           — static analysis
#
# Canonical invocation: `nix develop -c check-scripts` (supplies the static
# analysis tool). Run from the repo root.
set -euo pipefail

# Run in the caller's working directory: the script is installed into the
# nix store by the devShell, so its own location says nothing about the
# checkout under test.
[ -f flake.nix ] && [ -d scripts ] || {
	echo "check-scripts: run from the root of the go-daemon checkout (flake.nix and scripts not found in $(pwd))" >&2
	exit 2
}

command -v shellcheck >/dev/null 2>&1 || {
	echo "check-scripts: shellcheck not found — run via 'nix develop -c check-scripts'" >&2
	exit 1
}

failed=0
for script in scripts/*.sh; do
	if ! bash -n "$script"; then
		echo "check-scripts: bash -n failed for $script" >&2
		failed=1
	fi
	if ! shellcheck "$script"; then
		echo "check-scripts: shellcheck failed for $script" >&2
		failed=1
	fi
done

if [ "$failed" -eq 0 ]; then
	echo "check-scripts: all shell scripts pass (bash -n + shellcheck)."
fi
exit "$failed"
