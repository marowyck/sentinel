# Metrics

Every metric is computed from the syntax tree. Nothing is executed. The definitions below are what
the code in `packages/engine/src/sentinel_engine/metrics.py` does.

| Metric | Definition |
| --- | --- |
| Lines of code | Lines that hold at least one token. Blank lines and comments are left out. |
| Cyclomatic complexity | 1, plus 1 for each `if`, `else if`, loop, `case`, `catch`, ternary and logical operator (`&&`, `\|\|`, `??`, `and`, `or`). |
| Cognitive complexity | 1 for each break in the reading flow, plus 1 for each level of nesting around it. A run of the same logical operator counts once. Based on the SonarSource paper. |
| Nesting depth | Deepest level of control structures inside a function. A chain of `else if` stays at one level. |
| Parameters | Declared parameters, without `self`, `cls` or `this`. |
| Maintainability Index | `(171 - 5.2 ln V - 0.23 C - 16.2 ln L) * 100 / 171`, limited to 0 to 100. V is the token count times the base 2 logarithm of distinct tokens, C is the total cyclomatic complexity and L the lines of code. |
| Duplicated lines | Lines that belong to a block of at least 70 equal tokens and 6 lines found somewhere else. |
| Fan-in, fan-out | How many analysed files import a file, and how many it imports. |
| Instability | `fan-out / (fan-in + fan-out)`. 0 means only used by others, 1 means only using others. |
| Import cycle | Files that reach each other through load-time imports. Type-only and lazy imports do not count. |
| Test coverage | Read from an existing `lcov.info`, Cobertura XML, `coverage.json` or `coverage-summary.json`. Sentinel never runs tests, so without a report the value is "n/a", not zero. |

Nested functions are measured on their own and do not add to the function around them.

The Maintainability Index drops mostly because a file is long. Sentinel shows it, and reports only
values under 10.
