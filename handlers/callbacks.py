"""Inline callback queries."""
from core import state
from core.bot_checks import staff_admin
from core.config import CONCURRENCY
from handlers.user_handlers import build_menu_text, build_start_content
from utils.keyboard_helpers import menu_nav_markup
from utils.callback_owner import cb_action
from utils.premium_emojis import pe


async def _edit_or_fallback(bot, c, text, kb) -> str:
    """
    Try edit in place. Returns outcome: ok | unchanged | sent_new
    Caller must answer_callback_query once with toast text for unchanged.
    """
    chat_id = c.message.chat.id
    mid = c.message.message_id
    try:
        await bot.edit_message_text(
            text, chat_id, mid, reply_markup=kb, disable_web_page_preview=True
        )
        return "ok"
    except Exception as e:
        if "message is not modified" in str(e).lower():
            return "unchanged"
    try:
        await bot.edit_message_text(text, chat_id, mid, reply_markup=kb)
        return "ok"
    except Exception as e2:
        if "message is not modified" in str(e2).lower():
            return "unchanged"
    try:
        await bot.send_message(
            chat_id, text, reply_markup=kb, disable_web_page_preview=True
        )
        return "sent_new"
    except Exception:
        return "ok"


def register(bot):
    @bot.callback_query_handler(func=lambda c: cb_action(c.data) in ("menu_btn", "help_btn"))
    async def cb_menu(c):
        if str(c.from_user.id) != str(c.data).split("|")[-1]:
            await bot.answer_callback_query(c.id, "This button is not for you.", show_alert=True)
            return
        try:
            text = await build_menu_text(c.from_user.id)
            out = await _edit_or_fallback(bot, c, text, menu_nav_markup(c.from_user.id))
            if out == "unchanged":
                await bot.answer_callback_query(c.id, text="Already on Menu")
            else:
                await bot.answer_callback_query(c.id)
        except Exception:
            await bot.answer_callback_query(c.id, text="Could not load menu")

    @bot.callback_query_handler(func=lambda c: cb_action(c.data) == "start_return")
    async def cb_start_return(c):
        if str(c.from_user.id) != str(c.data).split("|")[-1]:
            await bot.answer_callback_query(c.id, "This button is not for you.", show_alert=True)
            return
        try:
            text, kb = await build_start_content(bot, user_id=c.from_user.id)
            out = await _edit_or_fallback(bot, c, text, kb)
            if out == "unchanged":
                await bot.answer_callback_query(c.id, text="Already on Home")
            else:
                await bot.answer_callback_query(c.id)
        except Exception:
            await bot.answer_callback_query(c.id, text="Could not load home")

    def _is_mass_stop(c):
        d = cb_action(getattr(c, "data", None))
        return d in ("stop_mass", "stop")

    @bot.callback_query_handler(func=_is_mass_stop)
    async def cb_stop(c):
        if str(c.from_user.id) != str(c.data).split("|")[-1]:
            await bot.answer_callback_query(c.id, "This button is not for you.", show_alert=True)
            return
        uid = str(c.from_user.id)
        state.stop_proc[uid] = True
        await bot.answer_callback_query(c.id, text="Stopping…")

    @bot.callback_query_handler(func=lambda c: cb_action(c.data) == "stats")
    async def cb_stats(c):
        if str(c.from_user.id) != str(c.data).split("|")[-1]:
            await bot.answer_callback_query(c.id, "This button is not for you.", show_alert=True)
            return
        from db import sum_bot_check_stats

        px = (
            f'{pe("live", "✅")} {len(state.proxy_list)}'
            if state.proxy_list
            else f'{pe("dead", "❌")} None'
        )
        _s = "▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬"
        chk = ""
        if await staff_admin(c.from_user.id):
            st = await sum_bot_check_stats()
            chk = (
                f'<b>Checks</b> · <code>{st["checks"]}</code> <i>(all gates)</i>\n'
                f'{pe("live", "")} <b>Live</b> · <code>{st["live"]}</code> · '
                f'{pe("charged", "")} <b>Charged</b> · <code>{st["charged"]}</code>\n'
                f"{_s}\n"
            )
        text = (
            f"<b>╭──────────────╮</b>\n"
            f"  {pe('chart', '📊')} <b>Stats</b>\n"
            f"<b>╰──────────────╯</b>\n"
            f"{_s}\n"
            f"{chk}"
            f'{pe("diamond", "💎")} <b>Premium</b> · <code>{len(state.premium)}</code>\n'
            f'{pe("ban", "🚫")} <b>Banned</b> · <code>{len(state.banned)}</code>\n'
            f'{pe("globe", "🌐")} <b>Proxies</b> · {px}\n'
            f"<b>Concurrency</b> · <code>{CONCURRENCY}</code>"
        )
        out = await _edit_or_fallback(bot, c, text, None)
        if out == "unchanged":
            await bot.answer_callback_query(c.id, text="Already showing stats")
        else:
            await bot.answer_callback_query(c.id)

    @bot.callback_query_handler(
        func=lambda c: c.data
        and cb_action(c.data) not in ("stats", "stop", "stop_mass", "menu_btn", "help_btn", "start_return")
        and not cb_action(c.data).startswith(
            ("p:", "ac", "addcmd:", "manage:", "delproxy:", "g:")
        )
    )
    async def cb_noop(c):
        if "|" in str(c.data) and str(c.from_user.id) != str(c.data).split("|")[-1]:
            await bot.answer_callback_query(c.id, "This button is not for you.", show_alert=True)
            return
        await bot.answer_callback_query(c.id)
