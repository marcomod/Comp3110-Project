import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluator import evaluate


def xml(pairs):
    return "<linemappings>" + "".join(
        f"<mapping><old>{old}</old><new>{new}</new></mapping>" for old, new in pairs
    ) + "</linemappings>"


class EvaluatorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.key = Path(self.tmp.name) / "expected.xml"
        self.pred = Path(self.tmp.name) / "predicted.xml"

    def score(self, expected, predicted):
        self.key.write_text(xml(expected), encoding="utf-8")
        self.pred.write_text(xml(predicted), encoding="utf-8")
        return evaluate(self.key, self.pred)

    def test_split_requires_both_destinations_for_same_old_line(self):
        result = self.score([(92, 64), (92, 65)], [(92, 64), (93, 65)])
        self.assertEqual((result.correct, result.incorrect, result.percent), (0, 1, 0))
        self.assertEqual(result.mismatches[0].predicted, {64})
        self.assertEqual(self.score([(92, 64), (92, 65)], [(92, 65), (92, 64)]).percent, 100)
        self.assertEqual(self.score([(92, 64), (92, 65)], [(92, 64), (92, 65), (92, 66)]).percent, 0)

    def test_missing_deletion_and_unlabeled_predictions(self):
        result = self.score([(1, -1), (2, 3), (3, 4)], [(1, -1), (2, -1), (9, 9)])
        self.assertEqual((result.correct, result.incorrect), (1, 2))
        self.assertEqual([m.old_line for m in result.mismatches], [2, 3])
        self.assertEqual(result.mismatches[1].predicted, set())

    def test_empty_key_has_undefined_score_even_with_predictions(self):
        self.assertEqual(self.score([], [(1, 1)]).percent, -1)
        self.assertEqual(self.score([], []).percent, -1)

    def test_invalid_mapping_raises_error(self):
        self.key.write_text(xml([(0, 1)]), encoding="utf-8")
        self.pred.write_text(xml([]), encoding="utf-8")
        with self.assertRaises(ValueError):
            evaluate(self.key, self.pred)

    def test_cli_calls_evaluator(self):
        self.score([(1, 2)], [(1, 3)])
        result = subprocess.run([sys.executable, str(Path(__file__).with_name("evaluator.py")), str(self.key), str(self.pred)], capture_output=True, text=True, check=True)
        self.assertIn("incorrect: 1", result.stdout)
        self.assertIn("Old line 1", result.stdout)


if __name__ == "__main__":
    unittest.main()

class OriginalInterfaceTest(unittest.TestCase):
    def test_legacy_function_returns_three_counts(self):
        from XML_evaluator import XMLevaluator
        from io import StringIO

        expected = StringIO(xml([(92, 64), (92, 65)]))
        predicted = StringIO(xml([(92, 64), (93, 65)]))
        self.assertEqual(XMLevaluator(expected, predicted), (1, 0, 0))


if __name__ == "__main__":
    unittest.main()
