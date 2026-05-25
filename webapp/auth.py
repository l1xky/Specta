import time

import jwt

from core.config import webapp_jwt_secret


def mint_jwt(uid: int, ttl_sec: int = 604800) -> str:
    now = int(time.time())
    return jwt.encode(
        {"sub": str(uid), "iat": now, "exp": now + ttl_sec},
        webapp_jwt_secret(),
        algorithm="HS256",
    )


def verify_jwt(token: str) -> int | None:
    try:
        p = jwt.decode(token, webapp_jwt_secret(), algorithms=["HS256"])
        return int(p["sub"])
    except Exception:
        return None
