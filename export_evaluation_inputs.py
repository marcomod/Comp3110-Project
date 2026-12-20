"""Prepare expected and predicted XML files for the line mapping evaluator."""

import argparse
import csv
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Iterable, Optional
from xml.etree import ElementTree

from instructor_xml import load_instructor_dataset


@dataclass(frozen=True)
class EvaluationInput:
    name: str
    old_file: Path
    new_file: Path
    expected_xml: bytes
    checked: Optional[bool] = None


def _mapping_xml(pairs: Iterable[tuple[int, int]]) -> bytes:
    root = ElementTree.Element("linemappings")
    for old_line, new_line in pairs:
        mapping = ElementTree.SubElement(root, "mapping")
        ElementTree.SubElement(mapping, "old").text = str(old_line)
        ElementTree.SubElement(mapping, "new").text = str(new_line)
    ElementTree.indent(root, space="    ")
    return ElementTree.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def _group_cases(dataset: Path) -> list[EvaluationInput]:
    cases = []
    for folder in sorted(dataset.glob("pair*")):
        if not folder.is_dir():
            continue
        suffix = folder.name.removeprefix("pair")
        cases.append(
            EvaluationInput(
                name=folder.name,
                old_file=folder / f"old{suffix}.txt",
                new_file=folder / f"new{suffix}.txt",
                expected_xml=(folder / f"lineMappings{suffix}.xml").read_bytes(),
            )
        )
    return cases


def _instructor_cases(dataset: Path) -> list[EvaluationInput]:
    cases = []
    for comparison in load_instructor_dataset(dataset):
        pairs = (
            (mapping.old_line, destination)
            for mapping in comparison.mappings
            for destination in (mapping.new_line, *mapping.alternate_new_lines)
        )
        cases.append(
            EvaluationInput(
                name=comparison.new_file.stem,
                old_file=comparison.old_file,
                new_file=comparison.new_file,
                expected_xml=_mapping_xml(pairs),
                checked=comparison.checked,
            )
        )
    return cases


def _predict(case: EvaluationInput, *, baseline: bool = False) -> bytes:
    # Only the old line determines whether a prediction can be evaluated.
    # Keep every destination, including mistakes and unmatched lines.
    try:
        key = ElementTree.fromstring(case.expected_xml)
        labeled = {int(mapping.findtext("old", "")) for mapping in key.findall("mapping")}
    except (ElementTree.ParseError, ValueError) as error:
        raise ValueError(f"Invalid answer key for {case.name}: {error}") from error

    matcher = Path(__file__).with_name("lhdiff.py")
    command = [sys.executable, str(matcher), str(case.old_file), str(case.new_file)]
    if baseline:
        command.append("--baseline")
    output = subprocess.check_output(command, encoding="utf-8")
    pairs = []
    for line in output.splitlines():
        old_line, new_line = map(int, line.split("-", 1))
        if old_line in labeled:
            pairs.append((old_line, new_line))
    return _mapping_xml(pairs)


def _write_bundle(
    cases: list[EvaluationInput], dataset: Path, output: Path, *, baseline: bool = False
) -> None:
    if not cases:
        raise ValueError(f"No file pairs found in {dataset}")
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Output path already exists: {output}")

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".evaluation-", dir=output.parent) as temporary:
        bundle = Path(temporary) / "inputs"
        bundle.mkdir()
        with (bundle / "cases.csv").open("w", encoding="utf-8", newline="") as manifest:
            rows = csv.writer(manifest)
            rows.writerow(("case", "old_file", "new_file", "checked", "expected", "predicted"))
            for case in cases:
                case_dir = bundle / case.name
                case_dir.mkdir()
                expected = case_dir / "expected.xml"
                predicted = case_dir / "predicted.xml"
                expected.write_bytes(case.expected_xml)
                predicted.write_bytes(_predict(case, baseline=baseline))
                checked = "" if case.checked is None else str(case.checked).lower()
                rows.writerow((
                    case.name,
                    case.old_file.relative_to(dataset).as_posix(),
                    case.new_file.relative_to(dataset).as_posix(),
                    checked,
                    expected.relative_to(bundle).as_posix(),
                    predicted.relative_to(bundle).as_posix(),
                ))
        bundle.rename(output)


def main() -> None:
    parser = argparse.ArgumentParser(description="Export XML inputs for the evaluator.")
    parser.add_argument("dataset_type", choices=("group", "instructor"))
    parser.add_argument("dataset", type=Path, help="path to the input dataset folder")
    parser.add_argument("output", type=Path, help="path to a new output directory")
    parser.add_argument(
        "--baseline", action="store_true",
        help="use the unchanged-line baseline for every comparison",
    )
    args = parser.parse_args()

    load_cases = _group_cases if args.dataset_type == "group" else _instructor_cases
    try:
        cases = load_cases(args.dataset)
        _write_bundle(cases, args.dataset, args.output, baseline=args.baseline)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
    print(f"Saved XML for {len(cases)} comparisons in {args.output}")


if __name__ == "__main__":
    main()
