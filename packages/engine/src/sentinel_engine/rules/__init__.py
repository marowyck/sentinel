"""Importing this package registers every built-in rule."""

from . import architecture, classes, dependencies, functions, security, testing
from .registry import Context, RuleSpec, run, specs

__all__ = [
    "Context",
    "RuleSpec",
    "architecture",
    "classes",
    "dependencies",
    "functions",
    "run",
    "security",
    "specs",
    "testing",
]
