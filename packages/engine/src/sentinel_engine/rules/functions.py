"""Function-level smells and complexity."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Iterator

from tree_sitter import Node

from ..languages import own_nodes, syntax_for
from ..model import (
    Category,
    Finding,
    Function,
    Module,
    Origin,
    Severity,
    end_line_of,
    line_of,
    text,
)
from .registry import Context, RuleSpec, escalate, rule

FOWLER = "https://refactoring.com/catalog/"
_COGNITIVE = "https://www.sonarsource.com/docs/CognitiveComplexity.pdf"


def _functions(context: Context) -> Iterator[tuple[Module, Function]]:
    for module in context.sources:
        for function in module.functions:
            yield module, function


def _measured(
    spec: RuleSpec, module: Module, function: Function, value: int, limit: int, what: str
) -> Finding:
    return spec.finding(
        module.path,
        function.start,
        function.end,
        f"`{function.qualname}` has {what} of {value}; the limit is {limit}.",
        symbol=function.qualname,
        evidence=module.snippet(function.start, function.end),
        severity=escalate(spec.severity, value, limit),
        data={"value": value, "limit": limit},
    )


@rule(
    RuleSpec(
        "SNT-SM001", "Long method", Category.SMELL, Severity.LOW, Origin.DETERMINISTIC,
        "A function has more lines of code than the configured limit. Blank lines, comments "
        "and JSX markup are not counted.",
        "Long functions tend to mix several steps, which makes them harder to name, test and reuse.",
        "Extract cohesive steps into functions named after what they do.",
        (FOWLER + "extractFunction.html",), "function_loc",
    )
)  # fmt: skip
def long_method(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    limit = context.config.thresholds.function_loc
    for module, function in _functions(context):
        if function.metrics.loc > limit:
            yield _measured(spec, module, function, function.metrics.loc, limit, "a length")


@rule(
    RuleSpec(
        "SNT-SM002", "Excessive parameters", Category.SMELL, Severity.LOW, Origin.DETERMINISTIC,
        "A function takes more parameters than the configured limit. `self`, `cls` and `this` "
        "are not counted.",
        "Long parameter lists are easy to call in the wrong order and often hide a missing concept.",
        "Group related parameters into an object, or split the function.",
        (FOWLER + "introduceParameterObject.html",), "parameters",
    )
)  # fmt: skip
def excessive_parameters(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    limit = context.config.thresholds.parameters
    for module, function in _functions(context):
        if function.metrics.parameters > limit:
            yield _measured(
                spec, module, function, function.metrics.parameters, limit, "a parameter count"
            )


@rule(
    RuleSpec(
        "SNT-SM003", "Deep nesting", Category.SMELL, Severity.MEDIUM, Origin.DETERMINISTIC,
        "Control structures are nested deeper than the configured limit. `else if` does not add depth.",
        "Each level is one more condition the reader has to keep in mind.",
        "Use guard clauses, or extract the inner block.",
        (FOWLER + "replaceNestedConditionalWithGuardClauses.html",), "nesting",
    )
)  # fmt: skip
def deep_nesting(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    limit = context.config.thresholds.nesting
    for module, function in _functions(context):
        if function.metrics.nesting > limit:
            yield _measured(
                spec, module, function, function.metrics.nesting, limit, "a nesting depth"
            )


@rule(
    RuleSpec(
        "SNT-SM004", "Excessive conditionals", Category.SMELL, Severity.LOW, Origin.DETERMINISTIC,
        "One expression combines too many logical operators, or one if / else-if chain has too "
        "many branches.",
        "Dense conditions hide the business rule and are hard to cover with tests.",
        "Name the condition with a variable or function, or replace the chain with a lookup table "
        "or polymorphism.",
        (FOWLER + "decomposeConditional.html",), "boolean_operators, branch_chain",
    )
)  # fmt: skip
def excessive_conditionals(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    limits = context.config.thresholds
    for module, function in _functions(context):
        metrics = function.metrics
        if metrics.max_boolean_operators > limits.boolean_operators:
            yield _measured(
                spec, module, function, metrics.max_boolean_operators, limits.boolean_operators,
                "a condition with a logical operator count",
            )  # fmt: skip
        elif metrics.longest_branch_chain > limits.branch_chain:
            yield _measured(
                spec, module, function, metrics.longest_branch_chain, limits.branch_chain,
                "an if / else-if chain with a branch count",
            )  # fmt: skip


@rule(
    RuleSpec(
        "SNT-CX001", "High cyclomatic complexity", Category.COMPLEXITY, Severity.MEDIUM,
        Origin.DETERMINISTIC,
        "The number of independent paths through a function exceeds the limit.",
        "Every path needs a test, so high values predict gaps in coverage.",
        "Split the function by responsibility, or replace branches with data.",
        ("https://doi.org/10.1109/TSE.1976.233837",), "cyclomatic",
    )
)  # fmt: skip
def cyclomatic(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    limit = context.config.thresholds.cyclomatic
    for module, function in _functions(context):
        if function.metrics.cyclomatic > limit:
            yield _measured(
                spec,
                module,
                function,
                function.metrics.cyclomatic,
                limit,
                "a cyclomatic complexity",
            )


@rule(
    RuleSpec(
        "SNT-CX002", "High cognitive complexity", Category.COMPLEXITY, Severity.MEDIUM,
        Origin.DETERMINISTIC,
        "Estimated effort to follow a function exceeds the limit. Nested breaks in flow cost more.",
        "Code that is hard to follow is where changes introduce defects.",
        "Flatten nesting first, then extract the steps that remain.",
        (_COGNITIVE,), "cognitive",
    )
)  # fmt: skip
def cognitive(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    limit = context.config.thresholds.cognitive
    for module, function in _functions(context):
        if function.metrics.cognitive > limit:
            yield _measured(
                spec, module, function, function.metrics.cognitive, limit, "a cognitive complexity"
            )


@rule(
    RuleSpec(
        "SNT-CX003", "Low maintainability index", Category.COMPLEXITY, Severity.LOW,
        Origin.DETERMINISTIC,
        "The file's Maintainability Index, from 0 to 100, is below the limit.",
        "The index combines size, vocabulary and complexity. It is a coarse signal for ranking "
        "files, not a verdict.",
        "Start with the longest and most complex functions in the file.",
        ("https://learn.microsoft.com/visualstudio/code-quality/code-metrics-maintainability-index-range-and-meaning",),
        "maintainability",
    )
)  # fmt: skip
def maintainability(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    limit = context.config.thresholds.maintainability
    for module in context.sources:
        if module.functions and module.maintainability < limit:
            yield spec.finding(
                module.path, 1, 1,
                f"Maintainability Index is {module.maintainability}; the minimum is {limit}.",
                symbol="file", data={"value": module.maintainability, "limit": limit},
            )  # fmt: skip


_OBVIOUS = {0, 1, 2, 3, 10, 60, 100, 1000}
_NAMING_CONTEXTS = {
    "default_parameter", "typed_default_parameter", "keyword_argument", "assignment_pattern",
    "enum_assignment", "enum_body", "pair", "subscript", "subscript_expression", "jsx_expression",
    "jsx_attribute", "literal_type", "variable_declarator", "required_parameter",
    "public_field_definition", "field_definition", "slice",
}  # fmt: skip


@rule(
    RuleSpec(
        "SNT-SM005", "Magic numbers", Category.SMELL, Severity.INFO, Origin.HEURISTIC,
        "A function uses several unexplained numeric literals. Numbers already named by a "
        "constant, key, default or argument name are ignored, as are common values such as 0, 1 and 100.",
        "An unnamed number does not say what it means or where else it must change.",
        "Name the values with constants.",
        (FOWLER + "replaceMagicLiteral.html",), "magic_numbers", 0.6,
    )
)  # fmt: skip
def magic_numbers(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    limit = context.config.thresholds.magic_numbers
    for module, function in _functions(context):
        numbers = [n for n in own_nodes(module, function.node) if _is_magic(module, n)]
        distinct = sorted({text(n) for n in numbers})
        if len(distinct) >= limit:
            first = line_of(numbers[0])
            yield spec.finding(
                module.path, first, end_line_of(numbers[-1]),
                f"`{function.qualname}` uses {len(distinct)} unnamed numbers: "
                f"{', '.join(distinct[:8])}.",
                symbol=function.qualname, evidence=module.snippet(first, first + 2),
                data={"numbers": distinct},
            )  # fmt: skip


def _is_magic(module: Module, node: Node) -> bool:
    if node.type not in syntax_for(module.language).numbers:
        return False
    try:
        if float(text(node).replace("_", "")) in _OBVIOUS:
            return False
    except ValueError:
        return False  # hex, octal and bigint literals usually are the name
    parent = node.parent
    if parent is not None and parent.type in ("unary_operator", "unary_expression"):
        parent = parent.parent
    if parent is None or parent.type in _NAMING_CONTEXTS:
        return False
    return not (parent.type == "assignment" and text(parent.child_by_field_name("left")).isupper())


@rule(
    RuleSpec(
        "SNT-SM006", "Unreachable code", Category.SMELL, Severity.MEDIUM, Origin.DETERMINISTIC,
        "A statement follows a return, throw, raise, break or continue in the same block.",
        "It can never run, so it misleads readers and may be a mistake.",
        "Delete it, or fix the control flow if it was meant to run.",
        ("https://cwe.mitre.org/data/definitions/561.html",),
    )
)  # fmt: skip
def unreachable(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    harmless = {"comment", "function_declaration", "class_declaration", "empty_statement"}
    for module, function in _functions(context):
        syntax = syntax_for(module.language)
        for block in own_nodes(module, function.node):
            if block.type not in syntax.blocks:
                continue
            statements = [c for c in block.named_children if c.type not in harmless]
            jump = next((i for i, s in enumerate(statements) if s.type in syntax.jumps), None)
            if jump is None or jump == len(statements) - 1:
                continue
            dead = statements[jump + 1]
            if text(dead).startswith("var ") or text(dead) == "yield":
                continue  # hoisting, and the empty-generator idiom
            start, end = line_of(dead), end_line_of(statements[-1])
            yield spec.finding(
                module.path, start, end,
                f"Code in `{function.qualname}` follows a "
                f"{statements[jump].type.split('_')[0]} on line {line_of(statements[jump])}.",
                symbol=f"{function.qualname}:{text(dead)[:60]}",
                evidence=module.snippet(line_of(statements[jump]), end),
            )  # fmt: skip


@rule(
    RuleSpec(
        "SNT-SM007", "Unused function", Category.SMELL, Severity.LOW, Origin.HEURISTIC,
        "A module-private function is never mentioned again in its file.",
        "Unused code costs reading and maintenance time. Dynamic access can hide real uses, so "
        "this stays a hypothesis.",
        "Confirm that nothing reaches it dynamically, then delete it.",
        ("https://cwe.mitre.org/data/definitions/561.html",), None, 0.8,
    )
)  # fmt: skip
def unused_function(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    imported = {name for m in context.modules for item in m.imports for name in item.names}
    for module in context.sources:
        words: Counter[str] = Counter()
        for token in module.tokens:
            words.update(re.findall(r"[\w$]+", token.text))
        for function in module.functions:
            if function.name in imported or not _is_private_candidate(module, function):
                continue
            if words[function.name] == 1:
                yield spec.finding(
                    module.path, function.start, function.end,
                    f"`{function.name}` is private to this file and nothing in it uses the name.",
                    symbol=function.qualname,
                    evidence=module.snippet(function.start, function.end, 4),
                )  # fmt: skip


def _is_private_candidate(module: Module, function: Function) -> bool:
    if function.owner or "." in function.qualname or not re.fullmatch(r"[\w$]+", function.name):
        return False
    if module.language == "python":
        decorated = function.node.parent is not None and (
            function.node.parent.type == "decorated_definition"
        )
        return (
            function.name.startswith("_") and not function.name.startswith("__") and not decorated
        )
    if function.node.type == "method_definition" or (
        function.node.parent is not None and function.node.parent.type == "pair"
    ):
        return False  # part of an object, reached through it
    is_module = bool(module.imports or module.exports)
    return is_module and not function.exported


@rule(
    RuleSpec(
        "SNT-SM008", "Feature envy", Category.SMELL, Severity.LOW, Origin.HEURISTIC,
        "A method reads one of its parameters far more than its own object.",
        "Behaviour that lives away from its data spreads knowledge of that data around.",
        "Consider moving the method, or the part that uses the data, next to the data.",
        (FOWLER + "moveFunction.html",), None, 0.6,
    )
)  # fmt: skip
def feature_envy(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    minimum_reads, ratio = 7, 4
    for module, function in _functions(context):
        if not function.owner or not function.params:
            continue
        own, foreign, members = _member_access(module, function)
        if not foreign:
            continue
        name, reads = foreign.most_common(1)[0]
        if reads >= minimum_reads and len(members[name]) >= 4 and own * ratio <= reads:
            yield spec.finding(
                module.path, function.start, function.end,
                f"`{function.qualname}` reads `{name}` {reads} times across {len(members[name])} "
                f"members, and its own object {own} times.",
                symbol=function.qualname, evidence=module.snippet(function.start, function.end),
                data={"target": name, "foreign": reads, "own": own},
            )  # fmt: skip


def _member_access(
    module: Module, function: Function
) -> tuple[int, Counter[str], dict[str, set[str]]]:
    syntax = syntax_for(module.language)
    own = 0
    foreign: Counter[str] = Counter()
    members: dict[str, set[str]] = {}
    for node in own_nodes(module, function.node):
        if node.type not in syntax.members or not node.named_children:
            continue
        subject = text(node.named_children[0])
        if subject in syntax.self_names:
            own += 1
        elif subject in function.params:
            foreign[subject] += 1
            members.setdefault(subject, set()).add(text(node.named_children[-1]))
    return own, foreign, members
