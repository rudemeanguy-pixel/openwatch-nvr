from fastapi.testclient import TestClient

from backend.config import reset_config_cache
from tests.conftest import login


def test_cors_allows_configured_origin_and_rejects_unknown(client: TestClient, monkeypatch) -> None:
    monkeypatch.setenv("OPENWATCH_CORS_ORIGINS", "https://viewer.example")
    reset_config_cache()

    allowed = client.options(
        "/api/health",
        headers={
            "Origin": "https://viewer.example",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert allowed.status_code == 204
    assert allowed.headers["access-control-allow-origin"] == "https://viewer.example"
    assert allowed.headers["access-control-allow-credentials"] == "true"

    denied = client.options(
        "/api/health",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert denied.status_code == 403
    assert "access-control-allow-origin" not in denied.headers

    health = client.get("/api/health", headers={"Origin": "https://viewer.example"})
    assert health.status_code == 200
    assert health.headers["access-control-allow-origin"] == "https://viewer.example"

    stranger = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert stranger.status_code == 200
    assert "access-control-allow-origin" not in stranger.headers


def test_cors_never_allows_wildcard(client: TestClient, monkeypatch) -> None:
    monkeypatch.setenv("OPENWATCH_CORS_ORIGINS", "*")
    reset_config_cache()
    response = client.get("/api/health", headers={"Origin": "https://anywhere.example"})
    assert "access-control-allow-origin" not in response.headers


def test_media_requires_auth_and_accepts_bearer_token(admin_client: TestClient) -> None:
    cameras = admin_client.get("/api/cameras").json()
    camera_id = cameras[0]["id"]
    recorded = admin_client.post(f"/api/cameras/{camera_id}/record")
    event = recorded.json()

    anonymous = TestClient(admin_client.app)
    assert anonymous.get(f"/api/cameras/{camera_id}/snapshot").status_code == 401
    assert anonymous.get(event["thumbnail_url"]).status_code == 401
    assert anonymous.get(event["clip_url"]).status_code == 401
    assert anonymous.get(event["download_url"]).status_code == 401

    login_response = admin_client.post("/api/auth/login", json={"username": "admin", "password": "farm-admin-pass"})
    token = login_response.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    bare = TestClient(admin_client.app)
    snap = bare.get(f"/api/cameras/{camera_id}/snapshot", headers=headers)
    assert snap.status_code == 200
    assert snap.content[:2] == b"\xff\xd8"
    thumb = bare.get(event["thumbnail_url"], headers=headers)
    assert thumb.status_code == 200
    clip = bare.get(event["download_url"], headers=headers)
    assert clip.status_code == 200


def test_login_still_sets_session_cookie(admin_client: TestClient) -> None:
    login(admin_client, "admin", "farm-admin-pass")
    assert admin_client.get("/api/auth/me").status_code == 200
