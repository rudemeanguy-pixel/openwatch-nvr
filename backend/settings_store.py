from __future__ import annotations

import json
import os
import secrets
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.orm import Session

from backend.config import get_config
from backend.models import Setting

DEFAULTS: dict[str, Any] = {
    "setup_complete": False,
    "demo_enabled": True,
    "arm_mode": "away",
    "retention_days": 14,
    "max_storage_gb": 50,
    "ntfy_enabled": False,
    "ntfy_server": "https://ntfy.sh",
    "ntfy_topic": "",
    "public_url": "",
    "family_share_token": "",
    "schedule_enabled": False,
    "schedule_json": json.dumps(
        {
            "away": [{"days": [0, 1, 2, 3, 4, 5, 6], "start": "22:00", "end": "06:00"}],
            "home": [{"days": [0, 1, 2, 3, 4], "start": "08:00", "end": "17:00"}],
        }
    ),
}


def _read_secret_file() -> str:
    cfg = get_config()
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(cfg.data_dir, 0o700)
    except OSError:
        pass
    path = cfg.secrets_path
    if path.exists():
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        return path.read_text(encoding="utf-8").strip()
    secret = secrets.token_urlsafe(48)
    path.write_text(secret, encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return secret


def get_secret() -> str:
    return _read_secret_file()


def _fernet() -> Fernet:
    import base64
    import hashlib

    key = base64.urlsafe_b64encode(hashlib.sha256(get_secret().encode("utf-8")).digest())
    return Fernet(key)


def get_setting(db: Session, key: str, default: Any = None) -> Any:
    row = db.get(Setting, key)
    if row is None:
        if key in DEFAULTS:
            return DEFAULTS[key]
        return default
    raw = row.value
    if raw in {"true", "false"}:
        return raw == "true"
    try:
        if raw.startswith("{") or raw.startswith("["):
            return json.loads(raw)
        if raw.isdigit() or (raw.startswith("-") and raw[1:].isdigit()):
            return int(raw)
    except (ValueError, json.JSONDecodeError):
        pass
    return raw


def set_setting(db: Session, key: str, value: Any) -> None:
    if isinstance(value, bool):
        stored = "true" if value else "false"
    elif isinstance(value, (dict, list)):
        stored = json.dumps(value)
    else:
        stored = str(value)
    row = db.get(Setting, key)
    if row is None:
        db.add(Setting(key=key, value=stored))
    else:
        row.value = stored


def ensure_defaults(db: Session) -> None:
    cfg = get_config()
    for key, value in DEFAULTS.items():
        if db.get(Setting, key) is None:
            set_setting(db, key, value)
    db.flush()
    if not get_setting(db, "family_share_token"):
        set_setting(db, "family_share_token", secrets.token_urlsafe(18))
    if cfg.public_url and not get_setting(db, "public_url"):
        set_setting(db, "public_url", cfg.public_url)
    if cfg.ntfy_topic and not get_setting(db, "ntfy_topic"):
        set_setting(db, "ntfy_topic", cfg.ntfy_topic)
        set_setting(db, "ntfy_enabled", True)
    if cfg.ntfy_server and db.get(Setting, "ntfy_server") is None:
        set_setting(db, "ntfy_server", cfg.ntfy_server)
    db.commit()


def all_settings(db: Session) -> dict[str, Any]:
    data = dict(DEFAULTS)
    for row in db.query(Setting).all():
        data[row.key] = get_setting(db, row.key)
    return data


def save_credentials(payload: dict[str, Any]) -> None:
    cfg = get_config()
    cfg.data_dir.mkdir(parents=True, exist_ok=True)
    token = _fernet().encrypt(json.dumps(payload).encode("utf-8"))
    cfg.credentials_path.write_bytes(token)
    try:
        os.chmod(cfg.credentials_path, 0o600)
    except OSError:
        pass


def load_credentials() -> dict[str, Any]:
    cfg = get_config()
    if not cfg.credentials_path.exists():
        return {}
    try:
        raw = _fernet().decrypt(cfg.credentials_path.read_bytes())
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else {}
    except (InvalidToken, json.JSONDecodeError, OSError):
        return {}
