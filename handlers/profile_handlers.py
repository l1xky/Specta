"""User profile, per-user proxy add/manage: /profile, /add proxy, /manage."""
from telebot import types

from core import state
from core.bot_checks import base_checks
from db import (
    add_user_proxy,
    clear_user_proxies,
    count_user_proxies,
    ensure_user,
    get_user_proxy_rows,
    remove_user_proxy_by_id,
    user_has_proxy,
)
from services.proxy_service import parse_proxy, test_proxy
from utils.callback_owner import cb_action, pack_cb
from utils.keyboard_helpers import inline_btn
from utils.premium_emojis import pe
from utils.utils_helpers import html_esc

_SEP = "▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬"
_DOT = " · "


def register(bot):
    # ── /add proxy <proxy> (single) ─────────────────────────────────────────
    @bot.message_handler(commands=["add"])
    async def cmd_add(msg):
        if not await base_checks(bot, msg):
            return
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        text = (msg.text or "").strip()
        parts = text.split(maxsplit=2)
        if len(parts) < 2:
            await bot.reply_to(
                msg,
                f"{pe('globe', '🌐')} <b>Add proxy</b>\n"
                f"{_SEP}\n"
                f"<code>/add proxy</code> <code>ip:port</code> or <code>user:pass@ip:port</code>\n"
                f"<code>/add proxy</code> — reply to a <b>.txt file</b> to add bulk (one proxy per line).",
                disable_web_page_preview=True,
            )
            return
        if parts[1].lower() != "proxy":
            return
        # Reply to document = bulk
        rep = msg.reply_to_message
        if rep and rep.document:
            fname = (rep.document.file_name or "").lower()
            if not fname.endswith(".txt"):
                await bot.reply_to(
                    msg,
                    f"{pe('error', '❌')} Reply to a <b>.txt</b> file.",
                    disable_web_page_preview=True,
                )
                return
            try:
                fi = await bot.get_file(rep.document.file_id)
                data = await bot.download_file(fi.file_path)
                lines = (data.decode("utf-8", errors="replace").strip().splitlines() if data else []) or []
            except Exception as e:
                await bot.reply_to(
                    msg,
                    f"{pe('error', '❌')} Could not read file: {e}",
                    disable_web_page_preview=True,
                )
                return
            proxies = [ln.strip() for ln in lines if ln.strip()]
            if not proxies:
                await bot.reply_to(
                    msg,
                    f"{pe('warn', '⚠️')} No proxies in file.",
                    disable_web_page_preview=True,
                )
                return
            st = await bot.reply_to(msg, f"{pe('refresh', '🔄')} Validating <b>{len(proxies)}</b> proxies…")
            added = 0
            failed = 0
            dupes = 0
            for p in proxies:
                if not parse_proxy(p):
                    failed += 1
                    continue
                if await user_has_proxy(msg.from_user.id, p):
                    dupes += 1
                    continue
                ok, _, _, _ = await test_proxy(p)
                if ok and await add_user_proxy(msg.from_user.id, p):
                    added += 1
                else:
                    failed += 1
            try:
                await bot.delete_message(msg.chat.id, st.message_id)
            except Exception:
                pass
            dup_line = f'{pe("warn", "⚠️")} <b>Duplicates skipped</b>{_DOT}<code>{dupes}</code>\n' if dupes else ""
            text = (
                f"<b>╭──────────────────╮</b>\n"
                f"  {pe('globe', '🌐')} <b>Bulk proxy</b>\n"
                f"<b>╰──────────────────╯</b>\n"
                f"{_SEP}\n"
                f'{pe("live", "✅")} <b>Added</b>{_DOT}<code>{added}</code>\n'
                f'{pe("dead", "❌")} <b>Skipped/failed</b>{_DOT}<code>{failed}</code>\n'
                f"{dup_line}"
                f'{pe("chart", "📊")} <b>Total yours</b>{_DOT}<code>{await count_user_proxies(msg.from_user.id)}</code>'
            )
            await bot.reply_to(
                msg,
                text,
                disable_web_page_preview=True,
            )
            return
        # Single proxy from command line
        try:
            proxy_raw = parts[2].strip() if len(parts) > 2 else ""
        except IndexError:
            proxy_raw = ""
        if not proxy_raw:
            await bot.reply_to(
                msg,
                f"{pe('error', '❌')} <code>/add proxy</code> <code>ip:port</code> or <code>user:pass@ip:port</code>",
                disable_web_page_preview=True,
            )
            return
        st = await bot.reply_to(msg, f"{pe('refresh', '🔄')} Checking proxy…")
        ok, ip, org, spd = await test_proxy(proxy_raw)
        try:
            await bot.delete_message(msg.chat.id, st.message_id)
        except Exception:
            pass
        if not ok:
            await bot.reply_to(
                msg,
                f"{pe('dead', '❌')} <b>Proxy failed</b> — invalid or unreachable.",
                disable_web_page_preview=True,
            )
            return
        if await user_has_proxy(msg.from_user.id, proxy_raw):
            await bot.reply_to(
                msg,
                f"{pe('warn', '⚠️')} <b>Duplicate proxy</b>\n"
                f"This proxy is already in your list. Use a different one.",
                disable_web_page_preview=True,
            )
            return
        if not await add_user_proxy(msg.from_user.id, proxy_raw):
            await bot.reply_to(
                msg,
                f"{pe('error', '❌')} Could not add proxy.",
                disable_web_page_preview=True,
            )
            return
        text = (
            f"<b>╭──────────────────╮</b>\n"
            f"  {pe('globe', '🌐')} <b>Proxy added</b>\n"
            f"<b>╰──────────────────╯</b>\n"
            f"{_SEP}\n"
            f'{pe("live", "✅")} <b>Status</b>{_DOT}OK\n'
            f'{pe("world", "🌍")} <b>IP</b>{_DOT}<code>{html_esc(ip or "—")}</code>\n'
            f'{pe("chart", "📊")} <b>Org</b>{_DOT}<code>{html_esc(org or "—")}</code>\n'
            f'{pe("timer", "⏱")} <b>Speed</b>{_DOT}<code>{spd}s</code>\n'
            f"{_SEP}\n"
            f'{pe("folder", "📁")} <b>Your proxies</b>{_DOT}<code>{await count_user_proxies(msg.from_user.id)}</code>'
        )
        await bot.reply_to(
            msg,
            text,
            disable_web_page_preview=True,
        )

    # ── /manage and /manage proxy ───────────────────────────────────────────
    @bot.message_handler(commands=["manage"])
    async def cmd_manage(msg):
        if not await base_checks(bot, msg):
            return
        await ensure_user(msg.from_user.id, msg.from_user.username, msg.from_user.first_name)
        text_cmd = (msg.text or "").strip().lower().split()
        if len(text_cmd) >= 2 and text_cmd[1] == "proxy":
            await _send_proxy_manage(bot, msg.chat.id, msg.from_user.id)
            return
        # Main manage menu
        proxy_count = await count_user_proxies(msg.from_user.id)
        text = (
            f"<b>╭──────────────────╮</b>\n"
            f"  {pe('folder', '📁')} <b>Manage</b>\n"
            f"<b>╰──────────────────╯</b>\n"
            f"{_SEP}\n"
            f"Tap a button below to manage your account.\n\n"
            f'{pe("globe", "🌐")} <b>Proxies</b>{_DOT}<code>{proxy_count}</code> saved'
        )
        kb = types.InlineKeyboardMarkup()
        kb.row(inline_btn("Proxies", callback_data=pack_cb("manage:proxy", msg.from_user.id), emoji_key="globe", style="primary"))
        await bot.reply_to(msg, text, reply_markup=kb, disable_web_page_preview=True)

    # Callbacks: manage:menu, manage:proxy, delproxy:<id>
    @bot.callback_query_handler(func=lambda c: cb_action(c.data) == "manage:menu")
    async def cb_manage_menu(c):
        if str(c.from_user.id) != str(c.data).split("|")[-1]:
            await bot.answer_callback_query(c.id, "This button is not for you.", show_alert=True)
            return
        await bot.answer_callback_query(c.id)
        proxy_count = await count_user_proxies(c.from_user.id)
        text = (
            f"<b>╭──────────────────╮</b>\n"
            f"  {pe('folder', '📁')} <b>Manage</b>\n"
            f"<b>╰──────────────────╯</b>\n"
            f"{_SEP}\n"
            f'{pe("globe", "🌐")} <b>Proxies</b>{_DOT}<code>{proxy_count}</code> saved'
        )
        kb = types.InlineKeyboardMarkup()
        kb.row(inline_btn("Proxies", callback_data=pack_cb("manage:proxy", c.from_user.id), emoji_key="globe", style="primary"))
        try:
            await bot.edit_message_text(text, c.message.chat.id, c.message.message_id, reply_markup=kb, disable_web_page_preview=True)
        except Exception:
            pass

    @bot.callback_query_handler(func=lambda c: cb_action(c.data) == "manage:proxy")
    async def cb_manage_proxy(c):
        if str(c.from_user.id) != str(c.data).split("|")[-1]:
            await bot.answer_callback_query(c.id, "This button is not for you.", show_alert=True)
            return
        await bot.answer_callback_query(c.id)
        await _send_proxy_manage(bot, c.message.chat.id, c.from_user.id, edit_msg=c.message)

    @bot.callback_query_handler(func=lambda c: c.data and cb_action(c.data).startswith("delproxy:"))
    async def cb_del_proxy(c):
        if str(c.from_user.id) != str(c.data).split("|")[-1]:
            await bot.answer_callback_query(c.id, "This button is not for you.", show_alert=True)
            return
        try:
            row_id = int(cb_action(c.data).split(":")[1])
        except (IndexError, ValueError):
            await bot.answer_callback_query(c.id)
            return
        await remove_user_proxy_by_id(c.from_user.id, row_id)
        await bot.answer_callback_query(c.id, "Removed")
        await _send_proxy_manage(bot, c.message.chat.id, c.from_user.id, edit_msg=c.message)

    @bot.callback_query_handler(func=lambda c: cb_action(c.data) == "manage:clearproxy")
    async def cb_clear_proxy(c):
        if str(c.from_user.id) != str(c.data).split("|")[-1]:
            await bot.answer_callback_query(c.id, "This button is not for you.", show_alert=True)
            return
        n = await clear_user_proxies(c.from_user.id)
        await bot.answer_callback_query(c.id, f"Cleared {n} proxies")
        await _send_proxy_manage(bot, c.message.chat.id, c.from_user.id, edit_msg=c.message)


