"""Browse enabled checkers: /gates + inline gate cards (photo + description)."""
from pathlib import Path

from telebot.types import InputFile, InlineKeyboardMarkup, InputMediaPhoto

from core.bot_checks import base_checks
from core.config import ADMIN_ID, GATES_NO_UPLOAD
from db import get_all_command_configs, get_command_config, get_setting, set_setting
from handlers.user_handlers import _admin_support_link, build_start_content
from utils.callback_owner import cb_action, pack_cb
from utils.keyboard_helpers import inline_btn
from utils.premium_emojis import pe
from utils.utils_helpers import html_esc

ROOT = Path(__file__).resolve().parent.parent
# After first disk upload, reuse Telegram file_id (no multipart — survives flaky net)
_FID_KEY = "gate_default_photo_file_id"


def _default_img_path() -> Path | None:
    for n in ("default.jpg", "default.png", "default.jpeg"):
        p = ROOT / n
        if p.is_file():
            return p
    return None


async def _cached_default_fid() -> str | None:
    s = (await get_setting(_FID_KEY) or "").strip()
    return s or None


def _cap(s: str, n: int = 1024) -> str:
    s = s or ""
    if len(s) <= n:
        return s
    return s[: max(0, n - 3)] + "…"


def _gate_desc_html(cfg: dict, adm_link: str) -> str:
    """Custom description (escaped) or default: display_name + admin link."""
    d = (cfg.get("gate_description") or "").strip()
    if d:
        return html_esc(d)
    dn = (cfg.get("display_name") or cfg.get("name") or "Gate").strip()
    return f"{html_esc(dn)} is an excellent checker api made by {adm_link}"


def _cmds_html(cfg: dict) -> str:
    t = (cfg.get("trigger") or "").strip().lstrip("/")
    te = html_esc(t)
    lines = []
    if cfg.get("single_enabled"):
        sc = int(cfg.get("single_cost") or 0)
        lines.append(f"• <code>/{te}</code> + card — <b>{sc}</b> cr")
    if cfg.get("mass_enabled"):
        mc = int(cfg.get("mass_cost") or 0)
        ml = int(cfg.get("mass_limit") or 50)
        lines.append(f"• <code>/m{te}</code> mass — <b>{mc}</b> cr (max {ml})")
        lines.append(f"• <code>/{te}txt</code> — mass from .txt")
    return "\n".join(lines) if lines else "<i>(disabled)</i>"


def _list_caption() -> str:
    return (
        f"{pe('eagle', '⚡')} <b>Gates</b>\n"
        f"<i>Every enabled checker — tap for photo, blurb, and commands.</i>\n"
        f"<i>Full index: <code>/menu</code></i>"
    )


