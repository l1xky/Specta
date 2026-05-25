"""Build check result / mass progress messages for Telegram."""
import html
import time

from core import state
from utils.premium_emojis import pe
from utils.utils_helpers import now_str


def _esc(s) -> str:
    """Escape for Telegram HTML (avoid ENTITY_TEXT_INVALID)."""
    if s is None:
        return ""
    return html.escape(str(s), quote=False)


_SEP = "▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬"
_DOT = " · "


def ulink(u):
    fn = _esc(getattr(u, "first_name", None) or "User")
    return f'<a href="tg://user?id={u.id}">{fn}</a>'


def make_msg(status, cc, result, bin_info, user, gateway_label: str = "Checker"):
    labels = {
        "CHARGED": f'{pe("charged", "💳")} <b>CHARGED</b>',
        "VBV": f'{pe("vbv", "🔐")} <b>VBV LIVE</b>',
        "LIVE": f'{pe("live", "✅")} <b>LIVE</b>',
        "CCN": f'{pe("ccn", "⚠️")} <b>CCN</b>',
        "DEAD": f'{pe("dead", "❌")} <b>DEAD</b>',
        "ERROR": f'{pe("error", "🔴")} <b>ERROR</b>',
    }
    st_esc = _esc(status)
    label = labels.get(status, f"❓ <b>{st_esc}</b>")
    # No <blockquote> here — <tg-emoji> inside blockquote breaks Telegram API
    return (
        f"{label}\n"
        f"{_SEP}\n"
        f'{pe("charged", "💳")} <b>Card</b>{_DOT}<code>{_esc(cc)}</code>\n'
        f'{pe("pin", "📌")} <b>Response</b>{_DOT}{_esc(result)}\n'
        f'{pe("globe", "🌐")} <b>Gateway</b>{_DOT}{_esc(gateway_label)}\n'
        f"{_SEP}\n"
        f'{pe("bank", "🏦")} <b>Bank</b>{_DOT}{_esc(bin_info.get("bank", "Unknown"))}\n'
        f'{pe("brand", "💠")} <b>Brand</b>{_DOT}{_esc(bin_info.get("brand", "Unknown"))} '
        f'{_esc(bin_info.get("type", "Unknown"))}\n'
        f'{pe("world", "🌍")} <b>Country</b>{_DOT}{_esc(bin_info.get("country_name", "Unknown"))} '
        f'{_esc(bin_info.get("country_flag", ""))}\n'
        f"{_SEP}\n"
        f'{pe("robot", "🤖")} <b>Bot</b>{_DOT}@{_esc(state.bot_username or "bot")}\n'
        f'{pe("clock", "🕐")} <b>Time</b>{_DOT}{now_str()}'
    )


def make_stats_msg(
    charged,
    live,
    dead,
    error,
    total,
    done,
    start_time,
    job_title: str = "Mass check",
    proxy_count: int = 0,
    workers: int = 10,
):
    """Live mass progress. VBV/CCN folded into <dead> by caller."""
    elapsed = round(time.time() - start_time, 1)
    pct = round((done / total) * 100, 1) if total else 0
    filled = int(10 * done / total) if total else 0
    bar = "█" * filled + "░" * (10 - filled)
    speed = round(done / elapsed, 2) if elapsed > 0 else 0
    eta = int((total - done) / speed) if speed > 0 else 0
    eta_s = f"{eta}s" if eta < 3600 else f"{eta//60}m"
    jt = _esc(job_title)
    return (
        f'{pe("refresh", "🔄")} <b>{jt}</b>\n'
        f"<i>checking…</i>\n"
        f"<code>[{bar}]</code> <b>{pct}%</b>  <code>{done}/{total}</code>\n"
        f"{_SEP}\n"
        f"<b>Results</b>\n"
        f'{pe("charged", "💳")} <b>Charged</b>{_DOT}<code>{charged}</code>\n'
        f'{pe("live", "✅")} <b>Live</b>{_DOT}<code>{live}</code>\n'
        f'{pe("dead", "❌")} <b>Dead</b>{_DOT}<code>{dead}</code>\n'
        f'{pe("error", "🔴")} <b>Error</b>{_DOT}<code>{error}</code>\n'
        f"{_SEP}\n"
        f'{pe("zap", "⚡")} <b>Speed</b>{_DOT}<code>{speed}</code> c/s\n'
        f'{pe("timer", "⏱")} <b>Elapsed</b>{_DOT}<code>{elapsed}s</code>  '
        f'{pe("clock", "🕐")} <b>ETA</b>{_DOT}<code>{eta_s}</code>\n'
        f'{pe("globe", "🌐")} <b>Your proxies</b>{_DOT}<code>{proxy_count}</code>  '
        f'{pe("rocket", "🚀")} <b>Workers</b>{_DOT}<code>{workers}</code>'
    )


def done_summary_html(
    charged, live, dead, error, total, elapsed, job_title: str = "Mass check"
):
    jt = _esc(job_title)
    return (
        f'{pe("live", "✅")} <b>{jt} done</b>\n'
        f"{_SEP}\n"
        f"<b>Results</b>\n"
        f'{pe("charged", "💳")} <b>Charged</b>{_DOT}<code>{charged}</code>\n'
        f'{pe("live", "✅")} <b>Live</b>{_DOT}<code>{live}</code>\n'
        f'{pe("dead", "❌")} <b>Dead</b>{_DOT}<code>{dead}</code>\n'
        f'{pe("error", "🔴")} <b>Error</b>{_DOT}<code>{error}</code>\n'
        f"{_SEP}\n"
        f'{pe("chart", "📊")} <b>Total</b>{_DOT}<code>{total}</code>  '
        f'{pe("timer", "⏱")} <b>Time</b>{_DOT}<code>{elapsed}s</code>'
    )


def report_caption_charged():
    return f'{pe("charged", "💳")} Charged'


def report_caption_live():
    return f'{pe("live", "✅")} Live'


def report_caption_vbv():
    return f'{pe("vbv", "🔐")} VBV'


def report_caption_ccn():
    return f'{pe("ccn", "⚠️")} CCN'


def report_caption_dead():
    return f'{pe("dead", "❌")} Dead'


def report_caption_all():
    return f'{pe("chart", "📊")} All'
