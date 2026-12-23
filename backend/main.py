from __future__ import annotations

import asyncio
import json
import os
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from adapters.arlo import FRIEND_ACCOUNT_TIP
from adapters.rtsp import validate_rtsp_url
from ai.detector import detector_backend
from backend.auth import (
    create_token,
    get_current_user,
    hash_password,
    optional_user,
    require_admin,
    verify_password,
)
from backend.config import get_config
from backend.db import get_db, init_db, session_scope
from backend.models import Camera, Event, User
from backend.recorder import camera_to_dict, record_event
from backend.runtime import bootstrap_runtime, runtime
from backend.schemas import (
    ArmRequest,
    ArloConnectRequest,
    CameraCreate,
    CameraUpdate,
    DemoToggleRequest,
    DemoTriggerRequest,
    LoginRequest,
    PtzRequest,
    RingConnectRequest,
    RtspConnectRequest,
    SettingsUpdate,
    SetupRequest,
    TwoFaRequest,
    UserCreate,
    UserUpdate,
)
from backend.settings_store import (
    all_settings,
    ensure_defaults,
    get_setting,
    load_credentials,
    save_credentials,
    set_setting,
)
from backend.storage import prune_storage, safe_media_path, storage_usage
from notifications.ntfy import send_ntfy_alert

APP_VERSION = "1.0.0"
_LOGIN_ATTEMPTS: dict[str, list[float]] = defaultdict(list)
_LOGIN_WINDOW_S = 300
_LOGIN_MAX_ATTEMPTS = 8


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _rate_limit_login(request: Request) -> None:
    if get_config().testing:
        return
    now = time.time()
    ip = _client_ip(request)
    recent = [stamp for stamp in _LOGIN_ATTEMPTS[ip] if now - stamp < _LOGIN_WINDOW_S]
    if len(recent) >= _LOGIN_MAX_ATTEMPTS:
        raise HTTPException(status_code=429, detail="Too many sign-in attempts. Wait a few minutes and try again.")
    recent.append(now)
    _LOGIN_ATTEMPTS[ip] = recent


