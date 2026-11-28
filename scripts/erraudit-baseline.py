#!/usr/bin/env python3
"""Compare an erraudit audit-mode findings file with the checked-in baseline.

usage: erraudit-baseline.py {check,write} FINDINGS_JSON BASELINE_TXT

A group is the pair (rule, base name of position.file). Line numbers are
deliberately ignored: they move with every edit, while a dismissed group
stays dismissed. The baseline is UTF-8 text; "#" lines are comments kept
verbatim, every other non-empty line is rule<TAB>file<TAB>count<TAB>reason
with the reason stating WHY the group is dismissed.

Exit codes: 0 = findings match the baseline (or the baseline was written),
1 = check found differences or unreasoned rows, 2 = malformed input or
wrong usage.
"""

import json
import sys
from pathlib import Path

HEADER = [
    "# erraudit audit-mode baseline: findings this repository dismissed on purpose.",
    "# One row per (rule, file) group: rule<TAB>file<TAB>count<TAB>reason. Counts are mechanical;",
    "# `scripts/erraudit-audit.sh --write` maintains them. The reason is the part that matters.",
    "# rule\tfile\tcount\treason",
]
TODO_REASON = "TODO: fix the finding, or replace this with the reason it is dismissed"


def die(message):
    print(f"erraudit-baseline: {message}", file=sys.stderr)
    raise SystemExit(2)


def load_findings(path):
    """Return (tool, groups) where groups maps (rule, file) to finding detail rows.

    A detail row is (file, line, first line of message), enough to point a
    human at the code without pinning the baseline to line numbers.
    """
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as err:
        die(f"cannot read findings file {path}: {err}")
    try:
        doc = json.loads(text)
    except ValueError as err:
        die(f"invalid JSON in {path}: {err}")
    if not isinstance(doc, dict) or not isinstance(doc.get("findings"), list):
        die(f"{path} has no findings array")
    if not isinstance(doc.get("tool"), dict):
        die(f"{path} has no tool object")
    groups = {}
    for finding in doc["findings"]:
        rule = finding.get("rule")
        pos = finding.get("position") or {}
        file = pos.get("file")
        if not rule or not file:
            die(f"finding in {path} lacks rule or position.file")
        base = Path(file).name
        detail = (
            base,
            pos.get("line", 0),
            str(finding.get("message", "")).splitlines()[0]
            if finding.get("message")
            else "",
        )
        groups.setdefault((rule, base), []).append(detail)
    return doc["tool"], groups


def load_baseline(path):
    """Return (comments, rows) where rows maps (rule, file) to [count, reason]."""
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError as err:
        die(f"cannot read baseline file {path}: {err}")
    comments, rows = [], {}
    for line in lines:
        if not line.strip():
            continue
        if line.startswith("#"):
            comments.append(line)
            continue
        fields = line.split("\t")
        if len(fields) != 4:
            die(f"baseline row needs exactly four TAB-separated fields: {line!r}")
        rule, file, count, reason = fields
        if not count.isdigit():
            die(f"baseline count must be a non-negative integer: {line!r}")
        rows[(rule, file)] = [int(count), reason]
    return comments, rows


def diff(tool, groups, rows):
    """Return (lines, mismatched): the report body plus whether anything differs."""
    lines = [
        f"erraudit audit: {tool.get('name', '?')} {tool.get('version', '?')}: "
        f"{sum(len(v) for v in groups.values())} findings in {len(groups)} group(s); "
        f"baseline lists {len(rows)} group(s)"
    ]
    new = sorted(set(groups) - set(rows))
    gone = sorted(set(rows) - set(groups))
    count = sorted(k for k in set(groups) & set(rows) if rows[k][0] != len(groups[k]))
    unreasoned = sorted(k for k in rows if rows[k][1].startswith("TODO"))
    for rule, file in new:
        lines.append(f"NEW\t{rule}\t{file}\tx{len(groups[(rule, file)])}")
        lines += [f"    {f}:{n}  {msg}" for f, n, msg in groups[(rule, file)]]
    for rule, file in gone:
        lines.append(f"GONE\t{rule}\t{file}\t(baseline {rows[(rule, file)][0]})")
    for rule, file in count:
        lines.append(
            f"COUNT\t{rule}\t{file}\tbaseline {rows[(rule, file)][0]}, now {len(groups[(rule, file)])}"
        )
        lines += [f"    {f}:{n}  {msg}" for f, n, msg in groups[(rule, file)]]
    for rule, file in unreasoned:
        lines.append(f"UNREASONED\t{rule}\t{file}\t{rows[(rule, file)][1]}")
    return lines, bool(new or gone or count or unreasoned)


def write_baseline(comments, rows, groups):
    """Return (text, kept, updated, added, removed) for the rewritten baseline.

    Existing rows keep their reason and get the fresh count; groups the
    findings no longer report are dropped rather than lingering forever.
    """
    kept = updated = added = removed = 0
    out = []
    for key in sorted(rows):
        if key in groups:
            if rows[key][0] == len(groups[key]):
                kept += 1
            else:
                updated += 1
            rows[key][0] = len(groups[key])
        else:
            removed += 1
            del rows[key]
    for key in sorted(groups):
        if key not in rows:
            added += 1
            rows[key] = [len(groups[key]), TODO_REASON]
    for comment in comments:
        out.append(comment)
    for rule, file in sorted(rows):
        count, reason = rows[(rule, file)]
        out.append(f"{rule}\t{file}\t{count}\t{reason}")
    return "\n".join(out) + "\n", kept, updated, added, removed


def run(argv):
    if len(argv) != 3 or argv[0] not in ("check", "write"):
        die("usage: erraudit-baseline.py {check,write} FINDINGS_JSON BASELINE_TXT")
    mode, findings_path, baseline_path = argv
    tool, groups = load_findings(findings_path)
    if mode == "check":
        if not Path(baseline_path).exists():
            die(f"baseline file {baseline_path} does not exist")
        _, rows = load_baseline(baseline_path)
        lines, mismatched = diff(tool, groups, rows)
        print("\n".join(lines))
        if not mismatched:
            print("erraudit audit: matches the baseline")
            return 0
        print(
            "fix a NEW finding, or dismiss it with `write` and replace its TODO reason; "
            "remove GONE rows; then re-run"
        )
        return 1
    if Path(baseline_path).exists():
        comments, rows = load_baseline(baseline_path)
    else:
        comments, rows = HEADER, {}
    text, kept, updated, added, removed = write_baseline(comments, rows, groups)
    Path(baseline_path).write_text(text, encoding="utf-8")
    print(
        f"baseline written: {kept} kept, {updated} count updated, "
        f"{added} added (need a reason), {removed} removed (no longer reported)"
    )
    return 0


def main():
    raise SystemExit(run(sys.argv[1:]))


if __name__ == "__main__":
    main()
