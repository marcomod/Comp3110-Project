"""Compatibility entry point for the original XML evaluator branch."""

from evaluator import evaluate, main


def XMLevaluator(base_file, test_file):
    """Return the original (incorrect, correct, percent) tuple.

    Use evaluator.evaluate for the same counts plus mismatch details.
    File paths and open binary or text XML files are accepted.
    """
    result = evaluate(base_file, test_file)
    return result.incorrect, result.correct, result.percent


if __name__ == "__main__":
    main()
