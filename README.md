<div align="center">
  <img src="docs/images/logo.svg" alt="Sentinel logo" width="120" />
  <h1>Sentinel</h1>
  <p><strong>Audit the code. See the proof.</strong></p>
</div>

<p align="center">
  <a href="https://github.com/marowyck/sentinel/actions/workflows/ci.yml"><img alt="CI status" src="https://github.com/marowyck/sentinel/actions/workflows/ci.yml/badge.svg" /></a>
  <a href="LICENSE"><img alt="Licence: Apache 2.0" src="https://img.shields.io/badge/licence-Apache_2.0-c9f7bd?style=flat-square&labelColor=070807" /></a>
  <img alt="Version 0.1.0" src="https://img.shields.io/badge/version-0.1.0-c9f7bd?style=flat-square&labelColor=070807" />
  <a href="docs/rules.md"><img alt="30 rules" src="https://img.shields.io/badge/rules-30-c9f7bd?style=flat-square&labelColor=070807" /></a>
</p>
<p align="center">
  <img alt="Analyses TypeScript" src="https://img.shields.io/badge/TypeScript-analysed-3178c6" />
  <img alt="Analyses JavaScript" src="https://img.shields.io/badge/JavaScript-analysed-3178c6" />
  <img alt="Analyses Python" src="https://img.shields.io/badge/Python-analysed-3178c6" />
  <a href="#ai-review"><img alt="Claude is optional" src="https://img.shields.io/badge/Claude-optional-blueviolet" /></a>
  <a href="#ai-review"><img alt="OpenAI-compatible models are optional" src="https://img.shields.io/badge/OpenAI--compatible-optional-blueviolet" /></a>
</p>
<p align="center">
  <a href="#how-to-use">Get started</a> ·
  <a href="docs/architecture.md">Architecture</a> ·
  <a href="docs/rules.md">Rules</a> ·
  <a href="docs/health-score.md">Health score</a> ·
  <a href="docs/api.md">API</a> ·
  <a href="ROADMAP.md">Roadmap</a>
</p>

---

