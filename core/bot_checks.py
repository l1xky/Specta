"""Channel join, ban, premium, proxy checks before commands run."""
from telebot import types

from core import state
from core.config import ADMIN_ID, CHANNEL
from db import count_user_proxies, is_admin, is_banned_db, is_developer
from utils.keyboard_helpers import inline_btn
from utils.premium_emojis import pe
from utils.utils_helpers import html_esc


async def must_join(bot, uid):
    try:
        m = await bot.get_chat_member(CHANNEL, uid)
        return m.status not in ("member", "administrator", "creator")
    except Exception:
        return True


async def no_proxy_msg(bot, chat_id, reply_to_msg=None):
    text = (
        f"{pe('warn', '⚠️')} <b>Need a proxy first</b>\n\n"
        f"This gate uses your own proxies.\n"
        f"<code>/add proxy</code> <code>host:port</code>\n"
        f"or reply to a .txt with <code>/add proxy</code>"
    )
    if reply_to_msg is not None:
        await bot.reply_to(reply_to_msg, text, disable_web_page_preview=True)
    else:
        await bot.send_message(chat_id, text, disable_web_page_preview=True)


async def staff_admin(uid: int) -> bool:
    return await is_admin(uid, admin_id=ADMIN_ID)


async def staff_developer(uid: int) -> bool:
    return await is_developer(uid, admin_id=ADMIN_ID)


async def base_checks(bot, msg, need_premium=False, need_proxy=False):
    uid = str(msg.from_user.id)
    if await must_join(bot, msg.from_user.id):
        ch = CHANNEL.strip().lstrip("@") or "channel"
        ch_tag = "@" + ch
        join_url = f"https://t.me/{ch}"
        kb = types.InlineKeyboardMarkup()
        kb.row(
            inline_btn(
                "Join channel — unlock bot",
                url=join_url,
                style="success",
            )
        )
        text = (
            f'{pe("warn", "⚠️")} <b>Join {html_esc(ch_tag)} first</b>\n\n'
            f'Updates and drops get posted there.\n'
            f'Join, then run your command again.\n\n'
            f'<i>Already joined? Wait a few seconds and retry.</i>'
        )
        await bot.reply_to(
            msg,
            text,
            reply_markup=kb,
            disable_web_page_preview=True,
        )
        return False
    if uid in state.banned or await is_banned_db(msg.from_user.id):
        await bot.reply_to(
            msg,
            f'{pe("ban", "🚫")} <b>Banned</b>',
            disable_web_page_preview=True,
        )
        return False
    if need_premium and uid not in state.premium:
        await bot.reply_to(
            msg,
            f'{pe("diamond", "💎")} <b>Premium only</b>\n'
            f"Grab a key from admin or redeem one.",
            disable_web_page_preview=True,
        )
        return False
    if need_proxy and await count_user_proxies(msg.from_user.id) == 0:
        await no_proxy_msg(bot, msg.chat.id, reply_to_msg=msg)
        return False
    return True
