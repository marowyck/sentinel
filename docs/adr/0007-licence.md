# 7. Apache 2.0, with React Bits kept apart

Status: accepted, December 2026.

## Context

Companies should be able to use and change Sentinel, with a clear patent grant. Some visual components come from React Bits, under MIT with the Commons Clause, which forbids selling the components themselves.

## Decision

Sentinel is Apache 2.0. React Bits files stay in `apps/web/src/components/reactbits` with their own licence, and `NOTICE` says so.

## Consequences

- That folder is not Apache 2.0. Whoever redistributes Sentinel has to keep its licence.
- The components are decorative. Removing the folder costs animations and nothing else.
