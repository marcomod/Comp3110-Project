import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from functools import partial
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from lhdiff import main, match_lines


class MatchLinesTest(unittest.TestCase):
    def test_disabling_scoring_keeps_unchanged_lines_and_splits(self):
        old = ["HEADER", "old body", "end"]
        new = ["header", "inserted", "new body", "end"]

        self.assertEqual(match_lines(old, new, score_pair=None), [(1, 1), (3, 4)])
        self.assertEqual(
            match_lines(["a + b"], ["a", "+ b"], score_pair=None), [(1, 1), (1, 2)]
        )

    def test_default_scorer_uses_context_to_choose_between_identical_edits(self):
        old = ["begin quote", "return amount + tax", "end quote"]
        new = [
            "unrelated", "return amount + fee", "other",
            "begin quote", "return amount + fee", "end quote",
        ]

        self.assertEqual(match_lines(old, new), [(1, 4), (2, 5), (3, 6)])

    def test_split_completes_a_scored_match_without_repeating_it(self):
        def score_pair(old_lines, new_lines, old_number, new_number):
            return 0.9 if new_number == 2 else 0.0

        self.assertEqual(
            match_lines(["a + b"], ["a", "+", "b"], score_pair=score_pair),
            [(1, 1), (1, 2), (1, 3)],
        )

    def test_split_cannot_take_a_fragment_matched_to_another_line(self):
        def score_pair(old_lines, new_lines, old_number, new_number):
            return 0.9 if (old_number, new_number) == (2, 2) else 0.0

        self.assertEqual(
            match_lines(["left right", "right!"], ["left", "right"], score_pair=score_pair),
            [(2, 2)],
        )

    def test_scorer_receives_normalized_files_and_unmatched_line_numbers(self):
        old = ["  Shared   header", "first old", "second old", "end"]
        new = ["SHARED header", "  inserted   line", "first new", "second new", "end"]
        scores = {
            (2, 2): 0.20,
            (2, 3): 0.86,
            (2, 4): 0.79,
            (3, 2): 0.10,
            (3, 3): 0.95,
            (3, 4): 0.60,
        }

        def score_pair(old_lines, new_lines, old_number, new_number):
            self.assertEqual(old_lines, ["shared header", "first old", "second old", "end"])
            self.assertEqual(
                new_lines, ["shared header", "inserted line", "first new", "second new", "end"]
            )
            return scores[old_number, new_number]

        self.assertEqual(
            match_lines(old, new, score_pair=score_pair),
            [(1, 1), (2, 4), (3, 3), (4, 5)],
        )


class CommandLineTest(unittest.TestCase):
    def run_with_matcher(self, old_text, new_text, matcher, *options):
        with TemporaryDirectory() as directory:
            old = Path(directory) / "old.txt"
            new = Path(directory) / "new.txt"
            old.write_text(old_text, encoding="utf-8")
            new.write_text(new_text, encoding="utf-8")
            output = StringIO()
            argv = ["lhdiff.py", *options, str(old), str(new)]
            with patch.object(sys, "argv", argv), patch("lhdiff.match_lines", matcher):
                with redirect_stdout(output):
                    main()
            return output.getvalue()

    def test_baseline_bypasses_the_matcher_and_keeps_only_unchanged_lines(self):
        old = "  Shared   Header\nold value\nend\n"
        new = "shared header\ninserted\nnew value\nEND\n"
        matcher = Mock(return_value=[(1, 1), (2, 3), (3, 4)])

        self.assertEqual(
            self.run_with_matcher(old, new, matcher, "--baseline"),
            "1-1\n2--1\n3-4\n",
        )
        matcher.assert_not_called()
        self.assertEqual(self.run_with_matcher(old, new, matcher), "1-1\n2-3\n3-4\n")
        matcher.assert_called_once()

    def test_scored_move_and_edit_keep_unchanged_lines_and_resolve_competition(self):
        # Both the edit and the removed line compete for new line 4.
        scores = {(2, 5): 1.0, (5, 4): 0.90, (6, 4): 0.70}

        def score_pair(old_lines, new_lines, old_number, new_number):
            return scores.get((old_number, new_number), 0.0)

        output = self.run_with_matcher(
            "start\nmove\nfixed 1\nfixed 2\nold name\nremove\nend\n",
            "start\nfixed 1\nfixed 2\nnew name\nmove\nend\n",
            partial(match_lines, score_pair=score_pair),
        )
        self.assertEqual(output, "1-1\n2-5\n3-2\n4-3\n5-4\n6--1\n7-6\n")

    def test_prints_every_destination_under_the_original_line(self):
        def multiple_destinations(old_lines, new_lines):
            return [(1, 1), (2, 2), (2, 3), (4, 4)]

        output = self.run_with_matcher(
            "start\nleft right\nremove\nend\n",
            "start\nleft\nright\nend\n",
            multiple_destinations,
        )
        self.assertEqual(output, "1-1\n2-2\n2-3\n3--1\n4-4\n")

    def assert_cli_modes(self, old_text, new_text, *, default, baseline):
        with TemporaryDirectory() as directory:
            old = Path(directory) / "old.txt"
            new = Path(directory) / "new.txt"
            old.write_text(old_text, encoding="utf-8")
            new.write_text(new_text, encoding="utf-8")
            command = [sys.executable, str(Path(__file__).with_name("lhdiff.py")), old, new]

            self.assertEqual(subprocess.check_output(command, text=True), default)
            self.assertEqual(subprocess.check_output([*command, "--baseline"], text=True), baseline)

    def test_cli_matches_a_moved_edit_only_in_default_mode(self):
        self.assert_cli_modes(
            "start\nlimit = 5\nfirst\nsecond\nend\n",
            "start\nfirst\nsecond\nlimit = 8\nend\n",
            default="1-1\n2-4\n3-2\n4-3\n5-5\n",
            baseline="1-1\n2--1\n3-2\n4-3\n5-5\n",
        )

    def test_cli_finds_both_splits_only_in_default_mode(self):
        self.assert_cli_modes(
            "start\nelse if (a)\nremoved\nelse if (b)\nend\n",
            "start\nelse\nif (a)\nelse\nif (b)\nend\n",
            default="1-1\n2-2\n2-3\n3--1\n4-4\n4-5\n5-6\n",
            baseline="1-1\n2--1\n3--1\n4--1\n5-6\n",
        )

    def test_prints_deleted_line_as_negative_one(self):
        with TemporaryDirectory() as directory:
            old = Path(directory) / "old.txt"
            new = Path(directory) / "new.txt"
            old.write_text("first\ndeleted\nlast\n", encoding="utf-8")
            new.write_text("first\nlast\n", encoding="utf-8")

            output = subprocess.check_output(
                [sys.executable, str(Path(__file__).with_name("lhdiff.py")), str(old), str(new)],
                text=True,
            )

        self.assertEqual(output, "1-1\n2--1\n3-2\n")
