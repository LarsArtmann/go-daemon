#!/usr/bin/env python3
"""Tests pinning the behaviour of scripts/check-rows.py.

Covers the row-completeness classification (COMPLETE / UNTOUCHED / PARTIAL),
the annotator marker format, code-span and separator exemptions, and a
seeded property sweep over randomly generated tables.
"""

import contextlib
import importlib.util
import io
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

checker_path = Path(__file__).with_name("check-rows.py")

# The property test calls check_file() in-process (a subprocess per variant
# would pay ~800 interpreter start-ups and dominate the docs gate). Loading
# by file path keeps the checker importable without package machinery.
_spec = importlib.util.spec_from_file_location("check_rows", checker_path)
check_rows = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_rows)


def run_in_process(content: str, dirname: str) -> int:
    """Run check_file on a temp file, swallowing its problem-line output."""
    md = Path(dirname) / "t.md"
    md.write_text(content)
    with contextlib.redirect_stdout(io.StringIO()):
        return check_rows.check_file(md)


def run_checker(content: str, dirname: str) -> subprocess.CompletedProcess:
    md = Path(dirname) / "t.md"
    md.write_text(content)
    return subprocess.run(
        [sys.executable, str(checker_path), str(md)], capture_output=True, text=True
    )


def table(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "--|" * len(header)]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines) + "\n"


def struck(cell: str) -> str:
    return f"~~{cell}~~"


class CheckRowsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_untouched_table_passes(self) -> None:
        """No ~~ anywhere: a clean table is fine."""
        r = run_checker(table(["a", "b"], [["1", "2"], ["3", "4"]]), self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_fully_struck_plain_passes(self) -> None:
        """Every cell of every data row plainly wrapped."""
        rows = [[struck("x"), struck("y")], [struck("p"), struck("q")]]
        r = run_checker(table(["a", "b"], rows), self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_fully_struck_marker_format_passes(self) -> None:
        """Annotator marker format: `~~task~~ done at `abc123`` in first cell."""
        rows = [["~~task~~ done at `abc123`", struck("x")], [struck("t2"), struck("y")]]
        r = run_checker(table(["a", "b"], rows), self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_partial_row_fails(self) -> None:
        """One unstruck cell inside an otherwise struck row: PARTIAL."""
        rows = [[struck("x"), struck("y")], [struck("p"), "q"]]
        r = run_checker(table(["a", "b"], rows), self.tmp.name)
        self.assertEqual(r.returncode, 1)
        self.assertIn("PARTIAL row", r.stdout)

    def test_mixed_table_fails(self) -> None:
        """One fully struck row next to a clean row in the same table."""
        rows = [[struck("x"), struck("y")], ["p", "q"]]
        r = run_checker(table(["a", "b"], rows), self.tmp.name)
        self.assertEqual(r.returncode, 1)
        self.assertIn("row in a struck table", r.stdout)

    def test_code_span_tildes_ignored(self) -> None:
        """Tildes inside an inline code span are not strikethrough."""
        r = run_checker(table(["a", "b"], [["`~~x~~`", "plain"]]), self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_two_dash_separator_recognised(self) -> None:
        """A `|--|--|` separator row is not a data row."""
        lines = [
            "| a | b |",
            "|--|--|",
            f"| {struck('x')} | {struck('y')} |",
        ]
        r = run_checker("\n".join(lines) + "\n", self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_header_only_table_passes(self) -> None:
        """Header plus separator, no data rows: nothing to check."""
        r = run_checker(table(["a", "b"], []), self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_prose_tildes_ignored(self) -> None:
        """~~ in ordinary prose outside any table is not table data."""
        content = "Some prose ~~struck words~~ here.\n\n" + table(
            ["a", "b"], [["1", "2"]]
        )
        r = run_checker(content, self.tmp.name)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_second_table_failure_names_its_header_line(self) -> None:
        """Two tables, second one partial: the report points at table two."""
        first = table(["h1a", "h1b"], [[struck("x"), struck("y")]])
        second = table(["h2a", "h2b"], [["p", struck("q")]])
        r = run_checker(first + "\n" + second, self.tmp.name)
        self.assertEqual(r.returncode, 1)
        second_header_line = 1 + len(first.splitlines()) + 1
        self.assertIn(f"table at line {second_header_line}", r.stdout)

    def test_property_random_tables(self) -> None:
        """Seeded property sweep over 200 random tables and 4 variants."""
        rng = random.Random(20261128)
        with tempfile.TemporaryDirectory() as tmp:
            for _ in range(200):
                cols = rng.randint(1, 6)
                nrows = rng.randint(1, 8)
                rows = [
                    [
                        "".join(rng.choices("abcdefghijkmnpqrstuvwxyz", k=4))
                        for _ in range(cols)
                    ]
                    for _ in range(nrows)
                ]
                header = [f"h{i}" for i in range(cols)]
                plain = table(header, rows)
                all_struck = table(header, [[struck(c) for c in row] for row in rows])

                rc = run_in_process(all_struck, tmp)
                self.assertEqual(rc, 0, f"all struck failed:\n{plain}")
                rc = run_in_process(plain, tmp)
                self.assertEqual(rc, 0, f"untouched failed:\n{plain}")

                # With a single data row, opening one cell turns the whole
                # row CLEAN (untouched table), not PARTIAL; only apply the
                # variant to tables with at least two data rows.
                if nrows >= 2:
                    one_open_rows = [[struck(c) for c in row] for row in rows]
                    i, j = rng.randrange(nrows), rng.randrange(cols)
                    one_open_rows[i][j] = rows[i][j]
                    rc = run_in_process(table(header, one_open_rows), tmp)
                    self.assertEqual(rc, 1, f"one-cell-open passed:\n{plain}")

                # With a single data row, leaving it unstruck makes the
                # table untouched, not mixed; the variant only applies to
                # tables with at least two data rows.
                if nrows >= 2:
                    one_row_open = [[struck(c) for c in row] for row in rows]
                    k = rng.randrange(nrows)
                    one_row_open[k] = list(rows[k])
                    rc = run_in_process(table(header, one_row_open), tmp)
                    self.assertEqual(rc, 1, f"one-row-open passed:\n{plain}")


if __name__ == "__main__":
    unittest.main()
