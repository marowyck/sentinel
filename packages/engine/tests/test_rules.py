"""One case that must be reported and one that must not, per rule."""

import json

import pytest
from conftest import FIXTURES, ids, of

from sentinel_engine.config import Config
from sentinel_engine.pipeline import Options, analyse
from sentinel_engine.rules import specs


def body(lines):
    return "def f():\n" + "".join(f"    step_{i}()\n" for i in range(lines))


def many(count):
    return ", ".join(f"p{i}" for i in range(count))


def ifs(count):
    return "def f(a):\n" + "".join(f"    if a == 'x{i}':\n        go{i}()\n" for i in range(count))


def chain(count):
    rest = "".join(f"    elif a == 'k{i}':\n        go{i}()\n" for i in range(1, count))
    return "def f(a):\n    if a == 'k0':\n        go0()\n" + rest


def nested(depth):
    lines = ["def f(a):"] + ["    " * (i + 1) + "if a:" for i in range(depth)]
    return "\n".join([*lines, "    " * (depth + 1) + "go()"]) + "\n"


def methods(count):
    return "class A:\n" + "".join(f"    def m{i}(self): return self.x{i}\n" for i in range(count))


GOD = "class A:\n" + "".join(
    f"    def m{i}(self, other):\n        if self.a{i}: go(other.p{i})\n"
    + "        if other: go()\n" * 3
    for i in range(12)
)
STATELESS = GOD.replace("self.a", "other.a")
ENVY = "class A:\n    def f(self, o):\n        return [o.a, o.b, o.c, o.d, o.e, o.f, o.g]\n"
OWN = "class A:\n    def f(self, o):\n        return [o.a, o.b, o.c, self.d, self.e, self.f, self.g]\n"
CLONE = """def {0}(rows, writer, clock):
    started = clock.now()
    writer.header(["id", "name", "email"])
    count = 0
    for row in rows:
        if row.deleted:
            continue
        values = [row.id, row.name.strip(), row.email.lower()]
        writer.write(values)
        count += 1
    if count > 0 and not writer.closed:
        writer.flush(force=True)
    writer.footer({{"count": count, "seconds": clock.now() - started}})
    return count
"""
RENAMED = CLONE.format("other")
for old, new in {
    "rows": "items",
    "row": "item",
    "writer": "sink",
    "clock": "timer",
    "count": "n",
}.items():
    RENAMED = RENAMED.replace(old, new)

CASES = [
    ("SNT-SM001", {"a.py": body(60)}, {"a.py": body(59)}),
    ("SNT-SM002", {"a.py": f"def f({many(6)}): pass"}, {"a.py": f"def f({many(5)}): pass"}),
    ("SNT-SM003", {"a.py": nested(5)}, {"a.py": nested(4)}),
    ("SNT-SM004", {"a.py": "def f(a):\n    return a and b and c and d and e and g\n"},
     {"a.py": "def f(a):\n    return a and b and c and d and e\n"}),
    ("SNT-SM004", {"a.py": chain(8)}, {"a.py": chain(7)}),
    ("SNT-CX001", {"a.py": ifs(10)}, {"a.py": ifs(9)}),
    ("SNT-CX002", {"a.py": nested(6)}, {"a.py": nested(5)}),
    ("SNT-SM005", {"a.py": "def f(x):\n    return x * 7.5 + 42 - 13\n"},
     {"a.py": "RATE = 7.5\ndef f(x, y=42):\n    LIMIT = 13\n    return x * RATE + 100\n"}),
    ("SNT-SM006", {"a.ts": "export function f(){ return 1; go(); }"},
     {"a.ts": "export function f(){ return g(); function g(){ return 1 } }"}),
    ("SNT-SM006", {"a.py": "def f():\n    raise E\n    go()\n"}, {"a.py": "def f():\n    return\n    yield\n"}),
    ("SNT-SM007", {"a.ts": "export const a = 1; function dead(){}"},
     {"a.ts": "export const a = used; function used(){}"}),
    ("SNT-SM007", {"a.ts": "export const a = 1; const dead = () => 1"},
     {"a.ts": "export const make = (<T>(x: T) => x) as Make; export var old = function () {}"}),
    ("SNT-SM007", {"a.py": "def _dead(): pass\n"}, {"a.py": "@hook\ndef _used(): pass\n"}),
    ("SNT-SM007", {"a.py": "def _dead(): pass\n", "b.py": "from a import _other\n"},
     {"a.py": "def _shared(): pass\n", "b.py": "from a import _shared\n"}),
    ("SNT-SM007", {"a.ts": "export const a = 1; const dead = function () {}"},
     {"a.ts": "export const api = { post: () => 1, put() {} }"}),
    ("SNT-DP005", {"ex/requirements.txt": "click\n", "ex/a.py": "import os\n"},
     {"ex/requirements.txt": "click\n", "ex/a.py": "import click\n", "src/click/__init__.py": ""}),
    ("SNT-SM008", {"a.py": ENVY}, {"a.py": OWN}),
    ("SNT-SM009", {"a.py": methods(21)}, {"a.py": methods(20)}),
    ("SNT-SM010", {"a.py": GOD}, {"a.py": STATELESS}),
    ("SNT-DU001", {"a.py": CLONE.format("a"), "b.py": CLONE.format("b")}, {"a.py": CLONE.format("a")}),
    ("SNT-DU002", {"a.py": CLONE.format("a") * 1, "b.py": RENAMED}, {"a.py": CLONE.format("a")}),
    ("SNT-DP001", {"a.py": "import b\n", "b.py": "import a\n"},
     {"a.py": "import b\n", "b.py": "def f():\n    import a\n"}),
    ("SNT-DP002", {"a.py": "".join(f"import m{i}\n" for i in range(21))},
     {"a.py": "".join(f"import m{i}\n" for i in range(20))}),
    ("SNT-DP003", {"hub.py": "".join(f"import t{i}\n" for i in range(11)),
                   **{f"t{i}.py": "" for i in range(11)}, **{f"u{i}.py": "import hub" for i in range(11)}},
     {"hub.py": "", **{f"u{i}.py": "import hub" for i in range(25)}}),
    ("SNT-DP004", {"a.ts": 'import "./gone"'}, {"a.ts": 'import "./b.js"; import "./s.svg"', "b.ts": ""}),
    ("SNT-DP005", {"package.json": '{"dependencies":{"left-pad":"1"}}', "a.js": ""},
     {"package.json": '{"dependencies":{"left-pad":"1"}}', "a.js": "require('left-pad/x')"}),
    ("SNT-AR001", {"domain/a.py": "import sqlalchemy"}, {"domain/a.py": "import decimal"}),
    ("SNT-AR002", {"routes/a.py": ifs(8)}, {"services/a.py": ifs(8)}),
    ("SNT-AR003", {"features/a/x.ts": 'import "../b/deep/y"', "features/b/index.ts": "", "features/b/deep/y.ts": ""},
     {"features/a/x.ts": 'import "../b"', "features/b/index.ts": "", "features/b/deep/y.ts": ""}),
    ("SNT-AR004", {"a.ts": "const r = new Redis(); function a(){} function b(){} function c(){}"},
     {"a.ts": "function a(){ return new Redis() } function b(){} function c(){}"}),
    ("SNT-TS002", {"a.py": ifs(10)}, {"a.py": ifs(10), "tests/test_a.py": "import a"}),
]  # fmt: skip


