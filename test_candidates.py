import unittest

from candidates import _fingerprint_lines, _simhash, _weighted_distance, shortlist_candidates


class SimHashTest(unittest.TestCase):
    def test_empty_and_single_character_lines(self):
        self.assertEqual(_simhash(""), 0)
        self.assertNotEqual(_simhash("a"), _simhash("b"))

    def test_repeated_character_pairs_have_more_votes(self):
        # Three "aa" pairs outvote the single "ab" pair at every bit.
        self.assertEqual(_simhash("aaaab"), _simhash("aa"))

    def test_context_uses_four_nonblank_lines_on_each_side(self):
        lines = ["outside", "a", "b", "", "c", "d", "target", "e", "", "f", "g", "h", "outside"]
        content, context = _fingerprint_lines(lines, [7])[7]
        self.assertEqual(content, _simhash("target"))
        self.assertEqual(context, _simhash("a b c d e f g h"))

    def test_content_and_context_distances_have_a_three_to_two_ratio(self):
        old = (0b101, 0b110)
        self.assertEqual(_weighted_distance(old, old), 0)
        self.assertEqual(_weighted_distance(old, (0b100, 0b110)), 3)
        self.assertEqual(_weighted_distance(old, (0b101, 0b100)), 2)


class ShortlistTest(unittest.TestCase):
    def test_small_edit_ranks_ahead_of_unrelated_line(self):
        old = ["return total + fee"]
        new = ["logger.info(message)", "return total + fees"]
        self.assertEqual(shortlist_candidates(old, new, [1], [1, 2], k=1), {1: [2]})

    def test_surrounding_lines_distinguish_identical_candidates(self):
        old = ["a", "b", "c", "d", "return", "e", "f", "g", "h"]
        new = ["start", "return", "stop"] + old
        self.assertEqual(shortlist_candidates(old, new, [5], [2, 8]), {5: [8, 2]})

    def test_only_unmatched_lines_are_considered(self):
        old = ["same", "old", "another"]
        new = ["same", "old", "edited"]
        self.assertEqual(shortlist_candidates(old, new, [2, 3], [3]), {2: [3], 3: [3]})

    def test_default_limit_breaks_ties_by_lower_line_number(self):
        candidates = shortlist_candidates([""], [""] * 20, [1], list(range(20, 0, -1)))
        self.assertEqual(candidates, {1: list(range(1, 16))})

    def test_no_unmatched_lines_on_either_side(self):
        self.assertEqual(shortlist_candidates([], ["new"], [], [1]), {})
        self.assertEqual(shortlist_candidates(["old"], [], [1], []), {1: []})

    def test_rejects_nonpositive_limits_and_out_of_range_line_numbers(self):
        for old, new, k in [(1, 1, 0), (1, 1, -1), (0, 1, 1), (1, 2, 1)]:
            with self.subTest(old=old, new=new, k=k), self.assertRaises(ValueError):
                shortlist_candidates(["old"], ["new"], [old], [new], k=k)
