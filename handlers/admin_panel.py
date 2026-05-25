"""Admin control panel: inline keyboards, command config, credits, addcommand, broadcast."""
import asyncio
import json
import re
from pathlib import Path

from telebot import types

from core import state
from command_loader import refresh_dynamic_route_map
from commands.runner import invalidate_api_module
from core.config import ADMIN_ID
from db import (
    add_command_config,
    add_credits,
    banned_bin_add,
    banned_bin_list_all,
    banned_bin_remove,
    command_name_exists,
    delete_command_config,
    ensure_user,
    get_all_command_configs,
    get_all_users_with_credits,
    get_all_user_ids,
    get_command_config,
    get_eye_group,
    get_user_credits,
    is_admin,
    is_developer,
    clear_eye_group,
    set_credits,
    trigger_exists,
    update_command_config,
)
from utils.callback_owner import cb_action, pack_cb
from utils.keyboard_helpers import inline_btn
from utils.premium_emojis import pe
from utils.utils_helpers import html_esc

_SEP = "▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬"


def _adm_scr(body_html: str) -> str:
    """Header + body. No blockquote right after header — breaks tg-emoji HTML."""
    return _admin_panel_header() + body_html


def _admin_panel_header():
    return f"{pe('warn', '⚠️')} <b>Admin</b>\n{_SEP}\n"


def _kb_main(uid: int, dev: bool):
    kb = types.InlineKeyboardMarkup()
    kb.row(
        inline_btn("Commands", callback_data=pack_cb("p:cmd", uid), emoji_key="folder", style="primary"),
        inline_btn("Users · credits", callback_data=pack_cb("p:us", uid), emoji_key="money", style="primary"),
    )
    kb.row(
        inline_btn("BIN bans", callback_data=pack_cb("p:bb", uid), emoji_key="ban", style="primary"),
        inline_btn("Broadcast", callback_data=pack_cb("p:bc", uid), emoji_key="bell", style="primary"),
    )
    if dev:
        kb.row(
            inline_btn("Add command", callback_data=pack_cb("p:ac", uid), emoji_key="rocket", style="success"),
            inline_btn("Refresh routes", callback_data=pack_cb("p:rf", uid), emoji_key="refresh", style="success"),
        )
        kb.row(
            inline_btn("Eye group", callback_data=pack_cb("p:ey", uid), emoji_key="eagle", style="primary"),
        )
    else:
        kb.row(
            inline_btn("Refresh routes", callback_data=pack_cb("p:rf", uid), emoji_key="refresh", style="success"),
        )
    return kb


def _kb_bin_bans(bins: list[str], uid: int):
    kb = types.InlineKeyboardMarkup()
    for b in bins[:24]:
        kb.row(
            inline_btn(
                f"× {b}",
                callback_data=pack_cb(f"p:bd:{b}", uid),
                emoji_key="ban",
                style="danger",
            )
        )
    kb.row(
        inline_btn("Add BIN", callback_data=pack_cb("p:ba", uid), emoji_key="rocket", style="success"),
        inline_btn("Refresh", callback_data=pack_cb("p:bb", uid), emoji_key="refresh", style="success"),
    )
    kb.add(inline_btn("« Back", callback_data=pack_cb("p:m", uid), emoji_key="folder", style="primary"))
    return kb


def _kb_commands_list(configs: list, uid: int):
    kb = types.InlineKeyboardMarkup()
    for c in configs[:20]:
        nm = c["name"]
        en = "✅" if c.get("enabled") else "❌"
        kb.add(
            inline_btn(
                f"{en} {nm} /{c.get('trigger', '')}",
                callback_data=pack_cb(f"p:n:{nm}", uid),
                emoji_key="live" if c.get("enabled") else "dead",
                style="success" if c.get("enabled") else "danger",
            )
        )
    kb.add(inline_btn("« Back", callback_data=pack_cb("p:m", uid), emoji_key="folder", style="primary"))
    return kb


def _kb_cmd_detail(name: str, cfg: dict, uid: int):
    kb = types.InlineKeyboardMarkup()
    e, s, x, f, rp = (
        cfg.get("enabled"),
        cfg.get("single_enabled"),
        cfg.get("mass_enabled"),
        cfg.get("free_enabled"),
        cfg.get("requires_proxy"),
    )
    kb.row(
        inline_btn(
            "Enabled",
            callback_data=pack_cb(f"p:E:{name}", uid),
            emoji_key="live" if e else "dead",
            style="success" if e else "danger",
        ),
    )
    kb.row(
        inline_btn(
            "Single",
            callback_data=pack_cb(f"p:S:{name}", uid),
            emoji_key="live" if s else "dead",
            style="success" if s else "danger",
        ),
        inline_btn(
            "Mass",
            callback_data=pack_cb(f"p:X:{name}", uid),
            emoji_key="live" if x else "dead",
            style="success" if x else "danger",
        ),
    )
    kb.row(
        inline_btn(
            "Free users",
            callback_data=pack_cb(f"p:F:{name}", uid),
            emoji_key="live" if f else "dead",
            style="success" if f else "danger",
        ),
        inline_btn(
            "Proxy required",
            callback_data=pack_cb(f"p:P:{name}", uid),
            emoji_key="globe" if rp else "dead",
            style="success" if rp else "danger",
        ),
    )
    kb.row(
        inline_btn("Stats", callback_data=pack_cb(f"p:st:{name}", uid), emoji_key="chart", style="primary"),
        inline_btn("Upload api.py", callback_data=pack_cb(f"p:up:{name}", uid), emoji_key="folder", style="primary"),
    )
    kb.row(
        inline_btn("Rename trigger", callback_data=pack_cb(f"p:tr:{name}", uid), emoji_key="pin", style="primary"),
        inline_btn("Display name", callback_data=pack_cb(f"p:dn:{name}", uid), emoji_key="brand", style="primary"),
    )
    kb.row(
        inline_btn("Single cost", callback_data=pack_cb(f"p:sc:{name}", uid), emoji_key="money", style="primary"),
        inline_btn("Mass cost", callback_data=pack_cb(f"p:mc:{name}", uid), emoji_key="money", style="primary"),
    )
    kb.row(
        inline_btn("Mass limit", callback_data=pack_cb(f"p:ml:{name}", uid), emoji_key="timer", style="primary"),
        inline_btn("Rate limit s", callback_data=pack_cb(f"p:rl:{name}", uid), emoji_key="clock", style="primary"),
    )
    kb.row(
        inline_btn(
            "Mass workers",
            callback_data=pack_cb(f"p:mw:{name}", uid),
            emoji_key="rocket",
            style="primary",
        ),
    )
    kb.row(
        inline_btn("Gate text", callback_data=pack_cb(f"p:gd:{name}", uid), emoji_key="pin", style="primary"),
        inline_btn("Gate photo", callback_data=pack_cb(f"p:gp:{name}", uid), emoji_key="eagle", style="primary"),
    )
    kb.row(
        inline_btn(
            "Clear gate photo",
            callback_data=pack_cb(f"p:gcp:{name}", uid),
            emoji_key="ban",
            style="danger",
        ),
    )
    kb.row(
        inline_btn("Delete command", callback_data=pack_cb(f"p:dl:{name}", uid), emoji_key="ban", style="danger"),
    )
    kb.add(inline_btn("« Commands", callback_data=pack_cb("p:cmd", uid), emoji_key="folder", style="primary"))
    return kb


