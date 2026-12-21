# COMP 3110 – Tracking Lines Across File Versions

This Python tool follows lines between two versions of a text file. It reports where each old line ended up, including lines that moved, changed, split across several lines or disappeared. The design draws on [LHDiff](https://www.cs.usask.ca/~croy/papers/2013/LHDiffFullPaper-preprint.pdf).

## Quick start

Use **Python 3.9 or newer**. All commands run from the repository root and use only the Python standard library. The example files and tests are included.

```sh
python3 lhdiff.py dataset/pairA/oldA.txt dataset/pairA/newA.txt
```

The first three results are `1-2`, `2-1` and `3-3`. The first two lines traded places. Each pair gives the old line number followed by its destination in the new file, counting from 1.

- `6--1` means old line 6 has no match.
- `92-64` and `92-65` together mean that old line 92 split into new lines 64 and 65.

To try your own files, replace the two paths with the older and newer UTF-8 files, in that order. To compare the baseline or run the test suite, use the following commands.

```sh
python3 lhdiff.py --baseline dataset/pairA/oldA.txt dataset/pairA/newA.txt
python3 -m unittest discover -v
```

## Evaluation results

We manually verified 54 mappings across [five group file pairs](https://github.com/marcomod/Comp3110-Project/blob/main/dataset/README.md). Pair A has 14 labels and each of the other four pairs has 10. The XML examples in `dataset/testPairings/` are separate tests.

| Dataset | File pairs | Labeled old lines | Baseline correct | Full matcher correct |
| --- | ---: | ---: | ---: | ---: |
| Group | 5 | 54 | 33 (61.11%) | 53 (98.15%) |
| Eclipse, checked | 27 | 286 | 90 (31.47%) | 251 (87.76%) |
| Eclipse, unchecked | 1 | 12 | 0 (0.00%) | 2 (16.67%) |

The instructor marked `DoubleCache_2` as unchecked, so we report it separately. Each labeled old line counts once. The prediction must include every expected destination and no others. For example, finding only line 64 for old line 92 in `RefreshLocal` counts as an error. The full matcher found both labeled splits and scored 6/6 on that file.

## Reproduce the results

### Check Pair A using only the repository

The first command generates XML answer keys and predictions for all five group pairs. The second scores Pair A. Choose a new output folder each time.

```sh
python3 export_evaluation_inputs.py group dataset ../group-evaluation
python3 XML_evaluator.py ../group-evaluation/pairA/expected.xml ../group-evaluation/pairA/predicted.xml
```

Expected output for Pair A is `Correct: 14, incorrect: 0, accuracy: 100.00%`.

### Run both datasets

Extract the instructor's `EvaluationDataset.zip` so the `eclipseTest` folder sits beside the repository. The XML and Java files should be directly inside `../eclipseTest/`. Run the command below with an output folder that does not already exist.

```sh
python3 run_evaluation.py ../evaluation
```

The runner evaluates both methods and independently checks the XML evaluator’s counts. It flags any disagreement as `review` and saves three CSV files in `../evaluation/`.

| File | Contents |
| --- | --- |
| `summary.csv` | Totals and accuracy for each dataset and mode |
| `results.csv` | Per-pair counts, accuracy and agreement between the two checks |
| `mismatches.csv` | Old line number, expected destinations and predicted destinations for each error |

The `baseline/` and `default/` subfolders contain the answer keys, predictions and file lists. To run just one method, add `--mode baseline` or `--mode default`. Use `--instructor` and `--group` to change the input folders.

## How the matcher works

1. **Baseline.** Lowercase each line, collapse whitespace and use Python's `difflib.SequenceMatcher` to find unchanged lines in order. The `--baseline` option stops here.
2. **Candidate selection.** For each unmatched old line, use SimHash to rank unmatched new lines. Keep up to 15 candidates, weighting line content at 60% and surrounding context at 40%.
3. **Scoring and matching.** Score candidates using 70% line similarity and 30% context similarity. Context includes up to four nonblank lines on each side. With no context in either file, use line similarity alone. Consider scores strictly above 0.45, highest first, and accept a pair only if both lines are available.
4. **Split detection.** Look for two to six consecutive nonblank lines that reconstruct the old line when case and whitespace are ignored. A split can extend an existing match without taking lines assigned to another old line.

Similar declarations can make a deletion look like an edit. In Pair C, the matcher linked the removed `LEGACY_FEE` declaration to `FREE_THRESHOLD` because their structure and nearby code were similar. This was the only error on the group dataset.

## Python interfaces

- `lhdiff.match_lines(old_lines, new_lines)` returns matched line pairs. The command-line tool adds `-1` for unmatched old lines. Pass `score_pair=None` to keep split detection while skipping similarity scoring.
- `instructor_xml.load_instructor_dataset("../eclipseTest")` loads the instructor's comparisons, including the checked flag and alternate destinations from `<ALT>` entries.
- `evaluator.evaluate(expected_path, predicted_path)` returns counts, accuracy and mismatches. The evaluator ignores unlabeled lines. A missing prediction is incorrect, including when the expected destination is `-1`. An empty key gives an undefined score (`-1`) in the standalone evaluator and stops the full evaluation run.

## Contributors

| Team member | Contributions |
| --- | --- |
| Marco Modestino | Candidate selection, match resolution, command-line tool, group dataset and manual verification, Eclipse loader, integration and evaluation runs |
| Matteo Muscat | Content and context similarity scoring and tests |
| Zihe Zhao | Split detection, tests and report preparation |
| Christopher Chalmers | Pair A example, XML evaluator, evaluator tests and results analysis |
