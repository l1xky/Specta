"""Generic single/mass check runner for any commands.<name>.api.check."""
import asyncio
import importlib
import inspect
import json
import sys
import time
from pathlib import Path

from core import state
from core.config import ADMIN_ID, CONCURRENCY
from db import (
    bump_command_check_stats,
    deduct_credits,
    ensure_user,
    get_eye_group,
    get_user_credits,
    inc_eye_forward_count,
    increment_command_usage,
    is_admin as db_is_admin,
    log_usage,
)
from utils.formatters import done_summary_html, make_msg, make_stats_msg
from services.http_bin import get_bin
from utils.premium_emojis import pe
from services.proxy_service import get_proxy_url_async_for_user
from services.reports import save_result, send_report_files
from utils.bin_norm import bin6_from_cc_line
from utils.keyboard_helpers import stop_mass_kb
from utils.utils_helpers import html_esc


def _gateway_label(config: dict) -> str:
    return (config.get("display_name") or "").strip() or config["name"].replace("_", " ").title()


def _is_prepaid_bin(info: dict) -> bool:
    if not isinstance(info, dict):
        return False
    t = str(info.get("type", "") or "").strip().lower()
    if "prepaid" in t:
        return True
    p = info.get("prepaid")
    if isinstance(p, bool):
        return p
    if isinstance(p, str):
        return p.strip().lower() in {"true", "yes", "1", "prepaid"}
    if isinstance(p, (int, float)):
        return int(p) == 1
    return False


def invalidate_api_module(name: str):
    key = f"commands.{name}.api"
    if key in sys.modules:
        del sys.modules[key]


def _normalize_status(result: dict) -> tuple[str, str]:
    raw = result.get("status", "error")
    s = str(raw).strip().upper()
    msg = str(result.get("message", "") or "")
    if s in ("CHARGED", "VBV", "LIVE", "CCN", "DEAD", "ERROR"):
        return s, msg
    if s in ("APPROVED", "SUCCESS", "OK"):
        return "LIVE", msg
    if s in ("DECLINED", "FAIL", "FAILED"):
        return "DEAD", msg
    return "ERROR", msg or str(result)


def _load_check(name: str):
    mod = importlib.import_module(f"commands.{name}.api")
    if not hasattr(mod, "check") or not callable(mod.check):
        raise RuntimeError(f"commands.{name}.api must define async def check(card, proxy=None)")
    return mod.check


def cmd_requires_user_proxy(name: str, cfg: dict = None) -> bool:
    """User must have /add proxy if config.requires_proxy or api.check has required proxy param."""
    if cfg is not None and cfg.get("requires_proxy"):
        return True
    try:
        mod = importlib.import_module(f"commands.{name}.api")
        fn = getattr(mod, "check", None)
        if not callable(fn):
            return False
        p = inspect.signature(fn).parameters.get("proxy")
        if p is None:
            return False
        if p.default is not inspect.Parameter.empty:
            return False
        return True
    except Exception:
        return False


def _load_resp_map(name: str) -> dict:
    p = Path("commands") / name / "responses.json"
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"live": [], "charged": []}
    if not isinstance(raw, dict):
        return {"live": [], "charged": []}
    live = raw.get("live", [])
    charged = raw.get("charged", [])
    if isinstance(live, str):
        live = [live]
    if isinstance(charged, str):
        charged = [charged]
    if not isinstance(live, list):
        live = []
    if not isinstance(charged, list):
        charged = []
    return {
        "live": [str(x).strip() for x in live if str(x).strip()],
        "charged": [str(x).strip() for x in charged if str(x).strip()],
    }


def _status_from_map(name: str, msg: str) -> str | None:
    t = str(msg or "").strip().lower()
    if not t:
        return None
    m = _load_resp_map(name)
    for pat in m["charged"]:
        if pat.lower() in t:
            return "CHARGED"
    for pat in m["live"]:
        if pat.lower() in t:
            return "LIVE"
    return None


def _is_error_msg(msg: str) -> bool:
    return "error" in str(msg or "").lower()


