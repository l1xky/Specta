"""Telegram WebApp initData validation (HMAC per Telegram docs)."""
import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl


def validate_init_data(init_data: str, bot_token: str, max_age_seconds: int = 86400) -> dict | None:
    if not init_data or not bot_token:
        return None
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    rh = pairs.pop("hash", None)
    if not rh:
        return None
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    sk = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    sig = hmac.new(sk, check.encode(), hashlib.sha256).hexdigest()
    if sig != rh:
        return None
    try:
        auth_date = int(pairs.get("auth_date") or 0)
    except ValueError:
        return None
    if auth_date and (time.time() - auth_date) > max_age_seconds:
        return None
    user = None
    if pairs.get("user"):
        try:
            user = json.loads(pairs["user"])
        except json.JSONDecodeError:
            return None
    return {
        "user": user,
        "auth_date": auth_date,
        "query_id": pairs.get("query_id"),
    }
