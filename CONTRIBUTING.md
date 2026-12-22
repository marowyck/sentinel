# Contributing

Bug reports, false positives and new rules are all welcome. A false positive report is most useful
with the shortest code that shows it.

## Set up

You need Python 3.12, Node 24, pnpm 10 and Docker.

```sh
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e "packages/engine[dev]"
(cd apps/web && pnpm install)
./scripts/setup.sh
docker compose -f compose.yml -f compose.dev.yml up --build -d
(cd apps/web && pnpm dev --port 3100)
```

## Checks

CI runs these, and they have to pass.

```sh
ruff check packages apps/api scripts && ruff format --check packages apps/api scripts
pytest packages/engine -n auto
python scripts/rules_doc.py --check
docker compose -f compose.test.yml run --rm test
(cd apps/web && pnpm lint && pnpm typecheck && pnpm test)
(cd apps/web && pnpm exec playwright install chromium && pnpm e2e)   # needs the system running
```

## Adding a rule

1. Write the check in `packages/engine/src/sentinel_engine/rules/` with a `RuleSpec`. Say why it
   matters and what to do about it.
2. Choose the origin honestly. If the rule can be wrong on valid code, it is heuristic.
3. Add a case that must be found and one that must not to `tests/test_rules.py`.
4. Run `python scripts/rules_doc.py`.
5. Try it on a real project and read the results before opening the pull request.

## Ground rules

- Never run, import or install analysed code.
- Never show a number that was not computed. An unknown value is "n/a".
- Never commit anything shaped like a credential. Tests create them while running.
- Contributions are licensed under Apache 2.0.
