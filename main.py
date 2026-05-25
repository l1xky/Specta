#!/usr/bin/env python3
"""Specta bot entrypoint. Config lives in .env — see .env.example."""
import asyncio
import sys

from core.config import (
    ADMIN_ID,
    CHANNEL,
    CONCURRENCY,
    validate_startup,
)
from db.storage import load_data

from core import state  # noqa: F401 — populated by load_data


async def main():
    missing = validate_startup()
    if missing:
        print("[!] Missing required configuration:")
        for k in missing:
            print(f"    - {k}")
        print("[!] Copy .env.example to .env and set your values.")
        sys.exit(1)

    try:
        from core.bot_app import bot
        from command_loader import register_dynamic_commands
        from handlers import register_all
    except ModuleNotFoundError as e:
        if e.name == "telebot":
            print("[!] Install deps: pip install -r requirements.txt")
            sys.exit(1)
        raise

    load_data()
    from db import ensure_user, load_banned_bins_state

    await ensure_user(ADMIN_ID)
    await load_banned_bins_state()

    try:
        me = await bot.get_me()
        state.bot_username = (getattr(me, "username", None) or "").strip()
    except Exception:
        state.bot_username = ""

    register_all(bot)
    await register_dynamic_commands(bot)

    print("-" * 40)
    print("Specta running")
    print(f"  @{state.bot_username or '?'}")
    print(f"  admin {ADMIN_ID}  channel {CHANNEL}")
    print(f"  premium {len(state.premium)}  proxies {len(state.proxy_list)}  workers {CONCURRENCY}")
    print("-" * 40)

    while True:
        try:
            await bot.infinity_polling(timeout=20, skip_pending=True)
        except Exception as e:
            print(f"[!] Polling crash: {e}")
            await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(main())
