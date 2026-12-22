import json
from datetime import timedelta

import pytest
from conftest import make_zip, upload, zip_fixture

from sentinel_api.models import Analysis, Finding, now
from sentinel_api.services import analysis as service

DEAD = "def f():\n    return 1\n    go()\n"


@pytest.fixture
def shop(client, work):
    repository = upload(client, zip_fixture("ts-shop")).json()
    work()
    return client.get(f"/api/v1/repositories/{repository['id']}").json()


def again(client, repository_id, files, work):
    sent = {"file": ("s.zip", make_zip(files))}
    reply = client.post(f"/api/v1/repositories/{repository_id}/upload", files=sent)
    assert reply.status_code == 201, reply.text
    work()
    return client.get(f"/api/v1/analyses/{reply.json()['id']}").json()


@pytest.mark.semgrep
def test_upload_is_analysed_end_to_end(client, shop, db):
    analysis = shop["latest_analysis"]
    assert shop["active_analysis"] is None
    assert (analysis["status"], analysis["progress"]) == ("completed", 100)
    assert {t["tool"]: t["status"] for t in analysis["tools"]} == {
        "gitleaks": "completed", "osv-scanner": "completed", "semgrep": "completed",
    }  # fmt: skip
    listed = client.get("/api/v1/findings", params={"size": 100}).json()
    assert listed["total"] == analysis["counts"]["total"] == sum(listed["severity"].values())
    base = f"/api/v1/analyses/{analysis['id']}"
    assert len(client.get(f"{base}/graph").json()["cycles"]) == 1
    assert client.get(f"{base}/inventory").json()["primary_language"] == "TypeScript"
    assert any(f["path"] == "src/shipping.ts" for f in client.get(f"{base}/files").json())
    assert not list(service.uploads_dir().iterdir())


def test_finding_detail_filters_and_groups(client, shop):
    def find(**params):
        return client.get("/api/v1/findings", params=params).json()

    item = find(rule="SNT-SM006")["items"][0]
    detail = client.get(f"/api/v1/findings/{item['id']}").json()
    assert "console.info" in "\n".join(detail["source_code"]["lines"])
    assert [e["kind"] for e in detail["events"]] == ["created"]
    assert {i["severity"] for i in find(severity=["high", "medium"])["items"]} <= {"high", "medium"}
    assert find(q="shipping")["total"] > 0
    assert find(q="%")["total"] == 0  # wildcards are searched literally
    groups = find(group="file")["groups"]
    assert sum(g["count"] for g in groups) == find()["total"]
    assert find(size=2, page=2)["items"][0]["id"] != find(size=2, page=1)["items"][0]["id"]
    assert client.get("/api/v1/findings", params={"severity": "huge"}).status_code == 422


def test_status_changes_need_a_reason_and_leave_history(client, shop):
    finding = client.get("/api/v1/findings").json()["items"][0]
    url = f"/api/v1/findings/{finding['id']}"
    assert client.patch(url, json={"status": "ignored"}).status_code == 422
    detail = client.patch(url, json={"status": "false_positive", "note": "Generated code"}).json()
    event = detail["events"][0]
    assert (event["from"], event["to"], event["note"], event["actor"]) == (
        "open", "false_positive", "Generated code", "Ana",
    )  # fmt: skip


def test_status_survives_and_follows_the_code(client, work):
    repository = upload(client, make_zip({"a.py": DEAD, "b.py": DEAD})).json()
    work()
    items = client.get("/api/v1/findings", params={"rule": "SNT-SM006"}).json()["items"]
    by_path = {i["path"]: i["id"] for i in items}
    client.patch(f"/api/v1/findings/{by_path['b.py']}", json={"status": "ignored", "note": "Kept"})
    before = client.get(f"/api/v1/repositories/{repository['id']}").json()["latest_analysis"]

    fixed = again(client, repository["id"], {"a.py": "x = 1\n", "b.py": "\n\n" + DEAD}, work)
    one = client.get(f"/api/v1/findings/{by_path['a.py']}").json()
    assert (one["status"], one["events"][0]["kind"]) == ("resolved", "resolved")
    two = client.get(f"/api/v1/findings/{by_path['b.py']}").json()
    assert (two["status"], two["start_line"]) == ("ignored", 5)
    assert (fixed["counts"]["total"], fixed["counts"]["suppressed"]) == (0, 1)
    assert fixed["score"]["value"] > before["score"]["value"]

    again(client, repository["id"], {"a.py": DEAD}, work)
    back = client.get(f"/api/v1/findings/{by_path['a.py']}").json()
    assert (back["status"], back["events"][0]["kind"]) == ("open", "reopened")


