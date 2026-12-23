from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any


@dataclass
class DiscoveredCamera:
    external_id: str
    name: str
    model: str = ""
    location: str = ""
    ptz_capable: bool = False
    battery_powered: bool = False
    battery_percent: int | None = None
    signal_percent: int | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class CameraStatus:
    online: bool = True
    battery_percent: int | None = None
    signal_percent: int | None = None
    streaming: bool = False
    detail: str = ""


@dataclass
class ConnectResult:
    ok: bool
    needs_2fa: bool = False
    message: str = ""
    devices: list[DiscoveredCamera] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)


class CameraAdapter(ABC):
    adapter_type: str = "base"
    display_name: str = "Camera"
    optional_dependency: str | None = None

    def dependency_available(self) -> bool:
        return True

    def dependency_message(self) -> str:
        return ""

    @abstractmethod
    async def snapshot(self, camera: dict[str, Any]) -> bytes:
        raise NotImplementedError

    async def stream_frames(self, camera: dict[str, Any]) -> AsyncIterator[bytes]:
        import asyncio

        while True:
            yield await self.snapshot(camera)
            await asyncio.sleep(0.12)

    async def ptz(self, camera: dict[str, Any], action: str, speed: float = 0.5) -> dict[str, Any]:
        raise RuntimeError("This camera does not support pan/tilt")

    async def status(self, camera: dict[str, Any]) -> CameraStatus:
        return CameraStatus(online=True)

    async def discover(self) -> list[DiscoveredCamera]:
        return []

    async def connect(self, credentials: dict[str, Any]) -> ConnectResult:
        return ConnectResult(ok=False, message="This adapter does not use account login")

    async def submit_2fa(self, code: str) -> ConnectResult:
        return ConnectResult(ok=False, message="No pending 2FA challenge")

    async def start_live(self, camera: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "mode": "mjpeg"}

    async def stop_live(self, camera: dict[str, Any]) -> None:
        return None
