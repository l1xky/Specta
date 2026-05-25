"""
Helpers for inline keyboards with optional premium custom emoji on buttons.
Telegram Bot API: InlineKeyboardButton supports icon_custom_emoji_id for animated emoji.
"""
from pathlib import Path
from telebot import types

from utils.premium_emojis import get_effective_emoji_id
from utils.callback_owner import pack_cb


def add_start_nav_rows(
    kb: types.InlineKeyboardMarkup,
    user_id: int | None = None,
    add_to_group_url: str | None = None,
    web_app_url: str | None = None,
) -> None:
    """/start only: Menu + Add to group (same row). Optional Web App row. No Home — Home shows under Menu."""
    if add_to_group_url:
        kb.row(
            inline_btn("Menu", callback_data="menu_btn", emoji_key="folder", style="primary"),
            inline_btn("Add To Group", url=add_to_group_url, style="success"),
        )
    else:
        kb.row(
            inline_btn("Menu", callback_data="menu_btn", emoji_key="folder", style="primary"),
        )
    if user_id is not None:
        for row in kb.keyboard:
            for btn in row:
                if getattr(btn, "callback_data", None) == "menu_btn":
                    btn.callback_data = pack_cb("menu_btn", user_id)
    if web_app_url:
        kb.row(
            inline_btn("Web App", web_app_url=web_app_url, emoji_key="rocket", style="primary"),
        )


def menu_nav_markup(user_id: int | None = None) -> types.InlineKeyboardMarkup:
    """Under /menu text: Home back to start."""
    kb = types.InlineKeyboardMarkup()
    cb = pack_cb("start_return", user_id) if user_id is not None else "start_return"
    kb.row(inline_btn("Home", callback_data=cb, emoji_key="live", style="success"))
    return kb


def stop_mass_kb(user_id: int | None = None) -> types.InlineKeyboardMarkup:
    """Mass job: one red STOP (no custom emoji — keeps callback reliable)."""
    kb = types.InlineKeyboardMarkup()
    cb = pack_cb("stop_mass", user_id) if user_id is not None else "stop_mass"
    kb.row(inline_btn("⏹ STOP", callback_data=cb, style="danger"))
    return kb


def start_nav_markup(
    user_id: int | None = None,
    add_to_group_url: str | None = None,
    web_app_url: str | None = None,
) -> types.InlineKeyboardMarkup:
    kb = types.InlineKeyboardMarkup()
    add_start_nav_rows(kb, user_id, add_to_group_url, web_app_url)
    return kb


async def start_nav_kb(bot, user_id: int | None = None) -> types.InlineKeyboardMarkup:
    from core.config import WEBAPP_ENABLED, WEB_APP_URL
    url = None
    try:
        me = await bot.get_me()
        if me and getattr(me, "username", None):
            url = f"https://t.me/{me.username}?startgroup=1"
    except Exception:
        pass
    wa = None
    if WEBAPP_ENABLED:
        wa = (WEB_APP_URL or "").strip()
        if not wa:
            fp = Path(__file__).resolve().parent.parent / "webapp_url.txt"
            if fp.is_file():
                try:
                    ln = fp.read_text(encoding="utf-8").strip().splitlines()
                    wa = (ln[0].strip() if ln else "").strip()
                except OSError:
                    wa = ""
        wa = wa or None
    return start_nav_markup(user_id, url, wa)


def inline_btn(
    text: str,
    *,
    callback_data: str = None,
    url: str = None,
    web_app_url: str = None,
    emoji_key: str = None,
    style: str = None,
) -> types.InlineKeyboardButton:
    """
    Build an InlineKeyboardButton with optional premium custom emoji and style.
    Pass exactly one of callback_data, url, or web_app_url.
    emoji_key = key (eagle, diamond, etc.). style = "primary" (blue), "success" (green), or "danger" (red).
    """
    n = sum(1 for x in (callback_data, url, web_app_url) if x is not None)
    if n != 1:
        raise ValueError("inline_btn: pass exactly one of callback_data, url, web_app_url")
    kw = {}
    if callback_data is not None:
        kw["callback_data"] = callback_data
    if url is not None:
        kw["url"] = url
    if web_app_url is not None:
        kw["web_app"] = types.WebAppInfo(url=web_app_url)
    eid = get_effective_emoji_id(emoji_key) if emoji_key else ""
    if emoji_key and eid:
        kw["icon_custom_emoji_id"] = eid
    if style and style in ("primary", "success", "danger"):
        kw["style"] = style
    return types.InlineKeyboardButton(text, **kw)
