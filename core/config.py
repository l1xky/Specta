"""Bot configuration — load from environment (.env supported)."""
import os
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv

    load_dotenv(_ROOT / ".env")
except ImportError:
    pass


def _env_int(name: str, default: int = 0) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def effective_token() -> str:
    return os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()


def token_for_bot() -> str:
    """Placeholder token so AsyncTeleBot can init before real token is validated."""
    t = effective_token()
    if t and ":" in t:
        return t
    return "000000000:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"


ADMIN_ID = _env_int("TELEGRAM_ADMIN_ID", 0)
CHANNEL = os.environ.get("TELEGRAM_CHANNEL", "@SpectaChecker").strip() or "@SpectaChecker"
SUPPORT_LINK = os.environ.get(
    "SUPPORT_LINK", f"https://t.me/{CHANNEL.lstrip('@')}"
).strip()
UPDATES_LINK = os.environ.get(
    "UPDATES_LINK", f"https://t.me/{CHANNEL.lstrip('@')}"
).strip()

GATES_NO_UPLOAD = os.environ.get("GATES_NO_UPLOAD", "").strip().lower() in (
    "1",
    "true",
    "yes",
)

_wen = os.environ.get("WEBAPP_ENABLED", "0").strip().lower()
WEBAPP_ENABLED = _wen in ("1", "true", "yes")
WEB_APP_URL = ""
WEBAPP_EMBED = False
if WEBAPP_ENABLED:
    WEB_APP_URL = os.environ.get("WEB_APP_URL", "").strip()
    if not WEB_APP_URL:
        _wf = _ROOT / "webapp_url.txt"
        if _wf.is_file():
            try:
                ln = _wf.read_text(encoding="utf-8").strip().splitlines()
                WEB_APP_URL = (ln[0].strip() if ln else "").strip()
            except OSError:
                WEB_APP_URL = ""
    _em = os.environ.get("WEBAPP_EMBED", "").strip().lower()
    WEBAPP_EMBED = _em not in ("0", "false", "no")
WEBAPP_HOST = os.environ.get("WEBAPP_HOST", "127.0.0.1").strip() or "127.0.0.1"
WEBAPP_PORT = _env_int("WEBAPP_PORT", 8090)
WEBAPP_TITLE = os.environ.get("WEBAPP_TITLE", "Specta").strip() or "Specta"


def webapp_jwt_secret() -> str:
    import hashlib

    env = os.environ.get("WEBAPP_JWT_SECRET", "").strip()
    if env:
        return env
    t = effective_token().encode()
    return hashlib.sha256(b"webapp:" + t).hexdigest()


PREM_F = "premium_users.txt"
BAN_F = "banned_users.txt"
PROXY_F = "proxies.txt"
REPORTS_DIR = "reports"
CONCURRENCY = max(1, _env_int("CONCURRENCY", 10))

os.makedirs(REPORTS_DIR, exist_ok=True)

USE_PREMIUM_EMOJI_HTML = os.environ.get("USE_PLAIN_EMOJI", "").strip().lower() not in (
    "1",
    "true",
    "yes",
)

PREMIUM_EMOJI = {
    "charged": "",
    "live": "",
    "dead": "",
    "vbv": "",
    "ccn": "",
    "error": "",
    "refresh": "",
    "chart": "",
    "zap": "",
    "timer": "",
    "clock": "",
    "eagle": "",
    "diamond": "",
    "user": "",
    "brand": "",
    "robot": "",
    "globe": "",
    "world": "",
    "pin": "",
    "folder": "",
    "target": "",
    "warn": "",
    "ban": "",
    "bell": "",
    "money": "",
    "bank": "",
    "mailbox": "",
    "rocket": "",
}


def validate_startup() -> list[str]:
    """Return list of missing required settings (empty = ok)."""
    missing = []
    if not effective_token() or ":" not in effective_token():
        missing.append("TELEGRAM_BOT_TOKEN")
    if not ADMIN_ID:
        missing.append("TELEGRAM_ADMIN_ID")
    return missing
