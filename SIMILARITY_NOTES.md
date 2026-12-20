# Similarity scorer notes

`similarity.score_pair(old_lines, new_lines, old_number, new_number)` provides the callback accepted by `lhdiff.match_lines`. The files should be normalized as the matcher already does; line numbers are 1-based. It returns a score from 0 to 1. The matcher can use it with `match_lines(old_lines, new_lines, score_pair=score_pair)`; connecting it to the CLI is left to Marco.

The score combines character-sequence similarity of the candidate lines (70%) with similarity of their surrounding context (30%). Context compares up to four nearest nonblank lines on each side, keeping the before and after sides separate. Missing neighbors lower the context score; when neither file has any context, only content is used. Blank candidate lines score zero. The 70/30 weights are an initial design choice, not a measured optimum; final dataset evaluation should assess their effect.

For the report: the matcher first shortlists candidate lines using SimHash. The scorer then compares each candidate's text and nearby nonblank lines, favoring text similarity while using context to distinguish similar lines. A separate resolver applies its threshold and selects one-to-one matches; split-line detection runs afterward.
