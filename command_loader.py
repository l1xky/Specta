"""Wire /trigger commands from the database into the bot."""
from core import state
from core.bot_checks import base_checks
from commands.runner import cmd_requires_user_proxy, run_mass, run_single
from core.config import ADMIN_ID
from db import can_use_checker, get_command_config, get_all_command_configs
from utils.premium_emojis import pe
from utils.utils_helpers import html_esc, parse_cc_list


async def refresh_dynamic_route_map():
    """Rebuild state.dynamic_route_map from command_config."""
    configs = await get_all_command_configs()
    m = {}
    for c in configs:
        if not c.get("enabled"):
            continue
        t = (c.get("trigger") or "").strip().lstrip("/").lower()
        if not t:
            continue
        if c.get("single_enabled"):
            m[t] = {"name": c["name"], "mode": "single"}
        if c.get("mass_enabled"):
            m[f"m{t}"] = {"name": c["name"], "mode": "mass_inline"}
            m[f"{t}txt"] = {"name": c["name"], "mode": "mass_file"}
    state.dynamic_route_map = m
    try:
        from core.bot_app import bot as app_bot
        from core.bot_menu_commands import sync_bot_commands

        await sync_bot_commands(app_bot)
    except Exception:
        pass


def _dynamic_command_key(msg) -> str | None:
    if not msg.text or not msg.text.startswith("/"):
        return None
    return msg.text.split()[0].split("@")[0].lower().lstrip("/")


def _is_dynamic_checker_message(msg) -> bool:
    cmd = _dynamic_command_key(msg)
    return bool(cmd and cmd in state.dynamic_route_map)


async def register_dynamic_commands(bot):
    await refresh_dynamic_route_map()

    @bot.message_handler(content_types=["text"], func=_is_dynamic_checker_message)
    async def dynamic_checker_router(msg):
        cmd = _dynamic_command_key(msg)
        meta = state.dynamic_route_map.get(cmd)
        if not meta:
            return
        cfg = await get_command_config(meta["name"])
        if not cfg or not cfg.get("enabled"):
            await bot.reply_to(
                msg,
                f'{pe("error", "")} That gate is turned off.',
                disable_web_page_preview=True,
            )
            return
        if not await can_use_checker(msg.from_user.id, cfg, ADMIN_ID):
            await bot.reply_to(
                msg,
                f'{pe("error", "")} Pro or staff only.\n'
                f"Redeem a code or ask admin.",
                disable_web_page_preview=True,
            )
            return
        mode = meta["mode"]
        if mode == "single":
            if not cfg.get("single_enabled"):
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} Single check is off for this gate.',
                    disable_web_page_preview=True,
                )
                return
            if not await base_checks(bot, msg):
                return
            await run_single(bot, msg, cfg)
            return
        if mode == "mass_inline":
            if not cfg.get("mass_enabled"):
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} Mass is off for this gate.',
                    disable_web_page_preview=True,
                )
                return
            if not await base_checks(
                bot, msg, need_proxy=cmd_requires_user_proxy(cfg["name"], cfg)
            ):
                return
            trig = (cfg.get("trigger") or "").strip().lstrip("/")
            te = html_esc(trig)
            try:
                ccs = parse_cc_list(msg.text.split(maxsplit=1)[1].strip())
            except Exception:
                ccs = []
            if not ccs:
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} <b>Format:</b>\n'
                    f"<code>/m{te}\ncc1|mm|yy|cvv\ncc2|mm|yy|cvv</code>\n\n"
                    f"Or reply .txt with /{te}txt",
                    disable_web_page_preview=True,
                )
                return
            await run_mass(bot, msg, ccs, cfg, is_file=False)
            return
        if mode == "mass_file":
            if not cfg.get("mass_enabled"):
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} Mass is off for this gate.',
                    disable_web_page_preview=True,
                )
                return
            if not await base_checks(
                bot, msg, need_proxy=cmd_requires_user_proxy(cfg["name"], cfg)
            ):
                return
            trig = (cfg.get("trigger") or "").strip().lstrip("/")
            te = html_esc(trig)
            if not msg.reply_to_message or not msg.reply_to_message.document:
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} Reply to a <b>.txt file</b> with <code>/{te}txt</code>',
                    disable_web_page_preview=True,
                )
                return
            try:
                fi = await bot.get_file(msg.reply_to_message.document.file_id)
                data = await bot.download_file(fi.file_path)
                ccs = parse_cc_list(data.decode("utf-8", errors="ignore"))
            except Exception as e:
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} File error: {html_esc(e)}',
                    disable_web_page_preview=True,
                )
                return
            if not ccs:
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} No valid CCs in file',
                    disable_web_page_preview=True,
                )
                return
            await run_mass(bot, msg, ccs, cfg, is_file=True)
