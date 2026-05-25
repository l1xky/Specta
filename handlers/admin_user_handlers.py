"""Admin: premium, ban, stats, reports, help."""
import html
import os
import secrets

from core import state
from core.bot_checks import staff_admin, staff_developer
from core.config import ADMIN_ID, PREMIUM_EMOJI, REPORTS_DIR
from db import banned_bin_add, banned_bin_remove, set_banned as db_set_banned
from db import (
    ensure_user,
    get_user_role,
    is_admin,
    is_developer,
    set_eye_group,
    set_user_role,
    create_redeem_code,
    get_recent_redeem_codes,
    get_redeem_code_stats,
    set_redeem_code_active,
)
from utils.premium_emojis import pe, set_emoji_override

_EMOJI_KEY_ORDER = (
    "charged",
    "live",
    "vbv",
    "ccn",
    "dead",
    "error",
    "money",
    "refresh",
    "chart",
    "diamond",
    "eagle",
    "globe",
    "rocket",
    "folder",
    "warn",
    "user",
    "clock",
    "robot",
    "pin",
    "brand",
    "world",
    "bank",
    "zap",
    "timer",
    "mailbox",
    "target",
    "ban",
)
from db.storage import (
    append_ban_line,
    append_premium_line,
    write_ban_file,
    write_premium_file,
)


