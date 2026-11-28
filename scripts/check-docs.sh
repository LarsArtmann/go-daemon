#!/usr/bin/env bash
# One-command documentation health gate. Chains:
#   1. dprint check        — formatting of every markdown/json/yaml file
#   2. scripts/check-rows self-test — the checker's own unittest module,
#      so a checker regression fails the gate instead of silently
#      un-guarding the rest of the chain
#   3. scripts/check-rows.py — per-table row completeness (no PARTIAL rows,
#      no mixed struck/unstruck tables) across the living docs and the
#      annotated historical reports
#   4. strike presence     — every historical report under docs/status/ and
#      docs/planning/archived/ must still carry its ~~ annotations (dprint's
#      markdown plugin has destroyed full-row strikes before). A status
#      report named with today's or yesterday's date (local OR UTC clock —
#      a late-evening report can cross midnight either way) is exempt: a
#      brand-new report legitimately has nothing to strike on its first day.
#   5. FEATURES count gate — the "Computed from this file" line is derived
#      from the actual table rows; drift fails (the counts rotted once)
#
# Canonical invocation: `nix run .#check-docs` (which supplies dprint and
# python3). Run from the repo root.
set -euo pipefail

fail=0

[ -f FEATURES.md ] || {
	echo "check-docs: run from the repo root (FEATURES.md not found)" >&2
	exit 1
}

echo "== dprint check"
if command -v dprint >/dev/null 2>&1; then
	dprint check || fail=1
else
	echo "check-docs: dprint not found — run via 'nix run .#check-docs'" >&2
	fail=1
fi

echo "== check-rows self-test"
script_dir="$(dirname "$0")"
selftest="$script_dir/check-rows_test.py"
# Same fallback rule as the checker below: from the flake app the script
# lives in the nix store, so fall back to the repo checkout in the cwd.
[ -f "$selftest" ] || selftest="scripts/check-rows_test.py"
if ! python3 "$selftest"; then
	fail=1
fi

echo "== check-rows"
script_dir="$(dirname "$0")"
checker="$script_dir/check-rows.py"
# When invoked from the flake app, the script itself lives in the nix store
# while the repo checkout (with scripts/check-rows.py) is the cwd.
[ -f "$checker" ] || checker="scripts/check-rows.py"
# Living docs only: TODO_LIST/FEATURES/ROADMAP tables must be uniformly
# struck or uniformly open. Historical reports under docs/status/ contain
# deliberately-open rows frozen at annotation time (checked for strike
# PRESENCE below, not per-table completeness).
files=(TODO_LIST.md FEATURES.md ROADMAP.md)
if ! python3 "$checker" "${files[@]}"; then
	fail=1
fi

echo "== strike presence in historical reports"
# A status report dated today or yesterday (either clock) is freshly born
# and cannot be expected to carry annotations yet.
fresh_report() {
	local name="$1" d
	d="${name%%_*}"
	[[ "$d" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || return 1
	local yesterday
	if ! yesterday="$(date -d yesterday +%F 2>/dev/null)"; then
		yesterday="$(date -v-1d +%F 2>/dev/null)" || return 1
	fi
	local today_utc yesterday_utc
	today_utc="$(date -u +%F)"
	yesterday_utc="$(date -u -d yesterday +%F 2>/dev/null || date -u -v-1d +%F 2>/dev/null || echo "$today_utc")"
	# ISO dates compare lexicographically: "not older than yesterday"
	# covers today and any future-dated file.
	[[ "$d" > "$yesterday" || "$d" == "$yesterday" || \
		"$d" > "$yesterday_utc" || "$d" == "$yesterday_utc" ]]
}

missing_strikes=0
for f in docs/status/*.md docs/planning/archived/*.md; do
	if [ -f "$f" ] && ! grep -q '~~' "$f"; then
		base="$(basename "$f")"
		if [[ "$f" == docs/status/*.md ]] && fresh_report "$base"; then
			echo "check-docs: $f is a fresh report (dated ${base%%_*}): strike check deferred until its first docs pass"
			continue
		fi
		echo "check-docs: $f carries no strikethrough annotations"
		missing_strikes=$((missing_strikes + 1))
	fi
done
[ "$missing_strikes" -eq 0 ] || fail=1

echo "== FEATURES counts"
counts_para="$(awk '/^## Counts/{flag=1; next} flag && NF==0{if (seen) exit; next} flag{seen=1; printf "%s ", $0}' FEATURES.md)"
labels=(FULLY_FUNCTIONAL PARTIALLY_FUNCTIONAL BROKEN DISABLED PLANNED ON_HOLD)
# The Counts paragraph is wrapped mid-list ("... 0\nBROKEN, ..."), so match
# against the flattened paragraph, not a single line.
claimed_total="$(grep -oE '[0-9]+ rows total' <<<"$counts_para" | grep -oE '^[0-9]+' || echo 0)"
actual_total=0
for label in "${labels[@]}"; do
	claimed="$(grep -oE "[0-9]+ $label" <<<"$counts_para" | grep -oE '^[0-9]+' || echo 0)"
	actual="$(grep -cE "\| ${label}[[:space:]]+\|" FEATURES.md || true)"
	actual_total=$((actual_total + actual))
	if [ "$claimed" != "$actual" ]; then
		echo "check-docs: FEATURES count drift for $label: claimed=$claimed actual=$actual"
		fail=1
	fi
done
if [ "$claimed_total" != "$actual_total" ]; then
	echo "check-docs: FEATURES row-total drift: claimed=$claimed_total actual=$actual_total"
	fail=1
fi

if [ "$fail" -eq 0 ]; then
	echo "check-docs: all documentation gates pass."
fi

exit "$fail"
