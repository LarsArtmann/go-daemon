#!/usr/bin/env python3
"""Tests for erraudit-baseline.py: exit codes, report lines, and baseline rewriting."""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REAL_FINDINGS = Path("/home/lars/.cache/go-daemon-work/erraudit-v080.json")
_spec = importlib.util.spec_from_file_location(
    "erraudit_baseline", Path(__file__).with_name("erraudit-baseline.py")
)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def findings_doc(groups):
    """groups: list of (rule, file, line) triples turned into a valid findings document."""
    return {
        "tool": {"name": "erraudit", "version": "v0.8.0"},
        "summary": {},
        "findings": [
            {
                "rule": rule,
                "severity": "error",
                "message": "m",
                "position": {
                    "file": f"/repo/{file}",
                    "line": line,
                    "column": 1,
                    "offset": 0,
                },
            }
            for rule, file, line in groups
        ],
    }


def baseline_text(rows):
    return "".join(
        f"{rule}\t{file}\t{count}\treason here\n" for rule, file, count in rows
    )


class ErrauditBaselineTest(unittest.TestCase):
    def run_cli(self, mode, findings, baseline, cwd):
        proc = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("erraudit-baseline.py")),
                mode,
                str(findings),
                str(baseline),
            ],
            capture_output=True,
            text=True,
            cwd=cwd,
        )
        return proc.returncode, proc.stdout + proc.stderr

    def do_check(self, doc, baseline, lines=None):
        with tempfile.TemporaryDirectory() as tmp:
            fpath = Path(tmp) / "f.json"
            bpath = Path(tmp) / "b.txt"
            fpath.write_text(json.dumps(doc), encoding="utf-8")
            bpath.write_text(baseline, encoding="utf-8")
            return self.run_cli("check", fpath, bpath, tmp)

    def test_matching_baseline_exits_zero(self):
        doc = findings_doc([("r", "a.go", 1)])
        code, out = self.do_check(doc, baseline_text([("r", "a.go", 1)]))
        self.assertEqual(code, 0)
        self.assertIn("matches the baseline", out)

    def test_new_group_lists_detail_line(self):
        doc = findings_doc([("r", "a.go", 1), ("r", "b.go", 7)])
        code, out = self.do_check(doc, baseline_text([("r", "a.go", 1)]))
        self.assertEqual(code, 1)
        self.assertIn("NEW", out)
        self.assertIn("b.go:7", out)

    def test_gone_group_reported(self):
        doc = findings_doc([])
        code, out = self.do_check(doc, baseline_text([("r", "a.go", 2)]))
        self.assertEqual(code, 1)
        self.assertIn("GONE", out)

    def test_count_change_reported(self):
        doc = findings_doc([("r", "a.go", 1), ("r", "a.go", 2)])
        code, out = self.do_check(doc, baseline_text([("r", "a.go", 1)]))
        self.assertEqual(code, 1)
        self.assertIn("COUNT", out)

    def test_todo_reason_reported(self):
        doc = findings_doc([("r", "a.go", 1)])
        code, out = self.do_check(doc, "r\ta.go\t1\tTODO: something\n")
        self.assertEqual(code, 1)
        self.assertIn("UNREASONED", out)

    def test_moved_lines_do_not_matter(self):
        doc = findings_doc([("r", "a.go", 100), ("r", "a.go", 200)])
        code, out = self.do_check(doc, "r\ta.go\t2\tkept\n")
        self.assertEqual(code, 0)
        self.assertIn("matches the baseline", out)

    def test_three_field_baseline_row_exits_two(self):
        doc = findings_doc([("r", "a.go", 1)])
        code, out = self.do_check(doc, "r\ta.go\t1\n")
        self.assertEqual(code, 2)
        self.assertIn("four", out)

    def test_invalid_json_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            fpath = Path(tmp) / "f.json"
            bpath = Path(tmp) / "b.txt"
            fpath.write_text("{not json", encoding="utf-8")
            bpath.write_text("", encoding="utf-8")
            code, out = self.run_cli("check", fpath, bpath, tmp)
        self.assertEqual(code, 2)
        self.assertIn("invalid JSON", out)

    def test_write_updates_existing_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            fpath = Path(tmp) / "f.json"
            bpath = Path(tmp) / "b.txt"
            fpath.write_text(
                json.dumps(
                    findings_doc(
                        [
                            ("b", "b.go", 1),
                            ("a", "a.go", 3),
                            ("a", "a.go", 4),
                            ("new", "n.go", 9),
                        ]
                    )
                ),
                encoding="utf-8",
            )
            bpath.write_text(
                "# keep me\n" + baseline_text([("a", "a.go", 1), ("gone", "g.go", 2)]),
                encoding="utf-8",
            )
            code, out = self.run_cli("write", fpath, bpath, tmp)
            self.assertEqual(code, 0)
            self.assertIn("added (need a reason)", out)
            text = bpath.read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertEqual(lines[0], "# keep me")
        self.assertEqual(
            [ln.split("\t")[0] for ln in lines if not ln.startswith("#")],
            ["a", "b", "new"],
        )
        self.assertIn("a.go\t2\treason here", text)
        self.assertNotIn("g.go", text)
        self.assertIn(mod.TODO_REASON, text)

    def test_write_creates_baseline_with_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            fpath = Path(tmp) / "f.json"
            bpath = Path(tmp) / "b.txt"
            fpath.write_text(
                json.dumps(findings_doc([("r", "a.go", 1)])), encoding="utf-8"
            )
            code, out = self.run_cli("write", fpath, bpath, tmp)
            self.assertEqual(code, 0)
            text = bpath.read_text(encoding="utf-8")
        for line in mod.HEADER:
            self.assertIn(line, text)
        self.assertTrue(text.startswith("#"))

    @unittest.skipUnless(REAL_FINDINGS.exists(), f"{REAL_FINDINGS} not present")
    def test_real_findings_smoke(self):
        with tempfile.TemporaryDirectory() as tmp:
            bpath = Path(tmp) / "b.txt"
            code, _ = self.run_cli("write", REAL_FINDINGS, bpath, tmp)
            self.assertEqual(code, 0)
            code, out = self.run_cli("check", REAL_FINDINGS, bpath, tmp)
            self.assertEqual(code, 1)
            report = [
                ln
                for ln in out.splitlines()
                if ln.startswith(("NEW", "GONE", "COUNT", "UNREASONED"))
            ]
            self.assertTrue(report)
            self.assertTrue(all(ln.startswith("UNREASONED") for ln in report), out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
