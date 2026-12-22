# 3. Dramatiq for background work

Status: accepted, December 2026.

## Context

An analysis takes from seconds to minutes and must survive a closed browser. Celery is the common choice, but most of it would go unused.

## Decision

Use Dramatiq with Redis. PostgreSQL holds the state of each analysis, and the queue holds only its id.

## Consequences

- Progress, cancelling and retrying are columns, so they are easy to see and test.
- Losing Redis loses waiting work but no results.
- Recurring jobs would need another tool.
