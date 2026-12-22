# Sentinel

**Audit the code. See the proof.**

Sentinel reads TypeScript, JavaScript and Python repositories and finds what is fragile or unsafe.
Every result says where it comes from: measured, inferred, or suggested by a model. It runs on your
own machine and never executes the code it reads.

![The landing page, with a globe drawn from Sentinel's own import graph](docs/images/landing.png)

## What it does

| Area | What you get |
| --- | --- |
| Code | Rules for complexity, long functions, god classes, unused code and duplication, with limits you can change |
| Dependencies | Import graph with cycles, coupling and centrality, unresolved imports, packages declared twice or never used |
| Architecture | Your own boundaries, such as "screens do not import the database", checked on every analysis |
| Security | Secrets with Gitleaks, known vulnerabilities with OSV-Scanner, dangerous patterns with Semgrep |
| Findings | Filters, search, grouping, status with a written reason, and a history that survives code moving around |
| Score | 0 to 100, with a [published formula](docs/health-score.md) and every part shown |
| Reports | PDF, HTML, Markdown and JSON, with method and limitations |
| AI review | Optional, with your own key. You see what will be sent before it leaves. It never changes code or the score |

| | |
| --- | --- |
| ![Repository page with the score and its parts](docs/images/repository.png) | ![Findings of a repository](docs/images/findings.png) |
| ![A finding with its source and history](docs/images/finding.png) | ![Dependency graph by folder](docs/images/graph.png) |

The screenshots show a real analysis of [pallets/click](https://github.com/pallets/click). The
numbers on the landing page come from Sentinel analysing this repository, and
`scripts/self-scan.sh` generates them.

## Three kinds of evidence

- **Deterministic**: a measurement or an exact match. The same source gives the same result.
- **Heuristic**: a pattern that often means trouble. It carries a confidence and weighs less.
- **AI suggestion**: text from a language model. It is labelled, and it never counts.

When a scanner does not run, the analysis is marked as partial and says why. It is never shown as
zero problems.

## Start

You need Docker with Compose.

```sh
git clone https://github.com/marowyck/sentinel
cd sentinel
./scripts/setup.sh
docker compose up --build
```

Open <http://localhost:3000>, create an account and paste the address of a public repository. The
[installation guide](docs/installation.md) covers servers, private repositories and AI.

## Without the server

```sh
pip install "git+https://github.com/marowyck/sentinel#subdirectory=packages/engine"
sentinel scan . --fail-on high
```

## How it is built

```
apps/web         Next.js, React, Tailwind
apps/api         FastAPI, SQLAlchemy, Dramatiq workers
packages/engine  Analysis engine and command line, plain Python
fixtures         Small repositories with known problems
docs             Architecture, rules, metrics, API
```

[Architecture](docs/architecture.md) · [Rules](docs/rules.md) · [Metrics](docs/metrics.md) ·
[Health score](docs/health-score.md) · [API](docs/api.md) · [Roadmap](ROADMAP.md) ·
[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

## Limits worth knowing

- There is no type information or data flow. Calls through dynamic names are not seen.
- The security patterns are a small set written for this project. A clean result does not prove
  that code is safe.
- Coverage is read from a report in the repository. Sentinel does not run tests.
- Functions a framework calls by itself can look unused. That rule is heuristic for this reason.

## Licence

[Apache 2.0](LICENSE). The components in `apps/web/src/components/reactbits` come from
[React Bits](https://reactbits.dev) and keep their own licence. See [NOTICE](NOTICE).
