# COMP 3110 LHDiff

We're building a Python version of LHDiff, a language-independent tool that maps source lines between two versions of a file.

## Run the matcher

Use Python 3.9 or newer. The matcher uses only the standard library. From the repo root, pass the paths to two UTF-8 text files.

```sh
python3 lhdiff.py old.txt new.txt
python3 lhdiff.py --baseline old.txt new.txt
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

Store at least five old/new file pairs in `dataset/`. Include both versions of each file and XML labels for at least 50 manually verified mappings across all pairs. Aim for a mix of additions, deletions, edits, and moves.

Compare the unchanged-line baseline and the completed matcher on both the instructor's dataset and the group dataset. Report results for each dataset separately. Include the total number of expected mappings, correct and incorrect counts, accuracy, and an analysis of failures. Count a missing prediction as incorrect. A prediction of `-1` is correct when the expected mapping is also `-1`.

### Load the instructor dataset

Pass the extracted `eclipseTest` folder to the loader.

```python
from instructor_xml import load_instructor_dataset

for comparison in load_instructor_dataset("../eclipseTest"):
    print(comparison.old_file, comparison.new_file, comparison.checked)
```

Each comparison pairs version 1 with a later version. `checked` reflects that target version's XML flag, and unchecked comparisons retain their labels. Each mapping exposes `old_line`, `new_line`, and `alternate_new_lines` for the XML's `<ALT>` entries. A `new_line` of `-1` marks a deletion.

### Export inputs for the XML evaluator

Run the export with the group dataset folder or the extracted instructor dataset. Choose a new output directory for each run.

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

Run `python3 -m unittest discover -v` to test the matcher and both export formats. The tests cover moved edits and splits in both CLI modes, how context breaks ties between similar lines, and whether the XML export preserves the matcher's predictions.

### Run both datasets

Run the following from the repository root with the extracted `eclipseTest` folder beside the repository. While the evaluator is on a separate branch, use a temporary copy of its Python file.

```sh
git fetch origin XML-Evaluator
checker_dir=$(mktemp -d)
git show origin/XML-Evaluator:XML_evaluator.py > "$checker_dir/XML_evaluator.py"
python3 run_evaluation.py ../evaluation --evaluator "$checker_dir/XML_evaluator.py"
```

Choose a new output folder each time. If `XML_evaluator.py` is already beside the runner, omit `--evaluator`. Override the dataset paths with `--group` and `--instructor`. The runner tests both CLI modes by default. Use `--mode baseline` or `--mode default` for a single run.

- `summary.csv` separates the group pairs, checked instructor cases and unchecked instructor cases. Totals weight each labeled old line equally.
- `results.csv` lists each comparison. The `evaluator_` columns show the checker's numbers. The other counts check each old line once and require its entire set of destinations to match. A `review` status flags a disagreement. Check the case before reporting results.
- `mismatches.csv` lists expected and predicted destinations for each incorrect old line. A missing prediction differs from an explicit deletion (`-1`).

Each mode's folder also contains the XML inputs and manifests. An empty answer key stops the run. A scoring disagreement prints a warning and preserves both results for review.

## Submission

Submit the GitHub repository link and an IEEE double-column report on Brightspace. Give the instructor and TAs access to the repository, which should include the source code, dataset, and run instructions. Submit one PowerPoint slide with all four members' names and photos.

## Team

- **Marco Modestino** owns the SimHash shortlist, match resolution, CLI output, and integration of scoring and split detection. He decides which matches to accept, preserves existing matches when adding splits, and tests edits, moves, deletions, and splits through the CLI. He prepares both datasets and writes the loader for the instructor's `eclipseTest` XML, including `<ALT>` entries for split lines. He runs the baseline and completed matcher on each dataset and makes the team intro slide.
- **Matteo Muscat** implements and tests content and context similarity scoring and sends Zihe a short explanation for the report.
- **Zihe Zhao** implements and tests line split detection and writes the IEEE report using the team's notes and evaluation results.
- **Christopher Chalmers** builds and tests the evaluator using the group file pairs and XML labels. He uses Marco's runs to prepare separate results tables for both datasets and picks examples of mismatches for Zihe's report.

Marco handles all five old/new file pairs in the group dataset and verifies at least 50 mappings by hand across the pairs.

The project is due December 20.

### Score exported XML

```sh
python XML_evaluator.py ../group-baseline/pairA/expected.xml ../group-baseline/pairA/predicted.xml
```

`XML_evaluator.XMLevaluator(expected_path, predicted_path)` returns `(incorrect, correct, percent)`. For mismatch details, import `evaluator.evaluate` instead: it returns an `Evaluation` with `correct`, `incorrect`, `percent`, and `mismatches` attributes. Each mismatch includes the old line and expected and predicted destination sets. Each labeled old line counts once, and its complete set of destinations must match. Missing predictions are incorrect; predictions for unlabeled old lines are ignored. An empty answer key yields a percentage of `-1` (undefined). Malformed XML or invalid line numbers raise an error.
