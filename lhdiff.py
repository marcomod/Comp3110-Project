"""Track unchanged, edited, moved and split lines between two file versions."""

import argparse
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
from typing import Callable, Optional

from candidates import shortlist_candidates
from resolver import resolve_matches
from similarity import score_pair as default_scorer
from split_detection import detect_splits


@dataclass
class DiffResult:
    """Matches and unmatched lines, using 1-based line numbers."""

    matches: list[tuple[int, int]]
    unmatched_old: list[int]
    unmatched_new: list[int]


def normalize_line(line: str) -> str:
    return " ".join(line.lower().split())


def find_unchanged_lines(old_lines: list[str], new_lines: list[str]) -> DiffResult:
    """Find in-order matches after normalization and keep unmatched line numbers."""
    old_normalized = [normalize_line(line) for line in old_lines]
    new_normalized = [normalize_line(line) for line in new_lines]
    return _diff_normalized_lines(old_normalized, new_normalized)


def _diff_normalized_lines(old_lines: list[str], new_lines: list[str]) -> DiffResult:
    matcher = SequenceMatcher(None, old_lines, new_lines, autojunk=False)

    result = DiffResult(matches=[], unmatched_old=[], unmatched_new=[])
    for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes():
        old_numbers = range(old_start + 1, old_end + 1)
        new_numbers = range(new_start + 1, new_end + 1)
        if tag == "equal":
            result.matches.extend(zip(old_numbers, new_numbers))
        else:
            result.unmatched_old.extend(old_numbers)
            result.unmatched_new.extend(new_numbers)

    return result


def match_lines(
    old_lines: list[str],
    new_lines: list[str],
    *,
    score_pair: Optional[Callable[[list[str], list[str], int, int], float]] = default_scorer,
) -> list[tuple[int, int]]:
    """Return 1-based (old, new) line mappings for the two files.

    Match unchanged lines, score the remaining candidates using content and
    context, then detect splits. A custom scorer receives both normalized
    files and two 1-based line numbers and returns a score from zero to one.
    Pass score_pair=None to skip scoring while keeping split detection.
    """
    old_normalized = [normalize_line(line) for line in old_lines]
    new_normalized = [normalize_line(line) for line in new_lines]
    diff = _diff_normalized_lines(old_normalized, new_normalized)
    matches = diff.matches
    if score_pair is not None:
        shortlists = shortlist_candidates(
            old_normalized, new_normalized, diff.unmatched_old, diff.unmatched_new
        )
        scored_candidates = (
            (
                old_number,
                new_number,
                score_pair(old_normalized, new_normalized, old_number, new_number),
            )
            for old_number, new_numbers in shortlists.items()
            for new_number in new_numbers
        )
        matches.extend(resolve_matches(scored_candidates))

    splits = detect_splits(old_lines, new_lines, matches)
    return sorted(matches + splits)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Print old-new line pairs, using -1 for unmatched old lines."
    )
    parser.add_argument("old_file", type=Path, help="path to the older version")
    parser.add_argument("new_file", type=Path, help="path to the newer version")
    parser.add_argument(
        "--baseline", action="store_true",
        help="match only lines unchanged after case and whitespace normalization",
    )
    args = parser.parse_args()

    try:
        with args.old_file.open(encoding="utf-8") as old_file:
            old_lines = old_file.readlines()
        with args.new_file.open(encoding="utf-8") as new_file:
            new_lines = new_file.readlines()
    except (OSError, UnicodeError) as error:
        parser.error(str(error))

    if args.baseline:
        matches = find_unchanged_lines(old_lines, new_lines).matches
    else:
        matches = match_lines(old_lines, new_lines)

    matches_by_old_line: dict[int, list[int]] = {}
    for old_number, new_number in matches:
        matches_by_old_line.setdefault(old_number, []).append(new_number)

    for old_number in range(1, len(old_lines) + 1):
        for new_number in matches_by_old_line.get(old_number, [-1]):
            print(f"{old_number}-{new_number}")


if __name__ == "__main__":
    main()
