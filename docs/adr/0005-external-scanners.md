# 5. Scanners as separate processes

Status: accepted, December 2026.

## Context

Finding secrets, known vulnerabilities and dangerous patterns well is years of work that others have done. The rules in the Semgrep registry have a licence that does not allow shipping them here.

## Decision

Run Gitleaks, OSV-Scanner and Semgrep as separate programs with fixed versions, a time limit and JSON output. Write our own Semgrep rules.

## Consequences

- A scanner that is missing or fails marks the analysis as partial. It never becomes a zero.
- Our pattern set is small and covers fewer cases than the registry.
- OSV-Scanner sends package names and versions to api.osv.dev. Source code is not sent.
