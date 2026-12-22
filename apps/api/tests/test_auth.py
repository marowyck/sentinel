import pytest
from conftest import upload, zip_fixture
from starlette.requests import Request

from sentinel_api import crypto
from sentinel_api.deps import client_address
from sentinel_api.models import LoginSession, User
from sentinel_api.settings import get_settings

LOGIN = {"email": "ana@example.com", "password": "correct horse battery"}


def test_register_login_logout(anonymous, db):
    client = anonymous.sign_up()
    assert client.get("/api/v1/auth/me").json()["email"] == "ana@example.com"
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401
    reply = client.post("/api/v1/auth/login", json=LOGIN | {"email": "ANA@Example.com"})
    assert reply.status_code == 200
    cookie = reply.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    raw = client.cookies["sentinel_session"]
    stored = db.query(LoginSession).one()
    assert raw not in (stored.token_hash, stored.csrf_token)
    assert db.query(User).one().password_hash.startswith("$argon2id$")


@pytest.mark.parametrize(
    "change", [{"password": "wrong password"}, {"email": "nobody@example.com"}]
)
def test_failed_login_says_the_same_thing(client, change):
    reply = client.post("/api/v1/auth/login", json=LOGIN | change)
    assert (reply.status_code, reply.json()["detail"]) == (401, "Email or password is incorrect.")


def test_login_is_rate_limited_per_account(anonymous):
    codes = [anonymous.post("/api/v1/auth/login", json=LOGIN).status_code for _ in range(12)]
    assert codes[:10] == [401] * 10
    assert codes[-1] == 429


def test_spoofed_forwarded_address_does_not_reset_the_limit(anonymous):
    body = {"name": "A", "email": "not-an-email", "password": "x"}
    codes = [
        anonymous.post(
            "/api/v1/auth/register", json=body, headers={"x-forwarded-for": f"9.9.9.{i}, 1.2.3.4"}
        ).status_code
        for i in range(12)
    ]
    assert codes[-1] == 429


def test_duplicate_and_weak_registration(client, anonymous):
    body = {"name": "B", "email": "ana@example.com", "password": "another password"}
    assert anonymous.post("/api/v1/auth/register", json=body).status_code == 409
    assert (
        anonymous.post("/api/v1/auth/register", json=body | {"password": "short"}).status_code
        == 422
    )


def test_writes_need_the_csrf_token(client):
    client.headers["x-csrf-token"] = "wrong"
    assert client.patch("/api/v1/auth/me", json={"name": "X"}).status_code == 403
    assert client.get("/api/v1/auth/me").status_code == 200


def test_password_change_signs_out_other_devices(client, anonymous):
    login = anonymous.post("/api/v1/auth/login", json=LOGIN)
    assert login.status_code == 200
    body = {"current": "wrong", "new": "a brand new password"}
    assert client.post("/api/v1/auth/password", json=body).status_code == 400
    body["current"] = LOGIN["password"]
    assert client.post("/api/v1/auth/password", json=body).status_code == 204
    assert anonymous.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 200


def test_every_resource_is_private_to_its_owner(client, other, work):
    repository = upload(client, zip_fixture("ts-shop")).json()
    work()
    rid, aid = repository["id"], repository["active_analysis"]["id"]
    fid = client.get("/api/v1/findings").json()["items"][0]["id"]
    paths = [
        f"/repositories/{rid}", f"/repositories/{rid}/analyses", f"/repositories/{rid}/reviews",
        f"/repositories/{rid}/disabled-rules", f"/repositories/{rid}/architecture-rules",
        f"/analyses/{aid}", f"/analyses/{aid}/files", f"/analyses/{aid}/graph",
        f"/analyses/{aid}/report?format=json", f"/findings/{fid}",
    ]  # fmt: skip
    for path in paths:
        assert client.get(f"/api/v1{path}").status_code == 200, path
        assert other.get(f"/api/v1{path}").status_code == 404, path
    assert other.delete(f"/api/v1/repositories/{rid}").status_code == 404
    assert other.patch(f"/api/v1/findings/{fid}", json={"status": "resolved"}).status_code == 404
    bulk = {"ids": [fid], "status": "resolved"}
    assert other.post("/api/v1/findings/bulk", json=bulk).json() == {"changed": 0}
    assert other.get("/api/v1/findings").json()["total"] == 0
    assert other.get("/api/v1/overview").json() == {"repositories": [], "recent": []}


