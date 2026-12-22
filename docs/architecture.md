# Architecture

## Containers

```mermaid
flowchart LR
  person([Browser]) --> web[web<br/>Next.js]
  cli([sentinel CLI]) --> web
  web -- "/api, same origin" --> api[api<br/>FastAPI]
  api --> db[(PostgreSQL)]
  api --> queue[(Redis)]
  queue --> worker[worker<br/>Dramatiq]
  worker --> db
  worker --> engine[[engine<br/>Python package]]
  engine --> tools[Gitleaks, OSV-Scanner, Semgrep]
  worker -. "only on request" .-> ai([AI provider])
```

| Part | Path | Responsibility |
| --- | --- | --- |
| Engine | `packages/engine` | Turns a directory into findings, metrics, a graph and a score. No database, no web. |
| API | `apps/api` | Accounts, repositories, findings, reports. Puts long work in the queue. |
| Worker | `apps/api`, `worker.py` | Fetches source, runs the engine, stores the result, asks the AI provider. |
| Web | `apps/web` | Landing page and application. Talks only to the API. |

The engine never imports the API. That is an architecture rule in `.sentinel.yml`, and Sentinel
checks it on itself.

## One analysis

```mermaid
sequenceDiagram
  actor P as Person
  participant A as API
  participant Q as Redis
  participant W as Worker
  participant E as Engine
  participant D as PostgreSQL
  P->>A: Start analysis
  A->>D: Analysis, queued
  A->>Q: run_analysis(id)
  A-->>P: 201
  Q->>W: run_analysis(id)
  W->>W: Clone or extract into a temporary folder
  W->>E: analyse(folder)
  loop Every stage
    E-->>W: Stage and percentage
    W->>D: Progress, and check for a cancel request
  end
  E-->>W: Findings, metrics, graph, score
  W->>D: Store in one transaction
  W->>W: Delete the folder
  P->>A: Poll until finished
```

If a worker dies, its analysis stops sending a heartbeat and is marked as failed the next time
someone opens the repository. It can then be started again.

## Engine pipeline

```mermaid
flowchart LR
  inventory --> parse --> metrics --> resolve[resolve imports] --> imports[import graph] --> duplication --> rules --> security --> score
```

Each language has an adapter that turns its Tree-sitter syntax tree into one common model:
modules, functions, classes, imports and tokens. Metrics and rules only see that model. To add a
language, write an adapter in `languages/`, a resolver in `resolve.py` and a fixture.

## Findings over time

A finding has a fingerprint made from its rule, file, symbol and evidence, not its line number.
That is how a finding keeps its status and history when code above it moves.

```mermaid
stateDiagram-v2
  [*] --> Open: found
  Open --> InProgress
  Open --> Ignored: with a reason
  Open --> FalsePositive: with a reason
  InProgress --> Resolved
  Open --> Resolved: no longer found
  Resolved --> Open: found again
```

A finding is resolved automatically only when the tool that found it ran again. If Semgrep fails,
its findings stay open.

## Data

```mermaid
erDiagram
  USER ||--o{ REPOSITORY : owns
  USER ||--o{ SESSION : has
  USER ||--o{ API_TOKEN : has
  REPOSITORY ||--o{ ANALYSIS : has
  REPOSITORY ||--o{ FINDING : has
  REPOSITORY ||--o{ SOURCE_FILE : keeps
  REPOSITORY ||--o{ AI_REVIEW : has
  REPOSITORY ||--o{ ARCHITECTURE_RULE : has
  REPOSITORY ||--o{ DISABLED_RULE : has
  ANALYSIS ||--o{ ANALYSIS_FINDING : saw
  FINDING ||--o{ ANALYSIS_FINDING : in
  FINDING ||--o{ FINDING_EVENT : history
```

Only files with findings are kept, with secrets already masked. Everything else is deleted when
the analysis ends.

## Decisions

1. [The engine is a separate package](adr/0001-separate-engine.md)
2. [Tree-sitter with a common model](adr/0002-tree-sitter.md)
3. [Dramatiq for background work](adr/0003-dramatiq.md)
4. [NetworkX for the graph](adr/0004-networkx.md)
5. [Scanners as separate processes](adr/0005-external-scanners.md)
6. [Session cookie on one origin](adr/0006-session-cookie.md)
7. [Apache 2.0, with React Bits kept apart](adr/0007-licence.md)
8. [AI is optional and never decides](adr/0008-ai-boundary.md)
