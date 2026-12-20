import unittest

from lhdiff import match_lines
from similarity import score_pair


class SimilarityTest(unittest.TestCase):
    def test_identical_and_edited_content_without_context(self):
        self.assertEqual(score_pair(["hello"], ["hello"], 1, 1), 1.0)
        edited = score_pair(["hello world"], ["hello there"], 1, 1)
        self.assertGreater(edited, score_pair(["hello world"], ["xyz"], 1, 1))
        self.assertLess(edited, 1.0)

    def test_context_distinguishes_duplicate_content(self):
        old = ["before", "target", "after"]
        new = ["other", "target", "different", "before", "target", "after"]
        self.assertGreater(score_pair(old, new, 2, 5), score_pair(old, new, 2, 2))

    def test_context_skips_blank_lines_and_stays_on_same_side(self):
        old = ["before", "", "target", "after"]
        same = ["before", "target", "", "after"]
        swapped = ["after", "target", "before"]
        self.assertAlmostEqual(score_pair(old, same, 3, 2), 1.0)
        self.assertGreater(score_pair(old, same, 3, 2), score_pair(old, swapped, 3, 2))

    def test_missing_context_does_not_look_like_an_exact_match(self):
        self.assertLess(score_pair(["before", "target"], ["target"], 2, 1), 1.0)

    def test_blank_candidates_and_invalid_indices(self):
        self.assertEqual(score_pair([" "], [""], 1, 1), 0.0)
        for old_number, new_number in [(0, 1), (1, 2), (-1, 1)]:
            with self.subTest(old_number=old_number, new_number=new_number):
                with self.assertRaises(ValueError):
                    score_pair(["a"], ["a"], old_number, new_number)

    def test_existing_matcher_can_use_scorer_for_edited_line(self):
        old = ["start", "total = price * 2", "end"]
        new = ["start", "total = price * 3", "end"]
        self.assertIn((2, 2), match_lines(old, new, score_pair=score_pair))


if __name__ == "__main__":
    unittest.main()