def test_old_reports_do_not_change(client, work):
    repository = upload(client, make_zip({"a.py": DEAD})).json()
    work()
    first = repository["active_analysis"]["id"]
    again(client, repository["id"], {"a.py": "\n\n\n" + DEAD}, work)
    report = client.get(f"/api/v1/analyses/{first}/report", params={"format": "json"}).json()
    assert [f["start_line"] for f in report["findings"] if f["rule_id"] == "SNT-SM006"] == [3]


@pytest.mark.semgrep
def test_failed_scanner_does_not_resolve_its_findings(client, work, monkeypatch):
    code = {"a.py": "def f(x):\n    return eval(x)\n"}
    repository = upload(client, make_zip(code)).json()
    work()
    monkeypatch.setattr("sentinel_engine.security.semgrep.scan", lambda binary, root: 1 / None)
    result = again(client, repository["id"], code, work)
    assert result["partial"] is True
    finding = client.get("/api/v1/findings", params={"rule": "SNT-SE003"}).json()["items"][0]
    assert finding["status"] == "open"


def test_disabled_rule_is_hidden_and_can_come_back(client, shop):
    url = f"/api/v1/repositories/{shop['id']}/disabled-rules/SNT-SM005"
    items = client.get("/api/v1/findings", params={"rule": "SNT-SM005"}).json()["items"]
    assert client.put(url, json={"reason": "x"}).status_code == 422
    assert client.put(url, json={"reason": "Too noisy here"}).status_code == 204
    assert client.get(f"/api/v1/findings/{items[0]['id']}").json()["status"] == "ignored"
    assert client.delete(url).status_code == 204
    assert client.get(f"/api/v1/findings/{items[0]['id']}").json()["status"] == "open"
    missing = f"/api/v1/repositories/{shop['id']}/disabled-rules/NOPE"
    assert client.put(missing, json={"reason": "whatever"}).status_code == 404


def test_architecture_rules_and_settings_apply_to_the_next_run(client, shop, work):
    url = f"/api/v1/repositories/{shop['id']}/architecture-rules"
    rule = {"key": "ARCH-1", "name": "Domain is pure", "source": "src/domain/**",
            "target": "src/infrastructure/**", "condition": "must_not_import", "severity": "high"}  # fmt: skip
    created = client.post(url, json=rule)
    assert created.status_code == 201
    assert client.post(url, json=rule).status_code == 409
    assert client.post(url, json=rule | {"key": "A 2"}).status_code == 422
    settings = {"thresholds": {"parameters": 6}, "exclude": ["src/ui/**"]}
    assert client.patch(f"/api/v1/repositories/{shop['id']}", json=settings).status_code == 200
    bad = {"thresholds": {"nope": 1}}
    assert client.patch(f"/api/v1/repositories/{shop['id']}", json=bad).status_code == 422
    sent = {"file": ("s.zip", zip_fixture("ts-shop"))}
    analysis = client.post(f"/api/v1/repositories/{shop['id']}/upload", files=sent).json()
    work()
    result = client.get(f"/api/v1/analyses/{analysis['id']}/architecture").json()["rules"][0]
    assert (result["id"], result["status"], result["violations"]) == ("ARCH-1", "failed", 1)
    active = {"status": "open", "size": 100}
    rules = {f["rule_id"] for f in client.get("/api/v1/findings", params=active).json()["items"]}
    assert "SNT-AR000" in rules
    assert not rules & {"SNT-SM002", "SNT-DP004"}