def _kb_users_menu(uid: int):
    kb = types.InlineKeyboardMarkup()
    kb.row(inline_btn("List users", callback_data=pack_cb("p:ul", uid), emoji_key="user", style="primary"))
    kb.row(inline_btn("Add credits", callback_data=pack_cb("p:uca", uid), emoji_key="money", style="success"))
    kb.row(inline_btn("Remove credits", callback_data=pack_cb("p:ucr", uid), emoji_key="ban", style="danger"))
    kb.row(inline_btn("Set credits", callback_data=pack_cb("p:ucs", uid), emoji_key="target", style="primary"))
    kb.add(inline_btn("« Back", callback_data=pack_cb("p:m", uid), emoji_key="folder", style="primary"))
    return kb


async def open_admin_panel(bot, msg):
    """Shared entry: clears wizard and shows main inline menu."""
    state.admin_wizard.pop(msg.from_user.id, None)
    is_dev = await is_developer(msg.from_user.id, admin_id=ADMIN_ID)
    await bot.send_message(
        msg.chat.id,
        _adm_scr("\n<b>Menu</b>\n<i>Tap a button below</i>"),
        reply_markup=_kb_main(msg.from_user.id, is_dev),
        disable_web_page_preview=True,
    )


async def start_addcmd_wizard(bot, chat_id, user_id):
    from core.reserved_commands import RESERVED_COMMANDS

    state.admin_wizard[user_id] = {"flow": "addcmd_name"}
    await bot.send_message(
        chat_id,
        f'{pe("pin", "")} <b>New checker</b>\n'
        f"Command name: <code>stripe</code>-style (lowercase)\n"
        f"Reserved: {', '.join(sorted(RESERVED_COMMANDS)[:10])}…",
        disable_web_page_preview=True,
    )


def _admin_cli_help_text():
    return (
        f"{pe('chart', '📊')} <b>Admin CLI</b> <i>(same as old slash commands)</i>\n"
        f"▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n"
        f"{pe('globe', '🌐')} <b>Proxy</b>\n"
        "<code>/addproxy</code> <code>ip:port:user:pass</code>\n"
        "<code>/addproxies</code> — reply to .txt\n"
        "<code>/removeproxy</code> · <code>/proxylist</code> · <code>/testproxy</code>\n"
        "<code>/checkproxies</code> · <code>/clearproxies</code> · <code>/myproxy</code>\n"
        f"▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n"
        f"{pe('user', '👤')} <b>Users</b>\n"
        "<code>/addpremium</code> <code>ID</code> · <code>/removepremium</code>\n"
        "<code>/premiumlist</code>\n"
        "<code>/ban user</code> <code>ID</code> · <code>/ban bin</code> <code>BIN</code>\n"
        "<code>/unban user</code> <code>ID</code> · <code>/unban bin</code> <code>BIN</code>\n"
        f"▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n"
        f"{pe('diamond', '💎')} <b>Other</b>\n"
        "<code>/stats</code> · <code>/clearreports</code>\n"
        "<code>/getemojiids</code> — reply to Premium emoji msg\n"
        "<code>/addcredits</code> <code>ID</code> <code>AMT</code> <i>(alias of</i> <code>/admin credits</code><i>)</i>\n"
        "<code>/genredeem</code> <code>CREDITS [USES] [EXPIRES] [single|multi] [pro]</code>\n"
        "<code>/redeemcodes</code> — recent codes\n"
        "<code>/disableredeem</code> <code>CODE</code>\n"
        "<code>/redeemstats</code> <code>CODE</code>"
    )


def _admin_tokens(msg):
    parts = (msg.text or "").strip().split()
    if not parts:
        return []
    out = [parts[0].split("@")[0].lower()]
    out.extend(parts[1:])
    return out


