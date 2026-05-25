"""FastAPI Mini App: validate initData, JWT session, profile + commands."""
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from faker import Faker
import importlib

from core.config import (
    CHANNEL,
    SUPPORT_LINK,
    UPDATES_LINK,
    WEBAPP_TITLE,
    effective_token,
)
from db import (
    count_user_proxies,
    ensure_user,
    get_all_command_configs,
    get_all_user_ids,
    is_banned_db,
    get_user_proxy_rows,
    add_user_proxy,
    remove_user_proxy_by_id,
    user_has_proxy,
    sum_bot_check_stats,
)
from db.database import get_db
from services.http_bin import get_bin
from services.proxy_service import test_proxy
from utils.cc_generator import gencc
from webapp.auth import mint_jwt, verify_jwt
from webapp.tg_validate import validate_init_data

_ROOT = Path(__file__).resolve().parent
_STATIC = _ROOT / "static"


class BootstrapIn(BaseModel):
    initData: str = ""


class ProxyCheckIn(BaseModel):
    proxy: str = ""


class BinLoopIn(BaseModel):
    bins: list[str] = []


class FakeIn(BaseModel):
    country: str = "US"


class CheckerIn(BaseModel):
    command: str = ""
    mode: str = "single"
    cards: list[str] = []


class CcGenIn(BaseModel):
    bins: list[str] = []
    amount: int = 10


class ProxyAddIn(BaseModel):
    proxy: str = ""


class ProxyDelIn(BaseModel):
    id: int = 0


class FakeAdvIn(BaseModel):
    country: str = "US"
    fields: dict = {}


_FAKE_LOCALES = {
    "US": "en_US",
    "USA": "en_US",
    "UK": "en_GB",
    "GB": "en_GB",
    "IN": "en_IN",
    "CA": "en_CA",
    "AU": "en_AU",
    "DE": "de_DE",
    "FR": "fr_FR",
    "ES": "es_ES",
    "IT": "it_IT",
    "JP": "ja_JP",
    "BR": "pt_BR",
    "RU": "ru_RU",
    "NL": "nl_NL",
    "PL": "pl_PL",
    "TR": "tr_TR",
    "MX": "es_MX",
    "KR": "ko_KR",
    "CN": "zh_CN",
}


def _norm_status(raw: str) -> str:
    s = str(raw or "").strip().upper()
    if s in {"CHARGED", "VBV", "LIVE", "CCN", "DEAD", "ERROR"}:
        return s
    if s in {"APPROVED", "SUCCESS", "OK"}:
        return "LIVE"
    if s in {"DECLINED", "FAIL", "FAILED"}:
        return "DEAD"
    return "ERROR"


async def _run_check(name: str, cc: str, proxy: str | None = None) -> dict:
    mod = importlib.import_module(f"commands.{name}.api")
    fn = getattr(mod, "check", None)
    if not callable(fn):
        raise RuntimeError(f"commands.{name}.api.check missing")
    res = await fn(cc, proxy=proxy)
    if isinstance(res, dict):
        st = _norm_status(res.get("status"))
        msg = str(res.get("message", "") or "")
    else:
        st = "ERROR"
        msg = str(res)
    return {"status": st, "message": msg}


async def _user_row(uid: int) -> dict | None:
    await ensure_user(uid)
    conn = await get_db()
    c = await conn.execute(
        "SELECT user_id, username, first_name, credits, banned FROM users WHERE user_id = ?",
        (uid,),
    )
    r = await c.fetchone()
    return dict(r) if r else None


async def uid_from_auth(authorization: str | None) -> int:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="auth")
    t = authorization[7:].strip()
    uid = verify_jwt(t)
    if uid is None:
        raise HTTPException(status_code=401, detail="bad token")
    return uid


async def require_uid(authorization: str | None = Header(None)) -> int:
    return await uid_from_auth(authorization)