def _validate_http_url(value: str, field: str) -> str:
    parsed = urlparse(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise HTTPException(status_code=400, detail=f"{field} must be an http:// or https:// address")
    if parsed.username or parsed.password:
        raise HTTPException(status_code=400, detail=f"{field} must not include a username or password")
    return value.strip()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    cfg = get_config()
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(cfg.data_dir, 0o700)
    except OSError:
        pass
    init_db()
    with session_scope() as db:
        ensure_defaults(db)
    bootstrap_runtime()
    if not cfg.testing:
        asyncio.create_task(runtime.seed_demo_events())
    runtime.start_background()
    yield
    from adapters.arlo_direct import HUB

    HUB.stop()
    await runtime.stop()


app = FastAPI(title="OpenWatch NVR", version=APP_VERSION, lifespan=lifespan)


class ExplicitCORSMiddleware(BaseHTTPMiddleware):
    """Allow only configured browser origins. Never open CORS to every site."""

    async def dispatch(self, request: Request, call_next):
        origin = request.headers.get("origin")
        allowed = bool(origin) and origin.rstrip("/") in get_config().cors_origin_list()
        if request.method == "OPTIONS" and origin:
            if not allowed:
                return Response(status_code=403)
            requested_headers = request.headers.get("access-control-request-headers", "Authorization, Content-Type")
            return Response(
                status_code=204,
                headers={
                    "Access-Control-Allow-Origin": origin,
                    "Access-Control-Allow-Credentials": "true",
                    "Access-Control-Allow-Methods": "GET, POST, PATCH, DELETE, OPTIONS",
                    "Access-Control-Allow-Headers": requested_headers,
                    "Access-Control-Max-Age": "600",
                    "Vary": "Origin",
                },
            )
        response = await call_next(request)
        if allowed and origin:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Vary"] = "Origin"
        return response


app.add_middleware(ExplicitCORSMiddleware)


def _set_session_cookie(response: Response, token: str, request: Request | None = None) -> None:
    cfg = get_config()
    forwarded = (request.headers.get("x-forwarded-proto") if request else "") or ""
    secure = bool(request and (request.url.scheme == "https" or forwarded == "https"))
    response.set_cookie(
        key=cfg.cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=secure,
        max_age=cfg.jwt_hours * 3600,
        path="/",
    )


def _user_out(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "display_name": user.display_name or user.username,
    }


def _camera_out(camera: Camera) -> dict[str, Any]:
    data = camera_to_dict(camera)
    data["snapshot_url"] = f"/api/cameras/{camera.id}/snapshot"
    data["stream_url"] = f"/api/cameras/{camera.id}/stream"
    return data


def _event_out(event: Event, camera_name: str) -> dict[str, Any]:
    return {
        "id": event.id,
        "camera_id": event.camera_id,
        "camera_name": camera_name,
        "started_at": event.started_at.isoformat() if event.started_at else None,
        "ended_at": event.ended_at.isoformat() if event.ended_at else None,
        "tag": event.tag,
        "confidence": event.confidence,
        "duration_ms": event.duration_ms,
        "source": event.source,
        "notes": event.notes,
        "thumbnail_url": f"/api/events/{event.id}/thumbnail",
        "clip_url": f"/api/events/{event.id}/clip",
        "download_url": f"/api/events/{event.id}/download",
    }


def _setup_complete(db: Session) -> bool:
    return bool(get_setting(db, "setup_complete", False)) and db.query(User).count() > 0


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "name": "OpenWatch NVR",
        "version": APP_VERSION,
        "detector": detector_backend(),
        "time": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/api/setup/status")
def setup_status(db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    return {
        "setup_complete": _setup_complete(db),
        "demo_available": True,
        "version": APP_VERSION,
    }


@app.post("/api/setup/complete")
def setup_complete(payload: SetupRequest, request: Request, response: Response, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    if _setup_complete(db):
        raise HTTPException(status_code=400, detail="OpenWatch is already set up")
    if payload.family_username and not payload.family_password:
        raise HTTPException(status_code=400, detail="Family viewer password is required when creating that account")
    if payload.family_password and len(payload.family_password) < 8:
        raise HTTPException(status_code=400, detail="Family viewer password must be at least 8 characters")

    admin = User(
        username=payload.admin_username.strip(),
        password_hash=hash_password(payload.admin_password),
        role="admin",
        display_name=payload.admin_display_name.strip() or payload.admin_username,
    )
    db.add(admin)
    if payload.family_username and payload.family_password:
        db.add(
            User(
                username=payload.family_username.strip(),
                password_hash=hash_password(payload.family_password),
                role="viewer",
                display_name=(payload.family_display_name or payload.family_username).strip(),
            )
        )
    set_setting(db, "setup_complete", True)
    set_setting(db, "demo_enabled", payload.enable_demo)
    db.commit()
    db.refresh(admin)
    if payload.enable_demo:
        runtime.ensure_demo_cameras(db)
    else:
        runtime.disable_demo_cameras(db)
    token = create_token(admin)
    _set_session_cookie(response, token, request)
    return {"ok": True, "token": token, "user": _user_out(admin)}


@app.post("/api/auth/login")
def login(payload: LoginRequest, request: Request, response: Response, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    _rate_limit_login(request)
    if not _setup_complete(db):
        raise HTTPException(status_code=409, detail="Finish first-run setup before signing in")
    user = db.query(User).filter(User.username == payload.username.strip()).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_token(user)
    _set_session_cookie(response, token, request)
    return {"ok": True, "token": token, "user": _user_out(user)}


@app.post("/api/auth/logout")
def logout(response: Response) -> dict[str, Any]:
    response.delete_cookie(get_config().cookie_name, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
def me(user: Annotated[User, Depends(get_current_user)]) -> dict[str, Any]:
    return _user_out(user)


@app.get("/api/auth/session")
def session(user: Annotated[User | None, Depends(optional_user)]) -> dict[str, Any]:
    return {"user": _user_out(user) if user else None}


@app.get("/api/cameras")
def list_cameras(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    include_disabled: bool = False,
) -> list[dict[str, Any]]:
    query = db.query(Camera).order_by(Camera.id.asc())
    if user.role != "admin" or not include_disabled:
        query = query.filter(Camera.enabled.is_(True))
    return [_camera_out(c) for c in query.all()]


@app.post("/api/cameras")
def create_camera(
    payload: CameraCreate,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    if payload.adapter_type not in {"demo", "arlo", "arlo_direct", "ring", "rtsp"}:
        raise HTTPException(status_code=400, detail="Unknown adapter type")
    config = dict(payload.config)
    if payload.adapter_type == "rtsp":
        try:
            config["rtsp_url"] = validate_rtsp_url(str(config.get("rtsp_url") or ""))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    camera = Camera(
        name=payload.name,
        adapter_type=payload.adapter_type,
        model=payload.model,
        location=payload.location,
        ptz_capable=payload.ptz_capable,
        battery_powered=payload.battery_powered,
        config_json=json.dumps(config),
    )
    db.add(camera)
    db.commit()
    db.refresh(camera)
    return _camera_out(camera)


@app.get("/api/cameras/{camera_id}")
def get_camera(
    camera_id: int,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")
    return _camera_out(camera)


@app.patch("/api/cameras/{camera_id}")
def update_camera(
    camera_id: int,
    payload: CameraUpdate,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")
    for field in ("name", "location", "enabled", "motion_enabled", "alerts_enabled"):
        value = getattr(payload, field)
        if value is not None:
            setattr(camera, field, value)
    db.commit()
    db.refresh(camera)
    return _camera_out(camera)


@app.delete("/api/cameras/{camera_id}")
def delete_camera(
    camera_id: int,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")
    db.delete(camera)
    db.commit()
    return {"ok": True}


@app.get("/api/cameras/{camera_id}/snapshot")
async def camera_snapshot(
    camera_id: int,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    camera = db.get(Camera, camera_id)
    if camera is None or not camera.enabled:
        raise HTTPException(status_code=404, detail="Camera not found")
    try:
        jpeg = await runtime.adapter_for(camera.adapter_type).snapshot(camera_to_dict(camera))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return Response(content=jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.get("/api/cameras/{camera_id}/stream")
async def camera_stream(
    camera_id: int,
    request: Request,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> StreamingResponse:
    camera = db.get(Camera, camera_id)
    if camera is None or not camera.enabled:
        raise HTTPException(status_code=404, detail="Camera not found")
    adapter = runtime.adapter_for(camera.adapter_type)
    cam = camera_to_dict(camera)
    await adapter.start_live(cam)

    async def frames():
        try:
            async for jpeg in adapter.stream_frames(cam):
                if await request.is_disconnected():
                    break
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
        finally:
            await adapter.stop_live(cam)

    return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")


@app.post("/api/cameras/{camera_id}/live/start")
async def start_live(
    camera_id: int,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")
    return await runtime.adapter_for(camera.adapter_type).start_live(camera_to_dict(camera))


@app.post("/api/cameras/{camera_id}/live/stop")
async def stop_live(
    camera_id: int,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")
    await runtime.adapter_for(camera.adapter_type).stop_live(camera_to_dict(camera))
    return {"ok": True}


@app.post("/api/cameras/{camera_id}/ptz")
async def camera_ptz(
    camera_id: int,
    payload: PtzRequest,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")
    if not camera.ptz_capable:
        raise HTTPException(status_code=400, detail="This camera does not support pan/tilt")
    try:
        result = await runtime.adapter_for(camera.adapter_type).ptz(camera_to_dict(camera), payload.action, payload.speed)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, **result}


@app.post("/api/cameras/{camera_id}/record")
async def manual_record(
    camera_id: int,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")
    event = await record_event(db, runtime, camera, source="manual", scenario=None, seconds=3.0, notify=False)
    return _event_out(event, camera.name)


@app.get("/api/events")
def list_events(
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    tag: str | None = None,
    camera_id: int | None = None,
    date: str | None = None,
    q: str | None = None,
    limit: int = Query(default=80, le=200),
) -> list[dict[str, Any]]:
    query = db.query(Event, Camera).join(Camera, Event.camera_id == Camera.id)
    if tag and tag != "all":
        query = query.filter(Event.tag == tag)
    if camera_id:
        query = query.filter(Event.camera_id == camera_id)
    if date:
        query = query.filter(Event.started_at >= f"{date} 00:00:00", Event.started_at <= f"{date} 23:59:59")
    if q:
        like = f"%{q}%"
        query = query.filter((Camera.name.ilike(like)) | (Event.tag.ilike(like)) | (Camera.location.ilike(like)))
    rows = query.order_by(Event.started_at.desc()).limit(limit).all()
    return [_event_out(event, camera.name) for event, camera in rows]


@app.get("/api/events/{event_id}")
def get_event(
    event_id: int,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    camera = db.get(Camera, event.camera_id)
    return _event_out(event, camera.name if camera else "Camera")


def _serve_event_file(event_id: int, db: Session, kind: str, download: bool = False) -> FileResponse:
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    cfg = get_config()
    try:
        if kind == "thumb":
            path = safe_media_path(event.thumbnail_path, cfg.thumbnails_dir)
            return FileResponse(path, media_type="image/jpeg")
        path = safe_media_path(event.clip_path, cfg.recordings_dir)
        headers = {}
        if download:
            headers["Content-Disposition"] = f'attachment; filename="openwatch-event-{event.id}.mp4"'
        return FileResponse(path, media_type="video/mp4", headers=headers)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail="Media file missing") from exc


@app.get("/api/events/{event_id}/thumbnail")
def event_thumbnail(
    event_id: int,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    return _serve_event_file(event_id, db, "thumb")


@app.get("/api/events/{event_id}/clip")
def event_clip(
    event_id: int,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    return _serve_event_file(event_id, db, "clip")


@app.get("/api/events/{event_id}/download")
def event_download(
    event_id: int,
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    return _serve_event_file(event_id, db, "clip", download=True)


@app.delete("/api/events/{event_id}")
def delete_event(
    event_id: int,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    for stored in (event.clip_path, event.thumbnail_path):
        if stored:
            Path(stored).unlink(missing_ok=True)
    db.delete(event)
    db.commit()
    return {"ok": True}


@app.get("/api/system/arm")
def get_arm(
    _user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    return {"mode": get_setting(db, "arm_mode", "away")}


@app.post("/api/system/arm")
def set_arm(
    payload: ArmRequest,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    if payload.mode not in {"away", "home", "disarmed"}:
        raise HTTPException(status_code=400, detail="Mode must be away, home, or disarmed")
    set_setting(db, "arm_mode", payload.mode)
    db.commit()
    return {"mode": payload.mode}


@app.get("/api/settings")
def read_settings(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    data = all_settings(db)
    data["storage"] = storage_usage()
    data["detector"] = detector_backend()
    data["bridges"] = {
        "arlo": {
            **runtime.bridge_status["arlo"],
            "dependency_available": runtime.adapter_for("arlo").dependency_available(),
            "dependency_message": runtime.adapter_for("arlo").dependency_message(),
            "tip": FRIEND_ACCOUNT_TIP,
        },
        "ring": {
            **runtime.bridge_status["ring"],
            "dependency_available": runtime.adapter_for("ring").dependency_available(),
            "dependency_message": runtime.adapter_for("ring").dependency_message(),
        },
    }
    if user.role != "admin":
        data.pop("family_share_token", None)
    return data


@app.patch("/api/settings")
async def update_settings(
    payload: SettingsUpdate,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    mapping = payload.model_dump(exclude_unset=True)
    if mapping.get("ntfy_server"):
        mapping["ntfy_server"] = _validate_http_url(str(mapping["ntfy_server"]), "ntfy server")
    if mapping.get("public_url"):
        mapping["public_url"] = _validate_http_url(str(mapping["public_url"]), "public URL")
    for key, value in mapping.items():
        set_setting(db, key, value)
    db.commit()
    if payload.demo_enabled is True:
        runtime.ensure_demo_cameras(db)
    elif payload.demo_enabled is False:
        runtime.disable_demo_cameras(db)
    return all_settings(db)


@app.post("/api/settings/prune")
def prune_now(
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    return prune_storage(db)


@app.get("/api/users")
def list_users(
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict[str, Any]]:
    return [_user_out(u) for u in db.query(User).order_by(User.id.asc()).all()]


@app.post("/api/users")
def create_user(
    payload: UserCreate,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    if payload.role not in {"admin", "viewer"}:
        raise HTTPException(status_code=400, detail="Role must be admin or viewer")
    if db.query(User).filter(User.username == payload.username.strip()).first():
        raise HTTPException(status_code=400, detail="Username already exists")
    user = User(
        username=payload.username.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        display_name=payload.display_name or payload.username,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _user_out(user)


@app.patch("/api/users/{user_id}")
def update_user(
    user_id: int,
    payload: UserUpdate,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if payload.display_name is not None:
        user.display_name = payload.display_name
    if payload.role is not None:
        if payload.role not in {"admin", "viewer"}:
            raise HTTPException(status_code=400, detail="Role must be admin or viewer")
        user.role = payload.role
    if payload.password:
        if len(payload.password) < 8:
            raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
        user.password_hash = hash_password(payload.password)
    db.commit()
    db.refresh(user)
    return _user_out(user)


@app.delete("/api/users/{user_id}")
def delete_user(
    user_id: int,
    admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    if admin.id == user_id:
        raise HTTPException(status_code=400, detail="You cannot delete the account you are signed in with")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    db.delete(user)
    db.commit()
    return {"ok": True}


def _persist_bridge(kind: str, credentials: dict[str, Any], extra: dict[str, Any] | None = None) -> None:
    store = load_credentials()
    store[kind] = {**credentials, **(extra or {})}
    # Never keep raw passwords in the status payload; encrypted store is local-only.
    save_credentials(store)


def _import_discovered(db: Session, adapter_type: str, devices: list[Any]) -> list[dict[str, Any]]:
    imported = []
    existing = {
        json.loads(c.config_json or "{}").get("external_id"): c
        for c in db.query(Camera).filter(Camera.adapter_type == adapter_type).all()
    }
    for device in devices:
        config = {"external_id": device.external_id, **device.extra}
        if device.external_id in existing:
            cam = existing[device.external_id]
            cam.name = device.name
            cam.model = device.model
            cam.battery_percent = device.battery_percent
            cam.signal_percent = device.signal_percent
            cam.online = True
            cam.enabled = True
        else:
            cam = Camera(
                name=device.name,
                adapter_type=adapter_type,
                model=device.model,
                location=device.location,
                ptz_capable=device.ptz_capable,
                battery_powered=device.battery_powered,
                battery_percent=device.battery_percent,
                signal_percent=device.signal_percent,
                config_json=json.dumps(config),
            )
            db.add(cam)
        db.commit()
        db.refresh(cam)
        imported.append(_camera_out(cam))
    return imported


@app.post("/api/bridges/arlo/connect")
async def arlo_connect(
    payload: ArloConnectRequest,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    result = await runtime.adapter_for("arlo").connect(payload.model_dump())
    runtime.bridge_status["arlo"] = {"connected": result.ok, "message": result.message, "needs_2fa": result.needs_2fa}
    cameras = []
    if result.ok:
        _persist_bridge("arlo", {"username": payload.username, "tfa_source": payload.tfa_source})
        cameras = _import_discovered(db, "arlo", result.devices)
    return {
        "ok": result.ok,
        "needs_2fa": result.needs_2fa,
        "message": result.message,
        "tip": FRIEND_ACCOUNT_TIP,
        "cameras": cameras,
        "dependency_available": runtime.adapter_for("arlo").dependency_available(),
    }


@app.post("/api/bridges/arlo/2fa")
async def arlo_2fa(
    payload: TwoFaRequest,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    result = await runtime.adapter_for("arlo").submit_2fa(payload.code)
    runtime.bridge_status["arlo"] = {"connected": result.ok, "message": result.message, "needs_2fa": result.needs_2fa}
    cameras = _import_discovered(db, "arlo", result.devices) if result.ok else []
    return {
        "ok": result.ok,
        "needs_2fa": result.needs_2fa,
        "message": result.message,
        "cameras": cameras,
        "tip": FRIEND_ACCOUNT_TIP,
    }


@app.post("/api/bridges/ring/connect")
async def ring_connect(
    payload: RingConnectRequest,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    result = await runtime.adapter_for("ring").connect(payload.model_dump())
    runtime.bridge_status["ring"] = {"connected": result.ok, "message": result.message, "needs_2fa": result.needs_2fa}
    cameras = []
    if result.ok:
        extra = {"token": result.extra.get("token")} if result.extra.get("token") else {}
        _persist_bridge("ring", {"username": payload.username}, extra)
        cameras = _import_discovered(db, "ring", result.devices)
    return {
        "ok": result.ok,
        "needs_2fa": result.needs_2fa,
        "message": result.message,
        "cameras": cameras,
        "dependency_available": runtime.adapter_for("ring").dependency_available(),
    }


@app.post("/api/bridges/ring/2fa")
async def ring_2fa(
    payload: TwoFaRequest,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    result = await runtime.adapter_for("ring").submit_2fa(payload.code)
    runtime.bridge_status["ring"] = {"connected": result.ok, "message": result.message, "needs_2fa": result.needs_2fa}
    cameras = _import_discovered(db, "ring", result.devices) if result.ok else []
    return {"ok": result.ok, "needs_2fa": result.needs_2fa, "message": result.message, "cameras": cameras}


@app.post("/api/bridges/rtsp/connect")
async def rtsp_connect(
    payload: RtspConnectRequest,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    result = await runtime.adapter_for("rtsp").connect(payload.model_dump())
    if not result.ok:
        raise HTTPException(status_code=400, detail=result.message)
    cameras = _import_discovered(db, "rtsp", result.devices)
    return {"ok": True, "message": result.message, "cameras": cameras}


@app.get("/api/bridges/status")
def bridges_status(_admin: Annotated[User, Depends(require_admin)]) -> dict[str, Any]:
    return {
        "arlo": {
            **runtime.bridge_status["arlo"],
            "dependency_available": runtime.adapter_for("arlo").dependency_available(),
            "dependency_message": runtime.adapter_for("arlo").dependency_message(),
            "tip": FRIEND_ACCOUNT_TIP,
        },
        "ring": {
            **runtime.bridge_status["ring"],
            "dependency_available": runtime.adapter_for("ring").dependency_available(),
            "dependency_message": runtime.adapter_for("ring").dependency_message(),
        },
        "rtsp": {"available": True, "message": "Any rtsp:// or rtsps:// camera"},
        "demo": {"available": True},
        "arlo_direct": arlo_direct_status(),
    }


def arlo_direct_status() -> dict[str, Any]:
    from adapters.arlo_direct import HUB

    cfg = get_config()
    cameras = HUB.list_cameras()
    state = "off"
    if cfg.arlo_direct:
        state = HUB.state if HUB.state != "stopped" else "waiting"
        if any(item["state"] == "unsupported" for item in cameras) and not any(item["state"] in {"registered", "streaming"} for item in cameras):
            state = "unsupported"
        elif any(item["state"] == "streaming" for item in cameras):
            state = "streaming"
        elif cameras:
            state = "registered"
    return {
        "enabled": bool(cfg.arlo_direct),
        "state": state,
        "bind": cfg.arlo_direct_bind,
        "port": cfg.arlo_direct_port,
        "cameras": cameras,
        "message": runtime.adapter_for("arlo_direct").dependency_message(),
        "last_error": HUB.last_error,
    }


@app.get("/api/bridges/arlo-direct/status")
def arlo_direct_bridge_status(_admin: Annotated[User, Depends(require_admin)]) -> dict[str, Any]:
    return arlo_direct_status()


@app.post("/api/demo/toggle")
def demo_toggle(
    payload: DemoToggleRequest,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    set_setting(db, "demo_enabled", payload.enabled)
    db.commit()
    if payload.enabled:
        cameras = runtime.ensure_demo_cameras(db)
    else:
        runtime.disable_demo_cameras(db)
        cameras = []
    return {"ok": True, "enabled": payload.enabled, "cameras": [_camera_out(c) for c in cameras]}


@app.post("/api/demo/trigger")
async def demo_trigger(
    payload: DemoTriggerRequest,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    query = db.query(Camera).filter(Camera.adapter_type == "demo", Camera.enabled.is_(True))
    camera = db.get(Camera, payload.camera_id) if payload.camera_id else query.first()
    if camera is None:
        raise HTTPException(status_code=404, detail="No demo camera available")
    event = await record_event(db, runtime, camera, source="demo", scenario=payload.scenario, seconds=2.5, notify=True)
    return _event_out(event, camera.name)


@app.get("/api/remote/status")
def remote_status(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    request: Request,
) -> dict[str, Any]:
    public_url = str(get_setting(db, "public_url", "") or "")
    share = str(get_setting(db, "family_share_token", "") or "")
    origin = str(request.base_url).rstrip("/")
    family_link = public_url or origin
    if user.role == "admin" and share:
        family_link = f"{family_link}/login?share={share}"
    return {
        "public_url": public_url,
        "local_url": origin,
        "family_share_link": family_link if user.role == "admin" else (public_url or origin),
        "cloudflared_hint": "cloudflared tunnel --url http://127.0.0.1:8787",
        "ntfy": {
            "enabled": bool(get_setting(db, "ntfy_enabled", False)),
            "server": get_setting(db, "ntfy_server", "https://ntfy.sh"),
            "topic": get_setting(db, "ntfy_topic", "") if user.role == "admin" else "",
        },
    }


@app.post("/api/notifications/test")
async def test_notification(
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    topic = str(get_setting(db, "ntfy_topic", "") or "")
    if not topic:
        raise HTTPException(status_code=400, detail="Set an ntfy topic first")
    result = await send_ntfy_alert(
        server=str(get_setting(db, "ntfy_server", "https://ntfy.sh")),
        topic=topic,
        title="OpenWatch NVR",
        message="Test alert from your farm NVR. If you can read this, phone notifications are working.",
        click_url=str(get_setting(db, "public_url", "") or ""),
        tags="white_check_mark",
    )
    if not result.get("ok"):
        raise HTTPException(status_code=502, detail=result.get("error") or "ntfy send failed")
    return result


# Frontend SPA
_cfg = get_config()
if _cfg.frontend_dist.exists():
    assets = _cfg.frontend_dist / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        candidate = _cfg.frontend_dist / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(candidate)
        index = _cfg.frontend_dist / "index.html"
        if index.exists():
            return FileResponse(index)
        return JSONResponse({"detail": "Frontend build missing"}, status_code=404)
else:

    @app.get("/")
    def root_placeholder() -> dict[str, Any]:
        return {
            "name": "OpenWatch NVR",
            "version": APP_VERSION,
            "detail": "API is running. Build the frontend with: cd frontend && npm install && npm run build",
        }