def register(bot):
    async def adm(uid) -> bool:
        return await is_admin(uid, admin_id=ADMIN_ID)

    async def dev(uid) -> bool:
        return await is_developer(uid, admin_id=ADMIN_ID)

    @bot.message_handler(commands=["admin"])
    async def cmd_admin(msg):
        if not await adm(msg.from_user.id):
            return
        tok = _admin_tokens(msg)
        if len(tok) < 2:
            await open_admin_panel(bot, msg)
            return
        sub = tok[1].lower()
        uid_a = msg.from_user.id
        chat_id = msg.chat.id

        if sub == "addcmd":
            if not await dev(msg.from_user.id):
                return
            await start_addcmd_wizard(bot, chat_id, uid_a)
            return
        if sub == "broadcast":
            state.admin_wizard[uid_a] = {"flow": "broadcast"}
            await bot.send_message(
                chat_id,
                f'{pe("pin", "")} Send the <b>broadcast</b> (HTML ok):',
                disable_web_page_preview=True,
            )
            return
        if sub == "credits":
            if len(tok) < 4:
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} <code>/admin credits USER_ID AMOUNT</code>',
                    disable_web_page_preview=True,
                )
                return
            try:
                target_uid = int(tok[2])
                amt = int(tok[3])
            except ValueError:
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} Numeric user ID and amount',
                    disable_web_page_preview=True,
                )
                return
            await ensure_user(target_uid)
            await add_credits(target_uid, amt)
            bal = await get_user_credits(target_uid)
            await bot.reply_to(
                msg,
                f'{pe("live", "")} <code>+{amt}</code> → <code>{target_uid}</code> · balance <code>{bal}</code>',
                disable_web_page_preview=True,
            )
            return
        if sub == "help":
            await bot.send_message(
                chat_id,
                _admin_cli_help_text(),
                disable_web_page_preview=True,
            )
            return
        await bot.reply_to(
            msg,
            f'{pe("error", "")} Unknown. <code>/admin</code> · <code>/admin help</code>',
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["addcommand"])
    async def cmd_addcommand(msg):
        if not await dev(msg.from_user.id):
            return
        await start_addcmd_wizard(bot, msg.chat.id, msg.from_user.id)

    @bot.message_handler(commands=["panel"])
    async def cmd_panel(msg):
        if not await adm(msg.from_user.id):
            return
        await open_admin_panel(bot, msg)

    @bot.callback_query_handler(func=lambda c: c.data and cb_action(c.data).startswith("p:"))
    async def cb_panel(c):
        if str(c.from_user.id) != str(c.data).split("|")[-1]:
            await bot.answer_callback_query(c.id, "This button is not for you.", show_alert=True)
            return
        if not await adm(c.from_user.id):
            await bot.answer_callback_query(c.id)
            return
        d = cb_action(c.data)
        parts = d.split(":", 2)
        action = parts[1] if len(parts) > 1 else ""
        arg = parts[2] if len(parts) > 2 else ""
        is_dev = await dev(c.from_user.id)

        async def edit(txt, kb=None):
            try:
                await bot.edit_message_text(
                    txt,
                    c.message.chat.id,
                    c.message.message_id,
                    reply_markup=kb,
                    disable_web_page_preview=True,
                )
            except Exception:
                pass

        if action == "m":
            await edit(_adm_scr("\n<b>Main menu</b>"), _kb_main(c.from_user.id, is_dev))
            await bot.answer_callback_query(c.id)
            return

        if action == "rf":
            await refresh_dynamic_route_map()
            await bot.answer_callback_query(c.id, "Routes refreshed")
            return

        if action in {"n", "E", "S", "X", "F", "P", "st", "up", "tr", "dn", "gd", "gp", "gcp", "sc", "mc", "ml", "mw", "rl", "dl", "DY", "ac", "ey", "erd"} and not is_dev:
            await bot.answer_callback_query(c.id, "Developer only", show_alert=True)
            return

        if action == "cmd":
            if not is_dev:
                await bot.answer_callback_query(c.id, "Developer only", show_alert=True)
                return
            configs = await get_all_command_configs()
            await edit(
                _adm_scr(f"\n<b>{len(configs)} commands</b>"),
                _kb_commands_list(configs, c.from_user.id),
            )
            await bot.answer_callback_query(c.id)
            return

        if action == "n" and arg:
            cfg = await get_command_config(arg)
            if not cfg:
                await bot.answer_callback_query(c.id, "Not found")
                return
            t = html_esc(str(cfg.get("trigger", "") or ""))
            nm = html_esc(str(cfg.get("name", "")))
            fe = "yes" if cfg.get("free_enabled") else "no"
            gds = (cfg.get("gate_description") or "").strip()
            gph = "custom" if (cfg.get("gate_photo_file_id") or "").strip() else "default.jpg"
            gtxt = (
                f"Gate text: <i>{html_esc(gds[:100])}{'…' if len(gds) > 100 else ''}</i>\n"
                if gds
                else "Gate text: <i>(default template)</i>\n"
            )
            body = _adm_scr(
                f"\n<b>{nm}</b>\n"
                f"Trigger <code>/{t}</code> <code>/m{t}</code> <code>/{t}txt</code>\n"
                f"Free <code>{fe}</code> · Proxy req <code>{'yes' if cfg.get('requires_proxy') else 'no'}</code> · "
                f"Single <code>{cfg.get('single_cost')}</code> · "
                f"Mass <code>{cfg.get('mass_cost')}</code> · "
                f"Limit <code>{cfg.get('mass_limit')}</code>\n"
                f"Workers <code>{cfg.get('mass_workers') or 10}</code> · "
                f"Rate <code>{cfg.get('rate_limit_seconds') or 0}</code>s\n"
                f"{gtxt}"
                f"Gate photo: <code>{html_esc(gph)}</code>"
            )
            await edit(body, _kb_cmd_detail(arg, cfg, c.from_user.id))
            await bot.answer_callback_query(c.id)
            return

        if action == "E" and arg:
            cfg = await get_command_config(arg)
            if cfg:
                await update_command_config(arg, enabled=1 - int(bool(cfg.get("enabled"))))
                await refresh_dynamic_route_map()
            cfg = await get_command_config(arg)
            await edit(
                _admin_panel_header() + f"<blockquote><b>{arg}</b> updated</blockquote>",
                _kb_cmd_detail(arg, cfg, c.from_user.id) if cfg else _kb_main(c.from_user.id, is_dev),
            )
            await bot.answer_callback_query(c.id)
            return

        if action == "S" and arg:
            cfg = await get_command_config(arg)
            if cfg:
                await update_command_config(
                    arg, single_enabled=1 - int(bool(cfg.get("single_enabled")))
                )
                await refresh_dynamic_route_map()
            cfg = await get_command_config(arg)
            await edit(
                _adm_scr(f"\n<b>{html_esc(arg)}</b> updated"),
                _kb_cmd_detail(arg, cfg, c.from_user.id) if cfg else _kb_main(c.from_user.id, is_dev),
            )
            await bot.answer_callback_query(c.id)
            return

        if action == "X" and arg:
            cfg = await get_command_config(arg)
            if cfg:
                await update_command_config(
                    arg, mass_enabled=1 - int(bool(cfg.get("mass_enabled")))
                )
                await refresh_dynamic_route_map()
            cfg = await get_command_config(arg)
            await edit(
                _adm_scr(f"\n<b>{html_esc(arg)}</b> updated"),
                _kb_cmd_detail(arg, cfg, c.from_user.id) if cfg else _kb_main(c.from_user.id, is_dev),
            )
            await bot.answer_callback_query(c.id)
            return

        if action == "F" and arg:
            cfg = await get_command_config(arg)
            if cfg:
                await update_command_config(
                    arg, free_enabled=1 - int(bool(cfg.get("free_enabled")))
                )
                await refresh_dynamic_route_map()
            cfg = await get_command_config(arg)
            await edit(
                _adm_scr(f"\n<b>{html_esc(arg)}</b> · Free users updated"),
                _kb_cmd_detail(arg, cfg, c.from_user.id) if cfg else _kb_main(c.from_user.id, is_dev),
            )
            await bot.answer_callback_query(c.id)
            return

        if action == "P" and arg:
            cfg = await get_command_config(arg)
            if cfg:
                await update_command_config(
                    arg, requires_proxy=1 - int(bool(cfg.get("requires_proxy")))
                )
                await refresh_dynamic_route_map()
            cfg = await get_command_config(arg)
            await edit(
                _adm_scr(f"\n<b>{html_esc(arg)}</b> · Proxy required updated"),
                _kb_cmd_detail(arg, cfg, c.from_user.id) if cfg else _kb_main(c.from_user.id, is_dev),
            )
            await bot.answer_callback_query(c.id)
            return

        if action == "st" and arg:
            cfg = await get_command_config(arg)
            if not cfg:
                await bot.answer_callback_query(c.id)
                return
            await edit(
                _adm_scr(
                    f"\n<b>{html_esc(arg)}</b>\n"
                    f"Usage <code>{cfg.get('usage_count') or 0}</code>\n"
                    f"Errors <code>{cfg.get('error_count') or 0}</code>\n"
                    f"Checks <code>{cfg.get('stat_checks') or 0}</code>\n"
                    f'{pe("live", "")} Live <code>{cfg.get("stat_live") or 0}</code> · '
                    f'{pe("charged", "")} Charged <code>{cfg.get("stat_charged") or 0}</code>'
                ),
                _kb_cmd_detail(arg, cfg, c.from_user.id),
            )
            await bot.answer_callback_query(c.id)
            return

        if action == "up" and arg:
            state.admin_wizard[c.from_user.id] = {
                "flow": "upload_api",
                "name": arg,
            }
            await bot.answer_callback_query(c.id)
            await edit(
                f'{pe("pin", "")} Send <b>checker .py</b> for <code>{html_esc(arg)}</code> '
                f"(must define <code>check_{arg}</code> or <code>check_*</code>)"
            )
            return

        if action == "tr" and arg:
            state.admin_wizard[c.from_user.id] = {"flow": "rename_trigger", "name": arg}
            await bot.answer_callback_query(c.id)
            await edit(
                f'{pe("pin", "")} New trigger for <code>{html_esc(arg)}</code> '
                f"(letters/digits, no /):"
            )
            return

        if action == "dn" and arg:
            state.admin_wizard[c.from_user.id] = {"flow": "display_name", "name": arg}
            await bot.answer_callback_query(c.id)
            await edit(
                f'{pe("pin", "")} Display name (gateway label) for '
                f"<code>{html_esc(arg)}</code>:"
            )
            return

        if action == "gd" and arg:
            state.admin_wizard[c.from_user.id] = {"flow": "gate_desc", "name": arg}
            await bot.answer_callback_query(c.id)
            await edit(
                f'{pe("pin", "")} <b>Gate description</b> for <code>{html_esc(arg)}</code>\n'
                f"<i>/gates card. Send <code>-</code> for default line.</i>"
            )
            return

        if action == "gp" and arg:
            state.admin_wizard[c.from_user.id] = {"flow": "gate_photo", "name": arg}
            await bot.answer_callback_query(c.id)
            await edit(
                f'{pe("pin", "")} Send a <b>photo</b> for <code>{html_esc(arg)}</code> '
                f"(/gates image)"
            )
            return

        if action == "gcp" and arg:
            await update_command_config(arg, gate_photo_file_id=None)
            cfg = await get_command_config(arg)
            await edit(
                _adm_scr(f"\n<b>{html_esc(arg)}</b> — gate photo → <code>default.jpg</code>"),
                _kb_cmd_detail(arg, cfg, c.from_user.id) if cfg else _kb_main(c.from_user.id, is_dev),
            )
            await bot.answer_callback_query(c.id)
            return

        for fld, key, action_code in (
            ("sc", "single_cost", "sc"),
            ("mc", "mass_cost", "mc"),
            ("ml", "mass_limit", "ml"),
            ("mw", "mass_workers", "mw"),
            ("rl", "rate_limit_seconds", "rl"),
        ):
            if action == action_code and arg:
                state.admin_wizard[c.from_user.id] = {
                    "flow": "set_int",
                    "name": arg,
                    "field": key,
                }
                await bot.answer_callback_query(c.id)
                labels = {
                    "single_cost": "single credit cost",
                    "mass_cost": "mass credit cost",
                    "mass_limit": "mass item limit",
                    "mass_workers": "mass parallel workers (1–100)",
                    "rate_limit_seconds": "per-user rate limit (0=off)",
                }
                await edit(
                    f'{pe("pin", "")} Send integer for <b>{labels[key]}</b> '
                    f"(<code>{html_esc(arg)}</code>):"
                )
                return

        if action == "dl" and arg:
            state.admin_wizard[c.from_user.id] = {"flow": "confirm_del", "name": arg}
            kb = types.InlineKeyboardMarkup()
            kb.row(
                inline_btn("Yes delete", callback_data=pack_cb(f"p:DY:{arg}", c.from_user.id), emoji_key="ban", style="danger"),
                inline_btn("Cancel", callback_data=pack_cb(f"p:n:{arg}", c.from_user.id), emoji_key="folder", style="primary"),
            )
            await edit(
                _adm_scr(
                    f"\nDelete <b>{html_esc(arg)}</b> from DB?\n"
                    f"<i>Package folder not deleted</i>"
                ),
                kb,
            )
            await bot.answer_callback_query(c.id)
            return

        if action == "DY" and arg:
            await delete_command_config(arg)
            await refresh_dynamic_route_map()
            state.admin_wizard.pop(c.from_user.id, None)
            configs = await get_all_command_configs()
            await edit(
                _adm_scr(f"\nDeleted <b>{html_esc(arg)}</b>"),
                _kb_commands_list(configs, c.from_user.id),
            )
            await bot.answer_callback_query(c.id)
            return

        if action == "ey":
            g = await get_eye_group()
            if g:
                txt = _adm_scr(
                    f"\n<b>Eye group</b>\n"
                    f"Name <code>{html_esc(g.get('title') or '-')}</code>\n"
                    f"Chat ID <code>{html_esc(str(g.get('chat_id') or '-'))}</code>\n"
                    f"Forwarded <code>{int(g.get('count') or 0)}</code>"
                )
            else:
                txt = _adm_scr(
                    f"\n<b>Eye group</b>\n"
                    f"<i>Not configured.</i>\n"
                    f"Add bot to a group and send <code>/set eye</code> there."
                )
            kb = types.InlineKeyboardMarkup()
            kb.row(inline_btn("Remove eye group", callback_data=pack_cb("p:erd", c.from_user.id), emoji_key="ban", style="danger"))
            kb.row(inline_btn("« Back", callback_data=pack_cb("p:m", c.from_user.id), emoji_key="folder", style="primary"))
            await edit(txt, kb)
            await bot.answer_callback_query(c.id)
            return

        if action == "erd":
            await clear_eye_group()
            await edit(_adm_scr("\n<b>Eye group removed</b>"), _kb_main(c.from_user.id, is_dev))
            await bot.answer_callback_query(c.id)
            return

        if action == "us":
            await edit(_adm_scr("\n<b>Users & credits</b>"), _kb_users_menu(c.from_user.id))
            await bot.answer_callback_query(c.id)
            return

        if action == "ul":
            users = await get_all_users_with_credits()
            lines = []
            for u in users[:80]:
                b = "🚫" if u.get("banned") else "✓"
                fn = str(u.get("first_name") or "").strip()
                un = str(u.get("username") or "").strip()
                if not fn and not un:
                    try:
                        ch = await bot.get_chat(int(u["user_id"]))
                        fn = str(getattr(ch, "first_name", "") or "").strip()
                        ln = str(getattr(ch, "last_name", "") or "").strip()
                        un = str(getattr(ch, "username", "") or "").strip()
                        full = " ".join(x for x in (fn, ln) if x).strip()
                        if full:
                            fn = full
                        if fn or un:
                            await ensure_user(
                                int(u["user_id"]),
                                un or None,
                                fn or None,
                            )
                    except Exception:
                        pass
                disp = fn or (f"@{un}" if un else "User")
                who = f'<a href="tg://user?id={u["user_id"]}">{html_esc(disp[:32])}</a>'
                lines.append(
                    f"{b} {who} · "
                    f'<code>{u.get("credits", 0)}</code> cr · '
                    f"<code>{u['user_id']}</code>"
                )
            more = f"\n… +{len(users) - 80} more" if len(users) > 80 else ""
            await edit(
                _adm_scr("\n<b>User list</b>\n" + "\n".join(lines[:80]) + more),
                _kb_users_menu(c.from_user.id),
            )
            await bot.answer_callback_query(c.id)
            return

        if action == "uca":
            state.admin_wizard[c.from_user.id] = {"flow": "add_cred_uid"}
            await bot.answer_callback_query(c.id)
            await edit(f'{pe("pin", "")} Send <b>Telegram user ID</b> to add credits to:')
            return

        if action == "ucr":
            state.admin_wizard[c.from_user.id] = {"flow": "rem_cred_uid"}
            await bot.answer_callback_query(c.id)
            await edit(f'{pe("pin", "")} Send <b>user ID</b> to remove credits from:')
            return

        if action == "ucs":
            state.admin_wizard[c.from_user.id] = {"flow": "set_cred_uid"}
            await bot.answer_callback_query(c.id)
            await edit(f'{pe("pin", "")} Send <b>user ID</b> to set credits:')
            return

        if action == "bb":
            bins = await banned_bin_list_all()
            tail = f"\n… +{len(bins) - 24} more" if len(bins) > 24 else ""
            shown = (
                "\n".join(f"<code>{html_esc(b)}</code>" for b in bins[:24]) or "<i>none</i>"
            )
            await edit(
                _adm_scr(
                    f"\n<b>Banned BINs</b> · <code>{len(bins)}</code>\n{shown}{tail}"
                ),
                _kb_bin_bans(bins, c.from_user.id),
            )
            await bot.answer_callback_query(c.id)
            return

        if action == "ba":
            state.admin_wizard[c.from_user.id] = {"flow": "binban_add"}
            await bot.answer_callback_query(c.id)
            await edit(
                f'{pe("pin", "")} Send <b>6-digit BIN</b> to ban (or <code>cancel</code>):',
            )
            return

        if action == "bd" and arg:
            await banned_bin_remove(arg)
            bins = await banned_bin_list_all()
            tail = f"\n… +{len(bins) - 24} more" if len(bins) > 24 else ""
            shown = (
                "\n".join(f"<code>{html_esc(b)}</code>" for b in bins[:24]) or "<i>none</i>"
            )
            await edit(
                _adm_scr(
                    f"\n<b>Banned BINs</b> · <code>{len(bins)}</code>\n{shown}{tail}"
                ),
                _kb_bin_bans(bins, c.from_user.id),
            )
            await bot.answer_callback_query(c.id, "Removed")
            return

        if action == "bc":
            state.admin_wizard[c.from_user.id] = {"flow": "broadcast"}
            await bot.answer_callback_query(c.id)
            await edit(f'{pe("pin", "")} Send the message to broadcast (HTML ok):')
            return

        if action == "ac":
            from core.reserved_commands import RESERVED_COMMANDS

            state.admin_wizard[c.from_user.id] = {"flow": "addcmd_name"}
            await bot.answer_callback_query(c.id)
            await bot.edit_message_text(
                f'{pe("pin", "")} <b>New command</b>\n'
                f"Name: lowercase <code>a-z</code> <code>0-9</code> <code>_</code> "
                f"(e.g. <code>stripe</code>)\n"
                f"Reserved: {', '.join(sorted(RESERVED_COMMANDS)[:15])}…",
                c.message.chat.id,
                c.message.message_id,
                disable_web_page_preview=True,
            )
            return

        await bot.answer_callback_query(c.id)

    @bot.callback_query_handler(func=lambda c: cb_action(c.data) in ("addcmd:yes", "addcmd:no"))
    async def cb_addcmd_confirm(c):
        if str(c.from_user.id) != str(c.data).split("|")[-1]:
            await bot.answer_callback_query(c.id, "This button is not for you.", show_alert=True)
            return
        if not await dev(c.from_user.id):
            await bot.answer_callback_query(c.id)
            return
        w = state.admin_wizard.get(c.from_user.id)
        if not w or w.get("flow") != "addcmd" or w.get("step") != "confirm_add":
            await bot.answer_callback_query(c.id)
            return
        if cb_action(c.data) == "addcmd:no":
            state.admin_wizard.pop(c.from_user.id, None)
            await bot.answer_callback_query(c.id)
            try:
                await bot.edit_message_text(
                    _adm_scr("\nCancelled. Use /addcommand to start over."),
                    c.message.chat.id,
                    c.message.message_id,
                )
            except Exception:
                pass
            return
        name = w["name"]
        body = w.get("upload_body")
        info_dict = w.get("upload_info")
        resp_map = w.get("resp_map")
        if not body or not info_dict:
            await bot.answer_callback_query(c.id)
            return
        from command_upload.parser import CheckFunctionInfo
        from command_upload import generate_api_py

        info = CheckFunctionInfo(
            name=info_dict["name"],
            param_names=info_dict.get("param_names", []),
            is_async=info_dict.get("is_async", True),
            has_card_param=info_dict.get("has_card_param", True),
            facilities=info_dict.get("facilities", []),
        )
        pdir = Path("commands") / name
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "__init__.py").write_text("")
        (pdir / "checker.py").write_text(body, encoding="utf-8")
        (pdir / "api.py").write_text(generate_api_py(name, info), encoding="utf-8")
        (pdir / "responses.json").write_text(
            json.dumps(resp_map or {"live": [], "charged": []}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (pdir / "single.py").write_text(
            '"""Single checks — logic in commands.runner."""\nfrom commands.runner import run_single\n\n__all__ = ["run_single"]\n',
            encoding="utf-8",
        )
        (pdir / "mass.py").write_text(
            '"""Mass checks — logic in commands.runner."""\nfrom commands.runner import run_mass\n\n__all__ = ["run_mass"]\n',
            encoding="utf-8",
        )
        invalidate_api_module(name)
        w["api_ok"] = True
        w["requires_proxy"] = "proxy" in (info_dict.get("facilities") or [])
        w["step"] = "single_yn"
        w.pop("upload_body", None)
        w.pop("upload_info", None)
        w.pop("resp_map", None)
        kb = types.InlineKeyboardMarkup()
        kb.row(
            inline_btn("Single yes", callback_data=pack_cb("ac1", c.from_user.id), emoji_key="live", style="success"),
            inline_btn("Single no", callback_data=pack_cb("ac0", c.from_user.id), emoji_key="dead", style="danger"),
        )
        try:
            await bot.edit_message_text(
                _adm_scr("\nEnable <b>single</b> mode?"),
                c.message.chat.id,
                c.message.message_id,
                reply_markup=kb,
                disable_web_page_preview=True,
            )
        except Exception:
            pass
        await bot.answer_callback_query(c.id)

    @bot.callback_query_handler(func=lambda c: cb_action(c.data) in ("ac1", "ac0", "ac2", "ac3"))
    async def cb_addcmd_yn(c):
        if str(c.from_user.id) != str(c.data).split("|")[-1]:
            await bot.answer_callback_query(c.id, "This button is not for you.", show_alert=True)
            return
        if not await dev(c.from_user.id):
            await bot.answer_callback_query(c.id)
            return
        w = state.admin_wizard.get(c.from_user.id)
        if not w or w.get("flow") != "addcmd":
            await bot.answer_callback_query(c.id)
            return
        data = cb_action(c.data)
        if w.get("step") == "single_yn":
            w["single_enabled"] = data == "ac1"
            w["step"] = "mass_yn"
            kb = types.InlineKeyboardMarkup()
            kb.row(
                inline_btn("Yes mass", callback_data=pack_cb("ac2", c.from_user.id), emoji_key="rocket", style="success"),
                inline_btn("No mass", callback_data=pack_cb("ac3", c.from_user.id), emoji_key="ban", style="danger"),
            )
            try:
                await bot.edit_message_text(
                    _adm_scr("\nEnable <b>mass</b> mode?"),
                    c.message.chat.id,
                    c.message.message_id,
                    reply_markup=kb,
                )
            except Exception:
                pass
            await bot.answer_callback_query(c.id)
            return
        if w.get("step") == "mass_yn":
            w["mass_enabled"] = data == "ac2"
            if not w.get("single_enabled") and not w.get("mass_enabled"):
                state.admin_wizard.pop(c.from_user.id, None)
                await bot.answer_callback_query(c.id)
                await bot.edit_message_text(
                    f'{pe("error", "")} Enable at least single or mass',
                    c.message.chat.id,
                    c.message.message_id,
                    disable_web_page_preview=True,
                )
                return
            await bot.answer_callback_query(c.id)
            if w.get("single_enabled"):
                w["step"] = "cost_s"
                await bot.edit_message_text(
                    f'{pe("pin", "")} <b>Single</b> credit cost (integer):',
                    c.message.chat.id,
                    c.message.message_id,
                    disable_web_page_preview=True,
                )
            else:
                w["single_cost"] = 0
                w["step"] = "cost_m"
                await bot.edit_message_text(
                    f'{pe("pin", "")} <b>Mass</b> credit cost (integer):',
                    c.message.chat.id,
                    c.message.message_id,
                    disable_web_page_preview=True,
                )
            return
        await bot.answer_callback_query(c.id)

    @bot.message_handler(
        content_types=["document"],
        func=lambda m: m.from_user.id == ADMIN_ID
        and (state.admin_wizard.get(m.from_user.id) or {}).get("flow") == "upload_api",
    )
    async def admin_upload_api(msg):
        w = state.admin_wizard.get(msg.from_user.id)
        if not w:
            return
        name = w["name"]
        if not msg.document or not (msg.document.file_name or "").endswith(".py"):
            await bot.reply_to(
                msg,
                f'{pe("error", "")} Send a <b>.py</b> file',
                disable_web_page_preview=True,
            )
            return
        try:
            fi = await bot.get_file(msg.document.file_id)
            raw = await bot.download_file(fi.file_path)
            body = raw.decode("utf-8", errors="replace")
        except Exception as e:
            await bot.reply_to(msg, f'{pe("error", "")} {e}', disable_web_page_preview=True)
            return
        from command_upload import discover_check_function, validate_checker, generate_api_py

        info = discover_check_function(body, name)
        if not info:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} File must define <code>check_{name}</code> (or <code>check_*</code>) with card param.',
                disable_web_page_preview=True,
            )
            return
        st = await bot.reply_to(
            msg,
            f'{pe("refresh", "")} Validating…',
            disable_web_page_preview=True,
        )
        validation = await validate_checker(name, body, info, write_to_commands_dir=False)
        if not validation["valid"]:
            try:
                await bot.delete_message(msg.chat.id, st.message_id)
            except Exception:
                pass
            await bot.reply_to(
                msg,
                f'{pe("error", "")} Validation failed: {html_esc(validation.get("error") or "unknown")}',
                disable_web_page_preview=True,
            )
            return
        pdir = Path("commands") / name
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "__init__.py").write_text("")
        (pdir / "checker.py").write_text(body, encoding="utf-8")
        (pdir / "api.py").write_text(generate_api_py(name, info), encoding="utf-8")
        if not (pdir / "single.py").exists():
            (pdir / "single.py").write_text(
                '"""Single checks — logic in commands.runner."""\nfrom commands.runner import run_single\n\n__all__ = ["run_single"]\n',
                encoding="utf-8",
            )
        if not (pdir / "mass.py").exists():
            (pdir / "mass.py").write_text(
                '"""Mass checks — logic in commands.runner."""\nfrom commands.runner import run_mass\n\n__all__ = ["run_mass"]\n',
                encoding="utf-8",
            )
        await update_command_config(name, api_path=str(pdir / "api.py"))
        invalidate_api_module(name)
        try:
            await bot.delete_message(msg.chat.id, st.message_id)
        except Exception:
            pass
        state.admin_wizard.pop(msg.from_user.id, None)
        facilities_txt = ", ".join(validation.get("facilities") or []) or "none"
        await bot.reply_to(
            msg,
            f'{pe("live", "")} <b>checker.py</b> + <b>api.py</b> saved for <code>{name}</code>\n'
            f"Facilities: <code>{html_esc(facilities_txt)}</code>",
            disable_web_page_preview=True,
        )

    @bot.message_handler(
        content_types=["photo"],
        func=lambda m: m.from_user.id == ADMIN_ID
        and (state.admin_wizard.get(m.from_user.id) or {}).get("flow") == "gate_photo",
    )
    async def admin_gate_photo(msg):
        w = state.admin_wizard.get(msg.from_user.id)
        if not w or w.get("flow") != "gate_photo":
            return
        name = w["name"]
        fid = msg.photo[-1].file_id
        await update_command_config(name, gate_photo_file_id=fid)
        state.admin_wizard.pop(msg.from_user.id, None)
        await bot.reply_to(
            msg,
            f'{pe("live", "")} Gate photo saved · <code>{html_esc(name)}</code>',
            disable_web_page_preview=True,
        )

    @bot.message_handler(
        content_types=["document"],
        func=lambda m: m.from_user.id == ADMIN_ID
        and (state.admin_wizard.get(m.from_user.id) or {}).get("flow") == "gate_photo",
    )
    async def admin_gate_photo_doc(msg):
        w = state.admin_wizard.get(msg.from_user.id)
        if not w or w.get("flow") != "gate_photo":
            return
        name = w["name"]
        doc = msg.document
        if not doc or not (doc.mime_type or "").startswith("image/"):
            await bot.reply_to(
                msg,
                f'{pe("error", "")} Send a <b>photo</b> or image file',
                disable_web_page_preview=True,
            )
            return
        await update_command_config(name, gate_photo_file_id=doc.file_id)
        state.admin_wizard.pop(msg.from_user.id, None)
        await bot.reply_to(
            msg,
            f'{pe("live", "")} Gate photo saved · <code>{html_esc(name)}</code>',
            disable_web_page_preview=True,
        )

    @bot.message_handler(
        content_types=["text"],
        func=lambda m: m.from_user.id == ADMIN_ID
        and bool(state.admin_wizard.get(m.from_user.id))
        and (not m.text or not m.text.startswith("/")),
    )
    async def admin_wizard_text(msg):
        w = state.admin_wizard[msg.from_user.id]
        flow = w.get("flow")
        text = (msg.text or "").strip()

        async def done_ok(msg_txt):
            state.admin_wizard.pop(msg.from_user.id, None)
            await bot.reply_to(msg, msg_txt, disable_web_page_preview=True)

        if flow == "rename_trigger":
            trig = re.sub(r"[^\w]", "", text).lower()
            if not trig or len(trig) > 32:
                await bot.reply_to(
                    msg, f'{pe("error", "")} Invalid trigger', disable_web_page_preview=True
                )
                return
            from core.reserved_commands import RESERVED_COMMANDS

            if trig in RESERVED_COMMANDS:
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} Reserved command name',
                    disable_web_page_preview=True,
                )
                return
            nm = w["name"]
            if await trigger_exists(trig, exclude_name=nm):
                await bot.reply_to(
                    msg, f'{pe("error", "")} Trigger taken', disable_web_page_preview=True
                )
                return
            await update_command_config(nm, trigger=trig)
            await refresh_dynamic_route_map()
            await done_ok(
                f'{pe("live", "")} Trigger <code>/{trig}</code> · refresh done'
            )
            return

        if flow == "display_name":
            await update_command_config(w["name"], display_name=text[:80] or None)
            await done_ok(f'{pe("live", "")} Display name updated')
            return

        if flow == "gate_desc":
            nm = w["name"]
            if text in ("-", ""):
                await update_command_config(nm, gate_description=None)
            else:
                await update_command_config(nm, gate_description=text[:2048])
            await done_ok(f'{pe("live", "")} Gate text saved')
            return

        if flow == "gate_photo":
            await bot.reply_to(
                msg,
                f'{pe("pin", "")} Send a <b>photo</b> (not text)',
                disable_web_page_preview=True,
            )
            return

        if flow == "set_int":
            try:
                v = max(0, int(text))
            except ValueError:
                await bot.reply_to(
                    msg, f'{pe("error", "")} Integer required', disable_web_page_preview=True
                )
                return
            if w.get("field") == "mass_workers":
                v = max(1, min(100, v))
            await update_command_config(w["name"], **{w["field"]: v})
            await refresh_dynamic_route_map()
            await done_ok(f'{pe("live", "")} Updated')
            return

        if flow == "add_cred_uid":
            try:
                uid = int(text)
            except ValueError:
                await bot.reply_to(
                    msg, f'{pe("error", "")} Numeric user ID', disable_web_page_preview=True
                )
                return
            w["flow"] = "add_cred_amt"
            w["target_uid"] = uid
            await bot.reply_to(
                msg,
                f'{pe("pin", "")} Amount to <b>add</b> for <code>{uid}</code>:',
                disable_web_page_preview=True,
            )
            return

        if flow == "add_cred_amt":
            try:
                amt = int(text)
            except ValueError:
                return
            uid = w["target_uid"]
            await add_credits(uid, amt)
            state.admin_wizard.pop(msg.from_user.id, None)
            await bot.reply_to(
                msg,
                f'{pe("live", "")} Added <code>{amt}</code> → user <code>{uid}</code>',
                disable_web_page_preview=True,
            )
            return

        if flow == "rem_cred_uid":
            try:
                uid = int(text)
            except ValueError:
                return
            w["flow"] = "rem_cred_amt"
            w["target_uid"] = uid
            await bot.reply_to(
                msg,
                f'{pe("pin", "")} Amount to <b>remove</b> from <code>{uid}</code>:',
                disable_web_page_preview=True,
            )
            return

        if flow == "rem_cred_amt":
            try:
                amt = int(text)
            except ValueError:
                return
            uid = w["target_uid"]
            await add_credits(uid, -amt)
            state.admin_wizard.pop(msg.from_user.id, None)
            await bot.reply_to(
                msg,
                f'{pe("live", "")} Removed <code>{amt}</code> from <code>{uid}</code>',
                disable_web_page_preview=True,
            )
            return

        if flow == "set_cred_uid":
            try:
                uid = int(text)
            except ValueError:
                return
            w["flow"] = "set_cred_amt"
            w["target_uid"] = uid
            await bot.reply_to(
                msg,
                f'{pe("pin", "")} New <b>balance</b> for <code>{uid}</code>:',
                disable_web_page_preview=True,
            )
            return

        if flow == "set_cred_amt":
            try:
                amt = max(0, int(text))
            except ValueError:
                return
            uid = w["target_uid"]
            await set_credits(uid, amt)
            state.admin_wizard.pop(msg.from_user.id, None)
            await bot.reply_to(
                msg,
                f'{pe("live", "")} User <code>{uid}</code> → <code>{amt}</code> credits',
                disable_web_page_preview=True,
            )
            return

        if flow == "binban_add":
            low = text.lower()
            if low == "cancel":
                state.admin_wizard.pop(msg.from_user.id, None)
                await bot.reply_to(
                    msg, f'{pe("folder", "")} Cancelled', disable_web_page_preview=True
                )
                return
            ok, b6 = await banned_bin_add(text)
            state.admin_wizard.pop(msg.from_user.id, None)
            if not ok or not b6:
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} Need a valid <b>6-digit BIN</b>',
                    disable_web_page_preview=True,
                )
                return
            await bot.reply_to(
                msg,
                f'{pe("ban", "")} Banned <code>{b6}</code>',
                disable_web_page_preview=True,
            )
            return

        if flow == "broadcast":
            state.admin_wizard.pop(msg.from_user.id, None)
            uids = await get_all_user_ids(active_only=True)
            ok = fail = 0
            for uid in uids:
                try:
                    await bot.send_message(uid, text, disable_web_page_preview=True)
                    ok += 1
                    await asyncio.sleep(0.04)
                except Exception:
                    fail += 1
            await bot.reply_to(
                msg,
                f'{pe("chart", "")} Broadcast: <code>{ok}</code> ok · <code>{fail}</code> fail',
                disable_web_page_preview=True,
            )
            return

        if flow == "addcmd_name":
            name = re.sub(r"[^\w]", "", text.lower())
            if not name or not re.match(r"^[a-z][a-z0-9_]{0,30}$", name):
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} Use lowercase name like <code>stripe</code>',
                    disable_web_page_preview=True,
                )
                return
            from core.reserved_commands import RESERVED_COMMANDS

            if name in RESERVED_COMMANDS:
                await bot.reply_to(
                    msg, f'{pe("error", "")} Reserved', disable_web_page_preview=True
                )
                return
            if await command_name_exists(name):
                await bot.reply_to(
                    msg, f'{pe("error", "")} Name exists', disable_web_page_preview=True
                )
                return
            w.clear()
            w.update({"flow": "addcmd", "step": "wait_api", "name": name})
            await bot.reply_to(
                msg,
                f'{pe("pin", "")} Upload your <b>checker .py</b> for <code>{name}</code>\n'
                f"(e.g. like cashfree_checker.py — must define <code>check_{name}</code> or <code>check_*</code> with card param)",
                disable_web_page_preview=True,
            )
            return

        if flow == "addcmd" and w.get("step") == "cost_s":
            try:
                sc = max(0, int(text))
            except ValueError:
                return
            w["single_cost"] = sc
            if w.get("mass_enabled"):
                w["step"] = "cost_m"
                await bot.reply_to(
                    msg,
                    f'{pe("pin", "")} <b>Mass</b> credit cost:',
                    disable_web_page_preview=True,
                )
            else:
                w["mass_cost"] = 0
                await _finalize_addcommand(bot, msg, w)
            return

        if flow == "addcmd" and w.get("step") == "cost_m":
            try:
                mc = max(0, int(text))
            except ValueError:
                return
            w["mass_cost"] = mc
            await _finalize_addcommand(bot, msg, w)
            return

    @bot.message_handler(
        content_types=["document"],
        func=lambda m: m.from_user.id == ADMIN_ID
        and (state.admin_wizard.get(m.from_user.id) or {}).get("flow") == "addcmd"
        and (state.admin_wizard.get(m.from_user.id) or {}).get("step") == "wait_api",
    )
    async def admin_addcmd_doc(msg):
        w = state.admin_wizard.get(msg.from_user.id)
        if not w or not msg.document:
            return
        name = w["name"]
        if not (msg.document.file_name or "").endswith(".py"):
            await bot.reply_to(
                msg,
                f'{pe("error", "")} Send a <b>.py</b> file',
                disable_web_page_preview=True,
            )
            return
        try:
            fi = await bot.get_file(msg.document.file_id)
            raw = await bot.download_file(fi.file_path)
            body = raw.decode("utf-8", errors="replace")
        except Exception as e:
            await bot.reply_to(msg, f'{pe("error", "")} {e}', disable_web_page_preview=True)
            return
        from command_upload import discover_check_function, validate_checker, generate_api_py

        info = discover_check_function(body, name)
        if not info:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} File must define <code>check_{name}</code> (or another <code>check_*</code>) '
                f"with a card parameter.",
                disable_web_page_preview=True,
            )
            return
        status_msg = await bot.reply_to(
            msg,
            f'{pe("refresh", "")} Validating with test card…',
            disable_web_page_preview=True,
        )
        validation = await validate_checker(name, body, info, write_to_commands_dir=False)
        if not validation["valid"]:
            try:
                await bot.delete_message(msg.chat.id, status_msg.message_id)
            except Exception:
                pass
            await bot.reply_to(
                msg,
                f'{pe("error", "")} Validation failed: {html_esc(validation.get("error") or "unknown")}',
                disable_web_page_preview=True,
            )
            return
        last_lines = (validation.get("last_lines") or "").strip() or "(no output)"
        facilities = validation.get("facilities") or []
        facilities_txt = ", ".join(facilities) if facilities else "none"
        try:
            await bot.delete_message(msg.chat.id, status_msg.message_id)
        except Exception:
            pass
        w["upload_body"] = body
        w["upload_info"] = {
            "name": info.name,
            "param_names": info.param_names,
            "is_async": info.is_async,
            "has_card_param": info.has_card_param,
            "facilities": info.facilities,
        }
        w["step"] = "wait_resp_json"
        preview_esc = html_esc(last_lines[:260])
        await bot.reply_to(
            msg,
            _adm_scr(
                f"\n{pe('live', '')} <b>Valid</b> · <code>{info.name}</code>\n"
                f"Facilities: <code>{html_esc(facilities_txt)}</code>\n"
                f"<b>Last lines:</b>\n<pre>{preview_esc}</pre>\n\n"
                f"Now send <b>responses.json</b> file with:\n"
                f'<pre>{{\n  "live": ["1000: Approved"],\n  "charged": []\n}}</pre>'
            ),
            disable_web_page_preview=True,
        )

    @bot.message_handler(
        content_types=["document"],
        func=lambda m: m.from_user.id == ADMIN_ID
        and (state.admin_wizard.get(m.from_user.id) or {}).get("flow") == "addcmd"
        and (state.admin_wizard.get(m.from_user.id) or {}).get("step") == "wait_resp_json",
    )
    async def admin_addcmd_resp_json(msg):
        w = state.admin_wizard.get(msg.from_user.id)
        if not w:
            return
        if not msg.document or not (msg.document.file_name or "").lower().endswith(".json"):
            await bot.reply_to(
                msg,
                f'{pe("error", "")} Send a <b>.json</b> file',
                disable_web_page_preview=True,
            )
            return
        try:
            fi = await bot.get_file(msg.document.file_id)
            raw = await bot.download_file(fi.file_path)
            data = json.loads(raw.decode("utf-8", errors="replace"))
        except Exception as e:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} Invalid JSON: {html_esc(str(e))}',
                disable_web_page_preview=True,
            )
            return
        if not isinstance(data, dict):
            await bot.reply_to(
                msg,
                f'{pe("error", "")} JSON root must be an object',
                disable_web_page_preview=True,
            )
            return
        live = data.get("live", [])
        charged = data.get("charged", [])
        if isinstance(live, str):
            live = [live]
        if isinstance(charged, str):
            charged = [charged]
        if not isinstance(live, list) or not isinstance(charged, list):
            await bot.reply_to(
                msg,
                f'{pe("error", "")} <code>live</code> and <code>charged</code> must be string or list',
                disable_web_page_preview=True,
            )
            return
        live = [str(x).strip() for x in live if str(x).strip()]
        charged = [str(x).strip() for x in charged if str(x).strip()]
        w["resp_map"] = {"live": live, "charged": charged}
        w["step"] = "confirm_add"
        kb = types.InlineKeyboardMarkup()
        kb.row(
            inline_btn("Yes, add it", callback_data=pack_cb("addcmd:yes", msg.from_user.id), emoji_key="live", style="success"),
            inline_btn("No, cancel", callback_data=pack_cb("addcmd:no", msg.from_user.id), emoji_key="dead", style="danger"),
        )
        await bot.reply_to(
            msg,
            _adm_scr(
                f"\n<b>responses.json loaded</b>\n"
                f"live: <code>{len(live)}</code> · charged: <code>{len(charged)}</code>\n\n"
                f"Add this checker now?"
            ),
            reply_markup=kb,
            disable_web_page_preview=True,
        )