def test_api_tokens_work_only_where_the_cli_needs_them(client, anonymous, work):
    created = client.post("/api/v1/tokens", json={"name": "laptop"}).json()
    repository = upload(client, zip_fixture("py-service")).json()
    work()
    anonymous.headers["authorization"] = f"Bearer {created['token']}"
    files = {"file": ("s.zip", zip_fixture("py-service"))}
    reply = anonymous.post(f"/api/v1/repositories/{repository['id']}/upload", files=files)
    assert reply.status_code == 201
    assert anonymous.get(f"/api/v1/analyses/{reply.json()['id']}").status_code == 200
    assert anonymous.get("/api/v1/findings").status_code == 401
    assert anonymous.post("/api/v1/tokens", json={"name": "x"}).status_code == 401
    listed = client.get("/api/v1/tokens").json()[0]
    assert "token" not in listed and listed["last_used_at"]
    client.delete(f"/api/v1/tokens/{created['id']}")
    assert anonymous.get(f"/api/v1/analyses/{reply.json()['id']}").status_code == 401


def test_account_deletion_removes_everything(client, db):
    upload(client, zip_fixture("ts-shop"))
    assert (
        client.post("/api/v1/auth/delete-account", json={"email": "x@example.com"}).status_code
        == 400
    )
    assert (
        client.post("/api/v1/auth/delete-account", json={"email": "ana@example.com"}).status_code
        == 204
    )
    assert db.query(User).count() == 0


def test_encryption_round_trip():
    sealed = crypto.encrypt("secret")
    assert "secret" not in sealed
    assert crypto.decrypt(sealed) == "secret"
    assert crypto.decrypt("garbage") is None


@pytest.fixture
def github(monkeypatch):
    from sentinel_api.routers import github as module
    from sentinel_api.settings import get_settings

    monkeypatch.setenv("SENTINEL_GITHUB_CLIENT_ID", "id")
    monkeypatch.setenv("SENTINEL_GITHUB_CLIENT_SECRET", "secret")
    get_settings.cache_clear()
    profile = {"id": 7, "login": "octo", "name": "Octo", "email": "octo@example.com"}
    scopes = {"read:user"}
    monkeypatch.setattr(module, "exchange", lambda code: ("gh-token", scopes))
    monkeypatch.setattr(module, "fetch_profile", lambda token: profile)
    yield profile, scopes
    get_settings.cache_clear()


def oauth(client, purpose="login", state=None):
    started = client.get(f"/api/v1/auth/github/start?purpose={purpose}", follow_redirects=False)
    sent = started.headers["location"].split("state=")[1]
    # The callback path only receives the cookie over the same host, as in a browser.
    reply = client.get(
        f"/api/v1/auth/github/callback?code=c&state={state or sent}", follow_redirects=False
    )
    return started.headers["location"], reply.headers["location"]


def test_github_sign_in_creates_and_finds_the_account(anonymous, github, db):
    url, target = oauth(anonymous)
    assert "repo" not in url.split("scope=")[1].split("&")[0].split("+")
    assert target.endswith("/overview")
    assert anonymous.get("/api/v1/auth/me").json()["github_login"] == "octo"
    assert db.query(User).one().github_token is None


def test_github_state_must_match(anonymous, github):
    assert oauth(anonymous, state="forged")[1].endswith("/login?error=github_state")


def test_github_never_takes_over_an_existing_account(client, anonymous, github):
    github[0]["email"] = "ana@example.com"
    assert oauth(anonymous)[1].endswith("/login?error=github_link")


def test_private_access_is_a_separate_grant_and_is_encrypted(client, github, db):
    github[1].add("repo")
    url, target = oauth(client, "private")
    assert "repo" in url
    assert target.endswith("/settings?github=connected")
    stored = db.query(User).one().github_token
    assert stored and "gh-token" not in stored
    assert client.delete("/api/v1/auth/github").status_code == 204
    assert client.get("/api/v1/auth/me").json()["github_login"] is None


def test_github_is_hidden_when_not_configured(anonymous):
    assert anonymous.get("/api/v1/auth/config").json()["github"] is False
    assert anonymous.get("/api/v1/auth/github/start").status_code == 404


def test_invented_addresses_do_not_escape_the_limits():
    def seen(forwarded: str | None) -> str:
        headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded else []
        return client_address(
            Request({"type": "http", "headers": headers, "client": ("10.0.0.1", 1)})
        )

    assert seen("6.6.6.6, 7.7.7.7, 203.0.113.9") == "203.0.113.9"
    assert seen(None) == "10.0.0.1"


def test_address_behind_a_reverse_proxy(monkeypatch):
    monkeypatch.setattr(get_settings(), "proxies_in_front", 1)
    headers = [(b"x-forwarded-for", b"6.6.6.6, 203.0.113.9, 10.0.0.2")]
    request = Request({"type": "http", "headers": headers, "client": ("10.0.0.1", 1)})
    assert client_address(request) == "203.0.113.9"
