from fastapi.testclient import TestClient

from tests.conftest import login


def test_login_rate_limit_when_not_testing(client: TestClient, monkeypatch) -> None:
    client.post(
        "/api/setup/complete",
        json={"admin_username": "admin", "admin_password": "openwatch-pass", "enable_demo": True},
    )
    monkeypatch.setenv("OPENWATCH_TESTING", "0")
    from backend.config import reset_config_cache
    from backend import main as main_mod

    reset_config_cache()
    main_mod._LOGIN_ATTEMPTS.clear()
    last = None
    for _ in range(9):
        last = client.post("/api/auth/login", json={"username": "admin", "password": "wrong-password"})
    assert last is not None
    assert last.status_code == 429
    monkeypatch.setenv("OPENWATCH_TESTING", "1")
    reset_config_cache()


def test_settings_reject_unsafe_urls(admin_client: TestClient) -> None:
    bad = admin_client.patch("/api/settings", json={"public_url": "file:///etc/passwd"})
    assert bad.status_code == 400
    creds = admin_client.patch("/api/settings", json={"ntfy_server": "https://user:pass@ntfy.sh"})
    assert creds.status_code == 400


def test_rtsp_rejects_localhost(admin_client: TestClient) -> None:
    response = admin_client.post(
        "/api/bridges/rtsp/connect",
        json={"name": "Nope", "rtsp_url": "rtsp://127.0.0.1/stream"},
    )
    assert response.status_code == 400


def test_https_login_sets_secure_cookie(admin_client: TestClient) -> None:
    login(admin_client, "admin", "farm-admin-pass")
    response = admin_client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "farm-admin-pass"},
        headers={"X-Forwarded-Proto": "https"},
    )
    cookie = response.headers.get("set-cookie", "")
    assert "Secure" in cookie or "secure" in cookie.lower()


def test_secret_file_is_owner_only(admin_client: TestClient) -> None:
    from backend.config import get_config

    path = get_config().secrets_path
    assert path.exists()
    assert oct(path.stat().st_mode & 0o777) == "0o600"
