from fastapi.testclient import TestClient

from tests.conftest import login


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["name"] == "OpenWatch NVR"


def test_session_is_anonymous_before_login(client: TestClient) -> None:
    response = client.get("/api/auth/session")
    assert response.status_code == 200
    assert response.json()["user"] is None


def test_setup_required_before_login(client: TestClient) -> None:
    status = client.get("/api/setup/status").json()
    assert status["setup_complete"] is False
    denied = client.post("/api/auth/login", json={"username": "admin", "password": "farm-admin-pass"})
    assert denied.status_code == 409


def test_setup_creates_admin_and_family(admin_client: TestClient) -> None:
    me = admin_client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["role"] == "admin"
    cameras = admin_client.get("/api/cameras")
    assert cameras.status_code == 200
    names = [c["name"] for c in cameras.json()]
    assert any("Farm Gate" in name for name in names)
    assert any("VMC3083" in name for name in names)


def test_rejects_short_admin_password(client: TestClient) -> None:
    response = client.post(
        "/api/setup/complete",
        json={"admin_username": "admin", "admin_password": "short", "enable_demo": True},
    )
    assert response.status_code == 422


def test_family_viewer_cannot_manage_system(admin_client: TestClient) -> None:
    login(admin_client, "family", "family-viewer-pass")
    me = admin_client.get("/api/auth/me").json()
    assert me["role"] == "viewer"
    assert admin_client.get("/api/cameras").status_code == 200
    assert admin_client.post("/api/system/arm", json={"mode": "disarmed"}).status_code == 403
    assert admin_client.get("/api/users").status_code == 403
    assert admin_client.post("/api/demo/toggle", json={"enabled": False}).status_code == 403
    assert (
        admin_client.post(
            "/api/bridges/rtsp/connect",
            json={"name": "Nope", "rtsp_url": "rtsp://192.168.1.20/stream"},
        ).status_code
        == 403
    )
