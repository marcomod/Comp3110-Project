import csv
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree


EXPORTER = Path(__file__).with_name("export_evaluation_inputs.py")


def read_pairs(path):
    return [
        (int(mapping.findtext("old")), int(mapping.findtext("new")))
        for mapping in ElementTree.parse(path).getroot().findall("mapping")
    ]


class EvaluationInputsTest(unittest.TestCase):
    def test_group_export_copies_the_labels_and_includes_unmatched_predictions(self):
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
            self.assertEqual(read_pairs(output / "pairA/predicted.xml"), [(1, 1), (2, -1)])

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
            output = Path(directory) / "export"

            subprocess.run(
                [sys.executable, str(EXPORTER), "instructor", dataset, output],
                check=True,
                capture_output=True,
            )

            self.assertEqual(read_pairs(output / "Example_2/expected.xml"), [(2, 2), (2, 3)])
            with (output / "cases.csv").open(encoding="utf-8", newline="") as manifest:
                row, = csv.DictReader(manifest)
            self.assertEqual(row["checked"], "false")
            self.assertEqual(row["old_file"], "Example_1.java")
            self.assertEqual(row["new_file"], "Example_2.java")
