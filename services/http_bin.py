"""Async BIN lookup."""
import aiohttp


async def get_bin(cc_prefix: str):
    try:
        timeout = aiohttp.ClientTimeout(total=5)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(
                f"https://bins.antipublic.cc/bins/{cc_prefix[:6]}"
            ) as r:
                if r.status == 200:
                    return await r.json()
    except Exception:
        pass
    return {}
