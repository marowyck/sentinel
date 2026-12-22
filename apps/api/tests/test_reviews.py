"""The review flow with a stand-in provider, plus each real adapter against recorded shapes."""

import json
from types import SimpleNamespace

import anthropic
import httpx
import pytest
from conftest import make_zip, upload

from sentinel_api.ai import providers, service
from sentinel_api.ai.providers import AnthropicProvider, CompatibleProvider, ProviderError, Reply
from sentinel_api.models import User
from sentinel_api.settings import get_settings

LONG = "def f():\n    return 1\n    go()\n" + "".join(f"value_{i} = {i}\n" for i in range(200))
GOOD = {
    "title": "Name the step", "path": "a.py", "start_line": 1, "end_line": 3, "severity": "low",
    "confidence": "medium", "explanation": "It is unclear.", "suggestion": "Rename f.",
}  # fmt: skip


class Fake:
    data: dict = {}
    seen: dict = {}

    def __init__(self, key, model):
        Fake.seen = {"key": key, "model": model}

    def review(self, system, prompt, schema):
        Fake.seen |= {"system": system, "prompt": prompt}
        return Reply(Fake.data, "claude-opus-5-6", 1000, 200)


@pytest.fixture
def repository(client, work, monkeypatch):
    monkeypatch.setitem(providers.PROVIDERS, "anthropic", Fake)
    Fake.data = {
        "summary": "Fine.",
        "suggestions": [GOOD, GOOD | {"end_line": 9999}, GOOD | {"path": "b.py"}],
    }
    settings = {"provider": "anthropic", "model": "claude-opus-5-6", "key": "sk-test-123"}
    assert client.put("/api/v1/ai/settings", json=settings).status_code == 200
    created = upload(client, make_zip({"a.py": LONG})).json()
    work()
    return created["id"]


def test_key_is_encrypted_and_never_returned(client, repository, db):
    assert "sk-test-123" not in client.get("/api/v1/ai/settings").text
    assert "sk-test-123" not in db.query(User).one().ai_key


def test_review_keeps_only_suggestions_it_can_prove(client, repository, work):
    url = f"/api/v1/repositories/{repository}/reviews"
    created = client.post(url, json={"kind": "file", "path": "a.py"})
    assert created.status_code == 201
    work()
    review = client.get(f"/api/v1/reviews/{created.json()['id']}").json()
    assert review["status"] == "completed", review["error"]
    assert len(review["result"]["suggestions"]) == 1
    assert review["result"]["dropped"] == 2
    assert review["cost_usd"] == 0.008
    assert Fake.seen["key"] == "sk-test-123"
    add = f"/api/v1/reviews/{review['id']}/suggestions/0/finding"
    first, second = client.post(add).json(), client.post(add).json()
    assert first["id"] == second["id"]
    assert (first["origin"], first["confidence"]) == ("ai", 0.5)


def test_ai_findings_are_not_resolved_by_the_engine(client, repository, work):
    created = client.post(
        f"/api/v1/repositories/{repository}/reviews", json={"kind": "file", "path": "a.py"}
    )
    work()
    finding = client.post(f"/api/v1/reviews/{created.json()['id']}/suggestions/0/finding").json()
    client.post(
        f"/api/v1/repositories/{repository}/upload",
        files={"file": ("s.zip", make_zip({"a.py": "x"}))},
    )
    work()
    assert client.get(f"/api/v1/findings/{finding['id']}").json()["status"] == "open"


def test_preview_and_budget(client, repository, monkeypatch):
    url = f"/api/v1/repositories/{repository}/reviews/preview"
    body = {"kind": "file", "path": "a.py"}
    full = client.post(url, json=body).json()
    assert full["includes_source"] and full["omitted_lines"] == 0
    monkeypatch.setattr(get_settings(), "ai_max_input_tokens", 800)
    small = client.post(url, json=body).json()
    assert small["omitted_lines"] > 0 and small["estimated_tokens"] <= 800
    assert client.post(url, json={"kind": "architecture"}).json()["includes_source"] is False
    assert client.post(url, json={"kind": "file", "path": "nope"}).status_code == 422
    finding = client.get("/api/v1/findings").json()["items"][0]["id"]
    assert client.post(url, json={"kind": "finding", "finding_id": finding}).status_code == 200


