import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from instructor_xml import ExpectedMapping, load_instructor_dataset


class InstructorXmlTest(unittest.TestCase):
    def setUp(self):
        temp_directory = TemporaryDirectory()
        self.addCleanup(temp_directory.cleanup)
        self.directory = Path(temp_directory.name)
        self.xml_file = self.directory / "Example.xml"
        self.xml_file.write_text(
            """<TEST NAME="Example" FILE="Example.java">
  <VERSION NUMBER="1" CHECKED="TRUE">
    <LOCATION ORIG="1" NEW="1" />
  </VERSION>
  <VERSION NUMBER="2" CHECKED="TRUE">
    <LOCATION ORIG="2" NEW="3">
      <ALT NEW="4" />
      <ALT NEW="5" />
    </LOCATION>
    <LOCATION ORIG="3" NEW="-1" />
  </VERSION>
  <VERSION NUMBER="3" CHECKED="FALSE">
    <LOCATION ORIG="2" NEW="6" />
  </VERSION>
</TEST>
""",
            encoding="utf-8",
        )
        for number in (1, 2, 3):
            (self.directory / f"Example_{number}.java").write_text("\n" * 6, encoding="utf-8")
        (self.directory / "reissExampleOutput.out").write_text("ignored", encoding="utf-8")
        (self.directory / "Example.xml~").write_text("ignored", encoding="utf-8")

    def test_pairs_each_target_with_version_one(self):
        comparisons = load_instructor_dataset(self.directory)

        self.assertEqual(
            [(pair.old_file.name, pair.new_file.name) for pair in comparisons],
            [("Example_1.java", "Example_2.java"), ("Example_1.java", "Example_3.java")],
        )

    def test_preserves_split_targets_and_deletions(self):
        checked, _ = load_instructor_dataset(self.directory)

        self.assertTrue(checked.checked)
        self.assertEqual(
            checked.mappings,
            (ExpectedMapping(2, 3, (4, 5)), ExpectedMapping(3, -1)),
        )

    def test_returns_unchecked_labels_with_their_status(self):
        _, unchecked = load_instructor_dataset(str(self.directory))

        self.assertFalse(unchecked.checked)
        self.assertEqual(unchecked.mappings, (ExpectedMapping(2, 6),))

    def test_reports_missing_version_file(self):
        (self.directory / "Example_3.java").unlink()

        with self.assertRaisesRegex(FileNotFoundError, r"Example_3\.java"):
            load_instructor_dataset(self.directory)