async def _eye_forward(bot, src_msg, sent_msg, status: str):
    if status not in ("CHARGED", "LIVE", "VBV"):
        return
    try:
        grp = await get_eye_group()
        if not grp or not grp.get("chat_id"):
            return
        await bot.copy_message(
            grp["chat_id"],
            sent_msg.chat.id,
            sent_msg.message_id,
        )
        await inc_eye_forward_count()
    except Exception:
        pass


async def run_single(bot, msg, config: dict):
    uid = str(msg.from_user.id)
    trigger = (config["trigger"] or "").strip().lstrip("/")
    name = config["name"]
    single_cost = int(config["single_cost"] or 0)
    rate_limit = int(config.get("rate_limit_seconds") or 0)
    gw = _gateway_label(config)

    await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
    is_admin = await db_is_admin(msg.from_user.id, admin_id=ADMIN_ID)
    if not is_admin:
        balance = await get_user_credits(msg.from_user.id)
        if balance < single_cost:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} <b>Insufficient credits</b>\n'
                f'Need <code>{single_cost}</code> · You have <code>{balance}</code>\n'
                f'Use /credits or /buy',
                disable_web_page_preview=True,
            )
            return

    if state.processing.get(uid):
        await bot.reply_to(
            msg,
            f'{pe("refresh", "")} <b>Already processing</b>',
            disable_web_page_preview=True,
        )
        return

    if rate_limit > 0:
        key = (uid, trigger)
        now = time.time()
        if key in state.last_check_cmd and (now - state.last_check_cmd[key]) < rate_limit:
            wait = rate_limit - int(now - state.last_check_cmd[key])
            await bot.reply_to(
                msg,
                f'{pe("timer", "")} <b>Cooldown</b> {wait}s',
                disable_web_page_preview=True,
            )
            return
        state.last_check_cmd[key] = now

    try:
        cc = msg.text.split(maxsplit=1)[1].strip()
    except Exception:
        await bot.reply_to(
            msg,
            f'{pe("error", "")} <code>/{html_esc(trigger)} cc|mm|yy|cvv</code>',
            disable_web_page_preview=True,
        )
        return
    if len(cc.split("|")) != 4:
        await bot.reply_to(
            msg,
            f'{pe("error", "")} <code>/{html_esc(trigger)} cc|mm|yy|cvv</code>',
            disable_web_page_preview=True,
        )
        return

    from db import count_user_proxies
    need_px = cmd_requires_user_proxy(name, config)
    if need_px and await count_user_proxies(msg.from_user.id) == 0:
        await bot.reply_to(
            msg,
            f'{pe("globe", "")} <b>No proxies</b>\nAdd your proxies first: <code>/add proxy</code> <code>ip:port</code> or reply to a .txt file with <code>/add proxy</code>',
            disable_web_page_preview=True,
        )
        return

    check_fn = _load_check(name)
    state.processing[uid] = True
    st = await bot.reply_to(
        msg,
        f'{pe("refresh", "")} <b>Checking</b>…',
        disable_web_page_preview=True,
    )
    b6 = bin6_from_cc_line(cc)
    if b6 and b6 in state.banned_bins:
        try:
            await bot.delete_message(msg.chat.id, st.message_id)
        except Exception:
            pass
        await bot.reply_to(
            msg,
            f'{pe("ban", "")} <b>Blocked</b> this BIN is banned by admin',
            disable_web_page_preview=True,
        )
        state.processing[uid] = False
        return
    bin_info = await get_bin(cc.split("|")[0])
    if _is_prepaid_bin(bin_info):
        try:
            await bot.delete_message(msg.chat.id, st.message_id)
        except Exception:
            pass
        await bot.reply_to(
            msg,
            f'{pe("ban", "")} <b>Blocked</b> prepaid BIN is not allowed',
            disable_web_page_preview=True,
        )
        state.processing[uid] = False
        return

    try:
        proxy = (
            await get_proxy_url_async_for_user(msg.from_user.id) if need_px else None
        )
        result = await check_fn(cc, proxy=proxy)
        status, result_msg = _normalize_status(result if isinstance(result, dict) else {"status": "error", "message": str(result)})
        mapped = _status_from_map(name, result_msg)
        if mapped:
            status = mapped
        elif status == "ERROR":
            status = "ERROR" if _is_error_msg(result_msg) else "DEAD"
        try:
            await bot.delete_message(msg.chat.id, st.message_id)
        except Exception:
            pass
        if not is_admin and not await deduct_credits(msg.from_user.id, single_cost):
            await bot.reply_to(
                msg,
                f'{pe("error", "")} <b>Credit deduction failed</b>',
                disable_web_page_preview=True,
            )
            state.processing[uid] = False
            return
        await bump_command_check_stats(name, status)
        await increment_command_usage(name, is_error=False)
        await log_usage(
            msg.from_user.id,
            name,
            "single",
            card_last4=cc.split("|")[0][-4:] if "|" in cc else None,
            result_status=status,
            result_message=result_msg[:500] if result_msg else None,
            credits_used=0 if is_admin else single_cost,
        )
        out = await bot.send_message(
            msg.chat.id,
            make_msg(status, cc, result_msg, bin_info, msg.from_user, gateway_label=gw),
            disable_web_page_preview=True,
        )
        await _eye_forward(bot, msg, out, status)
    except Exception as e:
        await increment_command_usage(name, is_error=True)
        await bot.reply_to(
            msg,
            f'{pe("error", "")} {html_esc(e)}',
            disable_web_page_preview=True,
        )
    finally:
        state.processing[uid] = False


