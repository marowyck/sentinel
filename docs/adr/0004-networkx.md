# 4. NetworkX for the graph

Status: accepted, December 2026.

## Context

Cycles, coupling and centrality are known graph problems. A graph database would be one more service to run.

## Decision

Build the graph in memory with NetworkX for each analysis and store the result as JSON.

## Consequences

- Cycles use strongly connected components, so none is missed.
- Exact centrality is slow in large graphs, so it is only used to rank files.
- Queries across repositories are not possible today.
