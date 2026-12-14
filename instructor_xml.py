"""Load file pairs and labels from the instructor's Eclipse benchmark."""

from dataclasses import dataclass
from pathlib import Path
from typing import Union
from xml.etree import ElementTree


@dataclass(frozen=True)
class ExpectedMapping:
    """A label with its primary destination and any additional XML targets."""

    old_line: int
    new_line: int
    alternate_new_lines: tuple[int, ...] = ()


@dataclass(frozen=True)
class InstructorComparison:
    """One comparison of version 1 against a target version."""

    old_file: Path
    new_file: Path
    checked: bool
    mappings: tuple[ExpectedMapping, ...]


def load_instructor_dataset(directory: Union[str, Path]) -> list[InstructorComparison]:
    """Load all target versions from an extracted eclipseTest directory."""
    xml_files = sorted(Path(directory).glob("*.xml"))
    if not xml_files:
        raise FileNotFoundError(f"No instructor XML files found in {directory}")

    comparisons = []
    for xml_file in xml_files:
        comparisons.extend(_load_comparisons(xml_file))
    return comparisons


def _load_comparisons(xml_file: Path) -> list[InstructorComparison]:
    comparisons = []
    try:
        test = ElementTree.parse(xml_file).getroot()
        if test.tag != "TEST":
            raise ValueError(f"Expected a TEST element, got {test.tag}")

        source = Path(test.attrib["FILE"])
        old_file = _version_file(xml_file.parent, source, 1)
        for version in test.findall("VERSION"):
            number = int(version.attrib["NUMBER"])
            if number == 1:
                continue

            checked = version.attrib["CHECKED"].strip().upper()
            if checked not in {"TRUE", "FALSE"}:
                raise ValueError(f"Version {number} has invalid CHECKED value {checked!r}")

            mappings = tuple(_read_mapping(entry) for entry in version.findall("LOCATION"))
            comparisons.append(
                InstructorComparison(
                    old_file=old_file,
                    new_file=_version_file(xml_file.parent, source, number),
                    checked=checked == "TRUE",
                    mappings=mappings,
                )
            )
    except (ElementTree.ParseError, KeyError, ValueError) as error:
        raise ValueError(f"Could not read {xml_file}: {error}") from error
    return comparisons


def _version_file(directory: Path, source: Path, number: int) -> Path:
    path = directory / f"{source.stem}_{number}{source.suffix}"
    if not path.is_file():
        raise FileNotFoundError(f"Missing instructor source file {path}")
    return path


def _read_mapping(location: ElementTree.Element) -> ExpectedMapping:
    return ExpectedMapping(
        old_line=int(location.attrib["ORIG"]),
        new_line=int(location.attrib["NEW"]),
        alternate_new_lines=tuple(int(alt.attrib["NEW"]) for alt in location.findall("ALT")),
    )
