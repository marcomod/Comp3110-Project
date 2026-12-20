"""Content and surrounding-line similarity for LHDiff candidates."""

from difflib import SequenceMatcher


CONTEXT_LINES = 4
CONTENT_WEIGHT = 0.7


def _similarity(left: str, right: str) -> float:
    return SequenceMatcher(None, left, right, autojunk=False).ratio()


def _neighbors(lines: list[str], index: int, step: int) -> list[str]:
    """Return up to four nonblank neighbors, nearest first, on one side."""
    result = []
    index += step
    while 0 <= index < len(lines) and len(result) < CONTEXT_LINES:
        if lines[index].strip():
            result.append(lines[index])
        index += step
    return result


def score_pair(old_lines: list[str], new_lines: list[str], old_number: int, new_number: int) -> float:
    """Score a candidate using normalized files and 1-based line numbers.

    Content contributes 70% and corresponding nonblank neighbors on each side
    contribute 30%. Missing neighbors score zero. If neither file has any
    context, use content alone. Identical blank lines score zero as candidates.
    """
    if not 1 <= old_number <= len(old_lines) or not 1 <= new_number <= len(new_lines):
        raise ValueError("Candidate line number is out of range")
    old_index, new_index = old_number - 1, new_number - 1
    old_line, new_line = old_lines[old_index], new_lines[new_index]
    if not old_line.strip() or not new_line.strip():
        return 0.0

    content = _similarity(old_line, new_line)
    total, count = 0.0, 0
    for step in (-1, 1):
        old_context = _neighbors(old_lines, old_index, step)
        new_context = _neighbors(new_lines, new_index, step)
        count += max(len(old_context), len(new_context))
        total += sum(_similarity(left, right) for left, right in zip(old_context, new_context))
    if not count:
        return content
    return CONTENT_WEIGHT * content + (1 - CONTENT_WEIGHT) * total / count
