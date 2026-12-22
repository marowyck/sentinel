# 1. The engine is a separate package

Status: accepted, December 2026.

## Context

The same analysis is needed in the web system, in a terminal and in CI. Tests of rules should not need a database.

## Decision

The engine is a plain Python package. It receives a folder and returns a dictionary. It does not know users, HTTP or SQL.

## Consequences

- The CLI and the server give the same result for the same source.
- Rules are tested in seconds.
- The result format is a contract. Changing it means changing the worker and the reports too.
