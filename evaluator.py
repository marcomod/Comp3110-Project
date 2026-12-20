"""Compare exported line-mapping XML files against a labeled answer key."""

import argparse
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree


@dataclass(frozen=True)
class Mismatch:
    old_line: int
    expected: frozenset[int]
    predicted: frozenset[int]


@dataclass(frozen=True)
class Evaluation:
    incorrect: int
    correct: int
    percent: float
    mismatches: tuple[Mismatch, ...]


def _read_mappings(path):
    root = ElementTree.parse(path).getroot()
    if root.tag != "linemappings":
        raise ValueError(f"{path}: expected a linemappings root")
    mappings = defaultdict(set)
    for entry in root.findall("mapping"):
        try:
            old = int(entry.findtext("old", ""))
            new = int(entry.findtext("new", ""))
        except ValueError as error:
            raise ValueError(f"{path}: mapping must contain integer old and new lines") from error
        if old < 1 or (new < 1 and new != -1):
            raise ValueError(f"{path}: invalid line numbers {old}, {new}")
        mappings[old].add(new)
    return mappings


def evaluate(base_file, test_file):
    """Return counts, percentage and mismatches for the labeled old lines.

    Each old line counts once; its complete set of destinations must match.
    Unlabeled predictions are ignored. An empty key has an undefined score (-1).
    """
    expected = _read_mappings(base_file)
    predicted = _read_mappings(test_file)
    mismatches = tuple(
        Mismatch(old, frozenset(destinations), frozenset(predicted.get(old, ())))
        for old, destinations in sorted(expected.items())
        if destinations != predicted.get(old, set())
    )
    incorrect = len(mismatches)
    correct = len(expected) - incorrect
    percent = 100.0 * correct / len(expected) if expected else -1.0
    return Evaluation(incorrect, correct, percent, mismatches)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_file", type=Path, help="answer-key XML")
    parser.add_argument("test_file", type=Path, help="predicted mappings XML")
    args = parser.parse_args()
    try:
        result = evaluate(args.base_file, args.test_file)
    except (OSError, ElementTree.ParseError, ValueError) as error:
        parser.error(str(error))
    if result.percent < 0:
        print("No valid mappings in answer key; accuracy is undefined (-1).")
    else:
        print(f"Correct: {result.correct}, incorrect: {result.incorrect}, accuracy: {result.percent:.2f}%")
    for mismatch in result.mismatches:
        print(f"Old line {mismatch.old_line}: expected {sorted(mismatch.expected)}, predicted {sorted(mismatch.predicted)}")


if __name__ == "__main__":
    main()
