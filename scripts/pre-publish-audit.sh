#!/usr/bin/env bash
# Pre-publish audit: the three trust scans every repo flip needs, in one
# command. Generalizes the 2026-10-01 go-daemon pre-flip pass:
#   1. History secrets — gitleaks over every commit, plus a manual-pattern
#      pass for things generic rules miss (internal hosts/paths,
#      .netrc-shaped content, long high-entropy strings).
#   2. Working-tree private paths — references to /home, GOPRIVATE,
#      git+ssh pins, and SSH remotes that would leak or break once public.
#   3. License sanity — every module in the build closure must carry a
#      permissive license file (MIT/BSD/Apache-2.0/MPL); copyleft fails.
#
# Exit 0 = publishable from a trust perspective (owner decisions aside).
# Exit 1 = findings listed above the exit. Run from the repo to audit.
set -uo pipefail

fail=0

echo "== 1/3 git-history secret scan"
if command -v gitleaks >/dev/null 2>&1; then
	# --redact: the audit also runs in CI (.github/workflows/security.yml) on
	# a public repository, so a finding must never print the secret itself.
	if ! gitleaks git --no-banner --redact -v . 2>&1 | tail -2; then
		fail=1
	fi
else
	echo "pre-publish: gitleaks not installed — install it or run via nix shell nixpkgs#gitleaks" >&2
	fail=1
fi

echo "== 1b/3 manual credential-pattern pass over all blobs"
# What generic rules miss: internal paths and remotes, .netrc-shaped content,
# long high-entropy strings. Each pattern prints WHERE it matched and WHICH
# rule, never the matched text, for the same reason as --redact above. Set
# PRE_PUBLISH_SHOW_HITS=1 to see the lines during a local review.
manual_patterns=(
	"private-path=/home/[a-z]+"
	"ssh-remote=git@github|ssh://"
	"netrc=\.netrc|machine .+ login"
	"aws-key=AKIA[0-9A-Z]{16}"
	"private-key=-----BEGIN [A-Z ]*PRIVATE KEY"
	"slack-token=xox[baprs]-"
	"github-token=gh[pousr]_[A-Za-z0-9]{36}"
	"google-key=AIza[0-9A-Za-z_-]{35}"
	"long-base64=[A-Za-z0-9+/]{60,}={0,2}"
)
mapfile -t objects < <(git rev-list --objects --all | awk 'NF>1' | sort -u -k1,1)
manual_hits=()
for object in "${objects[@]}"; do
	blob=$(git cat-file blob "${object%% *}" 2>/dev/null) || continue
	for pattern in "${manual_patterns[@]}"; do
		name="${pattern%%=*}"
		# -e: the private-key pattern starts with dashes, which grep would
		# otherwise read as options.
		if grep -qiE -e "${pattern#*=}" <<<"$blob"; then
			manual_hits+=("MANUAL-PATTERN ${name} in ${object#* }")
			if [ "${PRE_PUBLISH_SHOW_HITS:-0}" = "1" ]; then
				grep -niE -e "${pattern#*=}" <<<"$blob" | head -5
			fi
		fi
	done
done
# One line per pattern and path: the same path is reported once per historical
# version of its blob, which would bury the signal.
if [ "${#manual_hits[@]}" -gt 0 ]; then
	printf '%s\n' "${manual_hits[@]}" | sort -u
fi

echo "== 2/3 working-tree private-path scan"
# Exclusions are FILE-scoped on purpose: a line-scoped pattern silently
# dropped any line that merely mentioned the historical docs or this script
# (AGENTS.md carried a stale "audit exits 1" sentence that way for weeks).
if grep -rnE 'GOPRIVATE|git\+ssh|/home/[a-z]+' \
	--include='*.nix' --include='*.go' --include='*.mod' --include='*.yml' --include='*.md' \
	--exclude='pre-publish-audit.sh' --exclude='CHANGELOG.md' \
	--exclude-dir='.git' --exclude-dir='status' --exclude-dir='planning' . 2>/dev/null; then
	echo "pre-publish: private-path references above — de-GOPRIVATE or scrub before flipping" >&2
	fail=1
else
	echo "no private-path references outside historical docs."
fi

echo "== 3/3 build-closure license scan"
if command -v go >/dev/null 2>&1; then
	MC=$(go env GOMODCACHE)
	while read -r mod; do
		[ -z "$mod" ] && continue
		ver=$(go list -m -f '{{.Version}}' "$mod" 2>/dev/null) || continue
		# The root module (this repo) has no version in the module graph;
		# its license is the repo's own LICENSE file.
		[ -z "$ver" ] && continue
		f=$(find "$MC/$mod@$ver" -maxdepth 1 -name 'LICENSE*' -print -quit 2>/dev/null)
		t=$(cat "$f" 2>/dev/null)
		case "$t" in
		*"Apache License"* | *"Permission is hereby granted"* | *"Redistributions of source code"* | *"redistributions of source code"* | *"Redistribution and use in source and binary forms"* | *"Mozilla Public License"*) ;;
		*)
			echo "pre-publish: $mod@$ver has no recognizable permissive license file"
			fail=1
			;;
		esac
	done < <(go list -deps -f '{{if .Module}}{{.Module.Path}}{{end}}' ./... 2>/dev/null | sort -u)
	echo "build-closure licenses scanned."
else
	echo "pre-publish: go not installed — license scan skipped" >&2
	fail=1
fi

if [ "$fail" -eq 0 ]; then
	echo "pre-publish audit: CLEAN (owner decisions aside)."
fi

exit "$fail"
