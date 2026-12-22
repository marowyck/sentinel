"""Run external scanners as separate processes with a minimal environment.

A scanner that is missing or fails is reported as such. It must never look like
a clean result.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from ..model import Finding

_TIMEOUT_SECONDS = 300
_MESSAGE_LIMIT = 300


class ToolError(RuntimeError):
    pass


@dataclass(slots=True)
class ToolRun:
    tool: str
    status: str  # completed, unavailable, failed or skipped
    version: str = ""
    reason: str = ""
    findings: list[Finding] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["findings"] = len(self.findings)
        return data


def find_tool(name: str) -> str | None:
    return shutil.which(name)


def execute(command: list[str], accepted: tuple[int, ...], timeout: int = _TIMEOUT_SECONDS) -> str:
    """Return stdout. Secrets of the calling process are not passed on."""
    with tempfile.TemporaryDirectory(prefix="sentinel-tool-") as home:
        environment = {
            key: os.environ[key]
            for key in ("PATH", "SYSTEMROOT", "LANG", "SSL_CERT_FILE")
            if key in os.environ
        }
        environment |= {"HOME": home, "USERPROFILE": home, "TMPDIR": home, "TEMP": home}
        try:
            result = subprocess.run(
                command, cwd=home, env=environment, capture_output=True, timeout=timeout,
                check=False, stdin=subprocess.DEVNULL,
            )  # fmt: skip
        except subprocess.TimeoutExpired as error:
            raise ToolError(f"timed out after {timeout} seconds") from error
        except OSError as error:
            raise ToolError(f"could not start: {error.strerror}") from error
    if result.returncode not in accepted:
        message = result.stderr.decode("utf-8", "replace").strip().splitlines()
        detail = message[-1][:_MESSAGE_LIMIT] if message else "no message"
        raise ToolError(f"exit code {result.returncode}: {detail}")
    return result.stdout.decode("utf-8", "replace")


def relative(root: Path, raw: str) -> str:
    path = Path(raw)
    try:
        return (path if path.is_absolute() else root / path).relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()
