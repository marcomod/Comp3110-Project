"""Find exact line splits after one-to-one matching."""

from collections import defaultdict
from typing import Iterable


def _compact(line: str) -> str:
    return "".join(line.lower().split())


def detect_splits(
    old_lines: list[str],
    new_lines: list[str],
    matches: Iterable[tuple[int, int]] = (),
    *,
    max_parts: int = 6,
) -> list[tuple[int, int]]:
    """Return only additional 1-based mappings, before emitting -1 placeholders.

    An existing match may anchor a split but cannot be reassigned. Prefer
    anchored spans, then longer content, then the closest starting line.
    """
    if max_parts < 2:
        raise ValueError("max_parts must be at least two")

    targets = defaultdict(set)
    owners = {}
    for old, new in matches:
        if new > 0:
            targets[old].add(new)
            owners[new] = old

    parts = [_compact(line) for line in new_lines]
    sources = defaultdict(list)
    for old, line in enumerate(old_lines, 1):
        key = _compact(line)
        if not key or len(targets[old]) > 1:
            continue
        if any(parts[n - 1] == key for n in targets[old]):
            continue
        sources[key].append(old)

    candidates = []
    for start in range(1, len(parts) + 1):
        joined = ""
        for end in range(start, min(len(parts), start + max_parts - 1) + 1):
            if not parts[end - 1]:
                break
            joined += parts[end - 1]
            if start == end:
                continue
            for old in sources.get(joined, ()):
                span = range(start, end + 1)
                if targets[old].issubset(span):
                    candidates.append((not targets[old], -len(joined),
                                       abs(start - old), old, start, end))

    additions = []
    for _, _, _, old, start, end in sorted(candidates):
        span = range(start, end + 1)
        if len(targets[old]) > 1 or any(owners.get(n, old) != old for n in span):
            continue
        for new in span:
            if new not in targets[old]:
                additions.append((old, new))
                owners[new] = old
                targets[old].add(new)
    return sorted(additions)