def create_app() -> FastAPI:
    app = FastAPI(title="specta-miniapp")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.on_event("startup")
    async def _boot():
        await get_db()

    @app.post("/api/bootstrap")
    async def bootstrap(body: BootstrapIn):
        raw = (body.initData or "").strip()
        if not raw:
            raise HTTPException(status_code=400, detail="missing initData")
        data = validate_init_data(raw, effective_token())
        if not data or not data.get("user"):
            raise HTTPException(status_code=401, detail="invalid initData")
        u = data["user"]
        uid = int(u["id"])
        if await is_banned_db(uid):
            raise HTTPException(status_code=403, detail="banned")
        await ensure_user(uid, u.get("username"), u.get("first_name"))
        token = mint_jwt(uid)
        row = await _user_row(uid)
        return {"token": token, "user": row, "tg": u}

    @app.get("/api/me")
    async def me(uid: int = Depends(require_uid)):
        if await is_banned_db(uid):
            raise HTTPException(status_code=403, detail="banned")
        row = await _user_row(uid)
        if not row:
            raise HTTPException(status_code=404, detail="user")
        proxies = await count_user_proxies(uid)
        return {**row, "proxy_count": proxies}

    @app.get("/api/commands")
    async def commands_list(_uid: int = Depends(require_uid)):
        cfgs = await get_all_command_configs()
        out = []
        for c in cfgs:
            if not c.get("enabled"):
                continue
            out.append(
                {
                    "name": c.get("name"),
                    "trigger": (c.get("trigger") or "").lstrip("/"),
                    "display_name": c.get("display_name") or c.get("name"),
                    "single": bool(c.get("single_enabled")),
                    "mass": bool(c.get("mass_enabled")),
                    "single_cost": c.get("single_cost"),
                    "mass_cost": c.get("mass_cost"),
                    "mass_limit": c.get("mass_limit"),
                }
            )
        return {"commands": out}

    @app.get("/api/bot-commands")
    async def bot_commands(_uid: int = Depends(require_uid)):
        cfgs = await get_all_command_configs()
        gates = []
        for c in cfgs:
            if not c.get("enabled"):
                continue
            trg = (c.get("trigger") or "").lstrip("/")
            gates.append(
                {
                    "key": trg,
                    "type": "checker",
                    "title": c.get("display_name") or c.get("name") or trg,
                    "desc": f"/{trg} checker",
                    "single": bool(c.get("single_enabled")),
                    "mass": bool(c.get("mass_enabled")),
                    "single_cost": c.get("single_cost"),
                    "mass_cost": c.get("mass_cost"),
                    "mass_limit": c.get("mass_limit"),
                }
            )
        tools = [
            {"key": "bin", "type": "tool", "title": "BIN Lookup", "desc": "/bin"},
            {"key": "proxy", "type": "tool", "title": "Proxy Checker", "desc": "/proxy"},
            {"key": "gen", "type": "tool", "title": "CC Generator", "desc": "/gen"},
            {"key": "fake", "type": "tool", "title": "Address Generator", "desc": "/fake"},
            {"key": "manage", "type": "tool", "title": "Manage Proxies", "desc": "/manage proxy"},
        ]
        return {"commands": gates + tools}

    @app.get("/api/stats")
    async def stats_pub(_uid: int = Depends(require_uid)):
        s = await sum_bot_check_stats()
        n = len(await get_all_user_ids(active_only=True))
        return {
            "bot_checks": s,
            "active_users": n,
            "support_link": SUPPORT_LINK,
            "updates_link": UPDATES_LINK,
            "channel": CHANNEL,
            "app_title": WEBAPP_TITLE,
        }

    @app.post("/api/tools/proxy-check")
    async def tool_proxy_check(body: ProxyCheckIn, _uid: int = Depends(require_uid)):
        p = (body.proxy or "").strip()
        if not p:
            raise HTTPException(status_code=400, detail="missing proxy")
        ok1, ip1, org1, spd1 = await test_proxy(p)
        if not ok1:
            return {"ok": False, "status": "dead"}
        ok2, ip2, _org2, _spd2 = await test_proxy(p)
        rotating = bool(ok2 and ip2 and ip1 != ip2)
        return {
            "ok": True,
            "status": "live",
            "type": "rotating" if rotating else "static",
            "ip": ip1 or "",
            "org": org1 or "",
            "speed": spd1,
        }

    @app.post("/api/tools/bin-loop")
    async def tool_bin_loop(body: BinLoopIn, _uid: int = Depends(require_uid)):
        src = body.bins or []
        out = []
        seen = set()
        for raw in src[:50]:
            b = "".join(c for c in str(raw) if c.isdigit())[:6]
            if len(b) < 6 or b in seen:
                continue
            seen.add(b)
            info = await get_bin(b)
            out.append(
                {
                    "bin": b,
                    "bank": (info or {}).get("bank", "Unknown"),
                    "brand": (info or {}).get("brand", "Unknown"),
                    "type": (info or {}).get("type", "Unknown"),
                    "country": (info or {}).get("country_name", "Unknown"),
                    "flag": (info or {}).get("country_flag", ""),
                }
            )
        return {"items": out}

    @app.post("/api/tools/fake-address")
    async def tool_fake_address(body: FakeIn, _uid: int = Depends(require_uid)):
        cc = (body.country or "US").strip().upper()
        loc = _FAKE_LOCALES.get(cc, "en_US")
        try:
            fake = Faker(loc)
        except Exception:
            fake = Faker("en_US")
        try:
            st = fake.state_abbr() if hasattr(fake, "state_abbr") else ""
        except Exception:
            st = ""
        if not st:
            st = (fake.state() or "")[:2]
        return {
            "country": cc,
            "name": fake.name(),
            "address": fake.street_address(),
            "city": fake.city(),
            "state": st,
            "zip": fake.zipcode(),
            "phone": fake.phone_number(),
            "email": fake.email(),
        }

    @app.post("/api/tools/checker")
    async def tool_checker(body: CheckerIn, uid: int = Depends(require_uid)):
        cc_list = [str(x).strip() for x in (body.cards or []) if str(x).strip()]
        if not cc_list:
            raise HTTPException(status_code=400, detail="missing cards")
        cmd = (body.command or "").strip().lower().lstrip("/")
        cfgs = await get_all_command_configs()
        cfg = next((c for c in cfgs if c.get("enabled") and (c.get("trigger") or "").strip().lower() == cmd), None)
        if not cfg:
            raise HTTPException(status_code=404, detail="command not found")
        mode = (body.mode or "single").strip().lower()
        if mode not in {"single", "mass"}:
            mode = "single"
        if mode == "single":
            if not cfg.get("single_enabled"):
                raise HTTPException(status_code=400, detail="single disabled")
            if len(cc_list) != 1:
                raise HTTPException(status_code=400, detail="single needs one card")
        else:
            if not cfg.get("mass_enabled"):
                raise HTTPException(status_code=400, detail="mass disabled")
            lim = int(cfg.get("mass_limit") or 50)
            cc_list = cc_list[:lim]
        out = []
        live = dead = charged = 0
        for cc in cc_list:
            r = await _run_check(cfg["name"], cc, proxy=None)
            s = r["status"]
            if s == "CHARGED":
                charged += 1
            elif s == "LIVE":
                live += 1
            elif s == "DEAD":
                dead += 1
            out.append({"card": cc, "status": s, "message": r["message"]})
        return {"command": cfg.get("trigger"), "mode": mode, "results": out, "summary": {"total": len(out), "charged": charged, "live": live, "dead": dead}}

    @app.post("/api/tools/cc-gen")
    async def tool_cc_gen(body: CcGenIn, _uid: int = Depends(require_uid)):
        bins = [str(x).strip() for x in (body.bins or []) if str(x).strip()]
        if not bins:
            raise HTTPException(status_code=400, detail="missing bins")
        amt = max(1, min(int(body.amount or 10), 500))
        out = []
        for b in bins[:50]:
            items = [gencc(b) for _ in range(amt)]
            out.append({"bin": b, "items": items})
        return {"amount": amt, "groups": out}

    @app.get("/api/tools/proxies")
    async def tool_proxies(uid: int = Depends(require_uid)):
        rows = await get_user_proxy_rows(uid)
        return {"items": rows}

    @app.post("/api/tools/proxies")
    async def tool_proxy_add(body: ProxyAddIn, uid: int = Depends(require_uid)):
        p = (body.proxy or "").strip()
        if not p:
            raise HTTPException(status_code=400, detail="missing proxy")
        if await user_has_proxy(uid, p):
            raise HTTPException(status_code=400, detail="Proxy already in your list. Use a different one.")
        ok = await add_user_proxy(uid, p)
        if not ok:
            raise HTTPException(status_code=400, detail="Could not add proxy")
        return {"ok": True}

    @app.delete("/api/tools/proxies")
    async def tool_proxy_del(body: ProxyDelIn, uid: int = Depends(require_uid)):
        if int(body.id or 0) <= 0:
            raise HTTPException(status_code=400, detail="missing id")
        await remove_user_proxy_by_id(uid, int(body.id))
        return {"ok": True}

    @app.get("/api/tools/proxies/export")
    async def tool_proxy_export(uid: int = Depends(require_uid)):
        rows = await get_user_proxy_rows(uid)
        return {"text": "\n".join(r["proxy"] for r in rows)}

    @app.post("/api/tools/fake-address-adv")
    async def tool_fake_address_adv(body: FakeAdvIn, _uid: int = Depends(require_uid)):
        cc = (body.country or "US").strip().upper()
        loc = _FAKE_LOCALES.get(cc, "en_US")
        fake = Faker(loc)
        fields = body.fields or {}
        out = {"country": cc}
        if fields.get("name", True):
            out["name"] = fake.name()
        if fields.get("email", True):
            out["email"] = fake.email()
        if fields.get("address", True):
            out["address"] = fake.street_address()
        if fields.get("city", True):
            out["city"] = fake.city()
        if fields.get("state", True):
            try:
                out["state"] = fake.state_abbr() if hasattr(fake, "state_abbr") else ""
            except Exception:
                out["state"] = ""
        if fields.get("zip", True):
            out["zip"] = fake.zipcode()
        if fields.get("phone", True):
            out["phone"] = fake.phone_number()
        return out

    @app.get("/health")
    async def health():
        return {"ok": True}

    if _STATIC.is_dir():
        app.mount(
            "/assets",
            StaticFiles(directory=str(_STATIC)),
            name="assets",
        )

        @app.get("/logo.png")
        async def logo_png():
            p1 = _ROOT.parent / "logo.png"
            p2 = _STATIC / "logo.png"
            if p1.is_file():
                return FileResponse(p1)
            if p2.is_file():
                return FileResponse(p2)
            raise HTTPException(404)

        @app.get("/")
        async def index():
            p = _STATIC / "index.html"
            if p.is_file():
                return FileResponse(p)
            raise HTTPException(404)

    return app


app = create_app()
