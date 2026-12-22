"""Dependency graph rules."""

from __future__ import annotations

import os
import re
from collections.abc import Iterable
from pathlib import Path, PurePosixPath

from ..inventory import line_naming
from ..model import Category, Finding, Module, Origin, Severity
from ..resolve import is_standard_library
from .registry import Context, RuleSpec, escalate, rule

_ACYCLIC = "https://en.wikipedia.org/wiki/Acyclic_dependencies_principle"


@rule(
    RuleSpec(
        "SNT-DP001", "Circular import", Category.DEPENDENCY, Severity.HIGH, Origin.DETERMINISTIC,
        "Files import each other in a loop at load time. Type-only and deferred imports are excluded.",
        "Files in a cycle cannot be understood, tested or reused alone, and load order can break.",
        "Move what both sides share into a third module, or invert one of the dependencies.",
        (_ACYCLIC,),
    )
)  # fmt: skip
def circular_import(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    modules = {m.path: m for m in context.modules}
    for cycle in context.graph.cycles:
        first = min(cycle)
        index = cycle.index(first)
        ordered = cycle[index:] + cycle[:index]
        follower = ordered[1]
        line = context.graph.graph.edges[first, follower]["line"]
        yield spec.finding(
            first, line, line, f"{' -> '.join([*ordered, first])}",
            symbol="|".join(ordered), evidence=modules[first].snippet(line, line),
            data={"cycle": ordered},
        )  # fmt: skip


@rule(
    RuleSpec(
        "SNT-DP002", "Excessive dependencies", Category.DEPENDENCY, Severity.LOW,
        Origin.DETERMINISTIC,
        "A file imports more distinct modules than the configured limit.",
        "A file that needs everything breaks whenever anything changes.",
        "Split the file along the groups of imports that are used together.",
        (), "module_imports",
    )
)  # fmt: skip
def excessive_dependencies(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    limit = context.config.thresholds.module_imports
    for module in context.sources:
        names = {(i.level, i.specifier) for i in module.imports if i.kind != "type"}
        if len(names) > limit and PurePosixPath(module.path).stem not in ("index", "__init__"):
            yield spec.finding(
                module.path, module.imports[0].line, module.imports[-1].line,
                f"Imports {len(names)} modules; the limit is {limit}.", symbol="file",
                severity=escalate(spec.severity, len(names), limit), data={"value": len(names)},
            )  # fmt: skip


@rule(
    RuleSpec(
        "SNT-DP003", "Coupling hub", Category.DEPENDENCY, Severity.MEDIUM, Origin.HEURISTIC,
        "Many files depend on this one, and it depends on many others.",
        "Changes arrive from every direction and spread in every direction.",
        "Separate the stable part others rely on from the part that changes.",
        ("https://en.wikipedia.org/wiki/Coupling_(computer_programming)",), "coupling", 0.7,
    )
)  # fmt: skip
def coupling_hub(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    limit = context.config.thresholds.coupling
    for module in context.sources:
        incoming, outgoing = context.graph.fan_in(module.path), context.graph.fan_out(module.path)
        if incoming + outgoing > limit and min(incoming, outgoing) >= 5:
            yield spec.finding(
                module.path, 1, 1,
                f"{incoming} files import this one and it imports {outgoing}.", symbol="file",
                data={"fan_in": incoming, "fan_out": outgoing},
            )  # fmt: skip


@rule(
    RuleSpec(
        "SNT-DP004", "Unresolved relative import", Category.DEPENDENCY, Severity.MEDIUM,
        Origin.DETERMINISTIC,
        "A relative import points to a file that is not in the analysed repository.",
        "It fails at build or load time, unless the file is generated.",
        "Fix the path, or exclude the file if it is generated during the build.",
    )
)  # fmt: skip
def unresolved_import(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    code = re.compile(r"(^|/)[^/.]+$|\.([cm]?[jt]sx?|json)$")
    for module in context.sources:
        if module.language == "python":
            continue  # `from . import name` may refer to an attribute
        for item in module.imports:
            relative = item.specifier.startswith(".") and code.search(item.specifier)
            if relative and not item.resolved and not _on_disk(context, module, item.specifier):
                yield spec.finding(
                    module.path, item.line, item.line,
                    f"`{item.specifier}` does not match any file.", symbol=item.specifier,
                    evidence=module.snippet(item.line, item.line),
                )  # fmt: skip


def _on_disk(context: Context, module: Module, specifier: str) -> bool:
    """Files left out of the analysis still exist, so importing them is not broken."""
    target = Path(os.path.normpath(context.root / Path(module.path).parent / specifier))
    if not target.is_relative_to(context.root):
        return True  # outside the repository, so nothing can be said about it
    return target.exists() or any(p.stem == target.name for p in target.parent.glob("*.*"))


_IMPLICIT = re.compile(
    r"^(@types/|eslint|prettier|typescript$|react-dom$|tailwindcss|postcss|autoprefixer|"
    r"uvicorn|gunicorn|email-validator$|psycopg|asyncpg|python-multipart|.*-cli$|sharp$)"
)
_MODULE_NAMES = {
    "pyyaml": "yaml", "pillow": "pil", "beautifulsoup4": "bs4", "scikit-learn": "sklearn",
    "python-dateutil": "dateutil", "opencv-python": "cv2", "python-dotenv": "dotenv",
    "pyjwt": "jwt", "argon2-cffi": "argon2", "attrs": "attr", "protobuf": "google",
}  # fmt: skip


@rule(
    RuleSpec(
        "SNT-DP005", "Possibly unused dependency", Category.DEPENDENCY, Severity.INFO,
        Origin.HEURISTIC,
        "A runtime dependency is declared, but no analysed file imports or mentions it.",
        "Unused packages add install time and attack surface. Plugins and command-line tools can "
        "be used without an import.",
        "Check scripts and configuration, then remove it.",
        (), None, 0.5,
    )
)  # fmt: skip
def unused_dependency(spec: RuleSpec, context: Context) -> Iterable[Finding]:
    used = {(p.lower()) for m in context.modules for i in m.imports for p in [i.package] if p}
    # Modules of this repository, for examples that depend on the package they come with.
    used |= {i.specifier.split(".")[0].lower() for m in context.modules for i in m.imports}
    mentioned = _mentions(context)
    for dependency in context.inventory.dependencies:
        name = dependency.name.lower()
        module_name = _MODULE_NAMES.get(
            name, name.replace("-", "_") if _is_python(dependency) else name
        )
        if dependency.dev or _IMPLICIT.match(name) or name in context.inventory.packages:
            continue
        if not {name, module_name} & used and name not in mentioned:
            line = line_naming(context.root / dependency.manifest, dependency.name)
            yield spec.finding(
                dependency.manifest, line, line,
                f"`{dependency.name}` is declared but never imported.", symbol=dependency.name,
                data={"package": dependency.name},
            )  # fmt: skip


def _is_python(dependency) -> bool:
    return dependency.ecosystem == "PyPI"


def _mentions(context: Context) -> str:
    """Text of configuration and style files, where plugins are named without an import."""
    chunks = []
    for path in context.inventory.files:
        if PurePosixPath(path).suffix in (".css", ".scss", ".mdx"):
            chunks.append((context.root / path).read_text("utf-8", "replace").lower())
    chunks += [m.source.decode("utf-8", "replace").lower() for m in context.modules if _config(m)]
    return "\n".join(chunks)


def _config(module: Module) -> bool:
    return ".config." in module.path


def external_packages(context: Context) -> list[str]:
    return [
        name
        for name in context.graph.externals
        if not any(is_standard_library(name, lang) for lang in ("python", "javascript"))
    ]
