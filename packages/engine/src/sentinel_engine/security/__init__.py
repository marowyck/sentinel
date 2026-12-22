"""External security scanners."""

from __future__ import annotations

import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import gitleaks, osv, semgrep
from .runner import ToolError, ToolRun, find_tool

SCANNERS = (gitleaks, osv, semgrep)


def scan(root: Path, enabled: bool = True, find: Callable = find_tool) -> list[ToolRun]:
    if not enabled:
        return [ToolRun(s.NAME, "skipped", reason="disabled for this analysis") for s in SCANNERS]
    with ThreadPoolExecutor(len(SCANNERS)) as pool:
        return list(pool.map(lambda scanner: _run(scanner, root, find), SCANNERS))


def _run(scanner, root: Path, find: Callable) -> ToolRun:
    binary = find(scanner.NAME)
    if binary is None:
        return ToolRun(scanner.NAME, "unavailable", reason=f"{scanner.NAME} is not installed")
    try:
        version = scanner.version(binary)
        return ToolRun(scanner.NAME, "completed", version, findings=scanner.scan(binary, root))
    except ToolError as error:
        return ToolRun(scanner.NAME, "failed", reason=str(error))
    except (json.JSONDecodeError, KeyError, ValueError, TypeError, OSError) as error:
        return ToolRun(scanner.NAME, "failed", reason=f"unreadable output: {type(error).__name__}")


__all__ = ["SCANNERS", "ToolRun", "scan"]
