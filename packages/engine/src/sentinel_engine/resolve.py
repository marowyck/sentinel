"""Turn import specifiers into repository files or external packages."""

from __future__ import annotations

import json
import posixpath
import re
import sys
from collections.abc import Iterable
from pathlib import Path, PurePosixPath

from .inventory import Inventory
from .model import Import, Module

_JS_EXTENSIONS = (".ts", ".tsx", ".d.ts", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".json")
_JS_SWAP = {".js": (".ts", ".tsx"), ".jsx": (".tsx",), ".mjs": (".mts",), ".cjs": (".cts",)}
_COMMENT = re.compile(r'("(?:\\.|[^"\\])*")|/\*.*?\*/|//[^\n]*', re.S)
_TRAILING_COMMA = re.compile(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])', re.S)


def resolve_all(root: Path, modules: Iterable[Module], inventory: Inventory) -> None:
    files = set(inventory.files)
    javascript = _JavaScriptResolver(root, files, inventory.packages)
    python = _PythonResolver(files)
    for module in modules:
        resolver = python if module.language == "python" else javascript
        for item in module.imports:
            resolver.resolve(module.path, item)


class _JavaScriptResolver:
    def __init__(self, root: Path, files: set[str], packages: dict[str, str]) -> None:
        self.files = files
        self.packages = packages
        self.aliases = _read_aliases(root, files)

    def resolve(self, importer: str, item: Import) -> None:
        specifier = item.specifier.split("?")[0]
        if specifier.startswith("."):
            base = posixpath.normpath(posixpath.join(posixpath.dirname(importer), specifier))
            item.resolved = self._existing(base)
            return
        for base in self._aliased(importer, specifier):
            item.resolved = self._existing(base)
            if item.resolved:
                return
        parts = specifier.split("/")
        name = "/".join(parts[:2]) if specifier.startswith("@") else parts[0]
        if name in self.packages:
            item.resolved = self._workspace(name, specifier[len(name) + 1 :])
        if not item.resolved:
            item.package = name

    def _workspace(self, name: str, rest: str) -> list[str]:
        directory = self.packages[name]
        candidates = [f"src/{rest or 'index'}", rest or "index", f"src/{rest}/index"]
        for candidate in candidates:
            found = self._existing(posixpath.normpath(posixpath.join(directory, candidate)))
            if found:
                return found
        return []

    def _aliased(self, importer: str, specifier: str) -> Iterable[str]:
        matching = [a for a in self.aliases if a[0] in ("", ".") or importer.startswith(a[0] + "/")]
        for _, pattern, targets in sorted(matching, key=lambda a: -len(a[0])):
            head, star, tail = pattern.partition("*")
            if not star and specifier == pattern:
                yield from targets
            elif star and specifier.startswith(head) and specifier.endswith(tail):
                middle = specifier[len(head) : len(specifier) - len(tail)]
                yield from (target.replace("*", middle, 1) for target in targets)

    def _existing(self, base: str) -> list[str]:
        stem, extension = posixpath.splitext(base)
        candidates = [base, *(base + ext for ext in _JS_EXTENSIONS)]
        candidates += [stem + ext for ext in _JS_SWAP.get(extension, ())]
        candidates += [posixpath.join(base, "index" + ext) for ext in _JS_EXTENSIONS]
        return next(([c] for c in candidates if c in self.files), [])


def _read_aliases(root: Path, files: set[str]) -> list[tuple[str, str, list[str]]]:
    aliases: list[tuple[str, str, list[str]]] = []
    for file in sorted(files):
        if not re.fullmatch(r"(ts|js)config.*\.json", PurePosixPath(file).name):
            continue
        try:
            options = (_jsonc((root / file).read_text("utf-8")) or {}).get("compilerOptions") or {}
            directory = PurePosixPath(file).parent.as_posix()
            base = posixpath.normpath(posixpath.join(directory, options.get("baseUrl", ".")))
            for pattern, targets in (options.get("paths") or {}).items():
                resolved = [posixpath.normpath(posixpath.join(base, t)) for t in targets]
                aliases.append((directory, pattern, resolved))
            if "baseUrl" in options:
                aliases.append((directory, "*", [posixpath.normpath(posixpath.join(base, "*"))]))
        except (ValueError, OSError, TypeError, AttributeError):
            continue  # a broken tsconfig only costs alias resolution
    return aliases


def _jsonc(raw: str) -> dict:
    raw = _COMMENT.sub(lambda m: m[1] or "", raw)
    return json.loads(_TRAILING_COMMA.sub(lambda m: m[1] or "", raw))


class _PythonResolver:
    def __init__(self, files: set[str]) -> None:
        self.files = {f for f in files if f.endswith((".py", ".pyi"))}
        self.roots = self._source_roots()

    def _source_roots(self) -> list[str]:
        """Directories that act as import roots: parents of top-level packages."""
        packages = {posixpath.dirname(f) for f in self.files if f.endswith("/__init__.py")}
        roots = {"", "src"}
        roots |= {posixpath.dirname(p) for p in packages if posixpath.dirname(p) not in packages}
        roots |= {posixpath.dirname(f) for f in self.files if posixpath.dirname(f) not in packages}
        return sorted(roots, key=len)

    def resolve(self, importer: str, item: Import) -> None:
        if item.level:
            base = posixpath.dirname(importer)
            for _ in range(item.level - 1):
                base = posixpath.dirname(base)
            target = posixpath.join(base, *item.specifier.split(".")) if item.specifier else base
            item.resolved = self._targets(target, item.names)
            return
        relative = item.specifier.replace(".", "/")
        near = [r for r in self.roots if not r or importer.startswith(r + "/")]
        for root in sorted(near, key=len, reverse=True) + [r for r in self.roots if r not in near]:
            item.resolved = self._targets(posixpath.join(root, relative), item.names)
            if item.resolved:
                return
        item.package = item.specifier.split(".")[0]

    def _targets(self, base: str, names: tuple[str, ...]) -> list[str]:
        submodules = [found for n in names for found in self._existing(posixpath.join(base, n))]
        own = self._existing(base)
        if submodules and len(submodules) == len(names):
            return sorted(set(submodules))
        return sorted(set(own + submodules))

    def _existing(self, base: str) -> list[str]:
        for candidate in (f"{base}.py", f"{base}/__init__.py", f"{base}.pyi"):
            if candidate in self.files:
                return [candidate]
        return []


def is_standard_library(name: str, language: str) -> bool:
    if language == "python":
        return name in sys.stdlib_module_names
    return name.startswith("node:") or name in _NODE_BUILTINS


_NODE_BUILTINS = {
    "assert",
    "async_hooks",
    "buffer",
    "child_process",
    "cluster",
    "console",
    "constants",
    "crypto",
    "dgram",
    "dns",
    "domain",
    "events",
    "fs",
    "http",
    "http2",
    "https",
    "inspector",
    "module",
    "net",
    "os",
    "path",
    "perf_hooks",
    "process",
    "punycode",
    "querystring",
    "readline",
    "repl",
    "stream",
    "string_decoder",
    "timers",
    "tls",
    "trace_events",
    "tty",
    "url",
    "util",
    "v8",
    "vm",
    "worker_threads",
    "zlib",
}
