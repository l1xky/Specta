"""User commands: start, menu, profile, credits, redeem."""
from telebot import types

from core import state
from core.bot_checks import base_checks
from core.config import ADMIN_ID, CHANNEL, UPDATES_LINK
from db import (
    get_all_command_configs,
    get_user_credits,
    get_user_plan,
    get_user_role,
    is_admin,
    ensure_user,
    get_all_user_ids,
    count_user_proxies,
    redeem_code_for_user,
)
from utils.keyboard_helpers import inline_btn, menu_nav_markup, start_nav_kb
from utils.premium_emojis import pe
from utils.utils_helpers import html_esc

_SEP = "▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬"
_DOT = " · "
_CHANNEL_NAME = CHANNEL.lstrip("@") or "channel"


async def _enabled_commands():
    """Only enabled commands (enabled=1) from DB."""
    configs = await get_all_command_configs()
    return [c for c in configs if c.get("enabled")]


async def build_menu_text(user_id: int) -> str:
    """Full command index for /menu, /help, and Menu button."""
    commands = await _enabled_commands()
    n_en = len(commands)
    chk = (
        f"<code>/gates</code> — pick a gate, see costs & commands\n"
        f"<i>{n_en} active</i>"
        if n_en
        else "<i>Nothing enabled yet.</i>"
    )
    tools = (
        "<code>/bin</code> — BIN lookup\n"
        "<code>/proxy</code> — test proxy (static / rotating)\n"
        "<code>/fake</code> — random address (country optional)\n"
        "<code>/gen</code> — CC generator"
    )
    acct = (
        "<code>/start</code> — home\n"
        "<code>/menu</code> — this list\n"
        "<code>/profile</code> — credits & saved proxies\n"
        "<code>/manage</code> · <code>/add proxy</code>\n"
        "<code>/credits</code> · <code>/buy</code> · <code>/redeem</code>"
    )
    text = (
        f"<b>Menu</b>\n\n"
        f"<b>Checkers</b>\n{chk}\n\n"
        f"<b>Tools</b>\n{tools}\n\n"
        f"<b>Account</b>\n{acct}"
    )
    if await is_admin(user_id, admin_id=ADMIN_ID):
        text += (
            f"\n\n<b>Admin</b>\n"
            f"<code>/admin</code> — panel\n"
            f"<code>/admin addcmd</code> · <code>/admin broadcast</code>\n"
            f"<code>/admin credits</code> <code>USER_ID</code> <code>AMOUNT</code>\n"
            f"<code>/admin help</code> — CLI list\n"
            f"<i><code>/panel</code> = <code>/admin</code></i>"
        )
    return text


async def _admin_support_link(bot) -> str:
    """Link text = admin first name; href = t.me/username or tg://user?id=."""
    href = f"tg://user?id={ADMIN_ID}"
    label = "Admin"
    try:
        ch = await bot.get_chat(ADMIN_ID)
        un = (getattr(ch, "username", None) or "").strip()
        fn = (getattr(ch, "first_name", None) or "").strip()
        if un:
            href = f"https://t.me/{un.lstrip('@')}"
        if fn:
            label = fn
        elif un:
            label = f"@{un.lstrip('@')}"
    except Exception:
        pass
    return f'<a href="{html_esc(href)}">{html_esc(label)}</a>'


async def build_start_content(bot, user_id: int | None = None):
    """Return (text, reply_markup) for the start screen. Used by /start and Return callback."""
    user_count = len(await get_all_user_ids(active_only=True))
    adm = await _admin_support_link(bot)
    text = (
        f"{pe('live', '✅')} <b>Specta is online</b>\n\n"
        f"Support: {adm}\n"
        f"Channel: <a href=\"{html_esc(UPDATES_LINK)}\">{html_esc(_CHANNEL_NAME)}</a>\n"
        f"<i>{user_count} users on file</i>"
    )
    kb = await start_nav_kb(bot, user_id=user_id)
    return text, kb


