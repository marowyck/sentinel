import pytest

from sentinel_engine.languages import adapter_for


def parse(path, source):
    return adapter_for(path).parse(path, source.encode(), False)


def test_typescript_structure():
    module = parse(
        "a.ts",
        """
        import def, { one as uno, two } from "./x";
        import type { T } from "./types";
        export * from "./all";
        const lazy = () => import("./lazy");
        const old = require("old");
        export class Box { private f = () => 1; open(a: string) {} static make() {} }
        export const run = async () => {};
        export default function main() {}
        interface Shape {}
        """,
    )
    assert [(i.specifier, i.kind.value) for i in module.imports] == [
        ("./x", "static"), ("./types", "type"), ("./all", "static"), ("./lazy", "lazy"), ("old", "static"),
    ]  # fmt: skip
    assert set(module.imports[0].names) == {"default", "one", "two"}
    assert {f.qualname for f in module.functions} == {
        "lazy", "Box.f", "Box.open", "Box.make", "run", "main",
    }  # fmt: skip
    assert [m.name for m in module.classes[0].methods] == ["f", "open", "make"]
    assert {"Box", "run", "default", "main"} <= set(module.exports)
    assert {f.name for f in module.functions if f.exported} >= {"run", "main"}


def test_python_structure():
    module = parse(
        "a.py",
        """
import os, sys as system
from ..pkg import name as alias, other
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from x import Y

class A(B):
    @property
    def value(self): ...

def f():
    import json
""",
    )
    found = [(i.specifier, i.level, i.kind.value) for i in module.imports]
    assert found == [
        ("os", 0, "static"), ("sys", 0, "static"), ("pkg", 2, "static"),
        ("typing", 0, "static"), ("x", 0, "type"), ("json", 0, "lazy"),
    ]  # fmt: skip
    assert module.imports[2].names == ("name", "other")
    assert [f.qualname for f in module.functions] == ["A.value", "f"]


def test_top_level_callbacks_are_reported_with_a_label():
    module = parse("a.js", "app.get('/users', (req, res) => { res.send(1) })")
    assert module.functions[0].name == "callback@app.get('/users')"


@pytest.mark.parametrize("path", ["a.ts", "a.py", "a.jsx"])
def test_broken_and_empty_files_are_survivable(path):
    assert parse(path, "").loc == 0
    assert parse(path, "class { ((( \x00 ]] def").has_errors


def test_unknown_language_has_no_adapter():
    assert adapter_for("main.go") is None