def _new_cmd_broadcast_msg(name: str, trig: str, single_enabled: bool, mass_enabled: bool, single_cost: int, mass_cost: int) -> str:
    parts = []
    if single_enabled:
        parts.append(f"Single <code>{single_cost}</code> cr")
    if mass_enabled:
        parts.append(f"Mass <code>{mass_cost}</code> cr")
    cost_txt = " · ".join(parts) if parts else ""
    body = (
        f"{pe('live', '')} Admin just dropped a fresh checker — <b>{html_esc(name)}</b>\n\n"
        f"<b>Try it now:</b>\n<code>/{trig}</code> cc|mm|yy|cvv\n\n"
    )
    if cost_txt:
        body += f"{cost_txt}\n\n"
    body += f"{pe('zap', '⚡')} Don't sleep on it — be the first to test it out!"
    return (
        f"{pe('rocket', '🚀')} <b>NEW GATE ADDED!</b>\n"
        f"{_SEP}\n"
        f"{body}"
    )


async def _broadcast_new_command(bot, name: str, trig: str, single_enabled: bool, mass_enabled: bool, single_cost: int, mass_cost: int):
    """Background: broadcast new command announcement to all users."""
    text = _new_cmd_broadcast_msg(name, trig, single_enabled, mass_enabled, single_cost, mass_cost)
    uids = await get_all_user_ids(active_only=True)
    for uid in uids:
        try:
            await bot.send_message(uid, text, disable_web_page_preview=True)
            await asyncio.sleep(0.04)
        except Exception:
            pass


