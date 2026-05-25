"""Proxy parsing, rotation, and async testing."""
import time

import aiohttp

from core import state
from db import get_user_proxies
from db.storage import save_proxy_file


def parse_proxy(s):
    if not s:
        return None
    try:
        s = s.strip()
        if s.count(":") == 3 and "@" not in s:
            ip, port, user, pwd = s.split(":")
            s = f"http://{user}:{pwd}@{ip}:{port}"
        elif "@" in s and "://" not in s:
            s = "http://" + s
        elif s.count(":") == 1 and "://" not in s:
            s = "http://" + s
        return s
    except Exception:
        return None


async def get_next_proxy_str():
    async with state.proxy_lock:
        if not state.proxy_list:
            return None
        p = state.proxy_list[state.proxy_index % len(state.proxy_list)]
        state.proxy_index = (state.proxy_index + 1) % len(state.proxy_list)
        return p


def get_proxy_url():
    """Sync helper for contexts without await (uses snapshot — prefer async)."""
    if not state.proxy_list:
        return None
    idx = state.proxy_index % len(state.proxy_list)
    return parse_proxy(state.proxy_list[idx])


async def get_proxy_url_async():
    s = await get_next_proxy_str()
    return parse_proxy(s) if s else None


async def get_proxy_url_async_for_user(user_id: int):
    """Get next proxy from user's pool (rotating). Returns None if user has no proxies."""
    proxies = await get_user_proxies(user_id)
    if not proxies:
        return None
    uid = str(user_id)
    async with state.user_proxy_lock:
        idx = state.user_proxy_index.get(uid, 0) % len(proxies)
        state.user_proxy_index[uid] = idx + 1
    return parse_proxy(proxies[idx])


async def test_proxy(s: str):
    p = parse_proxy(s)
    if not p:
        return False, None, None, None
    t0 = time.time()
    try:
        timeout = aiohttp.ClientTimeout(total=10)
        connector = aiohttp.TCPConnector(ssl=False)
        async with aiohttp.ClientSession(
            timeout=timeout, connector=connector
        ) as session:
            async with session.get(
                "https://ipinfo.io/json", proxy=p, ssl=False
            ) as r:
                spd = round(time.time() - t0, 2)
                if r.status != 200:
                    return False, None, None, None
                d = await r.json()
                return True, d.get("ip", "N/A"), d.get("org", "Unknown"), spd
    except Exception:
        return False, None, None, None


async def remove_dead_proxy(ps: str):
    async with state.proxy_lock:
        if ps in state.proxy_list:
            state.proxy_list.remove(ps)
            save_proxy_file()