def test_review_needs_a_provider(other, client, repository):
    assert (
        other.put("/api/v1/ai/settings", json={"provider": "anthropic", "model": "m1"}).status_code
        == 422
    )
    body = {"provider": "openai_compatible", "model": "m1", "key": "k"}
    assert (
        other.put("/api/v1/ai/settings", json=body).status_code == 400
    )  # operator did not enable it
    client.delete("/api/v1/ai/settings")
    reply = client.post(f"/api/v1/repositories/{repository}/reviews", json={"kind": "architecture"})
    assert reply.status_code == 400


def test_malformed_answer_fails_cleanly(client, repository, work):
    Fake.data = {"summary": 3}
    created = client.post(
        f"/api/v1/repositories/{repository}/reviews", json={"kind": "architecture"}
    )
    work()
    review = client.get(f"/api/v1/reviews/{created.json()['id']}").json()
    assert review["status"] == "failed" and "format" in review["error"]


def test_schema_is_accepted_by_strict_modes():
    schema = service.Review.model_json_schema()
    for part in (schema, *schema["$defs"].values()):
        assert part["additionalProperties"] is False
        assert set(part["required"]) == set(part["properties"])


def sse(stop_reason="end_turn", text='{"summary":"ok","suggestions":[]}'):
    message = {"id": "m", "type": "message", "role": "assistant", "model": "claude-opus-5-6", "content": [],
               "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 1}}  # fmt: skip
    events = [
        {"type": "message_start", "message": message},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": text}},
        {"type": "content_block_stop", "index": 0},
        {
            "type": "message_delta",
            "delta": {"stop_reason": stop_reason, "stop_sequence": None},
            "usage": {"output_tokens": 7},
        },
        {"type": "message_stop"},
    ]
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)


def anthropic_with(monkeypatch, status, body):
    """The real SDK and the real adapter; only the network is replaced."""
    provider = AnthropicProvider("k", "claude-opus-5-6")
    sent = {}
    base = anthropic.DefaultHttpxClient.__mro__[1]
    module = __import__(base.__module__.split(".")[0])

    def handle(request):
        sent.update(json.loads(request.content), beta=request.headers.get("anthropic-beta"))
        kind = "text/event-stream" if status == 200 else "application/json"
        return module.Response(status, text=body, headers={"content-type": kind})

    client = module.Client(transport=module.MockTransport(handle))
    provider.client = anthropic.Anthropic(api_key="k", http_client=client, max_retries=0)
    return provider, sent


def test_anthropic_request_and_reply(monkeypatch):
    provider, sent = anthropic_with(monkeypatch, 200, sse())
    reply = provider.review("sys", "prompt", service.Review.model_json_schema())
    assert reply.data == {"summary": "ok", "suggestions": []}
    assert (reply.input_tokens, reply.output_tokens) == (10, 7)
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert sent["fallbacks"] == "default" and "server-side-fallback" in sent["beta"]


@pytest.mark.parametrize("stop", ["refusal", "max_tokens", "schema_enforcement_failed"])
def test_anthropic_early_stops(monkeypatch, stop):
    provider, _ = anthropic_with(monkeypatch, 200, sse(stop))
    with pytest.raises(ProviderError):
        provider.review("s", "p", {})


@pytest.mark.parametrize(
    ("status", "words"), [(401, "API key"), (404, "model"), (429, "limiting"), (500, "500")]
)
def test_anthropic_errors_are_explained(monkeypatch, status, words):
    body = json.dumps({"type": "error", "error": {"type": "x", "message": "secret detail"}})
    provider, _ = anthropic_with(monkeypatch, status, body)
    with pytest.raises(ProviderError, match=words) as caught:
        provider.review("s", "p", {})
    assert "secret detail" not in str(caught.value)


def test_compatible_provider(monkeypatch):
    answer = {"model": "local", "choices": [{"message": {"content": '{"summary":"ok"}'}}],
              "usage": {"prompt_tokens": 5, "completion_tokens": 2}}  # fmt: skip
    calls = SimpleNamespace(answer=answer)
    monkeypatch.setattr(
        httpx, "post",
        lambda url, **_: httpx.Response(200, json=calls.answer, request=httpx.Request("POST", url)),
    )  # fmt: skip
    reply = CompatibleProvider("k", "local").review("s", "p", {})
    assert (reply.data, reply.cost_usd, reply.input_tokens) == ({"summary": "ok"}, None, 5)
    calls.answer = {"choices": []}
    with pytest.raises(ProviderError):
        CompatibleProvider("k", "local").review("s", "p", {})
