import os
from dataclasses import dataclass, field
from pathlib import Path


def _flag(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        folder = Path(os.getenv("DATA_DIR", "storage"))
        folder.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{(folder / 'screener.db').as_posix()}"
    # Hosts hand out postgres://; SQLAlchemy needs the driver named.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=_database_url)
    secure_cookies: bool = field(default_factory=lambda: _flag("SECURE_COOKIES", False))
    allow_signup: bool = field(default_factory=lambda: _flag("ALLOW_SIGNUP", True))
    demo_hours: int = field(default_factory=lambda: int(os.getenv("DEMO_HOURS", "24")))
    session_days: int = field(default_factory=lambda: int(os.getenv("SESSION_DAYS", "14")))
    rate_limits: bool = field(default_factory=lambda: _flag("RATE_LIMITS", True))
    web_dir: Path = field(default_factory=lambda: Path(os.getenv("WEB_DIR", Path(__file__).parents[2] / "web" / "dist")))


MAX_JOBS = 50
MAX_CANDIDATES = 500  # per job; a rule change re-screens them all in one request
MAX_CANDIDATES_DEMO = 60
MAX_FILES = 20  # per request