async def _send_proxy_manage(bot, chat_id: int, user_id: int, edit_msg=None):
    rows = await get_user_proxy_rows(user_id)
    _SEP = "▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬"
    if not rows:
        text = (
            f"<b>╭──────────────────╮</b>\n"
            f"  {pe('globe', '🌐')} <b>Your proxies</b>\n"
            f"<b>╰──────────────────╯</b>\n"
            f"{_SEP}\n"
            f"{pe('warn', '⚠️')} No proxies.\n\n"
            f"<code>/add proxy</code> <code>ip:port</code>\n"
            f"Or reply to a .txt file with <code>/add proxy</code>"
        )
        kb = types.InlineKeyboardMarkup()
        kb.row(inline_btn("Back", callback_data=pack_cb("manage:menu", user_id), style="primary"))
    else:
        lines = []
        for i, r in enumerate(rows[:25], 1):
            pr = (r["proxy"][:40] + "…") if len(r["proxy"]) > 40 else r["proxy"]
            lines.append(f"{i}. <code>{html_esc(pr)}</code>")
        if len(rows) > 25:
            lines.append(f"<i>… and {len(rows) - 25} more</i>")
        text = (
            f"<b>╭──────────────────╮</b>\n"
            f"  {pe('globe', '🌐')} <b>Your proxies</b> · <code>{len(rows)}</code>\n"
            f"<b>╰──────────────────╯</b>\n"
            f"{_SEP}\n"
            + "\n".join(lines)
        )
        kb = types.InlineKeyboardMarkup()
        for r in rows[:15]:
            kb.row(
                inline_btn(
                    f"Remove #{r['id']}",
                    callback_data=pack_cb(f"delproxy:{r['id']}", user_id),
                    style="danger",
                )
            )
        if len(rows) > 15:
            kb.row(inline_btn("Clear all", callback_data=pack_cb("manage:clearproxy", user_id), style="danger"))
        kb.row(inline_btn("Back", callback_data=pack_cb("manage:menu", user_id), style="primary"))
    if edit_msg:
        try:
            await bot.edit_message_text(text, chat_id, edit_msg.message_id, reply_markup=kb, disable_web_page_preview=True)
        except Exception:
            pass
    else:
        await bot.send_message(chat_id, text, reply_markup=kb, disable_web_page_preview=True)
