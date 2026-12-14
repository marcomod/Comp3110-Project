# COMP 3110 LHDiff

We're building a Python version of LHDiff, a language-independent tool that maps source lines between two versions of a file.

## Run the starter

Use Python 3.9 or newer. The starter uses only the standard library. From the repo root, pass the paths to two UTF-8 text files.

```sh
python3 lhdiff.py old.txt new.txt
```

The starter CLI prints an `old-new` pair for each old line. For example, `4-5` maps old line 4 to new line 5, and `6--1` means old line 6 has no match.

In Python, `lhdiff.match_lines(old_lines, new_lines)` takes two lists of lines and returns 1-based `(old_line, new_line)` pairs. Pass a `score_pair` callback to score shortlisted candidates and resolve competing matches.

## Progress

- [x] Normalize case and whitespace, then use `difflib` to find unchanged lines in order and collect unmatched line numbers.
- [x] Build the SimHash shortlist and integrate it with match resolution in `match_lines()` through the scoring callback.
- [ ] Implement content and context similarity scoring and connect it to the CLI for edited and moved lines.
- [x] Display a mapping for every old line using 1-based line numbers and `-1` for unmatched lines.
- [ ] Detect lines that split across multiple lines in the new file.
- [ ] Collect the XML dataset and evaluate against both datasets.

## Dataset and evaluation

Store at least five old/new file pairs in `dataset/`. Include both versions of each file and XML labels for at least 50 manually verified mappings across all pairs. Aim for a mix of additions, deletions, edits, and moves.

Compare the unchanged-line baseline and the completed matcher on both the instructor's dataset and the group dataset. Report results for each dataset separately. Include the total number of expected mappings, correct and incorrect counts, accuracy, and an analysis of failures. Count a missing prediction as incorrect. A prediction of `-1` is correct when the expected mapping is also `-1`.

## Submission

Submit the GitHub repository link and an IEEE double-column report on Brightspace. Give the instructor and TAs access to the repository, which should include the source code, dataset, and run instructions. Submit one PowerPoint slide with all four members' names and photos.

## Team

- **Marco Modestino** owns the SimHash shortlist, match resolution, CLI output, and integration of scoring and split detection. He decides which matches to accept, preserves existing matches when adding splits, and tests edits, moves, deletions, and splits through the CLI. He prepares both datasets and writes the loader for the instructor's `eclipseTest` XML, including `<ALT>` entries for split lines. He runs the baseline and completed matcher on each dataset and makes the team intro slide.
- **Matteo Muscat** implements and tests content and context similarity scoring and sends Zihe a short explanation for the report.
- **Zihe Zhao** implements and tests line split detection and writes the IEEE report using the team's notes and evaluation results.
- **Christopher Chalmers** builds and tests the evaluator using the group file pairs and XML labels. He uses Marco's runs to prepare separate results tables for both datasets and picks examples of mismatches for Zihe's report.

Marco handles all five old/new file pairs in the group dataset and verifies at least 50 mappings by hand across the pairs.

The project is due December 20.