@pytest.mark.parametrize(
    ("rule", "bad", "good"), CASES, ids=[f"{c[0]}-{i}" for i, c in enumerate(CASES)]
)
def test_rule_reports_the_problem(scan, rule, bad, good):
    assert rule in ids(scan(bad))


@pytest.mark.parametrize(
    ("rule", "bad", "good"), CASES, ids=[f"{c[0]}-{i}" for i, c in enumerate(CASES)]
)
def test_rule_stays_quiet(scan, rule, bad, good):
    assert rule not in ids(scan(good))


def test_low_maintainability_and_coverage(scan):
    config = Config()
    config.thresholds.maintainability = 99
    source = body(40)
    lcov = "SF:a.py\n" + "".join(f"DA:{i},{int(i < 5)}\n" for i in range(1, 31)) + "end_of_record\n"
    result = scan({"a.py": source, "coverage/lcov.info": lcov}, config)
    assert {"SNT-CX003", "SNT-TS001"} <= ids(result)
    assert result["summary"]["coverage_percent"] == 13.3


def test_every_rule_is_documented_and_covered():
    covered = {c[0] for c in CASES} | {"SNT-CX003", "SNT-TS001", "SNT-AR000"}
    external = {"SNT-SE001", "SNT-SE002", "SNT-SE003"}  # see test_security.py
    assert {s.id for s in specs()} == covered | external
    assert all(s.description and s.rationale and s.recommendation for s in specs())
    assert all(s.confidence < 1 for s in specs() if s.origin == "heuristic")


@pytest.mark.parametrize("name", ["ts-shop", "py-service"])
def test_fixture_matches_exactly(name):
    root = FIXTURES / name
    result = analyse(root, options=Options(security=False))
    found = sorted({(f["rule_id"], f["path"]) for f in result["findings"]})
    assert found == sorted(map(tuple, json.loads((root / "expected.json").read_text())))


def test_duplicate_reports_both_places_and_real_similarity(scan):
    result = scan({"a.py": CLONE.format("a"), "b.py": RENAMED})
    clone = of(result, "SNT-DU002")[0]
    assert clone["data"]["other_path"] == "a.py"
    assert 40 < clone["data"]["similarity"] < 90
    assert clone["origin"] == "heuristic"


def test_findings_keep_their_identity_when_lines_move(scan):
    first = {f["fingerprint"] for f in scan({"a.py": nested(5)})["findings"]}
    moved = {f["fingerprint"] for f in scan({"a.py": "import os\n\n\n" + nested(5)})["findings"]}
    assert first == moved


def test_test_files_are_not_judged_as_production_code(scan):
    assert ids(scan({"tests/test_a.py": body(90)})) == set()


def test_disabled_rule(scan):
    result = scan({"a.py": nested(5), ".sentinel.yml": "disabled_rules: [SNT-SM003]"})
    assert "SNT-SM003" not in ids(result)