![Sentinel's landing page, with a hand-held instrument that draws its own import graph](docs/images/landing.png)

## What is Sentinel?

Sentinel is an open source codebase auditor for TypeScript, JavaScript and Python. Give it a GitHub
repository, a ZIP file or a local folder. It finds complex and duplicated code, import cycles,
broken architecture boundaries, leaked secrets and vulnerable dependencies.

Every finding points at a line, explains why it matters and says how it was found: **measured**,
**inferred** or **suggested** by a model. The result is one health score with a
[published formula](docs/health-score.md), a history of every finding, and a report you can export.

It runs on your own machine, as a web system or as a command line tool, and it never executes the
code it reads.

![30 rules, 3 scanners, 3 kinds of evidence, 0 lines executed, 1 public formula and 4 report formats](docs/images/highlights.png)

## Results on real projects

One complete analysis of each project, with all three scanners, on a developer laptop running
Docker. The time goes from the start of the clone to the stored result.

| Project | Lines | Files | Functions | Findings | Critical and high | Score | Time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [pallets/click](https://github.com/pallets/click) at `656c391` | 7,625 | 91 | 651 | 210 | 42 | 46 (F) | 11.2 s |
| [pmndrs/zustand](https://github.com/pmndrs/zustand) at `599b8d2` | 2,332 | 52 | 112 | 36 | 12 | 57 (F) | 8.4 s |
| Sentinel at `15d438e`, from a ZIP file | 11,509 | 167 | 682 | 77 | 0 | 90 (A) | 12.6 s |

Lines and functions leave tests out. Files include them.

> **How to read the scores.** Click and Zustand are good libraries. Both lock development tools with
> known vulnerabilities, and one proven critical finding holds the score at 59 or lower. The score is
> for following a project over time, not for ranking projects. Sentinel was tuned while reading its
> own code, so its 90 is no surprise.

This is not an accuracy benchmark. We have not measured precision or recall against a labelled
dataset, so we do not claim a number.

## Why Sentinel?

### The problem with most audits

- **Facts and guesses look the same.** A measured complexity of 40 and a hunch about dead code get
  the same red badge, so people stop trusting both.
- **Silence looks like success.** A scanner that crashed and a scanner that found nothing both
  show zero.
- **Scores cannot be checked.** A grade appears with no way to know what moved it.
- **Auditing can be dangerous.** Installing or building an unknown project runs its scripts.

### Core design: evidence first

Every result has an origin, and the origin decides how much it counts.

| Origin | What it is | Example | Weight in the score |
| --- | --- | --- | --- |
| **Deterministic** | A measurement or an exact match | A function with 23 paths, over a limit of 10 | Full |
| **Heuristic** | A pattern that often means trouble | A function that nothing seems to use | Half, times its confidence |
| **AI suggestion** | Text from a language model | An idea for splitting a service | None |

```mermaid
flowchart LR
  source[GitHub, ZIP<br/>or folder] --> parse[Syntax trees]
  parse --> metrics[Metrics]
  parse --> imports[Import graph]
  source --> scanners[Gitleaks<br/>OSV-Scanner<br/>Semgrep]
  metrics --> rules[Rules]
  imports --> rules
  rules --> findings[Findings]
  scanners --> findings
  findings --> score[Score and report]
  findings -. on request .-> ai[AI review]
```

**What engineering guarantees**

- **Nothing is executed.** No installs, builds, hooks or imports. The worker has no root, a
  read-only system and limits on memory, processor and time.
- **Missing checks are visible.** If a scanner does not run, the analysis is marked as partial and
  says why.
- **Findings keep their identity.** Status, reasons and history survive code moving around in a file.
- **Secrets are masked** before anything is stored, exported or sent to a model.

**What the model may do**

- Explain and suggest, only when you ask, and only after you see what will be sent.
- Never change code, the score or the status of a finding.

## What you get

| Area | Included |
| --- | --- |
| Code | Complexity, long functions, god classes, unused code and duplication, with limits you can change |
| Dependencies | Import graph with cycles, coupling and centrality, unresolved imports and unused packages |
| Architecture | Your own boundaries, such as "screens do not import the database", checked on every analysis |
| Security | Secrets, known vulnerabilities and dangerous patterns |
| Findings | Filters, search, grouping, and status with a written reason |
| Reports | PDF, HTML, Markdown and JSON, with method and limitations |

| | |
| --- | --- |
| ![Repository page with the score and its parts](docs/images/repository.png) | ![Findings of a repository](docs/images/findings.png) |
| ![A finding with its source and history](docs/images/finding.png) | ![Dependency graph by folder](docs/images/graph.png) |

## How to use

### Choose a way to run it

| | Web system | Command line |
| --- | --- | --- |
| Best for | Following projects over time | One-off checks and CI |
| Needs | Docker with Compose 2.24 or newer, on x86-64 | Python 3.12 or newer |
| Keeps | History, status, reports and graph | A result in the terminal or a JSON file |
| Scanners | Included | Used when installed on the machine |

### Web system

**1. Start it**

```bash
git clone https://github.com/marowyck/sentinel
cd sentinel
./scripts/setup.sh           # creates .env with random secrets
docker compose up --build
```

**2. Audit a repository**

Open <http://localhost:3000>, create an account and paste the address of a public GitHub
repository, or upload a ZIP file.

Private repositories, HTTPS and other settings are in the [installation guide](docs/installation.md).

### Command line

**1. Install**

```bash
pip install "git+https://github.com/marowyck/sentinel#subdirectory=packages/engine"
```

**2. Scan**

```bash
# Print the score and the worst findings
sentinel scan .

# Write everything to a file, for other tools
sentinel scan . --json result.json

# Fail when there is a high or critical finding, for CI
sentinel scan . --fail-on high

# Skip the external scanners
sentinel scan . --no-security

# List every rule
sentinel rules

# Send a local folder to your server, with a token created in Settings
SENTINEL_TOKEN=snt_... sentinel push . --server http://localhost:3000 --repository <id>
```

### Your own rules

Put a `.sentinel.yml` at the root of the project:

```yaml
thresholds:
  cyclomatic: 15
exclude:
  - legacy/**
architecture:
  - id: ui-no-db
    name: Screens do not talk to the database
    source: src/ui/**
    target: src/db/**
    condition: must_not_import
    severity: high
```

### AI review

AI is off until you add a key in Settings. Use Claude, or a server that speaks the OpenAI format,
such as a local model. Before each review Sentinel shows which files it will send and how large the
request is.

## Documentation

- [Installation](docs/installation.md): settings, servers, GitHub and backup
- [Rules](docs/rules.md): every rule, its limit and what to do about it
- [Metrics](docs/metrics.md): how each number is computed
- [Health score](docs/health-score.md): the formula, with a worked example
- [API](docs/api.md): endpoints and authentication
- [Architecture](docs/architecture.md): containers, data and [decisions](docs/adr)
- [Security policy](SECURITY.md): what is protected, and known limits
- [Roadmap](ROADMAP.md): what comes next

## Limits worth knowing

- There is no type information or data flow, and calls through dynamic names are not seen.
- The security patterns are a small set written for this project. A clean result does not prove
  that code is safe.
- Coverage is read from a report in the repository, because Sentinel does not run tests.
- Functions that only a framework calls can look unused. That rule is heuristic for this reason.

## Contributing

Bug reports, false positives and new rules are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) explains
the setup, the checks and how to add a rule. Report vulnerabilities in private, as described in
[SECURITY.md](SECURITY.md).

## Licence

[Apache 2.0](LICENSE). The components in `apps/web/src/components/reactbits` come from
[React Bits](https://reactbits.dev) and keep their own licence. See [NOTICE](NOTICE).
