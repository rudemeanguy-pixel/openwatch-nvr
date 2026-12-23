from __future__ import annotations

import asyncio
import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable

from adapters.base import CameraAdapter, CameraStatus, ConnectResult, DiscoveredCamera

_LOGGER = logging.getLogger("openwatch.arlo")

try:
    from pyaarlo import PyArlo  # type: ignore

    PYAARLO_AVAILABLE = True
except Exception:  # noqa: BLE001
    PyArlo = None  # type: ignore
    PYAARLO_AVAILABLE = False

# Tests inject a factory that mirrors pyaarlo's real constructor and camera API.
PYAARLO_FACTORY: Callable[..., Any] | None = None

FRIEND_ACCOUNT_TIP = (
    "Create a free secondary Arlo account and invite it as a Friend from the official Arlo app. "
    "Sign OpenWatch in with that Friend account so the owner stays logged in on their phone. "
    "Use email or SMS 2FA. Do not use the owner's primary Arlo login if you can avoid it."
)

# pyaarlo 0.8.0.27 constant MODEL_PRO_6
KNOWN_MODELS = {
    "VMC4070": {"name": "Arlo Pro 6", "battery": True, "ptz": False, "recognised": True},
    "VMC4072": {"name": "Arlo Pro 6 XL", "battery": True, "ptz": False, "recognised": True},
    # VMC3083 is the Essential Pan Tilt Outdoor 2K. pyaarlo 0.8.0.27 has no model
    # constant and no pan/tilt methods for it.
    "VMC3083": {"name": "Arlo Essential Pan Tilt Outdoor 2K", "battery": False, "ptz": False, "recognised": False},
}

BATTERY_STREAM_LIMIT_S = 30
WIRED_STREAM_LIMIT_S = 120
LOGIN_BACKOFF_S = 8
TFA_WAIT_S = 180
MAC_INSTALL_HINT = (
    "On macOS, including Catalina, run ./scripts/install-arlo-mac.sh "
    "or: .venv/bin/python -m pip install --only-binary=cryptography,curl_cffi,pycryptodome "
    '"pyaarlo==0.8.0.27" "cryptography==48.0.1"'
)


def _redact(text: str) -> str:
    lowered = text.lower()
    for needle in ("password", "token", "otp", "secret", "passwd", "authorization"):
        if needle in lowered:
            return "Arlo returned an error. Details were omitted because they may contain secrets."
    return text[:240]


def _looks_like_2fa_failure(text: str) -> bool:
    lowered = text.lower()
    return any(
        needle in lowered
        for needle in ("2fa", "two-factor", "two factor", "tfa", "otp", "verification code", "one-time")
    )


def _looks_like_password_failure(text: str) -> bool:
    if _looks_like_2fa_failure(text):
        return False
    lowered = text.lower()
    return any(
        needle in lowered
        for needle in ("password", "unauthor", "authentication failed", "invalid credentials", "login failed")
    )


class InteractiveTfa:
    """pyaarlo 2FA source: start/get/stop. get() waits for the code typed in the app."""

    def __init__(self, arlo: Any = None) -> None:
        self._arlo = arlo
        self._code: str | None = None
        self._waiting = threading.Event()
        self._ready = threading.Event()
        self._stopped = False
        self._timed_out = False

    def start(self) -> bool:
        self._stopped = False
        return True

    def get(self) -> str | None:
        self._waiting.set()
        # Wait until the UI submits a code or the attempt is cancelled.
        if not self._ready.wait(timeout=TFA_WAIT_S):
            self._timed_out = True
            return None
        if self._stopped:
            return None
        return self._code

    def stop(self) -> None:
        self._stopped = True
        self._ready.set()

    def submit(self, code: str) -> None:
        self._code = code.strip()
        self._ready.set()

    @property
    def waiting_for_code(self) -> bool:
        return self._waiting.is_set() and not self._ready.is_set() and not self._timed_out

    @property
    def challenged(self) -> bool:
        return self._waiting.is_set()

    @property
    def timed_out(self) -> bool:
        return self._timed_out


