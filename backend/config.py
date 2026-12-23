from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="OPENWATCH_",
        env_file=".env",
        extra="ignore",
    )

    host: str = "0.0.0.0"
    port: int = 8787
    data_dir: Path = Path("./data")
    demo: bool = True
    public_url: str = ""
    ntfy_server: str = "https://ntfy.sh"
    ntfy_topic: str = ""
    testing: bool = False
    seed_events: bool = True
    jwt_hours: int = 24 * 14
    cookie_name: str = "openwatch_session"
    frontend_dist: Path = Path("./frontend/dist")
    cors_origins: str = ""
    arlo_direct: bool = False
    arlo_direct_bind: str = ""
    arlo_direct_port: int = 4000

    def cors_origin_list(self) -> list[str]:
        defaults = [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8787",
            "http://127.0.0.1:8787",
        ]
        extra = [item.strip().rstrip("/") for item in self.cors_origins.split(",") if item.strip()]
        seen: list[str] = []
        for origin in [*defaults, *extra]:
            if origin == "*":
                continue
            if origin not in seen:
                seen.append(origin)
        return seen

    @property
    def db_path(self) -> Path:
        return self.data_dir / "openwatch.db"

    @property
    def recordings_dir(self) -> Path:
        return self.data_dir / "recordings"

    @property
    def thumbnails_dir(self) -> Path:
        return self.data_dir / "thumbnails"

    @property
    def secrets_path(self) -> Path:
        return self.data_dir / ".secret"

    @property
    def credentials_path(self) -> Path:
        return self.data_dir / "credentials.enc"


@lru_cache
def get_config() -> AppConfig:
    cfg = AppConfig()
    cfg.data_dir = Path(cfg.data_dir).expanduser().resolve()
    cfg.frontend_dist = Path(cfg.frontend_dist).expanduser()
    if not cfg.frontend_dist.is_absolute():
        cfg.frontend_dist = (Path.cwd() / cfg.frontend_dist).resolve()
    return cfg


def reset_config_cache() -> None:
    get_config.cache_clear()
