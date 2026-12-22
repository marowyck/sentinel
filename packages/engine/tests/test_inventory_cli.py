import json
import zipfile

import pytest

from sentinel_engine import coverage
from sentinel_engine.cli import main
from sentinel_engine.config import Config
from sentinel_engine.inventory import take
from sentinel_engine.push import PushError, pack, push


def write(root, files):
    for name, content in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(content, "utf-8")


def test_inventory(tmp_path):
    write(
        tmp_path,
        {
            "package.json": '{"name":"x","dependencies":{"next":"16"},"devDependencies":{"vitest":"4"}}',
            "requirements.txt": "# c\nfastapi==0.1 ; python_version>'3'\n-r other.txt\n",
            "src/a.ts": "export const a = 1;" * 5,
            "src/a.test.ts": "",
            "app.py": "x = 1",
            "gen.ts": "// @generated\nexport const g = 1",
            "lib.min.js": "x",
            "node_modules/x/index.js": "x",
            "pnpm-lock.yaml": "",
            "docs/skip.py": "x",
        },
    )
    found = take(tmp_path, Config(exclude=["docs/"]))
    assert found.primary_language == "TypeScript"
    assert found.frameworks == ["FastAPI", "Next.js", "Vitest"]
    assert found.build_tools == ["pnpm"]
    assert found.test_files == ["src/a.test.ts"]
    assert {(d.name, d.version, d.dev) for d in found.dependencies} == {
        ("next", "16", False), ("vitest", "4", True), ("fastapi", "==0.1", False),
    }  # fmt: skip
    assert {s["path"]: s["reason"] for s in found.skipped} == {
        "gen.ts": "generated",
        "lib.min.js": "minified",
    }
    assert not any("node_modules" in f or f.startswith("docs") for f in found.files)


def test_broken_manifest_is_noted(tmp_path):
    write(tmp_path, {"package.json": "{", "a.js": "1"})
    assert take(tmp_path, Config()).skipped[0]["reason"] == "manifest could not be read"


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("coverage/lcov.info", "SF:src/a.py\nDA:1,1\nDA:2,0\nend_of_record\n"),
        ("coverage.xml", '<class name="a" filename="src/a.py"><lines><line number="1" hits="1"/><line number="2" hits="0"/></lines></class>'),
        ("coverage.json", '{"files":{"src/a.py":{"summary":{"covered_lines":1,"num_statements":2}}}}'),
        ("coverage/coverage-summary.json", '{"total":{},"/ci/build/src/a.py":{"lines":{"covered":1,"total":2}}}'),
    ],
)  # fmt: skip
def test_coverage_formats(tmp_path, name, content):
    write(tmp_path, {name: content})
    report = coverage.find(tmp_path, {"src/a.py"})
    assert report.files == {"src/a.py": (1, 2)}
    assert report.percent == 50.0


def test_cli_scan(tmp_path, capsys):
    write(tmp_path, {"repo/a.py": "def f():\n    return 1\n    go()\n"})
    out = tmp_path / "out.json"
    code = main(
        ["scan", str(tmp_path / "repo"), "--no-security", "--json", str(out), "--fail-on", "medium"]
    )
    assert code == 1
    assert "SNT-SM006" in capsys.readouterr().out
    assert json.loads(out.read_text("utf-8"))["summary"]["source_files"] == 1
    assert main(["scan", str(tmp_path / "repo"), "--no-security", "--fail-on", "high"]) == 0
    assert main(["scan", str(tmp_path / "missing")]) == 2


def test_cli_empty_directory_and_rules(tmp_path, capsys):
    assert main(["scan", str(tmp_path), "--no-security"]) == 0
    assert "no source code" in capsys.readouterr().out
    assert main(["rules", "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)) > 20


def test_push_leaves_secrets_and_dependencies_behind(tmp_path):
    root = tmp_path / "repo"
    write(root, {"a.py": "x", ".env": "K=1", "node_modules/a.js": "", "coverage/lcov.info": "x"})
    pack(root, tmp_path / "s.zip")
    assert zipfile.ZipFile(tmp_path / "s.zip").namelist() == ["a.py", "coverage/lcov.info"]


def test_push_refuses_plain_http(tmp_path):
    with pytest.raises(PushError, match="https"):
        push(tmp_path, "http://example.com", "1", "token")
