import base64
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import settings
from app.core import security
from app.core.instagram_session_manager import save_instagram_session_to_env
from app.main import app
from app.storage.repositories import conversation_repository as conv_repo


def test_workspace_cookie_signing_and_tamper_rejection():
    ws_id = security.new_workspace_id()
    signed = security.sign_workspace_id(ws_id)
    assert security.verify_workspace_token(signed) == ws_id

    # Tampered signature or identifier must be rejected cleanly
    assert security.verify_workspace_token(signed[:-1] + ("0" if signed[-1] != "0" else "1")) is None
    assert security.verify_workspace_token("evil_123." + signed.split(".")[1]) is None
    assert security.verify_workspace_token(None) is None


def test_security_headers_and_cookie_issued():
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert security.WORKSPACE_COOKIE_NAME in res.cookies


def test_cross_workspace_isolation_in_production(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "ENFORCE_WORKSPACE_ISOLATION", True)

    client_a = TestClient(app)
    client_b = TestClient(app)

    # Bootstrap distinct signed cookies for Visitor A and Visitor B
    assert client_a.get("/api/health").status_code == 200
    assert client_b.get("/api/health").status_code == 200
    ws_a = security.verify_workspace_token(client_a.cookies.get(security.WORKSPACE_COOKIE_NAME))
    ws_b = security.verify_workspace_token(client_b.cookies.get(security.WORKSPACE_COOKIE_NAME))
    assert ws_a and ws_b and ws_a != ws_b

    # Seed one conversation owned by Visitor A and one legacy unowned conversation
    doc_a = conv_repo.create(title="Visitor A Private Target", initial_message="check @target_a", workspace_id=ws_a)
    cid_a = doc_a["conversation_id"]
    conv_repo.set_report(cid_a, {"summary": "A report", "markdown": "# Private A"})

    doc_unowned = conv_repo.create(title="Legacy Dev Case", initial_message="legacy", workspace_id=None)
    cid_unowned = doc_unowned["conversation_id"]

    # Visitor A sees only their own conversation (never legacy unowned in production)
    list_a = client_a.get("/api/chat/conversations")
    assert list_a.status_code == 200
    ids_a = {item["conversation_id"] for item in list_a.json()}
    assert cid_a in ids_a
    assert cid_unowned not in ids_a

    # Visitor B sees neither Visitor A's nor unowned conversations
    list_b = client_b.get("/api/chat/conversations")
    assert list_b.status_code == 200
    ids_b = {item["conversation_id"] for item in list_b.json()}
    assert cid_a not in ids_b
    assert cid_unowned not in ids_b

    # Visitor B cannot read, export, or delete Visitor A's conversation ID even if guessed
    assert client_b.get(f"/api/chat/conversations/{cid_a}").status_code == 404
    assert client_b.get(f"/api/chat/conversations/{cid_a}/status").status_code == 404
    assert client_b.get(f"/api/chat/conversations/{cid_a}/history").status_code == 404
    assert client_b.post(f"/api/chat/conversations/{cid_a}/export", json={"format": "markdown"}).status_code == 404
    assert client_b.delete(f"/api/chat/conversations/{cid_a}").status_code == 404

    # Visitor A retains full access to their own conversation
    assert client_a.post(f"/api/chat/conversations/{cid_a}/export", json={"format": "markdown"}).status_code == 200
    assert client_a.delete(f"/api/chat/conversations/{cid_a}").status_code == 200


def test_admin_routes_fail_closed_and_accept_valid_token(monkeypatch):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "ADMIN_TOKEN", None)

    client = TestClient(app)

    # Without ADMIN_TOKEN in production, fail closed (403)
    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/api/cases").status_code == 403

    # With ADMIN_TOKEN configured, require valid Basic / Bearer / X-Admin-Token auth
    monkeypatch.setattr(settings, "ADMIN_TOKEN", "super-secret-admin-pass")
    assert client.get("/admin/dashboard").status_code == 401
    assert client.get("/api/cases").status_code == 401
    assert client.get("/api/cases", headers={"X-Admin-Token": "wrong"}).status_code == 401

    assert client.get("/api/cases", headers={"X-Admin-Token": "super-secret-admin-pass"}).status_code == 200
    assert client.get("/admin/dashboard", headers={"Authorization": "Bearer super-secret-admin-pass"}).status_code == 200

    basic = base64.b64encode(b"admin:super-secret-admin-pass").decode("utf-8")
    assert client.get("/admin/catalogue", headers={"Authorization": f"Basic {basic}"}).status_code == 200

    # Providers telemetry must omit masked key details in production
    prov_res = client.get("/api/providers")
    assert prov_res.status_code == 200
    telemetry = prov_res.json()["llm_provider"]["telemetry"]
    assert "keys_detail" not in telemetry
    assert "dedicated_vectors" not in telemetry


def test_sliding_window_rate_limiter_enforces_429(monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(settings, "RATE_LIMIT_RPM", 3)

    async def _fake_pivot(_username: str):
        return {"username": _username, "results": []}

    monkeypatch.setattr("app.api.chat.probe_multi_platform_profiles", _fake_pivot)

    # Fresh limiter bucket key by clearing internal buckets for clean isolation
    security._expensive_limiter._buckets.clear()

    client = TestClient(app)
    for _ in range(3):
        r = client.get("/api/chat/pivot/octocat")
        assert r.status_code == 200

    blocked = client.get("/api/chat/pivot/octocat")
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers


def test_instagram_session_scoped_per_workspace_in_production(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "INSTAGRAM_SESSION_ID", None)
    monkeypatch.setattr(settings, "OSINTGRAM_SESSION_ID", None)
    monkeypatch.delenv("INSTAGRAM_SESSION_ID", raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text("APP_ENV=production\n", encoding="utf-8")

    ws_a = "ws_test_alpha"
    ws_b = "ws_test_beta"
    token = security._CURRENT_WORKSPACE_IG.set(None)
    try:
        save_instagram_session_to_env("12345678%3AtokenA%3A1", env_path=str(env_file), workspace_id=ws_a)

        # Production mode must never write visitor cookie to disk .env or global settings
        assert "tokenA" not in env_file.read_text(encoding="utf-8")
        assert settings.INSTAGRAM_SESSION_ID is None
        assert security.get_workspace_ig_session(ws_a) == "12345678%3AtokenA%3A1"
        assert security.get_workspace_ig_session(ws_b) is None
    finally:
        security._CURRENT_WORKSPACE_IG.reset(token)
        security._WORKSPACE_IG_SESSIONS.pop(ws_a, None)
