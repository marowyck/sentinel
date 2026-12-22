"""Read coverage reports that already exist. Sentinel never runs a test suite."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

_FILENAME = re.compile(r'<class\b[^>]*\bfilename="([^"]+)"[^>]*>(.*?)</class>', re.S)
_LINE = re.compile(r'<line\b[^>]*\bhits="(\d+)"')
REPORTS = ("lcov.info", "coverage.xml", "cobertura.xml", "cobertura-coverage.xml",
           "coverage.json", "coverage-summary.json")  # fmt: skip


@dataclass(slots=True)
class Coverage:
    report: str
    files: dict[str, tuple[int, int]] = field(default_factory=dict)  # path -> covered, total

    @property
    def percent(self) -> float | None:
        total = sum(t for _, t in self.files.values())
        covered = sum(c for c, _ in self.files.values())
        return round(100 * covered / total, 1) if total else None


def find(root: Path, known: set[str]) -> Coverage | None:
    """First readable report. `coverage/` is skipped by the inventory, so look directly."""
    for path in sorted(p for name in REPORTS for p in root.rglob(name)):
        if "node_modules" in path.parts or path.is_symlink():
            continue
        relative = path.relative_to(root).as_posix()
        try:
            raw = _read(path)
        except (ValueError, KeyError, TypeError, OSError, AttributeError):
            continue
        prefix = _project_dir(relative)
        files = {}
        for name, counts in raw.items():
            match = _locate(name, prefix, known)
            if match:
                files[match] = counts
        if files:
            return Coverage(relative, files)
    return None


def _read(path: Path) -> dict[str, tuple[int, int]]:
    content = path.read_text("utf-8")
    if path.suffix == ".info":
        return _lcov(content)
    if path.suffix == ".xml":
        # A regular expression on purpose: no XML parser, no entity expansion.
        return {
            name: (sum(1 for h in hits if int(h)), len(hits))
            for name, body in _FILENAME.findall(content)
            for hits in [_LINE.findall(body)]
        }
    data = json.loads(content)
    if "files" in data:  # coverage.py
        return {
            name: (item["summary"]["covered_lines"], item["summary"]["num_statements"])
            for name, item in data["files"].items()
        }
    return {  # Istanbul summary
        name: (item["lines"]["covered"], item["lines"]["total"])
        for name, item in data.items()
        if name != "total"
    }


def _lcov(content: str) -> dict[str, tuple[int, int]]:
    files: dict[str, tuple[int, int]] = {}
    name, covered, total = "", 0, 0
    for line in content.splitlines():
        if line.startswith("SF:"):
            name, covered, total = line[3:].strip(), 0, 0
        elif line.startswith("DA:"):
            total += 1
            covered += line.split(",")[1] != "0"
        elif line == "end_of_record" and name:
            files[name] = (covered, total)
    return files


def _project_dir(report: str) -> str:
    parent = PurePosixPath(report).parent
    return (parent.parent if parent.name == "coverage" else parent).as_posix()


def _locate(name: str, prefix: str, known: set[str]) -> str | None:
    name = name.replace("\\", "/").removeprefix("./")
    joined = name if prefix in (".", "") else f"{prefix}/{name}"
    for candidate in (joined, name):
        if candidate in known:
            return candidate
    parts = name.split("/")
    for index in range(1, len(parts)):  # absolute paths from another machine
        tail = "/".join(parts[index:])
        if "/" in tail and tail in known:
            return tail
    return None