def test_failure_is_explained_and_can_be_retried(client, work, monkeypatch):
    repository = upload(client, make_zip({"a.py": DEAD})).json()
    analysis = repository["active_analysis"]["id"]
    with monkeypatch.context() as patch:
        patch.setattr(service, "analyse", lambda *a: 1 / 0)
        work()
    failed = client.get(f"/api/v1/analyses/{analysis}").json()
    assert failed["status"] == "failed"
    assert "division" not in failed["error"]
    assert client.get(f"/api/v1/analyses/{analysis}/graph").status_code == 409
    assert client.post(f"/api/v1/analyses/{analysis}/retry").status_code == 200
    work()
    assert client.get(f"/api/v1/analyses/{analysis}").json()["status"] == "completed"


def test_broken_config_in_the_repository_is_explained(client, work):
    repository = upload(
        client, make_zip({".sentinel.yml": "thresholds: {nope: 1}", "a.py": "x"})
    ).json()
    work()
    analysis = client.get(f"/api/v1/analyses/{repository['active_analysis']['id']}").json()
    assert (analysis["status"], analysis["error"]) == ("failed", "unknown threshold: nope")


def test_cancel_while_queued_and_while_running(client, work, monkeypatch):
    repository = upload(client, make_zip({"a.py": DEAD})).json()
    analysis = repository["active_analysis"]["id"]
    assert client.post(f"/api/v1/analyses/{analysis}/cancel").json()["status"] == "cancelled"
    work()
    assert client.get(f"/api/v1/analyses/{analysis}").json()["status"] == "cancelled"

    client.post(f"/api/v1/analyses/{analysis}/retry")
    original = service.analyse

    def cancel_midway(root, config, options, progress):
        client.post(f"/api/v1/analyses/{analysis}/cancel")
        return original(root, config, options, progress)

    monkeypatch.setattr(service, "analyse", cancel_midway)
    work()
    assert client.get(f"/api/v1/analyses/{analysis}").json()["status"] == "cancelled"
    assert client.get("/api/v1/findings").json()["total"] == 0


def test_only_one_analysis_at_a_time(client):
    repository = upload(client, make_zip({"a.py": DEAD})).json()
    sent = {"file": ("s.zip", make_zip({"a.py": DEAD}))}
    url = f"/api/v1/repositories/{repository['id']}/upload"
    assert client.post(url, files=sent).status_code == 409


def test_dead_worker_is_noticed(client, db):
    repository = upload(client, make_zip({"a.py": DEAD})).json()
    analysis = db.query(Analysis).one()
    analysis.status, analysis.heartbeat_at = "running", now() - timedelta(hours=1)
    db.commit()
    listed = client.get(f"/api/v1/repositories/{repository['id']}/analyses").json()
    assert (listed[0]["status"], listed[0]["error"]) == ("failed", "The worker stopped responding.")


def test_deleting_a_running_repository_is_safe(client, work, db, monkeypatch):
    repository = upload(client, make_zip({"a.py": DEAD})).json()
    original = service.analyse

    def delete_midway(root, config, options, progress):
        assert client.delete(f"/api/v1/repositories/{repository['id']}").status_code == 204
        return original(root, config, options, progress)

    monkeypatch.setattr(service, "analyse", delete_midway)
    work()
    assert db.query(Analysis).count() == db.query(Finding).count() == 0


def test_private_repository_needs_a_connection(client):
    body = {"url": "https://github.com/a/b", "private": True}
    assert client.post("/api/v1/repositories", json=body).status_code == 400


def test_health_and_catalogue(anonymous):
    assert anonymous.get("/api/health").json() == {"status": "ok"}
    catalogue = anonymous.get("/api/v1/rules").json()
    assert len(catalogue["rules"]) > 25
    assert sum(catalogue["score"]["weights"].values()) == 100
    assert json.dumps(catalogue)
