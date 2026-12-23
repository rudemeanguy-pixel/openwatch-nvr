"""Fake that mirrors pyaarlo 0.8.0.27 constructor kwargs and camera methods."""

from __future__ import annotations

import threading
from typing import Any


class FakeCamera:
    def __init__(
        self,
        device_id: str,
        name: str,
        model_id: str,
        *,
        battery_level: int = 80,
        signal_strength: int = 4,
        unavailable: bool = False,
        snapshot: bytes = b"\xff\xd8fakejpeg",
        stream_url: str | None = "rtsps://example.invalid/stream",
        drop_stream: bool = False,
    ) -> None:
        self.device_id = device_id
        self.name = name
        self.model_id = model_id
        self.battery_level = battery_level
        self.signal_strength = signal_strength
        self.has_batteries = model_id.startswith("VMC4070")
        self.is_unavailable = unavailable
        self._snapshot = snapshot
        self._stream_url = stream_url
        self.drop_stream = drop_stream
        self.streaming = False
        self.stream_starts = 0
        self.stream_stops = 0

    def get_snapshot(self, timeout: int = 60) -> bytes:
        if self.is_unavailable:
            raise RuntimeError("camera offline")
        return self._snapshot

    @property
    def last_image(self) -> str | None:
        return None

    @property
    def last_image_from_cache(self) -> bytes:
        return self._snapshot

    def get_stream(self) -> str | None:
        self.stream_starts += 1
        if self.drop_stream or self.is_unavailable:
            return None
        self.streaming = True
        return self._stream_url

    def start_stream(self) -> str | None:
        return self.get_stream()

    def stop_stream(self) -> None:
        self.stream_stops += 1
        self.streaming = False


class FakePyArlo:
    instances: list["FakePyArlo"] = []
    password_ok = "friend-pass"
    expected_code = "123456"
    expire_session = False
    cameras_spec: list[dict[str, Any]] = []

    def __init__(self, **kwargs: Any) -> None:
        FakePyArlo.instances.append(self)
        self.kwargs = kwargs
        self.is_connected = False
        self.cameras: list[FakeCamera] = []
        username = kwargs.get("username")
        password = kwargs.get("password")
        tfa_source = kwargs.get("tfa_source")
        tfa_type = str(kwargs.get("tfa_type") or "")
        if "tfa_secret" in kwargs or "tfa_token" in kwargs:
            raise TypeError("unexpected guessed constructor argument")
        if tfa_source == "email":
            raise TypeError("tfa_source=email is invalid; email is a tfa_type")
        if tfa_type.lower() not in {"email", "sms", "push"}:
            raise TypeError(f"unsupported tfa_type {tfa_type}")
        if not kwargs.get("save_session", True):
            raise AssertionError("OpenWatch should save the Arlo session")
        if password != self.password_ok:
            self.is_connected = False
            return
        if self.expire_session:
            self.is_connected = False
            return
        if hasattr(tfa_source, "start"):
            if not tfa_source.start():
                self.is_connected = False
                return
            code = tfa_source.get()
            tfa_source.stop()
            if code != self.expected_code:
                self.is_connected = False
                return
        self.cameras = [FakeCamera(**spec) for spec in self.cameras_spec]
        self.is_connected = True

    def stop(self, logout: bool = False) -> None:
        self.is_connected = False


def reset_fake() -> None:
    FakePyArlo.instances = []
    FakePyArlo.password_ok = "friend-pass"
    FakePyArlo.expected_code = "123456"
    FakePyArlo.expire_session = False
    FakePyArlo.cameras_spec = [
        {"device_id": "PRO6", "name": "Farm Gate", "model_id": "VMC4070PA", "battery_level": 78, "signal_strength": 4},
        {"device_id": "PTZ1", "name": "Barn", "model_id": "VMC3083", "battery_level": 100, "signal_strength": 5},
        {"device_id": "ESS1", "name": "Yard", "model_id": "VMC3050", "battery_level": 64, "signal_strength": 3},
    ]
