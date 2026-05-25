"""Admin proxy management commands."""
import asyncio

from core import state
from core.bot_checks import staff_admin
from core.config import ADMIN_ID
from utils.premium_emojis import pe
from services.proxy_service import remove_dead_proxy, test_proxy
from db.storage import save_proxy_file


def register(bot):
    @bot.message_handler(commands=["addproxy"])
    async def addproxy(msg):
        if not await staff_admin(msg.from_user.id):
            return
        try:
            ps = msg.text.split(maxsplit=1)[1].strip()
        except Exception:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} <b>Formats:</b>\n'
                "<code>/addproxy ip:port:user:pass</code>\n"
                "<code>/addproxy user:pass@ip:port</code>\n"
                "<code>/addproxy ip:port</code>",
                disable_web_page_preview=True,
            )
            return
        st = await bot.reply_to(
            msg,
            f'{pe("refresh", "")} Testing proxy…',
            disable_web_page_preview=True,
        )
        ok, ip, isp, spd = await test_proxy(ps)
        if ok:
            async with state.proxy_lock:
                if ps not in state.proxy_list:
                    state.proxy_list.append(ps)
                    save_proxy_file()
            await bot.edit_message_text(
                f'{pe("live", "")} <b>Proxy Added!</b>\n\n'
                f'{pe("globe", "")} <b>IP</b> · <code>{ip}</code>\n'
                f'{pe("bank", "")} <b>ISP</b> · {isp}\n'
                f'{pe("zap", "")} <b>Speed</b> · {spd}s\n'
                f'{pe("chart", "")} <b>Pool</b> · {len(state.proxy_list)} proxies',
                msg.chat.id,
                st.message_id,
                disable_web_page_preview=True,
            )
        else:
            await bot.edit_message_text(
                f'{pe("dead", "")} <b>Proxy Dead!</b>\n<code>{ps}</code>',
                msg.chat.id,
                st.message_id,
                disable_web_page_preview=True,
            )

    @bot.message_handler(commands=["addproxies"])
    async def addproxies_bulk(msg):
        if not await staff_admin(msg.from_user.id):
            return
        rep = msg.reply_to_message
        if not rep or not rep.document:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} Reply to a <b>.txt file</b> with <code>/addproxies</code>',
                disable_web_page_preview=True,
            )
            return
        try:
            fi = await bot.get_file(rep.document.file_id)
            data = await bot.download_file(fi.file_path)
            lines = [
                l.strip()
                for l in data.decode("utf-8", errors="ignore").splitlines()
                if l.strip()
            ]
        except Exception as e:
            await bot.reply_to(
                msg, f'{pe("error", "")} {e}', disable_web_page_preview=True
            )
            return
        st = await bot.reply_to(
            msg,
            f'{pe("refresh", "")} Adding <code>{len(lines)}</code> proxies…',
            disable_web_page_preview=True,
        )
        added = 0
        async with state.proxy_lock:
            for p in lines:
                if p not in state.proxy_list:
                    state.proxy_list.append(p)
                    added += 1
            save_proxy_file()
        await bot.edit_message_text(
            f'{pe("live", "")} <b>Bulk Proxies Added!</b>\n\n'
            f'{pe("charged", "")} <b>Added</b> · {added}\n'
            f'{pe("chart", "")} <b>Total</b> · {len(state.proxy_list)}',
            msg.chat.id,
            st.message_id,
            disable_web_page_preview=True,
        )

    @bot.message_handler(commands=["removeproxy"])
    async def removeproxy_cmd(msg):
        if not await staff_admin(msg.from_user.id):
            return
        try:
            ps = msg.text.split(maxsplit=1)[1].strip()
            await remove_dead_proxy(ps)
            await bot.reply_to(
                msg,
                f'{pe("live", "")} Removed\n'
                f'{pe("chart", "")} Remaining: {len(state.proxy_list)}',
                disable_web_page_preview=True,
            )
        except Exception:
            await bot.reply_to(msg, f'{pe("error", "")} /removeproxy proxy')

    @bot.message_handler(commands=["proxylist"])
    async def proxylist(msg):
        if not await staff_admin(msg.from_user.id):
            return
        if not state.proxy_list:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} No proxies\nUse /addproxy',
                disable_web_page_preview=True,
            )
            return
        cur = state.proxy_index % len(state.proxy_list)
        text = f'{pe("folder", "")} <b>Proxy Pool:</b>\n\n'
        for i, p in enumerate(state.proxy_list, 1):
            mark = f" {pe('live', '')} current" if (i - 1) == cur else ""
            text += f"{i}. <code>{p}</code>{mark}\n"
        text += f"\n{pe('chart', '')} Total: {len(state.proxy_list)}"
        if len(text) > 4000:
            text = text[:3990] + "\n…"
        await bot.reply_to(msg, text, disable_web_page_preview=True)

    @bot.message_handler(commands=["testproxy"])
    async def testproxy_cmd(msg):
        if not await staff_admin(msg.from_user.id):
            return
        try:
            ps = msg.text.split(maxsplit=1)[1].strip()
        except Exception:
            await bot.reply_to(msg, f'{pe("error", "")} /testproxy proxy')
            return
        st = await bot.reply_to(
            msg,
            f'{pe("refresh", "")} Testing…',
            disable_web_page_preview=True,
        )
        ok, ip, isp, spd = await test_proxy(ps)
        if ok:
            await bot.edit_message_text(
                f'{pe("live", "")} <b>Proxy Working!</b>\n\n'
                f'{pe("globe", "")} <b>IP</b> · <code>{ip}</code>\n'
                f'{pe("bank", "")} <b>ISP</b> · {isp}\n'
                f'{pe("zap", "")} <b>Speed</b> · {spd}s',
                msg.chat.id,
                st.message_id,
                disable_web_page_preview=True,
            )
        else:
            await bot.edit_message_text(
                f'{pe("dead", "")} <b>Proxy Dead!</b>',
                msg.chat.id,
                st.message_id,
                disable_web_page_preview=True,
            )

    @bot.message_handler(commands=["checkproxies"])
    async def checkproxies(msg):
        if not await staff_admin(msg.from_user.id):
            return
        if not state.proxy_list:
            await bot.reply_to(
                msg,
                f'{pe("error", "")} No proxies to test',
                disable_web_page_preview=True,
            )
            return
        total_p = len(state.proxy_list)
        st = await bot.reply_to(
            msg,
            f'{pe("refresh", "")} Testing <code>{total_p}</code> proxies…',
            disable_web_page_preview=True,
        )

        async def run():
            sem = asyncio.Semaphore(10)
            plist = list(state.proxy_list)

            async def chk(p):
                async with sem:
                    ok, *_ = await test_proxy(p)
                    return p, ok

            pairs = await asyncio.gather(*(chk(p) for p in plist))
            bad = [p for p, ok in pairs if not ok]
            alive = sum(1 for _, ok in pairs if ok)
            for p in bad:
                await remove_dead_proxy(p)
            await bot.edit_message_text(
                f'{pe("live", "")} <b>Proxy Check Done!</b>\n\n'
                f'{pe("live", "")} <b>Alive</b> · {alive}\n'
                f'{pe("dead", "")} <b>Dead</b> · {len(bad)}\n'
                f'{pe("chart", "")} <b>Active</b> · {len(state.proxy_list)}',
                msg.chat.id,
                st.message_id,
                disable_web_page_preview=True,
            )

        asyncio.create_task(run())

    @bot.message_handler(commands=["clearproxies"])
    async def clearproxies(msg):
        if not await staff_admin(msg.from_user.id):
            return
        async with state.proxy_lock:
            state.proxy_list.clear()
            state.proxy_index = 0
        from db.storage import remove_proxy_file

        remove_proxy_file()
        await bot.reply_to(msg, f'{pe("live", "")} All proxies cleared')

    @bot.message_handler(commands=["myproxy"])
    async def myproxy(msg):
        if not await staff_admin(msg.from_user.id):
            return
        if not state.proxy_list:
            await bot.reply_to(
                msg, f'{pe("error", "")} No proxies\n/addproxy'
            )
            return
        p = state.proxy_list[state.proxy_index % len(state.proxy_list)]
        st = await bot.reply_to(
            msg,
            f'{pe("refresh", "")} Checking current proxy…',
            disable_web_page_preview=True,
        )
        ok, ip, isp, spd = await test_proxy(p)
        if ok:
            await bot.edit_message_text(
                f'{pe("live", "")} <b>Active Proxy</b>\n\n'
                f'{pe("globe", "")} <b>IP</b> · <code>{ip}</code>\n'
                f'{pe("bank", "")} <b>ISP</b> · {isp}\n'
                f'{pe("zap", "")} <b>Speed</b> · {spd}s\n'
                f'{pe("pin", "")} <b>Proxy</b> · <code>{p}</code>\n'
                f'{pe("chart", "")} <b>Pool</b> · {len(state.proxy_list)}\n'
                f'{pe("refresh", "")} <b>Index</b> · '
                f"{state.proxy_index % len(state.proxy_list) + 1}/"
                f"{len(state.proxy_list)}",
                msg.chat.id,
                st.message_id,
                disable_web_page_preview=True,
            )
        else:
            await remove_dead_proxy(p)
            await bot.edit_message_text(
                f'{pe("dead", "")} <b>Dead! Auto-removed.</b>\n'
                f'{pe("chart", "")} Remaining: {len(state.proxy_list)}',
                msg.chat.id,
                st.message_id,
                disable_web_page_preview=True,
            )