def _kb_gates(cfgs: list, uid: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardMarkup()
    row = []
    for c in sorted(
        cfgs, key=lambda x: (x.get("display_name") or x.get("name") or "").lower()
    ):
        nm = c["name"]
        lab = (c.get("display_name") or c.get("name") or nm)[:22]
        cb = pack_cb(f"g:v:{nm}", uid)
        row.append(
            inline_btn(lab, callback_data=cb, emoji_key="brand", style="primary")
        )
        if len(row) == 2:
            kb.row(*row)
            row = []
    if row:
        kb.row(*row)
    kb.row(
        inline_btn("Home", callback_data=pack_cb("g:h", uid), emoji_key="live", style="success"),
    )
    return kb


def _kb_back(uid: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardMarkup()
    kb.row(
        inline_btn("« All gates", callback_data=pack_cb("g:b", uid), emoji_key="folder", style="primary"),
        inline_btn("Home", callback_data=pack_cb("g:h", uid), emoji_key="live", style="success"),
    )
    return kb


async def _gate_media(cfg: dict, caption: str):
    """Custom file_id, then cached default file_id, then disk (one upload → cache fid)."""
    cap = _cap(caption)
    gf = (cfg.get("gate_photo_file_id") or "").strip()
    if gf:
        return InputMediaPhoto(media=gf, caption=cap, parse_mode="HTML")
    cf = await _cached_default_fid()
    if cf:
        return InputMediaPhoto(media=cf, caption=cap, parse_mode="HTML")
    dp = _default_img_path()
    if dp:
        return InputMediaPhoto(
            media=InputFile(dp), caption=cap, parse_mode="HTML"
        )
    return None


async def _list_media(caption: str):
    cap = _cap(caption)
    cf = await _cached_default_fid()
    if cf:
        return InputMediaPhoto(media=cf, caption=cap, parse_mode="HTML")
    dp = _default_img_path()
    if dp:
        return InputMediaPhoto(
            media=InputFile(dp), caption=cap, parse_mode="HTML"
        )
    return None


async def _cache_default_fid_from_message(sent):
    if not sent or not getattr(sent, "photo", None):
        return
    if await _cached_default_fid():
        return
    await set_setting(_FID_KEY, sent.photo[-1].file_id)


def register(bot):
    @bot.message_handler(commands=["gates"])
    async def cmd_gates(msg):
        if not await base_checks(bot, msg):
            return
        cfgs = [c for c in await get_all_command_configs() if c.get("enabled")]
        if not cfgs:
            await bot.send_message(
                msg.chat.id,
                f'{pe("error", "")} No gates enabled.',
                disable_web_page_preview=True,
            )
            return
        cap = _list_caption()
        kb = _kb_gates(cfgs, msg.from_user.id)
        if GATES_NO_UPLOAD:
            await bot.send_message(
                msg.chat.id, cap, parse_mode="HTML", reply_markup=kb
            )
            return
        had_fid = bool(await _cached_default_fid())
        m = await _list_media(cap)
        if m:
            try:
                sent = await bot.send_photo(
                    msg.chat.id,
                    m.media,
                    caption=m.caption,
                    parse_mode="HTML",
                    reply_markup=kb,
                )
                if not had_fid:
                    await _cache_default_fid_from_message(sent)
            except Exception:
                await bot.send_message(
                    msg.chat.id, cap, parse_mode="HTML", reply_markup=kb
                )
        else:
            await bot.send_message(
                msg.chat.id, cap, parse_mode="HTML", reply_markup=kb
            )

    @bot.callback_query_handler(func=lambda c: c.data and cb_action(c.data).startswith("g:"))
    async def cb_gates(c):
        if str(c.from_user.id) != str(c.data).split("|")[-1]:
            await bot.answer_callback_query(c.id, "This button is not for you.", show_alert=True)
            return
        d = cb_action(c.data)
        parts = d.split(":", 2)
        act = parts[1] if len(parts) > 1 else ""
        arg = parts[2] if len(parts) > 2 else ""

        async def ans(txt=None):
            try:
                await bot.answer_callback_query(c.id, text=txt)
            except Exception:
                pass

        if act == "h":
            try:
                text, kb = await build_start_content(bot, user_id=c.from_user.id)
                try:
                    await bot.delete_message(c.message.chat.id, c.message.message_id)
                except Exception:
                    pass
                await bot.send_message(
                    c.message.chat.id,
                    text,
                    reply_markup=kb,
                    disable_web_page_preview=True,
                )
            except Exception:
                pass
            await ans()
            return

        if act == "b":
            cfgs = [x for x in await get_all_command_configs() if x.get("enabled")]
            if not cfgs:
                await ans("Nothing to show")
                return
            cap = _list_caption()
            kb = _kb_gates(cfgs, c.from_user.id)
            chat_id = c.message.chat.id
            mid = c.message.message_id
            if GATES_NO_UPLOAD:
                try:
                    await bot.edit_message_text(
                        cap, chat_id, mid, reply_markup=kb, parse_mode="HTML"
                    )
                except Exception:
                    try:
                        await bot.delete_message(chat_id, mid)
                    except Exception:
                        pass
                    await bot.send_message(
                        chat_id, cap, parse_mode="HTML", reply_markup=kb
                    )
                await ans()
                return
            m = await _list_media(cap)
            if m:
                try:
                    await bot.edit_message_media(
                        m, chat_id, mid, reply_markup=kb
                    )
                    await ans()
                    return
                except Exception:
                    pass
            try:
                await bot.delete_message(chat_id, mid)
            except Exception:
                pass
            m2 = await _list_media(cap)
            if m2:
                try:
                    await bot.send_photo(
                        chat_id,
                        m2.media,
                        caption=m2.caption,
                        parse_mode="HTML",
                        reply_markup=kb,
                    )
                except Exception:
                    await bot.send_message(
                        chat_id, cap, parse_mode="HTML", reply_markup=kb
                    )
            else:
                await bot.send_message(
                    chat_id, cap, parse_mode="HTML", reply_markup=kb
                )
            await ans()
            return

        if act == "v" and arg:
            cfg = await get_command_config(arg)
            if not cfg or not cfg.get("enabled"):
                await ans("Unavailable")
                return
            adm_link = await _admin_support_link(bot)
            desc = _gate_desc_html(cfg, adm_link)
            title = html_esc((cfg.get("display_name") or cfg.get("name") or "?").strip())
            body = (
                f"{pe('brand', '◇')} <b>{title}</b>\n\n"
                f"<i>{desc}</i>\n\n"
                f"<b>Commands</b>\n{_cmds_html(cfg)}"
            )
            cap = _cap(body)
            chat_id = c.message.chat.id
            mid = c.message.message_id
            kb = _kb_back(c.from_user.id)
            if GATES_NO_UPLOAD:
                try:
                    await bot.edit_message_text(
                        cap, chat_id, mid, reply_markup=kb, parse_mode="HTML"
                    )
                except Exception:
                    try:
                        await bot.delete_message(chat_id, mid)
                    except Exception:
                        pass
                    await bot.send_message(
                        chat_id, cap, parse_mode="HTML", reply_markup=kb
                    )
                await ans()
                return
            media = await _gate_media(cfg, body)
            if media:
                try:
                    await bot.edit_message_media(
                        media, chat_id, mid, reply_markup=kb
                    )
                    await ans()
                    return
                except Exception:
                    pass
                try:
                    await bot.delete_message(chat_id, mid)
                except Exception:
                    pass
                m2 = await _gate_media(cfg, body)
                if m2:
                    try:
                        await bot.send_photo(
                            chat_id,
                            m2.media,
                            caption=m2.caption,
                            parse_mode="HTML",
                            reply_markup=kb,
                        )
                    except Exception:
                        await bot.send_message(
                            chat_id, cap, parse_mode="HTML", reply_markup=kb
                        )
                else:
                    await bot.send_message(
                        chat_id, cap, parse_mode="HTML", reply_markup=kb
                    )
                await ans()
                return
            try:
                await bot.delete_message(chat_id, mid)
            except Exception:
                pass
            await bot.send_message(
                chat_id, cap, parse_mode="HTML", reply_markup=kb
            )
            await ans()
            return

        await ans()
