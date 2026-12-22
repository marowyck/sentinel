"""Expected values were worked out by hand, branch by branch."""

import pytest

from sentinel_engine.languages import adapter_for
from sentinel_engine.metrics import measure


def metrics(path, source):
    module = adapter_for(path).parse(path, source.encode(), False)
    measure(module)
    return {f.qualname: f.metrics for f in module.functions}


PY_CHAIN = """
def grade(x):
    if x > 9:        # cc +1, cog +1
        return 'a'
    elif x > 7:      # cc +1, cog +1
        return 'b'
    else:            # cog +1
        return 'c'
"""
JS_CHAIN = """
function grade(x) {
  if (x > 9) { return 'a' }
  else if (x > 7) { return 'b' }
  else { return 'c' }
}
"""


@pytest.mark.parametrize(
    ("path", "source"), [("a.py", PY_CHAIN), ("a.ts", JS_CHAIN), ("a.js", JS_CHAIN)]
)
def test_else_if_chain_is_flat_in_every_language(path, source):
    m = metrics(path, source)["grade"]
    assert (m.cyclomatic, m.cognitive, m.nesting, m.longest_branch_chain) == (3, 3, 1, 2)


PY_NESTED = """
def f(rows, a, b, c):
    for row in rows:              # cc 1, cog 1
        if a and b or c:          # cc 1+2, cog 2 + 2 (two operator runs)
            while row:            # cc 1, cog 3
                row -= 1
"""
JS_NESTED = """
function f(rows, a, b, c) {
  for (const row of rows) {
    if (a && b || c) {
      while (row) { step() }
    }
  }
}
"""


@pytest.mark.parametrize(("path", "source"), [("a.py", PY_NESTED), ("a.tsx", JS_NESTED)])
def test_nesting_costs_more(path, source):
    m = metrics(path, source)["f"]
    assert (m.cyclomatic, m.cognitive, m.nesting) == (6, 8, 3)
    assert m.max_boolean_operators == 2
    assert m.parameters == 4


def test_switch_counts_cases_but_costs_one_cognitively():
    m = metrics(
        "a.ts", "function f(k){ switch(k){ case 1: a(); break; case 2: b(); break; default: c() } }"
    )
    assert (m["f"].cyclomatic, m["f"].cognitive) == (3, 1)


def test_try_except_and_ternary():
    m = metrics(
        "a.py",
        "def f(x):\n    try:\n        return 1 if x else 2\n    except ValueError:\n        return 0\n",
    )
    assert (m["f"].cyclomatic, m["f"].cognitive) == (3, 2)


def test_named_inner_functions_are_measured_apart_and_callbacks_are_not():
    source = """
    function outer(xs) {
      const inner = (x) => { if (x) { return 1 } }
      return xs.map((x) => x ? 1 : 2)
    }
    """
    m = metrics("a.js", source)
    assert m["outer.inner"].cyclomatic == 2
    assert m["outer"].cyclomatic == 2  # the ternary in the anonymous callback
    assert m["outer"].cognitive == 2  # nested one level by the callback


def test_length_ignores_blank_lines_comments_docstrings_and_markup():
    python = metrics("a.py", 'def f():\n    """Doc\n    string."""\n\n    # note\n    return 1\n')
    assert python["f"].loc == 2
    markup = metrics(
        "a.tsx", "const A = () => {\n  return (\n    <p>\n      <b>x</b>\n    </p>\n  );\n};\n"
    )
    assert markup["A"].loc == 5  # declaration, return, first markup line, ), }


def test_self_is_not_a_parameter():
    m = metrics("a.py", "class A:\n    def f(self, a, *b, c=1, **d):\n        pass\n")
    assert m["A.f"].parameters == 4


def test_very_deep_expressions_do_not_overflow():
    m = metrics("a.js", "function f(){ return " + "+".join(["x"] * 5000) + " }")
    assert m["f"].cyclomatic == 1