async def _finalize_addcommand(bot, msg, w):
    name = w["name"]
    if not w.get("single_enabled") and not w.get("mass_enabled"):
        state.admin_wizard.pop(msg.from_user.id, None)
        await bot.reply_to(
            msg,
            f'{pe("error", "")} Enable at least one mode',
            disable_web_page_preview=True,
        )
        return
    trig = name[:16]
    n = 0
    while await trigger_exists(trig) and n < 50:
        trig = f"{name[:10]}_{n}"
        n += 1
    from core.reserved_commands import RESERVED_COMMANDS

    while trig in RESERVED_COMMANDS:
        trig = f"{trig}_x"
    single_enabled = bool(w.get("single_enabled"))
    mass_enabled = bool(w.get("mass_enabled"))
    single_cost = int(w.get("single_cost", 1))
    mass_cost = int(w.get("mass_cost", 10))
    requires_proxy = bool(w.get("requires_proxy"))
    await add_command_config(
        name=name,
        trigger=trig,
        single_enabled=single_enabled,
        mass_enabled=mass_enabled,
        single_cost=single_cost,
        mass_cost=mass_cost,
        mass_limit=50,
        api_path=str(Path("commands") / name / "api.py"),
        requires_proxy=requires_proxy,
    )
    invalidate_api_module(name)
    await refresh_dynamic_route_map()
    state.admin_wizard.pop(msg.from_user.id, None)
    asyncio.create_task(_broadcast_new_command(bot, name, trig, single_enabled, mass_enabled, single_cost, mass_cost))
    await bot.reply_to(
        msg,
        f'{pe("live", "")} Command <b>{name}</b> live · trigger <code>/{trig}</code>\n'
        f"Broadcasting to users…",
        disable_web_page_preview=True,
    )
