import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import lhdiff
from split_detection import detect_splits


class SplitTests(unittest.TestCase):
    def test_synthetic_92_to_64_and_65(self):
        old = [""] * 91 + ["return f(a, b);"]
        new = [""] * 63 + ["RETURN f(a,", "  b);"]
        self.assertEqual(detect_splits(old, new), [(92, 64), (92, 65)])

    def test_middle_anchor_is_preserved(self):
        matches = [(1, 2)]
        result = detect_splits(["a + b"], ["a", "+", "b"], matches)
        self.assertEqual(result, [(1, 1), (1, 3)])
        self.assertEqual(matches, [(1, 2)])

    def test_other_owner_blocks_split(self):
        self.assertEqual(detect_splits(["abc", "bc"], ["a", "bc"], [(2, 2)]), [])

    def test_cannot_extend_a_match_elsewhere(self):
        self.assertEqual(detect_splits(["ab"], ["a", "b", "x"], [(1, 3)]), [])

    def test_overlapping_splits_use_each_destination_once(self):
        self.assertEqual(detect_splits(["ab", "bcd"], ["a", "b", "cd"]),
                         [(2, 2), (2, 3)])

    def test_anchor_beats_longer_unmatched_candidate(self):
        self.assertEqual(detect_splits(["ab", "bcd"], ["a", "b", "cd"], [(1, 1)]),
                         [(1, 2)])

    def test_no_duplicate_predictions(self):
        old, new = ["ab", "ab"], ["a", "b"]
        found = detect_splits(old, new)
        self.assertEqual(found, [(1, 1), (1, 2)])
        self.assertEqual(detect_splits(old, new, found), [])

    def test_reject_partial_or_noncontiguous_splits(self):
        for new in ([], ["ab"], ["a", " ", "b"], ["a", "x", "b"], ["a", "c"]):
            with self.subTest(new=new):
                self.assertEqual(detect_splits(["ab"], new), [])

    def test_configurable_limit(self):
        self.assertEqual(detect_splits(["abc"], list("abc"), max_parts=2), [])
        with self.assertRaises(ValueError):
            detect_splits([], [], max_parts=1)

    def test_cli_with_detector_attached(self):
        def match(old, new):
            pairs = lhdiff.find_unchanged_lines(old, new).matches
            return sorted(pairs + detect_splits(old, new, pairs))

        with TemporaryDirectory() as folder:
            a, b = Path(folder) / "old", Path(folder) / "new"
            a.write_text("header\na+b\ndeleted", encoding="utf8")
            b.write_text("header\na+\nb", encoding="utf8")
            output = StringIO()
            with patch("lhdiff.match_lines", match), redirect_stdout(output), patch(
                "sys.argv", ["lhdiff.py", str(a), str(b)]
            ):
                lhdiff.main()
            self.assertEqual(output.getvalue().splitlines(), ["1-1", "2-2", "2-3", "3--1"])
