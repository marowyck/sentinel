"""Scanner output handling. Real scanners run in test_scanners_live.py."""

import json

from sentinel_engine import pipeline, score, security
from sentinel_engine.config import Config
from sentinel_engine.model import Category, Finding, Origin, Severity
from sentinel_engine.security import osv
from sentinel_engine.security.runner import ToolRun


def finding(
    severity=Severity.HIGH, origin=Origin.DETERMINISTIC, category=Category.SECURITY, confidence=1.0
):
    return Finding("X", "t", category, severity, origin, "a", 1, 1, "m", "r", confidence=confidence)


DONE = [ToolRun("semgrep", "completed")]


def test_missing_scanners_are_reported_and_never_look_clean(tmp_path, monkeypatch):
    (tmp_path / "a.py").write_text("x = 1\n")
    monkeypatch.setattr("sentinel_engine.security.runner.shutil.which", lambda name: None)
    result = pipeline.analyse(tmp_path)
    assert {t["status"] for t in result["tools"]} == {"unavailable"}
    assert result["partial"] is True
    component = next(c for c in result["score"]["components"] if c["name"] == "security")
    assert component["score"] is None
    assert any("semgrep did not run" in note for note in result["limitations"])


def test_failing_scanner_keeps_the_analysis_alive(tmp_path):
    runs = security.scan(tmp_path, find=lambda name: "definitely-not-a-binary")
    assert {r.status for r in runs} == {"failed"}
    assert all(r.reason for r in runs)


def test_osv_report_is_translated(tmp_path):
    report = {
        "results": [
            {
                "source": {"path": str(tmp_path / "package-lock.json")},
                "packages": [
                    {
                        "package": {"name": "lodash", "version": "4.17.0"},
                        "vulnerabilities": [
                            {
                                "id": "GHSA-1",
                                "summary": "Prototype pollution",
                                "affected": [
                                    {
                                        "package": {"name": "lodash"},
                                        "ranges": [
                                            {"type": "SEMVER", "events": [{"fixed": "4.17.21"}]}
                                        ],
                                    }
                                ],
                            }
                        ],
                        "groups": [
                            {
                                "ids": ["GHSA-1"],
                                "aliases": ["CVE-1", "GHSA-1"],
                                "max_severity": "9.1",
                            }
                        ],
                    }
                ],
            }
        ]
    }
    (tmp_path / "package-lock.json").write_text(
        '{\n "lodash-es": "4.17.0",\n "lodash": "4.17.0"\n}'
    )
    item = next(iter(osv._findings(tmp_path, report)))
    assert item.start_line == 3
    assert (item.path, item.severity, item.data["fixed"]) == (
        "package-lock.json",
        "critical",
        ["4.17.21"],
    )
    assert item.data["aliases"] == ["CVE-1"]
    assert "4.17.21" in item.recommendation


def test_secret_lines_are_hidden_in_other_findings(tmp_path, monkeypatch):
    secret = "tok_" + "9f8e7d6c5b4a"
    (tmp_path / "a.py").write_text(
        f"def f():\n    raise E\n    key = '{secret}'\nconnect('{secret}', lambda x: x)\n"
    )
    leak = finding()
    leak.path, leak.source, leak.start_line, leak.end_line = "a.py", "gitleaks", 3, 3
    leak.evidence = "key = REDACTED"
    monkeypatch.setattr(
        security, "scan", lambda root, enabled: [ToolRun("gitleaks", "completed", findings=[leak])]
    )
    result = pipeline.analyse(tmp_path)
    assert len(result["findings"]) == 2
    assert secret not in json.dumps(result)


def test_score_without_findings_and_without_code():
    clean = score.compute([], 1000, 0.0, 100.0, DONE)
    assert (clean["value"], clean["grade"]) == (100, "A")
    assert score.compute([], 0, 0.0, None, DONE)["value"] is None


def test_score_arithmetic_matches_the_documentation():
    # 1 high finding = 5 points over 1 KLOC, the half point of security: component 50.
    result = score.compute([finding()], 1000, 0.0, 100.0, DONE)
    parts = {c["name"]: c["score"] for c in result["components"]}
    assert parts["security"] == 50.0
    # (50*30 + 100*70) / 100 = 85, then capped at 79 by the proven high finding.
    assert result["value"] == 79
    assert result["cap"]["limit"] == 79


def test_heuristics_weigh_less_and_ai_never_counts():
    assert score.penalty(finding(origin=Origin.HEURISTIC, confidence=0.6)) == 1.5
    assert score.penalty(finding(origin=Origin.AI)) == 0
    assert score.compute([finding(origin=Origin.HEURISTIC)], 1000, 0, 100.0, DONE)["cap"] is None


def test_missing_coverage_is_left_out_instead_of_counting_as_zero():
    assert score.compute([], 1000, 0.0, None, DONE)["value"] == 100


def test_suppressed_findings_do_not_affect_the_score(scan):
    files = {
        "a.py": "def f(a):\n" + "".join(f"    if a == 'x{i}':\n        go()\n" for i in range(30))
    }
    first = scan(files)
    again = scan(files, suppressed=[f["fingerprint"] for f in first["findings"]])
    assert again["score"]["value"] > first["score"]["value"]
    assert len(again["findings"]) == len(first["findings"])


def test_excluded_paths_have_no_scanner_findings(tmp_path, monkeypatch):
    found = []
    for name in ("app/a.py", "legacy/b.py"):
        (tmp_path / name).parent.mkdir()
        (tmp_path / name).write_text("x = 1\n")
        found.append(finding())
        found[-1].path, found[-1].source = name, "semgrep"
    run = ToolRun("semgrep", "completed", findings=found)
    monkeypatch.setattr(security, "scan", lambda root, enabled: [run])
    result = pipeline.analyse(tmp_path, Config(exclude=["legacy/**"]))
    assert {f["path"] for f in result["findings"] if f["source"] == "semgrep"} == {"app/a.py"}
    assert result["tools"][0]["findings"] == 1