class ArloAdapter(CameraAdapter):
    adapter_type = "arlo"
    display_name = "Arlo"
    optional_dependency = "pyaarlo==0.8.0.27"

    def __init__(self) -> None:
        self._arlo = None
        self._pending_tfa: InteractiveTfa | None = None
        self._login_thread: threading.Thread | None = None
        self._login_error: str | None = None
        self._login_done = threading.Event()
        self._cameras: dict[str, Any] = {}
        self._live_until: dict[str, float] = {}
        self._streams: dict[str, str] = {}
        self._last_login_attempt = 0.0
        self._password_rejected = False
        self._lock = threading.Lock()

    def dependency_available(self) -> bool:
        return PYAARLO_FACTORY is not None or PYAARLO_AVAILABLE

    def dependency_message(self) -> str:
        if self.dependency_available():
            return "pyaarlo 0.8.0.27 is installed. Real cameras still need a Friend-account sign-in."
        return (
            "The pyaarlo package is not installed. On the recorder run: "
            "pip install pyaarlo==0.8.0.27. "
            f"{MAC_INSTALL_HINT}. Demo cameras still work without it."
        )

    def _factory(self) -> Callable[..., Any]:
        if PYAARLO_FACTORY is not None:
            return PYAARLO_FACTORY
        if PyArlo is None:
            raise RuntimeError(self.dependency_message())
        return PyArlo

    def _cfg(self, camera: dict[str, Any]) -> dict[str, Any]:
        raw = camera.get("config") or {}
        if isinstance(raw, str):
            raw = json.loads(raw or "{}")
        return raw

    def _device(self, camera: dict[str, Any]):
        cfg = self._cfg(camera)
        key = str(cfg.get("external_id") or cfg.get("device_id") or camera.get("name"))
        if key in self._cameras:
            return self._cameras[key]
        if self._arlo is None:
            return None
        for cam in getattr(self._arlo, "cameras", []) or []:
            if str(getattr(cam, "device_id", "")) == key or str(getattr(cam, "name", "")) == camera.get("name"):
                self._cameras[key] = cam
                return cam
        return None

    def _storage_dir(self) -> str:
        from backend.config import get_config

        path = Path(get_config().data_dir) / "arlo"
        path.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(path, 0o700)
        except OSError:
            pass
        return str(path)

    def _model_info(self, model: str) -> dict[str, Any]:
        upper = (model or "").upper()
        for key, info in KNOWN_MODELS.items():
            if key in upper:
                return info
        return {"name": model or "Arlo camera", "battery": False, "ptz": False, "recognised": False}

    def _login_kwargs(self, username: str, password: str, tfa: InteractiveTfa, credentials: dict[str, Any]) -> dict[str, Any]:
        tfa_type = str(credentials.get("tfa_type") or "email").lower()
        if tfa_type not in {"email", "sms", "push"}:
            tfa_type = "email"
        # pyaarlo 0.8.0.27 accepts tfa_source as console|imap|rest-api|push, or a
        # custom object with start/get/stop. "email" is a tfa_type, not a source.
        kwargs: dict[str, Any] = {
            "username": username,
            "password": password,
            "tfa_source": tfa,
            "tfa_type": tfa_type,
            "save_session": True,
            "save_state": True,
            "wait_for_initial_setup": True,
            "storage_dir": self._storage_dir(),
            "synchronous_mode": True,
        }
        if credentials.get("imap_host"):
            kwargs["tfa_source"] = "imap"
            kwargs["tfa_host"] = credentials.get("imap_host")
            kwargs["tfa_username"] = credentials.get("imap_username") or username
            kwargs["tfa_password"] = credentials.get("imap_password") or ""
        return kwargs

    def _challenge_started(self, kwargs: dict[str, Any]) -> bool:
        tfa = kwargs.get("tfa_source")
        return isinstance(tfa, InteractiveTfa) and tfa.challenged

    def _mark_login_failure(self, message: str, *, password_rejected: bool) -> None:
        self._password_rejected = password_rejected
        self._login_error = message
        self._arlo = None

    def _run_login(self, kwargs: dict[str, Any]) -> None:
        try:
            arlo = self._factory()(**kwargs)
            challenged = self._challenge_started(kwargs)
            tfa = kwargs.get("tfa_source")
            timed_out = isinstance(tfa, InteractiveTfa) and tfa.timed_out
            if arlo is None or not getattr(arlo, "is_connected", False):
                if timed_out:
                    self._mark_login_failure(
                        "Arlo 2FA timed out before a code was entered. Start Friend-account sign-in again to get a new code.",
                        password_rejected=False,
                    )
                elif challenged:
                    self._mark_login_failure(
                        "Arlo rejected the 2FA code or the code expired. Start Friend-account sign-in again to get a new code.",
                        password_rejected=False,
                    )
                else:
                    self._mark_login_failure(
                        "Arlo rejected the password or the saved session expired. OpenWatch will not retry automatically.",
                        password_rejected=True,
                    )
            else:
                self._arlo = arlo
                self._login_error = None
                self._password_rejected = False
        except Exception as exc:  # noqa: BLE001
            raw = str(exc)
            message = _redact(raw)
            challenged = self._challenge_started(kwargs)
            if challenged or _looks_like_2fa_failure(raw):
                self._mark_login_failure(
                    f"Arlo 2FA failed: {message} Start Friend-account sign-in again to get a new code.",
                    password_rejected=False,
                )
            elif _looks_like_password_failure(raw):
                self._mark_login_failure(
                    "Arlo rejected the password. OpenWatch will not retry automatically.",
                    password_rejected=True,
                )
            else:
                self._mark_login_failure(f"Arlo sign-in failed: {message}", password_rejected=False)
            _LOGGER.warning("Arlo login failed")
        finally:
            self._login_done.set()

    async def connect(self, credentials: dict[str, Any]) -> ConnectResult:
        if not self.dependency_available():
            return ConnectResult(ok=False, message=self.dependency_message(), extra={"tip": FRIEND_ACCOUNT_TIP})
        username = str(credentials.get("username") or "").strip()
        password = str(credentials.get("password") or "")
        if not username or not password:
            return ConnectResult(ok=False, message="Arlo email and password are required", extra={"tip": FRIEND_ACCOUNT_TIP})

        now = time.monotonic()
        if self._password_rejected:
            if self._last_login_attempt and now - self._last_login_attempt < LOGIN_BACKOFF_S:
                wait = int(LOGIN_BACKOFF_S - (now - self._last_login_attempt)) + 1
                return ConnectResult(
                    ok=False,
                    message=(
                        "Arlo rejected the password. OpenWatch will not retry automatically. "
                        f"Wait {wait}s, then try again yourself with the Friend account."
                    ),
                    extra={"tip": FRIEND_ACCOUNT_TIP},
                )
            # A later explicit sign-in from the Cameras page is allowed after backoff.
            self._password_rejected = False
        if self._login_thread and self._login_thread.is_alive():
            if self._pending_tfa and self._pending_tfa.waiting_for_code:
                return ConnectResult(
                    ok=False,
                    needs_2fa=True,
                    message="Arlo is waiting for the 2FA code from the same sign-in. Enter that code; do not start another login.",
                    extra={"tip": FRIEND_ACCOUNT_TIP},
                )
            return ConnectResult(ok=False, message="An Arlo sign-in is already in progress.", extra={"tip": FRIEND_ACCOUNT_TIP})
        if self._last_login_attempt and now - self._last_login_attempt < LOGIN_BACKOFF_S:
            wait = int(LOGIN_BACKOFF_S - (now - self._last_login_attempt)) + 1
            return ConnectResult(ok=False, message=f"Please wait {wait}s before another Arlo sign-in.", extra={"tip": FRIEND_ACCOUNT_TIP})

        tfa = InteractiveTfa()
        kwargs = self._login_kwargs(username, password, tfa, credentials)
        self._pending_tfa = tfa
        self._login_error = None
        self._login_done.clear()
        self._last_login_attempt = now
        self._login_thread = threading.Thread(target=self._run_login, args=(kwargs,), name="arlo-login", daemon=True)
        self._login_thread.start()

        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            if tfa.waiting_for_code:
                return ConnectResult(
                    ok=False,
                    needs_2fa=True,
                    message="Arlo sent a 2FA code. Enter the code from email or SMS to finish this same sign-in.",
                    extra={"tip": FRIEND_ACCOUNT_TIP},
                )
            if self._login_done.is_set():
                break
            await asyncio.sleep(0.1)

        if self._login_thread and self._login_thread.is_alive() and not self._login_done.is_set():
            return ConnectResult(
                ok=False,
                message="Arlo sign-in is still in progress. Wait for the 2FA prompt or the result; do not start another login.",
                extra={"tip": FRIEND_ACCOUNT_TIP},
            )
        if self._login_error or self._arlo is None:
            self._pending_tfa = None
            return ConnectResult(ok=False, message=self._login_error or "Arlo sign-in failed.", extra={"tip": FRIEND_ACCOUNT_TIP})

        self._pending_tfa = None
        devices = await self.discover()
        return ConnectResult(ok=True, message=f"Connected to Arlo ({len(devices)} cameras)", devices=devices, extra={"tip": FRIEND_ACCOUNT_TIP})

    async def submit_2fa(self, code: str) -> ConnectResult:
        tfa = self._pending_tfa
        if tfa is None or self._login_thread is None:
            return ConnectResult(ok=False, message="No Arlo 2FA challenge is pending. Start sign-in first.")
        if self._login_done.is_set() and (self._arlo is None or not getattr(self._arlo, "is_connected", False)):
            self._pending_tfa = None
            return ConnectResult(
                ok=False,
                needs_2fa=False,
                message=self._login_error
                or "This Arlo 2FA challenge already ended. Start Friend-account sign-in again to get a new code.",
                extra={"tip": FRIEND_ACCOUNT_TIP},
            )
        if tfa.timed_out or (self._login_thread and not self._login_thread.is_alive() and not tfa.waiting_for_code and self._arlo is None):
            self._pending_tfa = None
            return ConnectResult(
                ok=False,
                needs_2fa=False,
                message="The Arlo 2FA wait expired. Start Friend-account sign-in again to get a new code.",
                extra={"tip": FRIEND_ACCOUNT_TIP},
            )
        if not code.strip():
            return ConnectResult(ok=False, needs_2fa=True, message="Enter the 2FA code Arlo sent.")
        tfa.submit(code)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and not self._login_done.is_set():
            await asyncio.sleep(0.1)
        if not self._login_done.is_set():
            return ConnectResult(ok=False, needs_2fa=True, message="Timed out finishing Arlo 2FA. The original sign-in is still waiting; do not start a second login.")
        if self._login_error or self._arlo is None or not getattr(self._arlo, "is_connected", False):
            self._pending_tfa = None
            return ConnectResult(
                ok=False,
                needs_2fa=False,
                message=self._login_error or "Arlo rejected the 2FA code or the code expired. Start Friend-account sign-in again to get a new code.",
                extra={"tip": FRIEND_ACCOUNT_TIP},
            )
        self._pending_tfa = None
        devices = await self.discover()
        return ConnectResult(ok=True, message="Arlo 2FA accepted", devices=devices, extra={"tip": FRIEND_ACCOUNT_TIP})

    async def discover(self) -> list[DiscoveredCamera]:
        if self._arlo is None:
            return []
        devices: list[DiscoveredCamera] = []
        for cam in getattr(self._arlo, "cameras", []) or []:
            model = str(getattr(cam, "model_id", "") or "")
            name = str(getattr(cam, "name", "Arlo Camera"))
            device_id = str(getattr(cam, "device_id", name))
            info = self._model_info(model)
            battery = getattr(cam, "battery_level", None)
            signal = getattr(cam, "signal_strength", None)
            # pyaarlo signal_strength is 0-5, not a percent.
            signal_pct = int(signal) * 20 if isinstance(signal, (int, float)) and signal <= 5 else (
                int(signal) if isinstance(signal, (int, float)) else None
            )
            battery_powered = bool(getattr(cam, "has_batteries", info["battery"])) or info["battery"]
            devices.append(
                DiscoveredCamera(
                    external_id=device_id,
                    name=name,
                    model=model,
                    ptz_capable=False,  # pyaarlo 0.8.0.27 has no pan/tilt API
                    battery_powered=battery_powered,
                    battery_percent=int(battery) if isinstance(battery, (int, float)) else None,
                    signal_percent=signal_pct,
                    extra={
                        "device_id": device_id,
                        "model": model,
                        "recognised_by_pyaarlo": info["recognised"],
                        "ptz_supported_by_pyaarlo": False,
                    },
                )
            )
        return devices

    async def snapshot(self, camera: dict[str, Any]) -> bytes:
        device = self._device(camera)
        if device is None:
            raise RuntimeError("Arlo camera is not connected. Reconnect the Friend account.")
        if getattr(device, "is_unavailable", False):
            raise RuntimeError("This Arlo camera is offline.")
        if hasattr(device, "get_snapshot"):
            data = await asyncio.to_thread(device.get_snapshot, 20)
            if data:
                return bytes(data)
        cached = getattr(device, "last_image_from_cache", None)
        if cached:
            return bytes(cached)
        url = getattr(device, "last_image", None)
        if isinstance(url, str) and url.startswith("http"):
            import httpx

            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                return resp.content
        raise RuntimeError("No Arlo snapshot is available yet")

    async def start_live(self, camera: dict[str, Any]) -> dict[str, Any]:
        device = self._device(camera)
        if device is None:
            raise RuntimeError("Arlo camera is not connected")
        if getattr(device, "is_unavailable", False):
            raise RuntimeError("This Arlo camera is offline.")
        key = str(camera.get("id") or self._cfg(camera).get("external_id"))
        stream = None
        if hasattr(device, "get_stream"):
            stream = await asyncio.to_thread(device.get_stream)
        elif hasattr(device, "start_stream"):
            stream = await asyncio.to_thread(device.start_stream)
        if not stream:
            raise RuntimeError("Arlo did not return a live stream URL.")
        limit = BATTERY_STREAM_LIMIT_S if camera.get("battery_powered") else WIRED_STREAM_LIMIT_S
        self._streams[key] = str(stream)
        self._live_until[key] = time.monotonic() + limit
        return {
            "ok": True,
            "mode": "rtsp",
            "stream_url": stream,
            "battery_friendly": bool(camera.get("battery_powered")),
            "timeout_seconds": limit,
        }

    async def stop_live(self, camera: dict[str, Any]) -> None:
        device = self._device(camera)
        key = str(camera.get("id") or self._cfg(camera).get("external_id"))
        self._streams.pop(key, None)
        self._live_until.pop(key, None)
        if device is not None and hasattr(device, "stop_stream"):
            await asyncio.to_thread(device.stop_stream)

    async def stream_frames(self, camera: dict[str, Any]):
        key = str(camera.get("id") or self._cfg(camera).get("external_id"))
        try:
            await self.start_live(camera)
        except Exception:
            async for frame in super().stream_frames(camera):
                yield frame
            return
        try:
            while True:
                until = self._live_until.get(key)
                if until is not None and time.monotonic() > until:
                    break
                try:
                    yield await self.snapshot(camera)
                except Exception:
                    break
                await asyncio.sleep(0.4)
        finally:
            await self.stop_live(camera)

    async def ptz(self, camera: dict[str, Any], action: str, speed: float = 0.5) -> dict[str, Any]:
        raise RuntimeError(
            "pyaarlo 0.8.0.27 does not expose pan/tilt controls. "
            "VMC3083 pan/tilt cannot be driven from OpenWatch until the library supports it."
        )

    async def status(self, camera: dict[str, Any]) -> CameraStatus:
        if self._arlo is not None and not getattr(self._arlo, "is_connected", True):
            return CameraStatus(online=False, detail="Arlo session expired. Reconnect from Cameras.")
        device = self._device(camera)
        if device is None:
            return CameraStatus(online=False, detail="Arlo session not connected")
        battery = getattr(device, "battery_level", camera.get("battery_percent"))
        signal = getattr(device, "signal_strength", None)
        signal_pct = int(signal) * 20 if isinstance(signal, (int, float)) and signal <= 5 else camera.get("signal_percent")
        online = not bool(getattr(device, "is_unavailable", False))
        return CameraStatus(
            online=online,
            battery_percent=int(battery) if isinstance(battery, (int, float)) else None,
            signal_percent=int(signal_pct) if isinstance(signal_pct, (int, float)) else None,
            streaming=str(camera.get("id")) in self._streams,
            detail="Arlo",
        )

    async def restore_session(self, username: str) -> bool:
        """Reuse a saved pyaarlo session after restart. Does not retry a rejected password."""
        if not username or not self.dependency_available():
            return False
        session = Path(self._storage_dir()) / "session.pickle"
        if not session.exists():
            return False
        # Session restore still needs the password in pyaarlo; OpenWatch does not keep it.
        return False
