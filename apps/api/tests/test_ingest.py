"""Hostile archives and addresses."""

import io
import stat
import subprocess
import zipfile

import pytest
from conftest import make_zip, upload

from sentinel_api.services import ingest
from sentinel_api.services.ingest import IngestError, clone, extract_zip, parse_github_url
from sentinel_api.settings import get_settings


def extract(tmp_path, content):
    archive, target = tmp_path / "a.zip", tmp_path / "out"
    archive.write_bytes(content)
    target.mkdir()
    extract_zip(archive, target)
    return sorted(p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file())


@pytest.mark.parametrize(
    "name", ["../evil", "a/../../evil", "/etc/evil", "C:/evil", "..\\evil", "\\\\host\\evil"]
)
def test_path_traversal_is_refused(tmp_path, name):
    with pytest.raises(IngestError):
        extract(tmp_path, make_zip({name: "x"}))
    assert not (tmp_path / "evil").exists()


def test_symlinks_are_refused(tmp_path):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        link = zipfile.ZipInfo("link")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(link, "/etc/passwd")
    with pytest.raises(IngestError, match="symbolic"):
        extract(tmp_path, buffer.getvalue())


def test_bombs_are_refused(tmp_path, monkeypatch):
    with pytest.raises(IngestError, match="ratio"):
        extract(tmp_path, make_zip({"a": b"\0" * 50_000_000}))
    monkeypatch.setattr(get_settings(), "max_archive_files", 3)
    with pytest.raises(IngestError, match="files"):
        extract(
            tmp_path / "x" if (tmp_path / "x").mkdir() else tmp_path / "x",
            make_zip({f"f{i}": "x" for i in range(4)}),
        )


def test_lying_about_the_size_does_not_help(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_extracted_bytes", 1000)
    monkeypatch.setattr(ingest, "_check_members", lambda members, size: None)
    with pytest.raises(IngestError, match="beyond"):
        extract(tmp_path, make_zip({"a": "x" * 5000}))


def test_wrapper_folder_is_removed_and_git_is_dropped(tmp_path):
    files = {"repo-main/src/a.py": "x", "repo-main/b.py": "x", "repo-main/.git/config": "x"}
    assert extract(tmp_path, make_zip(files)) == ["b.py", "src/a.py"]


@pytest.mark.parametrize("content", [b"", b"PK\x03\x04garbage", make_zip({})])
def test_broken_archives_are_explained(tmp_path, content):
    with pytest.raises(IngestError):
        extract(tmp_path, content)


def test_upload_checks_type_and_size(client, monkeypatch):
    assert upload(client, b"not a zip").status_code == 422
    huge = client.post(
        "/api/v1/auth/login", content=b"x" * 300_000, headers={"content-type": "application/json"}
    )
    assert huge.status_code == 413
    chunked = client.post("/api/v1/auth/login", content=(b"x" * 1000 for _ in range(400)))
    assert chunked.status_code == 413


@pytest.mark.parametrize(
    "url",
    ["http://github.com/a/b", "https://github.com.evil.com/a/b", "https://evil.com/a/b", "file:///etc",
     "https://github.com/a", "https://user@github.com/a/b", "https://github.com/a/b;rm", "--upload-pack=x",
     "https://github.com/a/..", "https://github.com/a/b\nhttps://x", "ssh://git@github.com/a/b"],
)  # fmt: skip
def test_only_plain_github_addresses(client, url):
    with pytest.raises(IngestError):
        parse_github_url(url)
    assert client.post("/api/v1/repositories", json={"url": url}).status_code == 422


@pytest.mark.parametrize(
    "url", ["https://github.com/a/b", "https://github.com/a/b.git", " https://github.com/a/b/ "]
)
def test_accepted_addresses(url):
    assert parse_github_url(url) == ("a", "b")


@pytest.mark.parametrize("branch", ["--upload-pack=x", "a..b", "a b", "a;b"])
def test_unsafe_branches(client, branch):
    body = {"url": "https://github.com/a/b", "branch": branch}
    assert client.post("/api/v1/repositories", json=body).status_code == 422


def test_token_never_reaches_the_command_line(tmp_path, monkeypatch):
    seen = {}

    def fake(command, env, **_):
        seen.update(command=command, env=env)
        raise OSError

    monkeypatch.setattr(subprocess, "Popen", fake)
    with pytest.raises(OSError):
        clone("https://github.com/a/b", None, "top-secret", tmp_path / "x")
    assert "top-secret" not in " ".join(seen["command"])
    assert "SENTINEL_SECRET_KEY" not in seen["env"]


def test_real_clone(tmp_path):
    """Needs network access to github.com."""
    result = clone("https://github.com/octocat/Hello-World", None, None, tmp_path / "x")
    assert len(result.commit) == 40 and result.branch == "master"
    assert (tmp_path / "x" / "README").is_file()
    assert not (tmp_path / "x" / ".git").exists()


def test_real_clone_failures_are_explained(tmp_path):
    """Needs network access to github.com."""
    with pytest.raises(IngestError, match="did not find"):
        clone("https://github.com/octocat/definitely-not-here-1234", None, None, tmp_path / "x")
    with pytest.raises(IngestError, match="branch does not exist"):
        clone("https://github.com/octocat/Hello-World", "nope", None, tmp_path / "y")
