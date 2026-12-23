from __future__ import annotations

import asyncio
import json
from typing import Any

from adapters.base import CameraAdapter, CameraStatus, ConnectResult, DiscoveredCamera

try:
    from ring_doorbell import Auth, Ring  # type: ignore

    RING_AVAILABLE = True
except Exception:  # noqa: BLE001
    Auth = None  # type: ignore
    Ring = None  # type: ignore
    RING_AVAILABLE = False


class RingAdapter(CameraAdapter):
    adapter_type = "ring"
    display_name = "Ring"
    optional_dependency = "ring-doorbell"

    def __init__(self) -> None:
        self._ring = None
        self._auth = None
        self._pending_creds: dict[str, Any] | None = None
        self._devices: dict[str, Any] = {}
        self._token: dict[str, Any] | None = None

    def dependency_available(self) -> bool:
        return RING_AVAILABLE

    def dependency_message(self) -> str:
        if RING_AVAILABLE:
            return "ring-doorbell is installed"
        return (
            "The optional ring-doorbell package is not installed. "
            "Install it with: pip install ring-doorbell. You can also bridge Ring via a local ring-client-api helper. "
            "Demo cameras still work without it."
        )

    def _cfg(self, camera: dict[str, Any]) -> dict[str, Any]:
        raw = camera.get("config") or {}
        if isinstance(raw, str):
            raw = json.loads(raw or "{}")
        return raw

    def _device(self, camera: dict[str, Any]):
        cfg = self._cfg(camera)
        key = str(cfg.get("external_id") or cfg.get("device_id") or camera.get("name"))
        return self._devices.get(key)

    def _token_updater(self, token: dict[str, Any]) -> None:
        self._token = token

    async def connect(self, credentials: dict[str, Any]) -> ConnectResult:
        if not RING_AVAILABLE:
            return ConnectResult(ok=False, message=self.dependency_message())
        username = str(credentials.get("username") or "").strip()
        password = str(credentials.get("password") or "")
        token = credentials.get("token")
        if not token and (not username or not password):
            return ConnectResult(ok=False, message="Ring email and password, or a saved token, are required")

        self._pending_creds = credentials
        try:
            if token:
                self._auth = Auth("OpenWatchNVR/1.0", token, self._token_updater)
            else:
                self._auth = Auth("OpenWatchNVR/1.0", None, self._token_updater)
                await self._auth.async_fetch_token(username, password)
        except Exception as exc:  # noqa: BLE001
            name = type(exc).__name__
            message = str(exc)
            if "2fa" in name.lower() or "2fa" in message.lower() or "Requires2FA" in name:
                return ConnectResult(
                    ok=False,
                    needs_2fa=True,
                    message="Ring sent a 2FA code. Enter it to finish linking the account.",
                )
            return ConnectResult(ok=False, message=f"Ring login failed: {message}")

        self._ring = Ring(self._auth)
        await self._ring.async_update_data()
        devices = await self.discover()
        return ConnectResult(
            ok=True,
            message=f"Connected to Ring ({len(devices)} cameras)",
            devices=devices,
            extra={"token": self._token},
        )

    async def submit_2fa(self, code: str) -> ConnectResult:
        if not self._pending_creds or self._auth is None:
            # Recreate auth if the process restarted mid-challenge.
            if not RING_AVAILABLE:
                return ConnectResult(ok=False, message=self.dependency_message())
            creds = self._pending_creds or {}
            self._auth = Auth("OpenWatchNVR/1.0", None, self._token_updater)
            try:
                await self._auth.async_fetch_token(creds.get("username"), creds.get("password"), code)
            except Exception as exc:  # noqa: BLE001
                return ConnectResult(ok=False, needs_2fa=True, message=f"Ring 2FA failed: {exc}")
        else:
            creds = self._pending_creds
            try:
                await self._auth.async_fetch_token(creds.get("username"), creds.get("password"), code)
            except Exception as exc:  # noqa: BLE001
                return ConnectResult(ok=False, needs_2fa=True, message=f"Ring 2FA failed: {exc}")
        self._ring = Ring(self._auth)
        await self._ring.async_update_data()
        self._pending_creds = None
        devices = await self.discover()
        return ConnectResult(ok=True, message="Ring 2FA accepted", devices=devices, extra={"token": self._token})

    async def discover(self) -> list[DiscoveredCamera]:
        if self._ring is None:
            return []
        devices: list[DiscoveredCamera] = []
        video_devices = []
        if hasattr(self._ring, "video_devices"):
            video_devices = list(self._ring.video_devices())
        elif hasattr(self._ring, "devices"):
            data = self._ring.devices()
            video_devices = list(getattr(data, "stickup_cams", []) or []) + list(getattr(data, "doorbots", []) or [])
        for dev in video_devices:
            device_id = str(getattr(dev, "device_id", None) or getattr(dev, "id", "") or getattr(dev, "name", ""))
            self._devices[device_id] = dev
            battery = getattr(dev, "battery_life", None)
            devices.append(
                DiscoveredCamera(
                    external_id=device_id,
                    name=str(getattr(dev, "name", "Ring Camera")),
                    model=str(getattr(dev, "model", "Ring")),
                    battery_powered=battery is not None,
                    battery_percent=int(battery) if isinstance(battery, (int, float, str)) and str(battery).isdigit() else None,
                    extra={"device_id": device_id, "kind": getattr(dev, "family", "ring")},
                )
            )
        return devices

    async def snapshot(self, camera: dict[str, Any]) -> bytes:
        device = self._device(camera)
        if device is None:
            raise RuntimeError("Ring camera is not connected. Link the Ring account in Settings.")
        if hasattr(device, "async_get_snapshot"):
            data = await device.async_get_snapshot()
            if data:
                return data
        if hasattr(device, "get_snapshot"):
            data = await asyncio.to_thread(device.get_snapshot)
            if data:
                return data
        raise RuntimeError("Ring snapshot unavailable")

    async def start_live(self, camera: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "mode": "snapshot", "detail": "Ring live view uses on-demand snapshots and event recordings"}

    async def status(self, camera: dict[str, Any]) -> CameraStatus:
        device = self._device(camera)
        if device is None:
            return CameraStatus(online=False, detail="Ring session not connected")
        battery = getattr(device, "battery_life", camera.get("battery_percent"))
        try:
            battery_i = int(battery) if battery is not None else None
        except (TypeError, ValueError):
            battery_i = None
        return CameraStatus(online=True, battery_percent=battery_i, detail="Ring")
