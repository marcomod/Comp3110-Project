"""Run the matcher and XML evaluator on both datasets and check the counts."""

import argparse
import csv
import importlib.util
import math
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import NamedTuple
from xml.etree import ElementTree

from export_evaluation_inputs import export_dataset


ROOT = Path(__file__).resolve().parent


class Scores(NamedTuple):
    total: int
    correct: int
    incorrect: int
    accuracy_pct: str
    evaluator_total: int
    evaluator_correct: int
    evaluator_incorrect: int
    evaluator_pct: str
    status: str


def load_evaluator(path):
    """Load the bundled XML evaluator or an alternative supplied with --evaluator."""
    if not path.is_file():
        raise FileNotFoundError(f"Missing {path}. Use --evaluator to point to XML_evaluator.py")
    spec = importlib.util.spec_from_file_location("XML_evaluator", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"Cannot import {path} as a Python module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not callable(getattr(module, "XMLevaluator", None)):
        raise ValueError(f"{path} must define XMLevaluator(base_file, test_file)")
    return module.XMLevaluator


def destinations(path):
    """Group every destination under its own old line, regardless of XML order."""
    result = defaultdict(set)
    for mapping in ElementTree.parse(path).findall("mapping"):
        old = int(mapping.findtext("old", ""))
        new = int(mapping.findtext("new", ""))
        if old < 1 or (new < 1 and new != -1):
            raise ValueError(f"Invalid mapping {old} to {new} in {path.name}")
        result[old].add(new)
    return result


def line_list(numbers):
    return " ".join(str(n) for n in sorted(numbers))


def check_case(expected_path, predicted_path, evaluator):
    expected = destinations(expected_path)
    if not expected:
        raise ValueError("Answer key contains no labeled old lines")
    predicted = destinations(predicted_path)
    mismatches = [
        (old, line_list(targets), line_list(predicted.get(old, set())) or "missing")
        for old, targets in sorted(expected.items())
        if predicted.get(old) != targets
    ]

    incorrect, correct, percent = evaluator(expected_path, predicted_path)
    total = len(expected)
    hits = total - len(mismatches)
    accuracy = 100 * hits / total
    issues = []
    if incorrect + correct != total:
        issues.append(f"evaluator counted {incorrect + correct} mappings for {total} old lines")
    if correct != hits:
        issues.append(f"evaluator credited {correct} matches, expected {hits}")
    if not issues and not math.isclose(percent, accuracy, abs_tol=0.005):
        issues.append(f"evaluator reported {percent}% for {hits}/{total}")
    row = Scores(
        total, hits, len(mismatches), f"{accuracy:.2f}",
        incorrect + correct, correct, incorrect, f"{percent:.2f}",
        "review" if issues else "ok",
    )
    return row, mismatches, issues


def summarize(rows):
    # Weight each labeled line equally, even when the file sizes differ.
    total = sum(row.total for row in rows)
    correct = sum(row.correct for row in rows)
    evaluator_total = sum(row.evaluator_total for row in rows)
    evaluator_correct = sum(row.evaluator_correct for row in rows)
    return Scores(
        total, correct, total - correct, f"{100 * correct / total:.2f}",
        evaluator_total, evaluator_correct, evaluator_total - evaluator_correct,
        f"{100 * evaluator_correct / evaluator_total:.2f}" if evaluator_total else "",
        "review" if any(row.status == "review" for row in rows) else "ok",
    )


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def evaluate_bundle(folder, evaluator):
    subsets = {"": "all", "true": "checked", "false": "unchecked"}
    with (folder / "cases.csv").open(encoding="utf-8", newline="") as stream:
        for case in csv.DictReader(stream):
            name = case["case"]
            label = f"{folder.parent.name}/{folder.name}/{name}"
            try:
                scores, errors, issues = check_case(
                    folder / case["expected"], folder / case["predicted"], evaluator
                )
            except (ValueError, ElementTree.ParseError) as error:
                raise ValueError(f"{label}: {error}") from error
            for issue in issues:
                print(f"Warning: {label}: {issue}", file=sys.stderr)
            yield subsets[case["checked"]], name, scores, errors


def run(group, instructor, output, evaluator, mode="both"):
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Output path already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    modes = ("baseline", "default") if mode == "both" else (mode,)
    results = []
    failures = []
    buckets = defaultdict(list)
    with TemporaryDirectory(prefix=".run-", dir=output.parent) as temporary:
        report = Path(temporary) / "report"
        for current in modes:
            for dataset, source in (("group", group), ("instructor", instructor)):
                folder = report / current / dataset
                export_dataset(dataset, source, folder, baseline=current == "baseline")
                for subset, name, scores, errors in evaluate_bundle(folder, evaluator):
                    key = (current, dataset, subset)
                    buckets[key].append(scores)
                    results.append((*key, name, *scores))
                    failures.extend((*key, name, *error) for error in errors)

        header = ("mode", "dataset", "subset")
        summary = [(key, len(rows), summarize(rows)) for key, rows in buckets.items()]
        write_csv(
            report / "summary.csv", (*header, "cases", *Scores._fields),
            ((*key, size, *scores) for key, size, scores in summary),
        )
        write_csv(report / "results.csv", (*header, "case", *Scores._fields), results)
        write_csv(
            report / "mismatches.csv",
            (*header, "case", "old_line", "expected", "predicted"), failures,
        )
        report.rename(output)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for XML inputs and CSV results")
    parser.add_argument("--group", type=Path, default=ROOT / "dataset",
                        help="group file pairs (default: dataset)")
    parser.add_argument("--instructor", type=Path, default=ROOT.parent / "eclipseTest",
                        help="extracted Eclipse files (default: ../eclipseTest)")
    parser.add_argument("--evaluator", type=Path, default=ROOT / "XML_evaluator.py",
                        help="Python file providing XMLevaluator (default: XML_evaluator.py)")
    parser.add_argument("--mode", choices=("baseline", "default", "both"), default="both",
                        help="matcher modes to run (default: both)")
    args = parser.parse_args()
    try:
        evaluator = load_evaluator(args.evaluator)
        summary = run(args.group, args.instructor, args.output, evaluator, args.mode)
    except (OSError, ValueError, ImportError, subprocess.CalledProcessError) as error:
        parser.error(str(error))

    for (mode, dataset, subset), cases, scores in summary:
        label = dataset if dataset == "group" else f"{dataset} ({subset})"
        print(f"{mode} {label} (cases: {cases}): {scores.correct}/{scores.total} old lines "
              f"({scores.accuracy_pct}%) [{scores.status}]")
    print(f"Results saved in {args.output}")


if __name__ == "__main__":
    main()
