import pytest
from conftest import ids, of

from sentinel_engine.config import Config, ConfigError


def edges(result):
    return {(e["source"], e["target"], e["kind"]) for e in result["graph"]["edges"]}


def test_typescript_resolution(scan):
    result = scan(
        {
            "tsconfig.json": '{"compilerOptions":{"paths":{"@/*":["./src/*"]}}, /* c */ "x":"a//b",}',
            "package.json": '{"name":"root"}',
            "libs/ui/package.json": '{"name":"@acme/ui"}',
            "libs/ui/src/index.ts": "",
            "src/a.ts": 'import "@/b"; import "./dir"; import "@acme/ui"; import "react/jsx"; import "./c.js"',
            "src/b.tsx": "",
            "src/c.ts": "",
            "src/dir/index.ts": "",
        }
    )
    assert edges(result) == {
        ("src/a.ts", "src/b.tsx", "static"),
        ("src/a.ts", "src/c.ts", "static"),
        ("src/a.ts", "src/dir/index.ts", "static"),
        ("src/a.ts", "libs/ui/src/index.ts", "static"),
    }
    assert result["graph"]["externals"] == [{"name": "react", "importers": 1}]


def test_python_resolution(scan):
    result = scan(
        {
            "src/pkg/__init__.py": "",
            "src/pkg/a.py": "from . import b\nfrom pkg.sub import thing\nimport pkg.sub.deep\nimport requests",
            "src/pkg/b.py": "",
            "src/pkg/sub/__init__.py": "thing = 1",
            "src/pkg/sub/deep.py": "from ..b import x",
        }
    )
    assert edges(result) == {
        ("src/pkg/a.py", "src/pkg/b.py", "static"),
        ("src/pkg/a.py", "src/pkg/sub/__init__.py", "static"),
        ("src/pkg/a.py", "src/pkg/sub/deep.py", "static"),
        ("src/pkg/sub/deep.py", "src/pkg/b.py", "static"),
    }


def test_cycles_are_reported_once_and_point_to_the_import(scan):
    result = scan(
        {
            "a.ts": '\nimport "./b"',
            "b.ts": 'import "./c"',
            "c.ts": 'import "./a"',
            "d.ts": 'import "./a"',
        }
    )
    cycle = of(result, "SNT-DP001")
    assert len(cycle) == 1
    assert cycle[0]["message"] == "a.ts -> b.ts -> c.ts -> a.ts"
    assert (cycle[0]["path"], cycle[0]["start_line"]) == ("a.ts", 2)
    flagged = {n["id"] for n in result["graph"]["nodes"] if n["in_cycle"]}
    assert flagged == {"a.ts", "b.ts", "c.ts"}


def test_type_only_cycle_is_not_a_cycle(scan):
    result = scan({"a.ts": 'import type { B } from "./b"', "b.ts": 'import "./a"'})
    assert "SNT-DP001" not in ids(result)
    assert ("a.ts", "b.ts", "type") in edges(result)


RULES = """
architecture:
  - {id: ARCH-1, name: UI stays out of data, source: "ui/**", target: "data/**", severity: high}
  - {id: ARCH-2, name: Core is isolated, source: "core/**", target: "core/**", condition: may_only_import}
  - {id: ARCH-3, name: Nothing here, source: "ghost/**", target: "data/**"}
"""


def test_custom_architecture_rules_report_pass_fail_and_not_applicable(scan):
    result = scan(
        {
            ".sentinel.yml": RULES,
            "ui/a.ts": 'import "../data/b"',
            "data/b.ts": "",
            "core/c.ts": 'import "./d"',
            "core/d.ts": "",
        }
    )
    assert [(r["id"], r["status"], r["violations"]) for r in result["architecture"]["rules"]] == [
        ("ARCH-1", "failed", 1),
        ("ARCH-2", "passed", 0),
        ("ARCH-3", "not_applicable", 0),
    ]
    finding = of(result, "SNT-AR000")[0]
    assert (finding["severity"], finding["origin"]) == ("high", "deterministic")


@pytest.mark.parametrize(
    "text",
    [
        "thresholds: {nope: 1}",
        "thresholds: {nesting: -1}",
        "exclude: 3",
        "architecture: [{id: a}]",
        "[1",
        "- a",
    ],
)
def test_bad_configuration_is_explained(scan, text):
    with pytest.raises(ConfigError):
        scan({".sentinel.yml": text})


def test_importing_an_excluded_file_is_not_a_broken_import(scan):
    files = {"a.ts": 'import "./vendor/b"; import "./missing"', "vendor/b.ts": ""}
    result = scan(files, Config(exclude=["vendor/**"]))
    assert [f["symbol"] for f in of(result, "SNT-DP004")] == ["./missing"]
    assert [n["id"] for n in result["graph"]["nodes"]] == ["a.ts"]
