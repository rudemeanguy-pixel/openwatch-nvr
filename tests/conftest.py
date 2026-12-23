from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    monkeypatch.setenv("OPENWATCH_DATA_DIR", str(data_dir))
    monkeypatch.setenv("OPENWATCH_TESTING", "1")
    monkeypatch.setenv("OPENWATCH_SEED_EVENTS", "0")
    monkeypatch.setenv("OPENWATCH_DEMO", "1")

    from backend.config import reset_config_cache
    from backend.db import reset_engine

    reset_config_cache()
    reset_engine()

    from backend.main import app

    with TestClient(app) as test_client:
        yield test_client

    reset_engine()
    reset_config_cache()


@pytest.fixture()
def admin_client(client: TestClient) -> TestClient:
    response = client.post(
        "/api/setup/complete",
        json={
            "admin_username": "admin",
            "admin_password": "farm-admin-pass",
            "admin_display_name": "Admin",
            "family_username": "family",
            "family_password": "family-viewer-pass",
            "family_display_name": "Family",
            "enable_demo": True,
        },
    )
    assert response.status_code == 200, response.text
    return client


def login(client: TestClient, username: str, password: str) -> None:
    client.post("/api/auth/logout")
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
