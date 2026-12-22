"""Adapter registry. Adding a language means adding one adapter here."""

from __future__ import annotations

from functools import cache
from pathlib import PurePosixPath

from .base import LanguageAdapter, Syntax, own_nodes
from .javascript import JavaScriptAdapter, TsxAdapter, TypeScriptAdapter
from .python import PythonAdapter

__all__ = ["LanguageAdapter", "Syntax", "adapter_for", "own_nodes", "syntax_for"]

ADAPTERS: tuple[type[LanguageAdapter], ...] = (
    TypeScriptAdapter,
    TsxAdapter,
    JavaScriptAdapter,
    PythonAdapter,
)


@cache
def _by_extension() -> dict[str, LanguageAdapter]:
    return {ext: adapter for cls in ADAPTERS for adapter in [cls()] for ext in cls.extensions}


def adapter_for(path: str) -> LanguageAdapter | None:
    return _by_extension().get(PurePosixPath(path).suffix.lower())


def syntax_for(language: str) -> Syntax:
    return PythonAdapter.syntax if language == "python" else JavaScriptAdapter.syntax
