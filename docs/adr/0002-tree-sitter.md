# 2. Tree-sitter with a common model

Status: accepted, December 2026.

## Context

TypeScript, JavaScript and Python have to be analysed with the same rules. Source may be incomplete or have syntax errors. Compiler APIs give more type information, but each has its own runtime and model.

## Decision

Parse with Tree-sitter and convert each tree to one common model. Rules read only the model.

## Consequences

- Files with errors are still analysed, and one parser stack serves every language.
- There is no type information. Rules that would need it are heuristic, and say so.
- A new language is an adapter, not a new engine.
