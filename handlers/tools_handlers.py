"""Tool commands: /bin, /proxy, /fake, /gen."""
import os
import tempfile
from io import BytesIO

from faker import Faker
from telebot import types

from core.bot_checks import base_checks
from services.http_bin import get_bin
from services.proxy_service import test_proxy
from utils.cc_generator import gencc
from utils.premium_emojis import pe
from utils.utils_helpers import html_esc

_SEP = "▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬"
_DOT = " · "

# Country code -> Faker locale
_FAKE_LOCALES = {
    "US": "en_US",
    "USA": "en_US",
    "UK": "en_GB",
    "GB": "en_GB",
    "IN": "en_IN",
    "CA": "en_CA",
    "AU": "en_AU",
    "DE": "de_DE",
    "FR": "fr_FR",
    "ES": "es_ES",
    "IT": "it_IT",
    "JP": "ja_JP",
    "BR": "pt_BR",
    "RU": "ru_RU",
    "NL": "nl_NL",
    "PL": "pl_PL",
    "TR": "tr_TR",
    "MX": "es_MX",
    "KR": "ko_KR",
    "CN": "zh_CN",
}

MAX_GEN_AMOUNT = 500
DEFAULT_GEN_AMOUNT = 10
FILE_UPLOAD_THRESHOLD = 10


def _bin_info_block(info: dict) -> str:
    if not info:
        return f'{pe("error", "⚠️")} No BIN data'
    bank = info.get("bank", "Unknown") or "Unknown"
    brand = info.get("brand", "Unknown") or "Unknown"
    card_type = info.get("type", "Unknown") or "Unknown"
    country = info.get("country_name", "Unknown") or "Unknown"
    flag = info.get("country_flag", "") or ""
    level = info.get("level", "") or ""
    return (
        f"{_SEP}\n"
        f'{pe("bank", "🏦")} <b>Bank</b>{_DOT}<code>{html_esc(bank)}</code>\n'
        f'{pe("brand", "💠")} <b>Brand</b>{_DOT}<code>{html_esc(brand)}</code> {html_esc(card_type)}\n'
        f'{pe("world", "🌍")} <b>Country</b>{_DOT}<code>{html_esc(country)}</code> {html_esc(flag)}\n'
        f'{pe("chart", "📊")} <b>Level</b>{_DOT}<code>{html_esc(level)}</code>'
    )


