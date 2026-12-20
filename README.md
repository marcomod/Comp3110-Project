# COMP 3110 LHDiff

This Python version of LHDiff tracks lines across two versions of a file without relying on a particular programming language.

## Run the matcher

Use Python 3.9 or newer. The matcher and evaluator use only the standard library. From the repository root, pass the paths to two UTF-8 text files. You can try the first pair in the group dataset.

```sh
python3 lhdiff.py dataset/pairA/oldA.txt dataset/pairA/newA.txt
python3 lhdiff.py --baseline dataset/pairA/oldA.txt dataset/pairA/newA.txt
```

The CLI prints one `old-new` pair per destination. For example, `4-5` maps old line 4 to new line 5, and `6--1` means old line 6 has no match. If line 92 splits into lines 64 and 65, the CLI prints both `92-64` and `92-65`.

Both modes normalize case and whitespace and match unchanged lines in order. With `--baseline`, the matcher stops there.

By default, the matcher also looks for edits, moves and splits.

1. For each unmatched old line, SimHash ranks the unmatched new lines by content and context and keeps up to 15 candidates.
2. The scorer gives 70% of the weight to the line's text and 30% to nearby lines. It compares up to four nonblank lines on each side. If neither file has any surrounding lines, it uses the text alone.
3. The matcher considers scores above 0.45, highest first. Each old and new line can be used once at this stage.
4. Split detection looks for two to six consecutive nonblank lines whose combined text matches the old line after ignoring case and whitespace. A split can extend an existing match but cannot take a line already matched to a different old line.

In Python, `lhdiff.match_lines(old_lines, new_lines)` takes two lists of lines and returns 1-based `(old_line, new_line)` pairs. Pass a custom `score_pair` callback to replace the default scorer. Pass `score_pair=None` to skip scoring and keep split detection.

## Progress

- [x] Normalize case and whitespace, then use `difflib` to find unchanged lines in order and collect unmatched line numbers.
- [x] Build the SimHash shortlist and integrate it with match resolution in `match_lines()` through the scoring callback.
- [x] Implement content and context similarity scoring and connect it to the CLI for edited and moved lines.
- [x] Display a mapping for every old line using 1-based line numbers and `-1` for unmatched lines.
- [x] Detect lines that split across multiple lines in the new file.
- [x] Collect the XML dataset and compare the baseline and default matcher on both datasets.

## Dataset and evaluation

The [group dataset](dataset/README.md) contains five file pairs and 54 manually verified old lines. The examples in `dataset/testPairings/` are separate XML test files and do not count toward those totals.

### Run both datasets

Extract the instructor's `eclipseTest` folder beside the repository. From the repository root, choose a new output folder and run the matcher and included XML evaluator together.

```sh
python3 run_evaluation.py ../evaluation
```

This runs both the baseline and the default matcher. Use `--mode baseline` or `--mode default` for just one. Use `--group` and `--instructor` to override the input paths. The optional `--evaluator` flag lets you test another checker.

- `summary.csv` gives separate totals for the group pairs, checked instructor cases and unchecked instructor cases. Each labeled old line has equal weight.
- `results.csv` lists each comparison. The `evaluator_` columns show the XML evaluator's numbers. The runner independently checks the counts and marks any disagreement as `review`.
- `mismatches.csv` lists the expected and predicted destinations for each incorrect old line.

The runner saves the XML files and manifests under `baseline/` and `default/`. It stops if an answer key is empty. If the counts disagree, it keeps both results and prints a warning.

### Check one pair

The XML evaluator takes the answer key first and the predictions second. This example checks Pair A from the default run.

```sh
python3 XML_evaluator.py ../evaluation/default/group/pairA/expected.xml ../evaluation/default/group/pairA/predicted.xml
```

Each labeled old line counts once. If the key maps line 92 to both 64 and 65, the prediction must assign exactly those two destinations to line 92, in either order. Missing predictions are incorrect. A prediction of `-1` is correct only for a labeled deletion. The evaluator ignores predictions for unlabeled old lines.

In Python, `XML_evaluator.XMLevaluator(expected_path, predicted_path)` returns `(incorrect, correct, percent)`. For mismatch details, call `evaluator.evaluate(expected_path, predicted_path)`. Its result also includes `mismatches` with the old line and both sets of destinations. The standalone evaluator reports `-1` for an undefined percentage when the key is empty. Malformed XML or invalid line numbers raise an error.

### Load the instructor dataset

Pass the extracted `eclipseTest` folder to the loader.

```python
from instructor_xml import load_instructor_dataset

for comparison in load_instructor_dataset("../eclipseTest"):
    print(comparison.old_file, comparison.new_file, comparison.checked)
```

Each comparison pairs version 1 with a later version. `checked` reflects that target version's XML flag, and unchecked comparisons retain their labels. Each mapping exposes `old_line`, `new_line`, and `alternate_new_lines` for the XML's `<ALT>` entries. A `new_line` of `-1` marks a deletion.

### Export inputs for the XML evaluator

The runner already exports both datasets. To export XML without scoring it, run either command with a new output directory.

```sh
python3 export_evaluation_inputs.py group dataset ../group-evaluation
python3 export_evaluation_inputs.py instructor ../eclipseTest ../instructor-evaluation
```

For a baseline comparison, export the same datasets to separate folders with `--baseline`.

```sh
python3 export_evaluation_inputs.py --baseline group dataset ../group-baseline
python3 export_evaluation_inputs.py --baseline instructor ../eclipseTest ../instructor-baseline
```

Each case has an `expected.xml` answer key and a `predicted.xml` file. The matcher runs on both complete files. The exporter then keeps predictions only for old lines listed in the answer key. For example, Pair C has 19 old lines and 10 labeled lines.

The exporter keeps every predicted destination for a labeled line, including incorrect guesses and `-1`. Each destination gets its own XML mapping with the same old line number. The `cases.csv` manifest lists the source files and the instructor's `checked` flag. Unchecked cases are included so you can review them separately.

## Tests

Run the test suite from the repository root. The tests include a small instructor-style example, so you can run them without downloading the Eclipse dataset.

```sh
python3 -m unittest discover -v
```

## Submission

Submit the GitHub repository link and an IEEE double-column report on Brightspace. Give the instructor and TAs access to the repository, which should include the source code, dataset, and run instructions. Submit one PowerPoint slide with all four members' names and photos.

## Team

- **Marco Modestino** owns the SimHash shortlist, match resolution, CLI output, and integration of scoring and split detection. He decides which matches to accept, preserves existing matches when adding splits, and tests edits, moves, deletions, and splits through the CLI. He prepares both datasets and writes the loader for the instructor's `eclipseTest` XML, including `<ALT>` entries for split lines. He runs the baseline and completed matcher on each dataset and makes the team intro slide.
- **Matteo Muscat** implements and tests content and context similarity scoring and sends Zihe a short explanation for the report.
- **Zihe Zhao** implements and tests line split detection and writes the IEEE report using the team's notes and evaluation results.
- **Christopher Chalmers** builds and tests the evaluator using the group file pairs and XML labels. He uses Marco's runs to prepare separate results tables for both datasets and picks examples of mismatches for Zihe's report.

Marco handles all five old/new file pairs in the group dataset and verifies at least 50 mappings by hand across the pairs.

The project is due December 20.
