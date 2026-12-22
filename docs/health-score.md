# Health score

A number from 0 to 100 that sums up one analysis. It exists to compare a repository with itself
over time. It is not a certificate of quality, and comparing two different projects by it says
little. The code is in `packages/engine/src/sentinel_engine/score.py`.

## Points per finding

| Severity | Points |
| --- | --- |
| Critical | 10 |
| High | 5 |
| Medium | 2 |
| Low | 0.5 |
| Info | 0 |

- A heuristic finding counts for `points * 0.5 * confidence`.
- An AI suggestion counts for nothing, even after someone adds it to the findings.
- Ignored findings and false positives do not count.

## Parts

| Part | Weight | Score |
| --- | --- | --- |
| Security | 30 | `100 * 5 / (5 + d)` |
| Complexity | 20 | `100 * 10 / (10 + d)` |
| Smells | 15 | `100 * 10 / (10 + d)` |
| Duplication | 10 | `100 - 5 * duplicated percent`, never below 0 |
| Dependencies | 10 | `100 * 5 / (5 + d)` |
| Architecture | 5 | `100 * 5 / (5 + d)` |
| Testing | 10 | Line coverage from a report in the repository |

`d` is the number of points of that part per 1,000 lines of code. Projects under 1,000 lines are
counted as if they had 1,000, so one finding in a tiny project does not sink it.

The total is the weighted average of the parts that could be measured. A part with no data is left
out: without a coverage report, the other weights add up to 90 and the average is taken over 90.

## Limits

- One deterministic critical security finding keeps the total at 59 or lower.
- One deterministic high security finding keeps it at 79 or lower.

Good averages must not hide a proven vulnerability.

## Grades

A from 90, B from 80, C from 70, D from 60, F below that.

## Example

A project with 4,000 lines has one high complexity finding (5 points), two medium ones (4) and
nothing else. No coverage report exists.

1. Complexity: `d = 9 / 4 = 2.25`, so the part scores `100 * 10 / 12.25 = 81.6`.
2. Every other measured part scores 100, with weights 30 + 15 + 10 + 10 + 5 = 70.
3. Total: `(81.6 * 20 + 100 * 70) / 90 = 95.9`, shown as 96, grade A.
