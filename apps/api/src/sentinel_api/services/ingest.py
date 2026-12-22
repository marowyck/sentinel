"""Bring untrusted code to disk without ever executing any of it."""

from __future__ import annotations

import base64
import os
import re
import shutil
import stat
import subprocess
import tempfile
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from ..settings import get_settings

GITHUB_URL = re.compile(
    r"^https://github\.com/([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9._-]{1,100}?)(?:\.git)?/?$"
)
BRANCH = re.compile(r"^(?!-)(?!.*\.\.)[A-Za-z0-9._/-]{1,200}$")
_CHUNK = 1024 * 1024
_POLL_SECONDS = 0.5


class IngestError(Exception):
    """Message is safe to show to the user."""


@dataclass(slots=True)
class Checkout:
    commit: str
    branch: str


def parse_github_url(url: str) -> tuple[str, str]:
    match = GITHUB_URL.match(url.strip())
    if match is None or match[2] in (".", ".."):
        raise IngestError("Use an address like https://github.com/owner/repository.")
    return match[1], match[2]


def extract_zip(archive: Path, target: Path) -> None:
    settings = get_settings()
    try:
        with zipfile.ZipFile(archive) as source:
            members = [m for m in source.infolist() if not m.is_dir()]
            _check_members(members, archive.stat().st_size)
            budget = settings.max_extracted_bytes
            for member in members:
                budget -= _extract_member(source, member, target, budget)
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, EOFError) as error:
        raise IngestError("This file is not a readable ZIP archive.") from error
    _unwrap(target)


def _check_members(members: list[zipfile.ZipInfo], compressed: int) -> None:
    settings = get_settings()
    if not members:
        raise IngestError("The archive is empty.")
    if len(members) > settings.max_archive_files:
        raise IngestError(f"The archive has more than {settings.max_archive_files:,} files.")
    declared = sum(m.file_size for m in members)
    if declared > settings.max_extracted_bytes:
        limit = settings.max_extracted_bytes // _CHUNK
        raise IngestError(f"The archive expands to more than {limit} MB.")
    if declared > _CHUNK and declared / max(compressed, 1) > settings.max_compression_ratio:
        raise IngestError("The archive has a suspicious compression ratio.")


def _extract_member(
    source: zipfile.ZipFile, member: zipfile.ZipInfo, target: Path, budget: int
) -> int:
    path = PurePosixPath(member.filename.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts or ":" in path.parts[0] or "\0" in member.filename:
        raise IngestError("The archive contains an unsafe path.")
    if stat.S_ISLNK(member.external_attr >> 16):
        raise IngestError("The archive contains a symbolic link.")
    if ".git" in path.parts:
        return 0
    destination = target.joinpath(*path.parts)
    if not destination.resolve().is_relative_to(target.resolve()):
        raise IngestError("The archive contains an unsafe path.")
    written = 0
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with source.open(member) as reader, destination.open("xb") as writer:
            while chunk := reader.read(_CHUNK):
                written += len(chunk)  # declared sizes can lie, so count what is written
                if written > budget:
                    raise IngestError("The archive expands beyond the size limit.")
                writer.write(chunk)
    except (FileExistsError, NotADirectoryError, IsADirectoryError) as error:
        raise IngestError("The archive contains conflicting paths.") from error
    except OSError as error:
        raise IngestError("The archive contains a path that cannot be written.") from error
    return written


def _unwrap(target: Path) -> None:
    """GitHub archives wrap everything in one folder. Paths should start inside it."""
    entries = [e for e in target.iterdir() if e.name != "__MACOSX"]
    if len(entries) != 1 or not entries[0].is_dir():
        return
    wrapper = entries[0].rename(target / f".unwrap-{os.getpid()}")
    for item in wrapper.iterdir():
        item.rename(target / item.name)
    wrapper.rmdir()


def clone(url: str, branch: str | None, token: str | None, target: Path) -> Checkout:
    """Shallow clone with hooks, submodules, LFS, symlinks and other protocols off."""
    owner, name = parse_github_url(url)
    if branch and not BRANCH.match(branch):
        raise IngestError("This branch name is not valid.")
    command = ["git", "clone", "--depth", "1", "--single-branch", "--no-tags", "--quiet"]
    if branch:
        command += ["--branch", branch]
    command += ["--", f"https://github.com/{owner}/{name}.git", str(target)]
    with tempfile.TemporaryDirectory(prefix="sentinel-git-") as home:
        environment = _git_environment(home, token)
        _run_limited(command, environment, target)
        commit = _git(["rev-parse", "HEAD"], target, environment)
        name_of_branch = _git(["rev-parse", "--abbrev-ref", "HEAD"], target, environment)
    shutil.rmtree(target / ".git", ignore_errors=True)
    return Checkout(commit, name_of_branch)


def _git_environment(home: str, token: str | None) -> dict[str, str]:
    options = {
        "core.hooksPath": "/dev/null",
        "core.symlinks": "false",
        "protocol.allow": "never",
        "protocol.https.allow": "always",
        "filter.lfs.smudge": "",
        "filter.lfs.process": "",
        "filter.lfs.required": "false",
        "http.followRedirects": "initial",
    }
    if token:  # through the environment, so it never shows up in a process list
        basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        options["http.https://github.com/.extraHeader"] = f"Authorization: Basic {basic}"
    environment = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": home,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_COUNT": str(len(options)),
    }
    for index, (key, value) in enumerate(options.items()):
        environment |= {f"GIT_CONFIG_KEY_{index}": key, f"GIT_CONFIG_VALUE_{index}": value}
    return environment


def _run_limited(command: list[str], environment: dict[str, str], target: Path) -> None:
    settings = get_settings()
    deadline = time.monotonic() + settings.clone_timeout_seconds
    process = subprocess.Popen(
        command, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )  # fmt: skip
    try:
        while process.poll() is None:
            if time.monotonic() > deadline:
                raise IngestError("Cloning took too long and was stopped.")
            if _size(target) > settings.max_extracted_bytes:
                limit = settings.max_extracted_bytes // _CHUNK
                raise IngestError(f"The repository is larger than {limit} MB.")
            time.sleep(_POLL_SECONDS)
    finally:
        if process.poll() is None:
            process.kill()
        _, stderr = process.communicate()
    if process.returncode:
        raise IngestError(_explain(stderr.decode("utf-8", "replace")))


def _explain(stderr: str) -> str:
    lowered = stderr.lower()
    if "remote branch" in lowered:
        return "This branch does not exist in the repository."
    if "not found" in lowered or "could not read username" in lowered or "403" in lowered:
        return "GitHub did not find this repository. If it is private, connect your GitHub account."
    if "could not resolve host" in lowered:
        return "GitHub could not be reached. Try again in a moment."
    return "Git could not clone this repository."


def _git(arguments: list[str], cwd: Path, environment: dict[str, str]) -> str:
    result = subprocess.run(
        ["git", *arguments], cwd=cwd, env=environment, capture_output=True, text=True, timeout=30,
        check=False,
    )  # fmt: skip
    if result.returncode:
        raise IngestError("The repository has no commits to analyse.")
    return result.stdout.strip()


def _size(path: Path) -> int:
    total = 0
    for current, _, names in os.walk(path):
        for name in names:
            try:
                total += os.lstat(os.path.join(current, name)).st_size
            except OSError:
                continue  # git renames temporary files while we look
    return total
