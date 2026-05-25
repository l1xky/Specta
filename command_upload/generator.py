"""
Generate commands/<name>/api.py that imports the discovered check_* and exposes check(card, proxy=None).
"""
from command_upload.parser import CheckFunctionInfo


def _normalize_block() -> str:
    """Return Python code that normalizes user result to dict with status, message."""
    return '''    if isinstance(result, (list, tuple)) and len(result) >= 2:
        return {"status": str(result[0]), "message": str(result[1])}
    if isinstance(result, dict) and "status" in result:
        return {"status": str(result.get("status", "error")), "message": str(result.get("message", ""))}
    return {"status": "error", "message": str(result)}'''


def generate_api_py(command_name: str, info: CheckFunctionInfo) -> str:
    """
    Generate source code for commands/<name>/api.py.
    Imports check_<name> from .checker and exposes async def check(card, proxy=None).
    """
    fn_name = info.name
    # Build call args: first param = card, then proxy if present
    call_args = ["card"]
    if "proxy" in info.param_names:
        call_args.append("proxy=proxy")
    if "timeout" in info.param_names:
        call_args.append("timeout=15")
    call_str = ", ".join(call_args)

    async_call = f"result = await {fn_name}({call_str})"
    sync_call = f"result = await asyncio.to_thread({fn_name}, {call_str})"

    norm = _normalize_block()
    return f'''"""
commands/{command_name}/api.py — Generated wrapper. Checker logic in checker.py.
Format: cc|mm|yy|cvv
Returns: {{"status": "...", "message": "..."}}
"""
import asyncio

from .checker import {fn_name}


async def check(card: str, proxy: str = None) -> dict:
    """Single-card check; calls {fn_name} from checker.py."""
    try:
        if asyncio.iscoroutinefunction({fn_name}):
            {async_call}
        else:
            {sync_call}
    except Exception as e:
        return {{"status": "error", "message": str(e)}}
{norm}
'''