def register(bot):
    @bot.message_handler(commands=["start"])
    async def cmd_start(msg):
        if not await base_checks(bot, msg):
            return
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        text, kb = await build_start_content(bot, user_id=msg.from_user.id)
        await bot.send_message(
            msg.chat.id,
            text,
            reply_markup=kb,
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["menu", "help"])
    async def cmd_menu(msg):
        if not await base_checks(bot, msg):
            return
        text = await build_menu_text(msg.from_user.id)
        await bot.send_message(
            msg.chat.id,
            text,
            reply_markup=menu_nav_markup(msg.from_user.id),
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["buy"])
    async def cmd_buy(msg):
        if not await base_checks(bot, msg):
            return
        await bot.send_message(
            msg.chat.id,
            f"{pe('money', '💸')} <b>Credits</b>\n\n"
            f"Ask admin to top you up — there is no auto payment here yet.",
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["profile"])
    async def cmd_profile(msg):
        if not await base_checks(bot, msg):
            return
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        uid = msg.from_user.id
        fn = html_esc(msg.from_user.first_name or "User")
        un = html_esc(msg.from_user.username or "")
        balance = await get_user_credits(uid)
        proxy_count = await count_user_proxies(uid)
        user_role = await get_user_role(uid)
        plan = await get_user_plan(uid)
        plan_label = {"pro": "Pro", "free": "Free"}.get(plan, "Free")
        plan_label = {"admin": "Admin", "developer": "Developer"}.get(user_role, plan_label)
        plan_emoji = "eagle" if await is_admin(uid, admin_id=ADMIN_ID) else ("diamond" if plan == "pro" else "user")
        credits_txt = "∞" if await is_admin(uid, admin_id=ADMIN_ID) else str(balance)
        username_line = f'{pe("pin", "📌")} <b>Username</b>{_DOT}@{un}\n' if un else ""
        text = (
            f"{pe('user', '👤')} <b>Profile</b>\n"
            f"{_SEP}\n"
            f'{pe("user", "👤")} <b>Name</b>{_DOT}{fn}\n'
            f"{username_line}"
            f'{pe("target", "🎯")} <b>ID</b>{_DOT}<code>{uid}</code>\n'
            f"{_SEP}\n"
            f'{pe(plan_emoji, "👤")} <b>Plan</b>{_DOT}<b>{plan_label}</b>\n'
            f'{pe("money", "💸")} <b>Credits</b>{_DOT}<code>{credits_txt}</code>\n'
            f'{pe("globe", "🌐")} <b>Proxies</b>{_DOT}<code>{proxy_count}</code>\n'
            f"{_SEP}\n"
            f'{pe("folder", "📁")} <code>/manage</code> — proxy, settings'
        )
        kb = types.InlineKeyboardMarkup()
        from utils.callback_owner import pack_cb
        kb.row(inline_btn("Manage", callback_data=pack_cb("manage:menu", msg.from_user.id), emoji_key="folder", style="primary"))
        await bot.send_message(
            msg.chat.id,
            text,
            reply_markup=kb,
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["credits"])
    async def cmd_credits(msg):
        if not await base_checks(bot, msg):
            return
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        balance = await get_user_credits(msg.from_user.id)
        await bot.send_message(
            msg.chat.id,
            f"{pe('diamond', '💎')} <b>Credits</b>\n\n"
            f"Balance: <code>{balance}</code>\n"
            f"<i>Gates spend credits — ping admin for a top-up.</i>",
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["redeem"])
    async def cmd_redeem(msg):
        if not await base_checks(bot, msg):
            return
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        parts = (msg.text or "").strip().split(maxsplit=1)
        if len(parts) < 2 or not parts[1].strip():
            await bot.send_message(
                msg.chat.id,
                f"{pe('diamond', '🎁')} <b>Redeem</b>\n\n"
                f"<code>/redeem YOUR_CODE</code>",
                disable_web_page_preview=True,
            )
            return
        code = parts[1].strip()
        res = await redeem_code_for_user(msg.from_user.id, code)
        if not res.get("ok"):
            reason = res.get("reason")
            reason_map = {
                "invalid": "Code not found.",
                "inactive": "Code is inactive.",
                "expired": "Code expired.",
                "exhausted": "Code already fully used.",
                "already": "You already used this code.",
            }
            await bot.send_message(
                msg.chat.id,
                f"{pe('error', '❌')} {html_esc(reason_map.get(reason, 'Could not redeem.'))}",
                disable_web_page_preview=True,
            )
            return
        await bot.send_message(
            msg.chat.id,
            f"{pe('live', '✅')} +<code>{res['credits']}</code> credits "
            f"(balance <code>{res['new_balance']}</code>)",
            disable_web_page_preview=True,
        )
        # Notify admin on successful redemption.
        user_tag = f"@{html_esc(msg.from_user.username)}" if msg.from_user.username else html_esc(msg.from_user.first_name or "User")
        try:
            await bot.send_message(
                ADMIN_ID,
                f"{pe('warn', '⚠️')} <b>Redeem</b> {user_tag} "
                f"<code>{msg.from_user.id}</code>\n"
                f"code <code>{html_esc(res['code'])}</code> "
                f"+<code>{res['credits']}</code>",
                disable_web_page_preview=True,
            )
        except Exception:
            pass
