from __future__ import annotations

import asyncio
import json
import time
from typing import Any

from adapters.base import CameraAdapter, CameraStatus, DiscoveredCamera
from adapters.demo_render import render_jpeg

DEMO_CAMERAS = [
    {
        "external_id": "demo-farm-gate",
        "name": "Farm Gate — Arlo Pro 6",
        "model": "VMC4070",
        "location": "North pasture gate",
        "scene": "farm_gate",
        "ptz_capable": False,
        "battery_powered": True,
        "battery_percent": 78,
        "signal_percent": 86,
    },
    {
        "external_id": "demo-barn-ptz",
        "name": "Barn Eave PTZ — Arlo VMC3083",
        "model": "VMC3083",
        "location": "Barn eave, south wall",
        "scene": "barn_ptz",
        "ptz_capable": True,
        "battery_powered": False,
        "battery_percent": None,
        "signal_percent": 94,
    },
    {
        "external_id": "demo-driveway",
        "name": "Driveway — RTSP",
        "model": "RTSP",
        "location": "Main driveway",
        "scene": "driveway",
        "ptz_capable": False,
        "battery_powered": False,
        "battery_percent": None,
        "signal_percent": 99,
    },
]


class DemoAdapter(CameraAdapter):
    adapter_type = "demo"
    display_name = "Simulated Demo Camera"

    def __init__(self) -> None:
        self._ptz: dict[str, dict[str, float]] = {}
        self._live: set[str] = set()

    def _cfg(self, camera: dict[str, Any]) -> dict[str, Any]:
        raw = camera.get("config") or {}
        if isinstance(raw, str):
            raw = json.loads(raw or "{}")
        return raw

    def _key(self, camera: dict[str, Any]) -> str:
        return str(camera.get("id") or self._cfg(camera).get("external_id") or camera.get("name"))

    def _ptz_state(self, camera: dict[str, Any]) -> dict[str, float]:
        key = self._key(camera)
        if key not in self._ptz:
            self._ptz[key] = {"pan": 0.0, "tilt": 0.0}
        return self._ptz[key]

    async def discover(self) -> list[DiscoveredCamera]:
        return [
            DiscoveredCamera(
                external_id=item["external_id"],
                name=item["name"],
                model=item["model"],
                location=item["location"],
                ptz_capable=item["ptz_capable"],
                battery_powered=item["battery_powered"],
                battery_percent=item["battery_percent"],
                signal_percent=item["signal_percent"],
                extra={"scene": item["scene"]},
            )
            for item in DEMO_CAMERAS
        ]

    async def snapshot(self, camera: dict[str, Any]) -> bytes:
        cfg = self._cfg(camera)
        scene = cfg.get("scene") or "farm_gate"
        state = self._ptz_state(camera)
        jpeg, _hint = render_jpeg(
            scene=scene,
            camera_name=camera.get("name") or "Demo Camera",
            model=camera.get("model") or "DEMO",
            t=time.time(),
            pan=state["pan"],
            tilt=state["tilt"],
            scenario=cfg.get("force_scenario"),
        )
        return jpeg

    async def snapshot_with_hint(self, camera: dict[str, Any], scenario: str | None = None) -> tuple[bytes, dict[str, Any]]:
        cfg = self._cfg(camera)
        scene = cfg.get("scene") or "farm_gate"
        state = self._ptz_state(camera)
        return render_jpeg(
            scene=scene,
            camera_name=camera.get("name") or "Demo Camera",
            model=camera.get("model") or "DEMO",
            t=time.time(),
            pan=state["pan"],
            tilt=state["tilt"],
            scenario=scenario,
        )

    async def stream_frames(self, camera: dict[str, Any]):
        key = self._key(camera)
        self._live.add(key)
        try:
            while key in self._live:
                yield await self.snapshot(camera)
                await asyncio.sleep(0.12)
        finally:
            self._live.discard(key)

    async def ptz(self, camera: dict[str, Any], action: str, speed: float = 0.5) -> dict[str, Any]:
        if not camera.get("ptz_capable"):
            raise RuntimeError("This camera does not support pan/tilt")
        state = self._ptz_state(camera)
        step = 12.0 * max(0.2, min(speed, 1.0))
        if action == "left":
            state["pan"] = max(-180.0, state["pan"] - step)
        elif action == "right":
            state["pan"] = min(180.0, state["pan"] + step)
        elif action == "up":
            state["tilt"] = min(90.0, state["tilt"] + step)
        elif action == "down":
            state["tilt"] = max(-90.0, state["tilt"] - step)
        elif action == "home":
            state["pan"] = 0.0
            state["tilt"] = 0.0
        elif action == "stop":
            pass
        else:
            raise RuntimeError(f"Unknown PTZ action: {action}")
        return {"pan": state["pan"], "tilt": state["tilt"]}

    async def status(self, camera: dict[str, Any]) -> CameraStatus:
        cfg = self._cfg(camera)
        battery = camera.get("battery_percent")
        if camera.get("battery_powered") and battery is not None:
            # Slow simulated drain so the badge looks alive without dying immediately.
            battery = max(12, int(battery) - int((time.time() / 3600) % 8))
        return CameraStatus(
            online=True,
            battery_percent=battery,
            signal_percent=camera.get("signal_percent") or cfg.get("signal_percent") or 90,
            streaming=self._key(camera) in self._live,
            detail="Simulated demo feed",
        )

    async def start_live(self, camera: dict[str, Any]) -> dict[str, Any]:
        self._live.add(self._key(camera))
        return {"ok": True, "mode": "mjpeg", "battery_friendly": bool(camera.get("battery_powered"))}

    async def stop_live(self, camera: dict[str, Any]) -> None:
        self._live.discard(self._key(camera))
