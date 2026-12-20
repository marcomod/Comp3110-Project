import csv
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree

from export_evaluation_inputs import EvaluationInput, _predict, main


EXPORTER = Path(__file__).with_name("export_evaluation_inputs.py")


def read_pairs(path):
    return [
        (int(mapping.findtext("old")), int(mapping.findtext("new")))
        for mapping in ElementTree.parse(path).getroot().findall("mapping")
    ]


class EvaluationInputsTest(unittest.TestCase):
    def test_matcher_gets_the_baseline_flag_only_when_requested(self):
        dataset = EXPORTER.parent / "dataset"
        for options in ([], ["--baseline"]):
            with self.subTest(options=options), TemporaryDirectory() as directory:
                output = Path(directory) / "export"
                argv = [str(EXPORTER), *options, "group", str(dataset), str(output)]
                with patch.object(sys, "argv", argv), redirect_stdout(StringIO()):
                    with patch("subprocess.check_output", return_value="1--1\n") as run:
                        main()
                self.assertEqual(run.call_count, 5)
                for call in run.call_args_list:
                    self.assertEqual("--baseline" in call.args[0], bool(options))

    def test_group_export_keeps_labeled_deletions_and_skips_unlabeled_lines(self):
        with TemporaryDirectory() as directory:
            dataset = Path(directory) / "dataset"
            pair = dataset / "pairA"
            pair.mkdir(parents=True)
            (pair / "oldA.txt").write_text("same\ndeleted\n", encoding="utf-8")
            (pair / "newA.txt").write_text("same\n", encoding="utf-8")
            labels = b"<linemappings><mapping><old>2</old><new>-1</new></mapping></linemappings>\n"
            (pair / "lineMappingsA.xml").write_bytes(labels)
            output = Path(directory) / "export"

            subprocess.run(
                [sys.executable, str(EXPORTER), "group", dataset, output],
                check=True,
                capture_output=True,
            )

            self.assertEqual((output / "pairA/expected.xml").read_bytes(), labels)
            self.assertEqual(read_pairs(output / "pairA/predicted.xml"), [(2, -1)])

    def test_group_export_uses_each_pairs_own_labels(self):
        dataset = EXPORTER.parent / "dataset"
        with TemporaryDirectory() as directory:
            output = Path(directory) / "export"
            subprocess.run(
                [sys.executable, str(EXPORTER), "group", dataset, output],
                check=True,
                capture_output=True,
            )
            with (output / "cases.csv").open(encoding="utf-8", newline="") as manifest:
                rows = list(csv.DictReader(manifest))
            self.assertEqual([row["case"] for row in rows], [f"pair{x}" for x in "ABCDE"])
            for row in rows:
                with self.subTest(case=row["case"]):
                    expected = read_pairs(output / row["expected"])
                    labeled = {old for old, _ in expected}
                    predictions = read_pairs(output / row["predicted"])
                    self.assertEqual({old for old, _ in predictions}, labeled)

                    # Export what the matcher actually found, even when the key disagrees.
                    command = [
                        sys.executable, str(EXPORTER.with_name("lhdiff.py")),
                        dataset / row["old_file"], dataset / row["new_file"],
                    ]
                    raw = subprocess.check_output(command, text=True).splitlines()
                    self.assertEqual(
                        [f"{old}-{new}" for old, new in predictions],
                        [line for line in raw if int(line.partition("-")[0]) in labeled],
                    )
                    if row["case"] == "pairC":
                        self.assertEqual(len(labeled), 10)
                        self.assertIn((6, -1), expected)
                        baseline = subprocess.check_output([*command, "--baseline"], text=True)
                        self.assertIn("6--1", baseline.splitlines())

    def test_filter_keeps_wrong_and_repeated_destinations_without_filling_gaps(self):
        labels = b"""<linemappings>
            <mapping><old>92</old><new>64</new></mapping>
            <mapping><old>92</old><new>65</new></mapping>
            <mapping><old>94</old><new>67</new></mapping>
        </linemappings>"""
        case = EvaluationInput("example", Path("old.txt"), Path("new.txt"), labels)
        # The matcher assigned 65 to line 93 and skipped line 94 entirely.
        with patch("subprocess.check_output", return_value="92-64\n92-66\n93-65\n"):
            xml = ElementTree.fromstring(_predict(case))
        self.assertEqual(
            [(m.findtext("old"), m.findtext("new")) for m in xml.findall("mapping")],
            [("92", "64"), ("92", "66")],
        )

    def test_empty_key_keeps_no_predictions(self):
        case = EvaluationInput("empty", Path("old.txt"), Path("new.txt"), b"<linemappings/>")
        with patch("subprocess.check_output", return_value="1-1\n2--1\n"):
            self.assertEqual(ElementTree.fromstring(_predict(case)).findall("mapping"), [])

    def test_invalid_old_line_identifies_the_case(self):
        labels = b"<linemappings><mapping><old>bad</old><new>1</new></mapping></linemappings>"
        case = EvaluationInput("pairX", Path("old.txt"), Path("new.txt"), labels)
        with self.assertRaisesRegex(ValueError, "pairX"):
            _predict(case)

    def test_instructor_export_keeps_split_targets_and_unchecked_status(self):
        with TemporaryDirectory() as directory:
            dataset = Path(directory) / "eclipseTest"
            dataset.mkdir()
            (dataset / "Example_1.java").write_text("same\nleft right\n", encoding="utf-8")
            (dataset / "Example_2.java").write_text("same\nleft\nright\n", encoding="utf-8")
            (dataset / "Example.xml").write_text(
                """<TEST FILE="Example.java">
    <VERSION NUMBER="1" CHECKED="FALSE">
        <LOCATION ORIG="1" NEW="1" />
    </VERSION>
    <VERSION NUMBER="2" CHECKED="FALSE">
        <LOCATION ORIG="2" NEW="2"><ALT NEW="3" /></LOCATION>
    </VERSION>
</TEST>
""",
                encoding="utf-8",
            )
            split = [(2, 2), (2, 3)]
            for mode, options, predictions in (
                ("baseline", ["--baseline"], [(2, -1)]),
                ("default", [], split),
            ):
                with self.subTest(mode=mode):
                    output = Path(directory) / mode
                    subprocess.run(
                        [sys.executable, str(EXPORTER), *options, "instructor", dataset, output],
                        check=True,
                        capture_output=True,
                    )
                    self.assertEqual(read_pairs(output / "Example_2/expected.xml"), split)
                    self.assertEqual(read_pairs(output / "Example_2/predicted.xml"), predictions)
                    with (output / "cases.csv").open(encoding="utf-8", newline="") as manifest:
                        row, = csv.DictReader(manifest)
                    self.assertEqual(row["checked"], "false")
                    self.assertEqual(row["old_file"], "Example_1.java")
                    self.assertEqual(row["new_file"], "Example_2.java")
