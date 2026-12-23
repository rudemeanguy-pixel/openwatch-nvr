from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SetupRequest(BaseModel):
    admin_username: str = Field(min_length=2, max_length=80)
    admin_password: str = Field(min_length=8, max_length=200)
    admin_display_name: str = "Admin"
    family_username: str | None = None
    family_password: str | None = None
    family_display_name: str | None = "Family"
    enable_demo: bool = True


class LoginRequest(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=8, max_length=200)
    role: str = "viewer"
    display_name: str = ""


class UserUpdate(BaseModel):
    display_name: str | None = None
    password: str | None = None
    role: str | None = None


class CameraCreate(BaseModel):
    name: str
    adapter_type: str
    model: str = ""
    location: str = ""
    ptz_capable: bool = False
    battery_powered: bool = False
    config: dict[str, Any] = Field(default_factory=dict)


class CameraUpdate(BaseModel):
    name: str | None = None
    location: str | None = None
    enabled: bool | None = None
    motion_enabled: bool | None = None
    alerts_enabled: bool | None = None


class PtzRequest(BaseModel):
    action: str
    speed: float = 0.6


class ArmRequest(BaseModel):
    mode: str


class SettingsUpdate(BaseModel):
    demo_enabled: bool | None = None
    retention_days: int | None = None
    max_storage_gb: float | None = None
    ntfy_enabled: bool | None = None
    ntfy_server: str | None = None
    ntfy_topic: str | None = None
    public_url: str | None = None
    schedule_enabled: bool | None = None
    schedule_json: dict[str, Any] | None = None


class ArloConnectRequest(BaseModel):
    username: str
    password: str
    tfa_source: str = "console"
    tfa_type: str = "email"
    totp_secret: str | None = None
    imap_host: str | None = None
    imap_username: str | None = None
    imap_password: str | None = None
    twofa_code: str | None = None


class RingConnectRequest(BaseModel):
    username: str = ""
    password: str = ""
    token: dict[str, Any] | None = None
    twofa_code: str | None = None


class TwoFaRequest(BaseModel):
    code: str


class RtspConnectRequest(BaseModel):
    name: str = "RTSP Camera"
    rtsp_url: str
    location: str = ""
    model: str = "ONVIF/RTSP"
    onvif_url: str = ""
    ptz_capable: bool = False


class DemoToggleRequest(BaseModel):
    enabled: bool


class DemoTriggerRequest(BaseModel):
    camera_id: int | None = None
    scenario: str = "person"


class EventOut(BaseModel):
    id: int
    camera_id: int
    camera_name: str
    started_at: datetime
    ended_at: datetime | None
    tag: str
    confidence: float
    duration_ms: int
    source: str
    notes: str
    thumbnail_url: str
    clip_url: str
    download_url: str
