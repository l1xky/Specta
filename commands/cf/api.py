"""
commands/cf/api.py — Generated wrapper. Checker logic in checker.py.
Format: cc|mm|yy|cvv
Returns: {"status": "...", "message": "..."}
"""
import asyncio

from .checker import check_cf


async def check(card: str, proxy: str = None) -> dict:
    """Single-card check; calls check_cf from checker.py."""
    try:
        if asyncio.iscoroutinefunction(check_cf):
            result = await check_cf(card, proxy=proxy)
        else:
            result = await asyncio.to_thread(check_cf, card, proxy=proxy)
    except Exception as e:
        return {"status": "error", "message": str(e)}
    if isinstance(result, (list, tuple)) and len(result) >= 2:
        return {"status": str(result[0]), "message": str(result[1])}
    if isinstance(result, dict) and "status" in result:
        return {"status": str(result.get("status", "error")), "message": str(result.get("message", ""))}
    return {"status": "error", "message": str(result)}
