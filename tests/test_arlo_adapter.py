from __future__ import annotations

import asyncio
import time

import pytest

from adapters import arlo as arlo_mod
from adapters.arlo import ArloAdapter, KNOWN_MODELS
from tests.fakes.pyaarlo_fake import FakePyArlo, reset_fake


@pytest.fixture()
def adapter(tmp_path, monkeypatch):
    reset_fake()
    monkeypatch.setenv("OPENWATCH_DATA_DIR", str(tmp_path / "data"))
    from backend.config import reset_config_cache

    reset_config_cache()
    monkeypatch.setattr(arlo_mod, "PYAARLO_FACTORY", FakePyArlo)
    monkeypatch.setattr(arlo_mod, "LOGIN_BACKOFF_S", 0)
    inst = ArloAdapter()
    yield inst
    reset_config_cache()


async def _connect_with_code(adapter: ArloAdapter, code: str = "123456"):
    started = await adapter.connect({"username": "friend@example.com", "password": "friend-pass", "tfa_type": "email"})
    assert started.needs_2fa, started.message
    assert len(FakePyArlo.instances) == 1
    return await adapter.submit_2fa(code)


def test_pyaarlo_constructor_names_match_library() -> None:
    # Guard against guessed kwargs that 0.8.0.27 does not accept as login fields.
    assert "tfa_secret" not in ArloAdapter()._login_kwargs("a", "b", arlo_mod.InteractiveTfa(), {})
    kwargs = ArloAdapter()._login_kwargs("a", "b", arlo_mod.InteractiveTfa(), {"tfa_type": "email"})
    assert kwargs["tfa_type"] == "email"
    assert kwargs["save_session"] is True
    assert kwargs["wait_for_initial_setup"] is True
    assert "storage_dir" in kwargs
    assert not isinstance(kwargs["tfa_source"], str) or kwargs["tfa_source"] in {"imap", "console", "rest-api", "push"}


def test_model_recognition_notes() -> None:
    assert KNOWN_MODELS["VMC4070"]["recognised"] is True
    assert KNOWN_MODELS["VMC3083"]["recognised"] is False
    assert KNOWN_MODELS["VMC3083"]["ptz"] is False


def test_wrong_password_is_not_retried(adapter: ArloAdapter) -> None:
    result = asyncio.run(adapter.connect({"username": "friend@example.com", "password": "nope"}))
    assert result.ok is False
    assert "password" in result.message.lower()
    again = asyncio.run(adapter.connect({"username": "friend@example.com", "password": "friend-pass"}))
    assert again.ok is False
    assert "will not retry" in again.message.lower()
    assert len(FakePyArlo.instances) == 1


def test_2fa_reuses_same_login(adapter: ArloAdapter) -> None:
    result = asyncio.run(_connect_with_code(adapter))
    assert result.ok, result.message
    assert len(FakePyArlo.instances) == 1
    models = {device.model: device for device in result.devices}
    assert any("VMC4070" in model for model in models)
    ptz = next(device for device in result.devices if "VMC3083" in device.model)
    assert ptz.ptz_capable is False
    pro = next(device for device in result.devices if "VMC4070" in device.model)
    assert pro.battery_percent == 78
    assert pro.signal_percent == 80  # pyaarlo 0-5 scale converted to percent


def test_wrong_or_expired_code(adapter: ArloAdapter) -> None:
    started = asyncio.run(adapter.connect({"username": "friend@example.com", "password": "friend-pass"}))
    assert started.needs_2fa
    failed = asyncio.run(adapter.submit_2fa("000000"))
    assert failed.ok is False
    assert len(FakePyArlo.instances) == 1


def test_second_connect_does_not_start_another_login_while_waiting(adapter: ArloAdapter) -> None:
    started = asyncio.run(adapter.connect({"username": "friend@example.com", "password": "friend-pass"}))
    assert started.needs_2fa
    again = asyncio.run(adapter.connect({"username": "friend@example.com", "password": "friend-pass"}))
    assert again.needs_2fa
    assert len(FakePyArlo.instances) == 1
    finished = asyncio.run(adapter.submit_2fa("123456"))
    assert finished.ok


def test_offline_camera_snapshot(adapter: ArloAdapter) -> None:
    FakePyArlo.cameras_spec = [
        {"device_id": "OFF", "name": "Offline", "model_id": "VMC4070", "unavailable": True},
    ]
    result = asyncio.run(_connect_with_code(adapter))
    assert result.ok
    camera = {"name": "Offline", "config": {"external_id": "OFF"}, "battery_powered": True}
    with pytest.raises(RuntimeError, match="offline"):
        asyncio.run(adapter.snapshot(camera))


def test_expired_session(adapter: ArloAdapter) -> None:
    FakePyArlo.expire_session = True
    result = asyncio.run(adapter.connect({"username": "friend@example.com", "password": "friend-pass"}))
    # Expired session still asks for 2FA in this fake only if password matches; expire happens after password.
    # Our fake returns disconnected immediately when expire_session is set after password check... 
    # Fake sets expire after password ok and before 2FA. Adjust: expire_session returns disconnected without 2FA.
    assert result.ok is False


def test_dropped_stream(adapter: ArloAdapter) -> None:
    FakePyArlo.cameras_spec = [
        {"device_id": "DROP", "name": "Drop", "model_id": "VMC4070", "drop_stream": True},
    ]
    asyncio.run(_connect_with_code(adapter))
    camera = {"id": 9, "name": "Drop", "config": {"external_id": "DROP"}, "battery_powered": True}
    with pytest.raises(RuntimeError, match="stream"):
        asyncio.run(adapter.start_live(camera))


def test_battery_stream_time_limit(adapter: ArloAdapter, monkeypatch) -> None:
    monkeypatch.setattr(arlo_mod, "BATTERY_STREAM_LIMIT_S", 0.2)
    asyncio.run(_connect_with_code(adapter))
    camera = {"id": 1, "name": "Farm Gate", "config": {"external_id": "PRO6"}, "battery_powered": True}

    async def collect() -> int:
        count = 0
        async for _frame in adapter.stream_frames(camera):
            count += 1
            if count > 20:
                break
        return count

    started = time.monotonic()
    frames = asyncio.run(collect())
    elapsed = time.monotonic() - started
    assert frames >= 1
    assert elapsed < 3
    device = adapter._device(camera)
    assert device.streaming is False
    assert device.stream_stops >= 1


def test_ptz_reports_unsupported(adapter: ArloAdapter) -> None:
    asyncio.run(_connect_with_code(adapter))
    camera = {"name": "Barn", "config": {"external_id": "PTZ1"}, "ptz_capable": True}
    with pytest.raises(RuntimeError, match="pan/tilt"):
        asyncio.run(adapter.ptz(camera, "left"))