def register(bot):
    def _target_uid(msg):
        parts = (msg.text or "").strip().split(maxsplit=1)
        if len(parts) >= 2:
            try:
                return int(parts[1].strip())
            except ValueError:
                return None
        rep = getattr(msg, "reply_to_message", None)
        if rep and getattr(rep, "from_user", None):
            try:
                return int(rep.from_user.id)
            except Exception:
                return None
        return None

    def _make_code(prefix: str = "RD", size: int = 10) -> str:
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
        body = "".join(alphabet[secrets.randbelow(len(alphabet))] for _ in range(size))
        return f"{prefix}-{body}"

    @bot.message_handler(commands=["getemojiids"])
    async def getemojiids(msg):
        if not await staff_developer(msg.from_user.id):
            return
        r = msg.reply_to_message
        if not r:
            await bot.reply_to(
                msg,
                "Reply to a message that contains <b>Premium custom emojis</b> "
                "(send them from your main account, then reply with /getemojiids).",
                disable_web_page_preview=True,
            )
            return
        ents = []
        if getattr(r, "text", None):
            ents = list(r.entities or [])
        elif getattr(r, "caption", None):
            ents = list(r.caption_entities or [])
        seen = set()
        ordered = []
        for e in ents:
            if getattr(e, "type", None) == "custom_emoji":
                cid = getattr(e, "custom_emoji_id", None)
                if cid and cid not in seen:
                    seen.add(cid)
                    ordered.append(str(cid))
        if not ordered:
            await bot.reply_to(
                msg,
                "No custom emoji entities in that message. "
                "Use Premium emoji picker on your phone, send a message here, then "
                "<b>reply</b> to it with /getemojiids.",
                disable_web_page_preview=True,
            )
            return
        lines = [
            "# Map to config.PREMIUM_EMOJI — keys are suggested order:\n",
        ]
        for i, eid in enumerate(ordered):
            k = _EMOJI_KEY_ORDER[i] if i < len(_EMOJI_KEY_ORDER) else f"extra_{i}"
            lines.append(f'    "{k}": "{eid}",\n')
        body = "".join(lines)
        await bot.reply_to(
            msg,
            f"<pre>{html.escape(body)}</pre>",
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["set"])
    async def set_emoji(msg):
        parts = (msg.text or "").strip().split()
        if len(parts) >= 2 and parts[1].strip().lower() == "eye":
            if not await is_admin(msg.from_user.id, admin_id=ADMIN_ID):
                return
            if msg.chat.type not in ("group", "supergroup"):
                await bot.reply_to(
                    msg,
                    f'{pe("error", "❌")} Use this inside a group.',
                    disable_web_page_preview=True,
                )
                return
            await set_eye_group(msg.chat.id, msg.chat.title or "")
            await bot.reply_to(
                msg,
                f'{pe("live", "✅")} <b>Eye group set</b>\n'
                f'Name <code>{html.escape(msg.chat.title or "-")}</code>\n'
                f'Chat ID <code>{msg.chat.id}</code>',
                disable_web_page_preview=True,
            )
            return
        if not await staff_admin(msg.from_user.id):
            return
        if len(parts) < 2:
            keys = ", ".join(sorted(PREMIUM_EMOJI.keys()))
            await bot.reply_to(
                msg,
                f"Use: <code>/set &lt;key&gt;</code>\n"
                f"Example: <code>/set eagle</code>\n"
                f"Reply to a message that contains the <b>custom emoji</b> you want for that key.\n\n"
                f"Valid keys: {keys}",
                disable_web_page_preview=True,
            )
            return
        key = parts[1].strip().lower()
        if key not in PREMIUM_EMOJI:
            await bot.reply_to(msg, f"Unknown key <code>{html.escape(key)}</code>. Use /set without args to see valid keys.")
            return
        r = msg.reply_to_message
        if not r:
            await bot.reply_to(
                msg,
                "Reply to a message that contains the custom emoji (e.g. send the eagle emoji, then reply with <code>/set eagle</code>).",
                disable_web_page_preview=True,
            )
            return
        ents = list(getattr(r, "entities", None) or []) if getattr(r, "text", None) else list(getattr(r, "caption_entities", None) or [])
        emoji_id = None
        for e in ents:
            if getattr(e, "type", None) == "custom_emoji":
                emoji_id = getattr(e, "custom_emoji_id", None)
                if emoji_id:
                    break
        if not emoji_id:
            await bot.reply_to(
                msg,
                "No custom emoji in that message. Send a Premium/custom emoji and reply to it with /set &lt;key&gt;.",
                disable_web_page_preview=True,
            )
            return
        if set_emoji_override(key, str(emoji_id)):
            await bot.reply_to(msg, f"{pe('live', '✅')} <b>{html.escape(key)}</b> set. It will show everywhere that key is used.")
        else:
            await bot.reply_to(msg, f"{pe('error', '❌')} Failed to save.")

    @bot.message_handler(commands=["spromote"])
    async def cmd_spromote(msg):
        if not await is_developer(msg.from_user.id, admin_id=ADMIN_ID):
            return
        uid = _target_uid(msg)
        if uid is None:
            await bot.reply_to(
                msg,
                f'{pe("error", "❌")} <code>/spromote USER_ID</code>\n'
                f"or reply to user with <code>/spromote</code>",
                disable_web_page_preview=True,
            )
            return
        await ensure_user(uid)
        role = await get_user_role(uid)
        if role == "admin":
            await bot.reply_to(msg, f'{pe("warn", "⚠️")} Already admin', disable_web_page_preview=True)
            return
        if role == "developer":
            await bot.reply_to(msg, f'{pe("warn", "⚠️")} Target is developer', disable_web_page_preview=True)
            return
        await set_user_role(uid, "admin")
        await bot.reply_to(msg, f'{pe("live", "✅")} Promoted <code>{uid}</code> to <b>Admin</b>', disable_web_page_preview=True)

    @bot.message_handler(commands=["sdemote"])
    async def cmd_sdemote(msg):
        if not await is_developer(msg.from_user.id, admin_id=ADMIN_ID):
            return
        uid = _target_uid(msg)
        if uid is None:
            await bot.reply_to(
                msg,
                f'{pe("error", "❌")} <code>/sdemote USER_ID</code>\n'
                f"or reply to user with <code>/sdemote</code>",
                disable_web_page_preview=True,
            )
            return
        await ensure_user(uid)
        role = await get_user_role(uid)
        if role != "admin":
            await bot.reply_to(msg, f'{pe("warn", "⚠️")} User is not admin', disable_web_page_preview=True)
            return
        await set_user_role(uid, "user")
        await bot.reply_to(msg, f'{pe("live", "✅")} Demoted <code>{uid}</code> to <b>User</b>', disable_web_page_preview=True)

    @bot.message_handler(commands=["addpremium"])
    async def addpremium(msg):
        if not await staff_admin(msg.from_user.id):
            return
        try:
            uid = msg.text.split()[1]
            state.premium.add(str(uid))
            append_premium_line(uid)
            await bot.reply_to(
                msg,
                f'{pe("live", "")} <b>Premium Added!</b>\n'
                f'{pe("user", "")} ID: <code>{uid}</code>',
                disable_web_page_preview=True,
            )
        except Exception:
            await bot.reply_to(msg, f'{pe("error", "")} /addpremium USER_ID')

    @bot.message_handler(commands=["removepremium"])
    async def removepremium(msg):
        if not await staff_admin(msg.from_user.id):
            return
        try:
            uid = msg.text.split()[1]
            if str(uid) in state.premium:
                state.premium.remove(str(uid))
                write_premium_file()
                await bot.reply_to(
                    msg,
                    f'{pe("live", "")} <b>Premium Removed!</b>\n'
                    f'{pe("user", "")} ID: <code>{uid}</code>',
                    disable_web_page_preview=True,
                )
            else:
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} User not in premium list',
                    disable_web_page_preview=True,
                )
        except Exception:
            await bot.reply_to(msg, f'{pe("error", "")} /removepremium USER_ID')

    @bot.message_handler(commands=["premiumlist"])
    async def premiumlist(msg):
        if not await staff_admin(msg.from_user.id):
            return
        if not state.premium:
            await bot.reply_to(msg, f'{pe("error", "")} No premium users')
            return
        text = f'{pe("diamond", "")} <b>Premium Users:</b>\n\n'
        for i, u in enumerate(state.premium, 1):
            text += f"{i}. <code>{u}</code>\n"
        text += f"\n{pe('chart', '')} Total: {len(state.premium)}"
        await bot.reply_to(msg, text, disable_web_page_preview=True)

    @bot.message_handler(commands=["ban"])
    async def ban_user(msg):
        if not await staff_admin(msg.from_user.id):
            return
        parts = (msg.text or "").strip().split()
        if len(parts) < 2:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} <code>/ban user &lt;telegram_id&gt;</code>\n'
                f'<code>/ban bin &lt;6-digit BIN&gt;</code>\n'
                f"<i>Legacy:</i> <code>/ban &lt;telegram_id&gt;</code>",
                disable_web_page_preview=True,
            )
            return
        sub = parts[1].lower()
        if sub == "bin" and len(parts) >= 3:
            ok, b6 = await banned_bin_add(parts[2])
            if not ok or not b6:
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} Need a valid <b>6-digit BIN</b>',
                    disable_web_page_preview=True,
                )
                return
            await bot.reply_to(
                msg,
                f'{pe("ban", "")} <b>Banned BIN</b> <code>{b6}</code>',
                disable_web_page_preview=True,
            )
            return
        if sub == "user" and len(parts) >= 3:
            uid = parts[2]
            state.banned.add(str(uid))
            append_ban_line(uid)
            try:
                await db_set_banned(int(uid), True)
            except (ValueError, TypeError):
                pass
            await bot.reply_to(
                msg,
                f'{pe("ban", "")} <b>Banned!</b>\n'
                f'{pe("user", "")} ID: <code>{uid}</code>',
                disable_web_page_preview=True,
            )
            return
        if sub in ("user", "bin") and len(parts) < 3:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} <code>/ban user &lt;id&gt;</code> · <code>/ban bin &lt;BIN&gt;</code>',
                disable_web_page_preview=True,
            )
            return
        if len(parts) == 2:
            uid = parts[1]
            state.banned.add(str(uid))
            append_ban_line(uid)
            try:
                await db_set_banned(int(uid), True)
            except (ValueError, TypeError):
                pass
            await bot.reply_to(
                msg,
                f'{pe("ban", "")} <b>Banned!</b>\n'
                f'{pe("user", "")} ID: <code>{uid}</code>',
                disable_web_page_preview=True,
            )
            return
        await bot.reply_to(
            msg,
            f'{pe("error", "")} <code>/ban user &lt;id&gt;</code> · <code>/ban bin &lt;BIN&gt;</code>',
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["unban"])
    async def unban_user(msg):
        if not await staff_admin(msg.from_user.id):
            return
        parts = (msg.text or "").strip().split()
        if len(parts) < 2:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} <code>/unban user &lt;telegram_id&gt;</code>\n'
                f'<code>/unban bin &lt;BIN&gt;</code>\n'
                f"<i>Legacy:</i> <code>/unban &lt;telegram_id&gt;</code>",
                disable_web_page_preview=True,
            )
            return
        sub = parts[1].lower()
        if sub == "bin" and len(parts) >= 3:
            ok, b6 = await banned_bin_remove(parts[2])
            if not ok:
                await bot.reply_to(
                    msg,
                    f'{pe("error", "")} BIN not in ban list or invalid',
                    disable_web_page_preview=True,
                )
                return
            await bot.reply_to(
                msg,
                f'{pe("live", "")} <b>Unbanned BIN</b> <code>{b6}</code>',
                disable_web_page_preview=True,
            )
            return
        if sub == "user" and len(parts) >= 3:
            uid = parts[2]
            if str(uid) in state.banned:
                state.banned.remove(str(uid))
                write_ban_file()
            try:
                await db_set_banned(int(uid), False)
            except (ValueError, TypeError):
                pass
            await bot.reply_to(
                msg,
                f'{pe("live", "")} <b>Unbanned!</b>\n'
                f'{pe("user", "")} ID: <code>{uid}</code>',
                disable_web_page_preview=True,
            )
            return
        if sub in ("user", "bin") and len(parts) < 3:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} <code>/unban user &lt;id&gt;</code> · <code>/unban bin &lt;BIN&gt;</code>',
                disable_web_page_preview=True,
            )
            return
        if len(parts) == 2:
            uid = parts[1]
            if str(uid) in state.banned:
                state.banned.remove(str(uid))
                write_ban_file()
            try:
                await db_set_banned(int(uid), False)
            except (ValueError, TypeError):
                pass
            await bot.reply_to(
                msg,
                f'{pe("live", "")} <b>Unbanned!</b>\n'
                f'{pe("user", "")} ID: <code>{uid}</code>',
                disable_web_page_preview=True,
            )
            return
        await bot.reply_to(
            msg,
            f'{pe("error", "")} <code>/unban user &lt;id&gt;</code> · <code>/unban bin &lt;BIN&gt;</code>',
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["stats"])
    async def stats_cmd(msg):
        if not await staff_admin(msg.from_user.id):
            return
        from core.config import CONCURRENCY
        from db import sum_bot_check_stats

        st = await sum_bot_check_stats()
        px = (
            f'{pe("live", "")} {len(state.proxy_list)}'
            if state.proxy_list
            else f'{pe("error", "")} None'
        )
        n = max(len(state.proxy_list), 1)
        await bot.reply_to(
            msg,
            f"▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n"
            f'{pe("chart", "")} <b>Bot Stats</b>\n'
            f"▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n"
            f'<b>Checks</b> · <code>{st["checks"]}</code> '
            f'<i>(cards)</i>\n'
            f'{pe("live", "")} <b>Live</b> · <code>{st["live"]}</code> · '
            f'{pe("charged", "")} <b>Charged</b> · <code>{st["charged"]}</code>\n'
            f"▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n"
            f'{pe("diamond", "")} <b>Premium</b> · {len(state.premium)}\n'
            f'{pe("ban", "")} <b>Banned</b> · {len(state.banned)}\n'
            f'{pe("globe", "")} <b>Proxies</b> · {px}\n'
            f'{pe("refresh", "")} <b>Proxy Idx</b> · '
            f"{state.proxy_index % n}/{n}\n"
            f'{pe("chart", "")} <b>Concurrency</b> · {CONCURRENCY}',
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["clearreports"])
    async def clearreports(msg):
        if not await staff_admin(msg.from_user.id):
            return
        try:
            count = 0
            for f in os.listdir(REPORTS_DIR):
                os.remove(os.path.join(REPORTS_DIR, f))
                count += 1
            await bot.reply_to(
                msg,
                f'{pe("live", "")} Cleared <code>{count}</code> report files',
                disable_web_page_preview=True,
            )
        except Exception as e:
            await bot.reply_to(msg, f'{pe("error", "")} {e}')

    @bot.message_handler(commands=["addcredits"])
    async def addcredits_cmd(msg):
        if not await staff_admin(msg.from_user.id):
            return
        from db import add_credits as db_add, ensure_user

        try:
            parts = msg.text.split()
            uid, amt = int(parts[1]), int(parts[2])
            await ensure_user(uid)
            await db_add(uid, amt)
            await bot.reply_to(
                msg,
                f'{pe("live", "")} +<code>{amt}</code> → <code>{uid}</code>',
                disable_web_page_preview=True,
            )
        except Exception:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} <code>/addcredits USER_ID AMOUNT</code>',
                disable_web_page_preview=True,
            )

    @bot.message_handler(commands=["genredeem"])
    async def gen_redeem(msg):
        if not await staff_admin(msg.from_user.id):
            return
        # /genredeem CREDITS [USES] [EXPIRES_HOURS] [single|multi] [pro]
        try:
            parts = (msg.text or "").strip().split()
            if len(parts) < 2:
                raise ValueError("usage")
            credits = int(parts[1])
            uses = int(parts[2]) if len(parts) >= 3 else 1
            exp_h = int(parts[3]) if len(parts) >= 4 else 0
            code_type = (parts[4].strip().lower() if len(parts) >= 5 else "single")
            if code_type not in {"single", "multi"}:
                raise ValueError("type")
            if code_type == "single":
                uses = 1
            grants_pro = len(parts) >= 6 and parts[5].strip().lower() == "pro"
            if credits <= 0 or uses <= 0:
                raise ValueError("invalid")
            expires_at = None
            if exp_h > 0:
                # SQLite datetime literal in UTC.
                from datetime import datetime, timedelta, UTC

                expires_at = (datetime.now(UTC) + timedelta(hours=exp_h)).strftime("%Y-%m-%d %H:%M:%S")
            # Try a few times in case of random code collision.
            last_err = None
            code = None
            for _ in range(5):
                code = _make_code()
                try:
                    await create_redeem_code(
                        code=code,
                        credits=credits,
                        max_uses=uses,
                        created_by=msg.from_user.id,
                        expires_at=expires_at,
                        grants_pro=grants_pro,
                    )
                    last_err = None
                    break
                except Exception as e:
                    last_err = e
                    continue
            if last_err:
                raise last_err
            exp_txt = f"<code>{expires_at} UTC</code>" if expires_at else "<i>never</i>"
            await bot.reply_to(
                msg,
                f"<b>╭──────────────────╮</b>\n"
                f"  {pe('live', '✅')} <b>Redeem code created</b>\n"
                f"<b>╰──────────────────╯</b>\n"
                f"▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n"
                f'{pe("pin", "📌")} Code <code>{html.escape(code)}</code>\n'
                f'{pe("money", "💸")} Credits <code>{credits}</code>\n'
                f'{pe("folder", "📁")} Type <b>{html.escape(code_type)}</b>\n'
                f'{pe("eagle", "⚡")} Pro <b>{"yes" if grants_pro else "no"}</b>\n'
                f'{pe("chart", "📊")} Max uses <code>{uses}</code>\n'
                f'{pe("clock", "🕐")} Expires {exp_txt}\n\n'
                f"<b>User command:</b> <code>/redeem {html.escape(code)}</code>",
                disable_web_page_preview=True,
            )
        except Exception:
            await bot.reply_to(
                msg,
                f'{pe("error", "❌")} <b>Usage:</b>\n'
                f"<code>/genredeem CREDITS [USES] [EXPIRES_HOURS] [single|multi] [pro]</code>\n"
                f"Examples:\n"
                f"<code>/genredeem 50</code>\n"
                f"<code>/genredeem 50 3 24 multi pro</code>",
                disable_web_page_preview=True,
            )

    @bot.message_handler(commands=["redeemcodes"])
    async def redeem_codes(msg):
        if not await staff_admin(msg.from_user.id):
            return
        rows = await get_recent_redeem_codes(limit=25)
        if not rows:
            await bot.reply_to(
                msg,
                f'{pe("warn", "⚠️")} No redeem codes yet.',
                disable_web_page_preview=True,
            )
            return
        lines = []
        for r in rows:
            status = "✅" if int(r.get("active", 0)) else "❌"
            lines.append(
                f'{status} <code>{html.escape(r["code"])}</code> · '
                f'{r["uses_count"]}/{r["max_uses"]} · '
                f'{r["credits"]}cr'
            )
        await bot.reply_to(
            msg,
            f"<b>╭──────────────────╮</b>\n"
            f"  {pe('folder', '📁')} <b>Recent redeem codes</b>\n"
            f"<b>╰──────────────────╯</b>\n"
            f"▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n"
            + "\n".join(lines),
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["disableredeem"])
    async def disable_redeem(msg):
        if not await staff_admin(msg.from_user.id):
            return
        parts = (msg.text or "").strip().split(maxsplit=1)
        if len(parts) < 2 or not parts[1].strip():
            await bot.reply_to(
                msg,
                f'{pe("error", "❌")} Usage: <code>/disableredeem CODE</code>',
                disable_web_page_preview=True,
            )
            return
        code = parts[1].strip()
        ok = await set_redeem_code_active(code, False)
        if not ok:
            await bot.reply_to(
                msg,
                f'{pe("error", "❌")} Code not found.',
                disable_web_page_preview=True,
            )
            return
        await bot.reply_to(
            msg,
            f'{pe("live", "✅")} Disabled <code>{html.escape(code.upper())}</code>',
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["redeemstats"])
    async def redeem_stats(msg):
        if not await staff_admin(msg.from_user.id):
            return
        parts = (msg.text or "").strip().split(maxsplit=1)
        if len(parts) < 2 or not parts[1].strip():
            await bot.reply_to(
                msg,
                f'{pe("error", "❌")} Usage: <code>/redeemstats CODE</code>',
                disable_web_page_preview=True,
            )
            return
        data = await get_redeem_code_stats(parts[1].strip())
        if not data:
            await bot.reply_to(
                msg,
                f'{pe("error", "❌")} Code not found.',
                disable_web_page_preview=True,
            )
            return
        claims = data.get("claims") or []
        rows = []
        for c in claims[:20]:
            who = f"@{html.escape(c.get('username'))}" if c.get("username") else html.escape(c.get("first_name") or "User")
            rows.append(
                f"• <code>{c['user_id']}</code> ({who}) · +{c['credits_awarded']} · {c['claimed_at']}"
            )
        if not rows:
            rows = ["<i>No claims yet</i>"]
        await bot.reply_to(
            msg,
            f"<b>╭──────────────────╮</b>\n"
            f"  {pe('chart', '📊')} <b>Redeem stats</b>\n"
            f"<b>╰──────────────────╯</b>\n"
            f"▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n"
            f'{pe("pin", "📌")} Code <code>{html.escape(data["code"])}</code>\n'
            f'{pe("money", "💸")} Credits <code>{data["credits"]}</code>\n'
            f'{pe("chart", "📊")} Uses <code>{data["uses_count"]}/{data["max_uses"]}</code>\n'
            f'{pe("live", "✅")} Active <code>{1 if data["active"] else 0}</code>\n'
            f'{pe("clock", "🕐")} Expires <code>{html.escape(data["expires_at"] or "never")}</code>\n'
            f"▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n"
            + "\n".join(rows),
            disable_web_page_preview=True,
        )