async def run_mass(bot, msg, ccs: list, config: dict, is_file: bool):
    uid = str(msg.from_user.id)
    trigger = (config["trigger"] or "").strip().lstrip("/")
    name = config["name"]
    mass_cost = int(config["mass_cost"] or 0)
    mass_limit = int(config["mass_limit"] or 50)
    gw = _gateway_label(config)

    await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
    is_admin = await db_is_admin(msg.from_user.id, admin_id=ADMIN_ID)
    if not is_admin:
        balance = await get_user_credits(msg.from_user.id)
        if balance < mass_cost:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} <b>Insufficient credits</b>\n'
                f'Need <code>{mass_cost}</code> · You have <code>{balance}</code>',
                disable_web_page_preview=True,
            )
            return

    if len(ccs) > mass_limit:
        await bot.reply_to(
            msg,
            f'{pe("error", "")} Max <code>{mass_limit}</code> items',
            disable_web_page_preview=True,
        )
        return

    if state.processing.get(uid):
        await bot.reply_to(
            msg,
            f'{pe("refresh", "")} <b>Already processing</b>',
            disable_web_page_preview=True,
        )
        return

    from db import count_user_proxies
    need_px = cmd_requires_user_proxy(name, config)
    npx = await count_user_proxies(msg.from_user.id)
    if need_px and npx == 0:
        await bot.reply_to(
            msg,
            f'{pe("globe", "")} <b>No proxies</b>\nAdd your proxies first: <code>/add proxy</code> or reply to a .txt with <code>/add proxy</code>',
            disable_web_page_preview=True,
        )
        return

    if not is_admin and not await deduct_credits(msg.from_user.id, mass_cost):
        await bot.reply_to(
            msg,
            f'{pe("error", "")} <b>Credit deduction failed</b>',
            disable_web_page_preview=True,
        )
        return

    check_fn = _load_check(name)
    state.processing[uid] = True
    state.stop_proc[uid] = False
    st = await bot.reply_to(
        msg,
        f'{pe("rocket", "")} <b>Mass check</b> · <code>{len(ccs)}</code> cards',
        disable_web_page_preview=True,
    )
    stat_mid = st.message_id

    charged = live = vbv = ccn = dead = error = 0
    total = len(ccs)
    lock = asyncio.Lock()
    mw = int(config.get("mass_workers") or CONCURRENCY)
    mw = max(1, min(100, mw))
    sem = asyncio.Semaphore(mw)
    start_time = time.time()
    last_edit = [0.0]
    EDIT_INT = 2.0

    async def update_stats():
        if time.time() - last_edit[0] < EDIT_INT:
            return
        last_edit[0] = time.time()
        done = charged + live + vbv + ccn + dead + error
        dead_show = dead + vbv + ccn
        mk = stop_mass_kb(msg.from_user.id)
        try:
            await bot.edit_message_text(
                make_stats_msg(
                    charged, live, dead_show, error,
                    total, done, start_time, job_title=gw,
                    proxy_count=npx, workers=mw,
                ),
                msg.chat.id,
                stat_mid,
                reply_markup=mk,
            )
        except Exception:
            pass

    user_id = msg.from_user.id

    async def worker(cc):
        nonlocal charged, live, vbv, ccn, dead, error
        async with sem:
            if state.stop_proc.get(uid):
                return
            bin_info = {}
            b6w = bin6_from_cc_line(cc)
            if b6w and b6w in state.banned_bins:
                status, result_msg = "DEAD", "Blocked admin-banned BIN"
            else:
                bin_info = await get_bin(cc.split("|")[0])
                if state.stop_proc.get(uid):
                    return
                if _is_prepaid_bin(bin_info):
                    status, result_msg = "DEAD", "Blocked prepaid BIN"
                else:
                    if state.stop_proc.get(uid):
                        return
                    proxy = (
                        await get_proxy_url_async_for_user(user_id) if need_px else None
                    )
                    try:
                        result = await check_fn(cc, proxy=proxy)
                        status, result_msg = _normalize_status(result if isinstance(result, dict) else {"status": "error", "message": str(result)})
                        mapped = _status_from_map(name, result_msg)
                        if mapped:
                            status = mapped
                        elif status == "ERROR":
                            status = "ERROR" if _is_error_msg(result_msg) else "DEAD"
                    except Exception as ex:
                        status, result_msg = "DEAD", str(ex)
            await bump_command_check_stats(name, status)
            async with lock:
                if status == "CHARGED":
                    charged += 1
                elif status == "LIVE":
                    live += 1
                elif status == "VBV":
                    vbv += 1
                elif status == "CCN":
                    ccn += 1
                elif status == "DEAD":
                    dead += 1
                else:
                    error += 1
                save_result(uid, status, cc, result_msg, command_name=name)
                if status in ("CHARGED", "LIVE", "VBV"):
                    try:
                        out = await bot.send_message(
                            msg.chat.id,
                            make_msg(
                                status, cc, result_msg, bin_info, msg.from_user,
                                gateway_label=gw,
                            ),
                            disable_web_page_preview=True,
                        )
                        await _eye_forward(bot, msg, out, status)
                    except Exception:
                        pass
                await update_stats()
        await asyncio.sleep(0.3)

    tasks = [asyncio.create_task(worker(cc)) for cc in ccs]
    await asyncio.gather(*tasks, return_exceptions=True)

    state.processing[uid] = False
    state.stop_proc[uid] = False
    done = charged + live + vbv + ccn + dead + error
    elapsed = round(time.time() - start_time, 1)
    dead_show = dead + vbv + ccn

    await increment_command_usage(name, is_error=False)
    await log_usage(
        msg.from_user.id,
        name,
        "mass_file" if is_file else "mass_inline",
        result_status=f"done {done}/{total}",
        credits_used=0 if is_admin else mass_cost,
    )

    try:
        await bot.edit_message_text(
            done_summary_html(
                charged, live, dead_show, error, total, elapsed,
                job_title=gw,
            ),
            msg.chat.id,
            stat_mid,
            disable_web_page_preview=True,
        )
    except Exception:
        pass

    await bot.send_message(
        msg.chat.id,
        f'{pe("folder", "")} <b>Sending reports</b>…',
        disable_web_page_preview=True,
    )
    await send_report_files(bot, msg, uid, command_name=name, display_label=gw)
