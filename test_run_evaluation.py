import csv
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from export_evaluation_inputs import _mapping_xml
from run_evaluation import check_case, run, summarize


class EvaluationTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.expected = self.root / "expected.xml"
        self.predicted = self.root / "predicted.xml"

    def compare(self, expected, predicted, result):
        self.expected.write_bytes(_mapping_xml(expected))
        self.predicted.write_bytes(_mapping_xml(predicted))
        evaluator = Mock(return_value=result)
        scores, errors, issues = check_case(self.expected, self.predicted, evaluator)
        evaluator.assert_called_once_with(self.expected, self.predicted)
        return scores, errors, issues

    def test_destinations_must_belong_to_the_same_old_line(self):
        scores, errors, issues = self.compare(
            [(92, 64), (92, 65)], [(92, 64), (93, 65)], (0, 2, 100)
        )
        self.assertEqual((scores.total, scores.correct), (1, 0))
        self.assertEqual((scores.evaluator_total, scores.evaluator_correct), (2, 2))
        self.assertEqual(scores.status, "review")
        self.assertTrue(issues)
        self.assertEqual(errors, [(92, "64 65", "64")])

    def test_destination_order_does_not_matter_and_deletions_count(self):
        scores, errors, issues = self.compare(
            [(92, 64), (92, 65), (93, -1)], [(92, 65), (93, -1), (92, 64)], (0, 2, 100)
        )
        self.assertEqual((scores.correct, scores.status), (2, "ok"))
        self.assertEqual((errors, issues), ([], []))

    def test_missing_prediction_is_not_a_deletion(self):
        scores, errors, issues = self.compare([(1, -1)], [], (1, 0, 0))
        self.assertEqual((scores.incorrect, scores.status), (1, "ok"))
        self.assertEqual(errors, [(1, "-1", "missing")])
        self.assertFalse(issues)

    def test_empty_answer_key_is_rejected_before_scoring(self):
        self.expected.write_bytes(_mapping_xml([]))
        self.predicted.write_bytes(_mapping_xml([(1, 2)]))
        evaluator = Mock()
        with self.assertRaisesRegex(ValueError, "no labeled old lines"):
            check_case(self.expected, self.predicted, evaluator)
        evaluator.assert_not_called()

    def test_totals_weight_by_old_line_and_keep_case_warnings(self):
        one, _, _ = self.compare([(1, 1)], [(1, 1)], (0, 1, 100))
        three, _, _ = self.compare([(1, 1), (2, 2), (3, 3)], [], (2, 1, 100 / 3))
        result = summarize([one, three])
        self.assertEqual((result.total, result.correct, result.accuracy_pct), (4, 1, "25.00"))
        self.assertEqual((result.evaluator_pct, result.status), ("50.00", "review"))

    def test_rejects_wrong_percentage_even_when_counts_match(self):
        scores, _, issues = self.compare([(1, 2)], [(1, 2)], (0, 1, 0))
        self.assertEqual(scores.status, "review")
        self.assertTrue(issues)

    def make_group(self):
        group = self.root / "dataset"
        pair = group / "pairA"
        pair.mkdir(parents=True)
        (pair / "oldA.txt").write_text("same\nremoved\n")
        (pair / "newA.txt").write_text("same\n")
        (pair / "lineMappingsA.xml").write_bytes(_mapping_xml([(2, -1)]))
        return group

    def test_cli_counts_a_split_once_with_the_bundled_evaluator(self):
        instructor = self.root / "eclipseTest"
        instructor.mkdir()
        (instructor / "Demo_1.java").write_text("else if (ready)\n")
        (instructor / "Demo_2.java").write_text("else\nif (ready)\n")
        (instructor / "Demo.xml").write_text(
            """<TEST FILE="Demo.java">
            <VERSION NUMBER="1" CHECKED="TRUE"/>
            <VERSION NUMBER="2" CHECKED="TRUE">
                <LOCATION ORIG="1" NEW="1"><ALT NEW="2"/></LOCATION>
            </VERSION>
            </TEST>"""
        )
        output = self.root / "results"
        subprocess.run(
            [sys.executable, Path(__file__).with_name("run_evaluation.py"), output,
             "--group", self.make_group(), "--instructor", instructor],
            check=True, capture_output=True,
        )
        with (output / "results.csv").open(newline="") as stream:
            rows = [r for r in csv.DictReader(stream) if r["case"] == "Demo_2"]
        self.assertEqual(
            {r["mode"]: (r["evaluator_total"], r["evaluator_correct"], r["status"]) for r in rows},
            {"baseline": ("1", "0", "ok"), "default": ("1", "1", "ok")},
        )

    def test_cli_imports_evaluator_and_separates_modes_and_unchecked_cases(self):
        group = self.make_group()
        instructor = self.root / "eclipseTest"
        instructor.mkdir()
        for version in (1, 2, 3):
            (instructor / f"Demo_{version}.java").write_text("same\n")
        (instructor / "Demo.xml").write_text(
            """<TEST FILE="Demo.java">
            <VERSION NUMBER="1" CHECKED="TRUE"/>
            <VERSION NUMBER="2" CHECKED="TRUE"><LOCATION ORIG="1" NEW="1"/></VERSION>
            <VERSION NUMBER="3" CHECKED="FALSE"><LOCATION ORIG="1" NEW="-1"/></VERSION>
            </TEST>"""
        )
        evaluator = self.root / "separate_evaluator.py"
        evaluator.write_text(
            "def XMLevaluator(base_file, test_file):\n"
            "    assert base_file.is_file() and test_file.is_file()\n"
            "    return (1, 0, 0) if base_file.parent.name == 'Demo_3' else (0, 1, 100)\n"
        )
        output = self.root / "results"
        subprocess.run(
            [sys.executable, Path(__file__).with_name("run_evaluation.py"), output,
             "--group", group, "--instructor", instructor, "--evaluator", evaluator],
            check=True, capture_output=True,
        )

        def rows(filename):
            with (output / filename).open(newline="") as stream:
                return list(csv.DictReader(stream))

        summary = rows("summary.csv")
        self.assertEqual(len(summary), 6)
        self.assertEqual(len(rows("results.csv")), 6)
        for mode in ("baseline", "default"):
            accuracies = {
                r["subset"]: r["accuracy_pct"] for r in summary if r["mode"] == mode
            }
            self.assertEqual(accuracies, {"all": "100.00", "checked": "100.00", "unchecked": "0.00"})
        self.assertEqual([r["case"] for r in rows("mismatches.csv")], ["Demo_3", "Demo_3"])
        with self.assertRaises(FileExistsError):
            run(group, instructor, output, Mock())
        self.assertEqual(rows("summary.csv"), summary)

    def test_failed_run_does_not_leave_a_partial_report(self):
        output = self.root / "incomplete"
        group = Path(__file__).parent / "dataset"
        evaluator = Mock(side_effect=ValueError("bad input"))
        with self.assertRaisesRegex(ValueError, "baseline/group/pairA: bad input"):
            run(group, self.root / "missing", output, evaluator, "baseline")
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