def register(bot):
    @bot.message_handler(commands=["bin"])
    async def cmd_bin(msg):
        if not await base_checks(bot, msg):
            return
        try:
            raw = msg.text.split(maxsplit=1)[1].strip()
        except IndexError:
            await bot.reply_to(
                msg,
                f'{pe("error", "⚠️")} <b>BIN Lookup</b>\n'
                f"<code>/bin</code> <code>411111</code> or <code>4111111111111111</code>",
                disable_web_page_preview=True,
            )
            return
        bin_prefix = "".join(c for c in raw if c.isdigit())[:6]
        if len(bin_prefix) < 6:
            await bot.reply_to(
                msg,
                f'{pe("error", "⚠️")} Use at least <b>6 digits</b> (BIN)',
                disable_web_page_preview=True,
            )
            return
        st = await bot.reply_to(msg, f'{pe("refresh", "🔄")} Looking up…', disable_web_page_preview=True)
        info = await get_bin(bin_prefix)
        try:
            await bot.delete_message(msg.chat.id, st.message_id)
        except Exception:
            pass
        text = (
            f"<b>╭────────────────╮</b>\n"
            f"  {pe('bank', '🏦')} <b>BIN Lookup</b>\n"
            f"<b>╰────────────────╯</b>\n"
            f"{_SEP}\n"
            f'{pe("pin", "📌")} <b>BIN</b>{_DOT}<code>{html_esc(bin_prefix)}</code>\n'
            f"{_bin_info_block(info)}"
        )
        await bot.reply_to(
            msg,
            text,
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["proxy"])
    async def cmd_proxy(msg):
        if not await base_checks(bot, msg):
            return
        try:
            proxy_raw = msg.text.split(maxsplit=1)[1].strip()
        except IndexError:
            await bot.reply_to(
                msg,
                f'{pe("error", "⚠️")} <b>Proxy Checker</b>\n'
                f"<code>/proxy</code> <code>ip:port</code> or <code>user:pass@ip:port</code>",
                disable_web_page_preview=True,
            )
            return
        st = await bot.reply_to(msg, f'{pe("refresh", "🔄")} Checking proxy…', disable_web_page_preview=True)
        ok1, ip1, org1, spd1 = await test_proxy(proxy_raw)
        if not ok1:
            try:
                await bot.delete_message(msg.chat.id, st.message_id)
            except Exception:
                pass
            await bot.reply_to(
                msg,
                f'{pe("dead", "❌")} <b>Proxy failed</b> — invalid or unreachable.',
                disable_web_page_preview=True,
            )
            return
        ok2, ip2, org2, _ = await test_proxy(proxy_raw)
        rotating = bool(ok2 and ip2 and ip1 != ip2)
        try:
            await bot.delete_message(msg.chat.id, st.message_id)
        except Exception:
            pass
        ptype = f'{pe("refresh", "🔄")} <b>Rotating</b>' if rotating else f'{pe("pin", "📌")} <b>Static</b>'
        text = (
            f"<b>╭────────────────╮</b>\n"
            f"  {pe('globe', '🌐')} <b>Proxy Info</b>\n"
            f"<b>╰────────────────╯</b>\n"
            f"{_SEP}\n"
            f'{pe("live", "✅")} <b>Status</b>{_DOT}OK\n'
            f'{pe("zap", "⚡")} <b>Type</b>{_DOT}{ptype}\n'
            f'{pe("world", "🌍")} <b>IP</b>{_DOT}<code>{html_esc(ip1)}</code>\n'
            f'{pe("chart", "📊")} <b>Org</b>{_DOT}<code>{html_esc(org1)}</code>\n'
            f'{pe("timer", "⏱")} <b>Speed</b>{_DOT}<code>{spd1}s</code>'
        )
        await bot.reply_to(
            msg,
            text,
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["fake"])
    async def cmd_fake(msg):
        if not await base_checks(bot, msg):
            return
        try:
            country = msg.text.split(maxsplit=1)[1].strip().upper()
        except IndexError:
            country = "US"
        locale = _FAKE_LOCALES.get(country, "en_US")
        try:
            fake = Faker(locale)
        except Exception:
            fake = Faker("en_US")
        name = fake.name()
        address = fake.street_address()
        city = fake.city()
        try:
            state = fake.state_abbr() if hasattr(fake, "state_abbr") else ""
        except Exception:
            state = ""
        if not state:
            state = (fake.state() or "")[:2]
        zipcode = fake.zipcode()
        phone = fake.phone_number()
        email = fake.email()
        text = (
            f"<b>╭────────────────╮</b>\n"
            f"  {pe('user', '👤')} <b>Fake Address</b> <code>{country}</code>\n"
            f"<b>╰────────────────╯</b>\n"
            f"{_SEP}\n"
            f'{pe("pin", "📌")} <b>Name</b>{_DOT}<code>{html_esc(name)}</code>\n'
            f'{pe("folder", "📁")} <b>Address</b>{_DOT}<code>{html_esc(address)}</code>\n'
            f'{pe("world", "🌍")} <b>City</b>{_DOT}<code>{html_esc(city)}</code>\n'
            f'{pe("target", "🎯")} <b>State</b>{_DOT}<code>{html_esc(state)}</code>\n'
            f'{pe("mailbox", "📭")} <b>ZIP</b>{_DOT}<code>{html_esc(zipcode)}</code>\n'
            f'{pe("zap", "⚡")} <b>Phone</b>{_DOT}<code>{html_esc(phone)}</code>\n'
            f'{pe("bell", "🔔")} <b>Email</b>{_DOT}<code>{html_esc(email)}</code>'
        )
        await bot.reply_to(
            msg,
            text,
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["gen"])
    async def cmd_gen(msg):
        if not await base_checks(bot, msg):
            return
        parts = (msg.text or "").strip().split()
        if len(parts) < 2:
            await bot.reply_to(
                msg,
                f'{pe("error", "⚠️")} <b>CC Generator</b>\n'
                f"<code>/gen</code> <code>BIN</code> [amount]\n"
                f"BIN: min 6 digits. Amount: 1–{MAX_GEN_AMOUNT} (default {DEFAULT_GEN_AMOUNT}). "
                f"If &gt;{FILE_UPLOAD_THRESHOLD} → file upload.",
                disable_web_page_preview=True,
            )
            return
        bin_raw = parts[1]
        bin_digits = "".join(c for c in bin_raw if c.isdigit())
        if len(bin_digits) < 6:
            await bot.reply_to(
                msg,
                f'{pe("error", "⚠️")} BIN must be at least <b>6 digits</b>.',
                disable_web_page_preview=True,
            )
            return
        try:
            amount = int(parts[2]) if len(parts) > 2 else DEFAULT_GEN_AMOUNT
        except (IndexError, ValueError):
            amount = DEFAULT_GEN_AMOUNT
        amount = max(1, min(MAX_GEN_AMOUNT, amount))
        st = await bot.reply_to(
            msg,
            f'{pe("refresh", "🔄")} Generating <b>{amount}</b> CCs…',
            disable_web_page_preview=True,
        )
        lines = []
        for _ in range(amount):
            lines.append(gencc(bin_digits))
        try:
            await bot.delete_message(msg.chat.id, st.message_id)
        except Exception:
            pass
        bin_prefix = bin_digits[:6]
        info = await get_bin(bin_prefix)
        bin_block = _bin_info_block(info)
        if amount > FILE_UPLOAD_THRESHOLD:
            body = "\n".join(lines)
            fd, path = tempfile.mkstemp(suffix=".txt")
            try:
                with os.fdopen(fd, "w") as f:
                    f.write(body)
                with open(path, "rb") as f:
                    data = f.read()
                bio = BytesIO(data)
                bio.name = f"gen_{bin_prefix}_{amount}.txt"
                caption = (
                    f"<b>╭────────────────╮</b>\n"
                    f"  {pe('charged', '💳')} <b>CC Gen</b> <code>{amount}</code> cards\n"
                    f"<b>╰────────────────╯</b>\n"
                    f"{_SEP}\n"
                    f'{pe("pin", "📌")} <b>BIN</b>{_DOT}<code>{html_esc(bin_prefix)}</code>\n'
                    f"{bin_block}"
                )
                await bot.send_document(
                    msg.chat.id,
                    bio,
                    caption=caption,
                )
            finally:
                try:
                    os.unlink(path)
                except Exception:
                    pass
        else:
            cc_block = "\n".join(f"<code>{html_esc(line)}</code>" for line in lines)
            text = (
                f"<b>╭────────────────╮</b>\n"
                f"  {pe('charged', '💳')} <b>CC Gen</b> <code>{amount}</code> cards\n"
                f"<b>╰────────────────╯</b>\n"
                f"{_SEP}\n"
                f"{cc_block}\n"
                f"{bin_block}"
            )
            await bot.reply_to(
                msg,
                text,
                disable_web_page_preview=True,
            )
