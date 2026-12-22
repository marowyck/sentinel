"""Send a local directory to a server, leaving out what an analysis would skip."""

from __future__ import annotations

import json
import tempfile
import urllib.error
import urllib.request
import uuid
import zipfile
from pathlib import Path

from . import inventory
from .config import load
from .coverage import REPORTS

_TIMEOUT_SECONDS = 120


class PushError(RuntimeError):
    pass


def push(root: Path, server: str, repository: str, token: str) -> str:
    if not root.is_dir():
        raise PushError(f"not a directory: {root}")
    if not server.startswith(("https://", "http://localhost", "http://127.0.0.1")):
        raise PushError("the server must use https, so the token is not sent in clear text")
    with tempfile.TemporaryDirectory(prefix="sentinel-push-") as directory:
        archive = Path(directory, "source.zip")
        pack(root, archive)
        body, boundary = _multipart(archive.read_bytes())
    request = urllib.request.Request(
        f"{server.rstrip('/')}/api/v1/repositories/{repository}/upload", body, method="POST"
    )
    request.add_header("Authorization", f"Bearer {token}")
    request.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
            analysis = json.load(response)
    except urllib.error.HTTPError as error:
        raise PushError(f"server answered {error.code}: {error.read(300).decode()}") from error
    except urllib.error.URLError as error:
        raise PushError(f"could not reach {server}: {error.reason}") from error
    return f"Queued analysis {analysis['id']}"


def pack(root: Path, archive: Path) -> None:
    """`.env` files never leave the machine."""
    found = inventory.take(root, load(root))
    paths = [p for p in found.files if not Path(p).name.startswith(".env")]
    reports = [p for n in REPORTS for p in root.rglob(n) if "node_modules" not in p.parts]
    paths += [p.relative_to(root).as_posix() for p in reports]
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as target:
        for path in sorted(set(paths)):
            target.write(root / path, path)


def _multipart(content: bytes) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    head = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="source.zip"\r\n'
        "Content-Type: application/zip\r\n\r\n"
    )
    return head.encode() + content + f"\r\n--{boundary}--\r\n".encode(), boundary
