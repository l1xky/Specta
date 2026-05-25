"""
Validate uploaded checker by running it with a test card.
Writes to a temp module, imports, calls the discovered check_* function, captures result.
"""
import asyncio
import importlib
import sys
import tempfile
from pathlib import Path
from typing import Optional

from command_upload.parser import CheckFunctionInfo

# Test card that should get a response (decline/error is ok)
TEST_CARD = "5364342506361299|12|2029|269"

# Max time for one validation run
VALIDATION_TIMEOUT = 20.0

# Last N lines of response to show
LAST_LINES_COUNT = 8


def _format_result_preview(result) -> str:
    """Turn return value into last few lines of text."""
    if result is None:
        return "(no return value)"
    if isinstance(result, (list, tuple)):
        if len(result) >= 2:
            return f"status={result[0]!r}\nmessage={result[1]!r}"
        return "\n".join(str(x) for x in result)
    if isinstance(result, dict):
        lines = []
        for k, v in (list(result.items())[:6]):
            lines.append(f"{k}={v!r}")
        return "\n".join(lines)
    return str(result)[:500]


async def _run_check_async(check_fn, info: CheckFunctionInfo) -> tuple[bool, str, Optional[str]]:
    """Call check_* with test card; return (success, preview_text, error_message)."""
    kwargs = {}
    # Build kwargs: card as first positional; proxy=None if in params
    args = [TEST_CARD]
    if "proxy" in info.param_names:
        kwargs["proxy"] = None
    if "timeout" in info.param_names:
        kwargs["timeout"] = 15
    try:
        if info.is_async:
            result = await asyncio.wait_for(
                check_fn(*args, **kwargs),
                timeout=VALIDATION_TIMEOUT,
            )
        else:
            result = await asyncio.wait_for(
                asyncio.to_thread(check_fn, *args, **kwargs),
                timeout=VALIDATION_TIMEOUT,
            )
        preview = _format_result_preview(result)
        lines = preview.strip().split("\n")
        last = "\n".join(lines[-LAST_LINES_COUNT:]) if lines else preview
        return True, last, None
    except asyncio.TimeoutError:
        return False, "", "Validation timed out"
    except Exception as e:
        return False, "", str(e)


async def validate_checker(
    command_name: str,
    source: str,
    info: CheckFunctionInfo,
    *,
    write_to_commands_dir: bool = False,
) -> dict:
    """
    Run the checker with a test card.
    If write_to_commands_dir is False, uses a temp dir and temporary import.
    If True, writes to commands/<name>/checker.py and imports from there (for final save).
    Returns dict: valid (bool), last_lines (str), facilities (list[str]), error (str or None).
    """
    facilities = list(info.facilities) or []
    if write_to_commands_dir:
        cmd_dir = Path("commands") / command_name
        cmd_dir.mkdir(parents=True, exist_ok=True)
        (cmd_dir / "__init__.py").write_text("", encoding="utf-8")
        checker_path = cmd_dir / "checker.py"
        checker_path.write_text(source, encoding="utf-8")
        module_name = f"commands.{command_name}.checker"
        try:
            if module_name in sys.modules:
                importlib.reload(sys.modules[module_name])
            mod = importlib.import_module(module_name)
        except Exception as e:
            return {
                "valid": False,
                "last_lines": "",
                "facilities": facilities,
                "error": f"Import failed: {e}",
            }
        check_fn = getattr(mod, info.name, None)
        if not check_fn or not callable(check_fn):
            return {
                "valid": False,
                "last_lines": "",
                "facilities": facilities,
                "error": f"Function {info.name!r} not found or not callable",
            }
        ok, last_lines, err = await _run_check_async(check_fn, info)
        return {
            "valid": ok,
            "last_lines": last_lines,
            "facilities": facilities,
            "error": err,
        }

    # Temp dir: write source, import, run, clean up
    with tempfile.TemporaryDirectory(prefix="cumback_validate_") as tmp:
        tmp_path = Path(tmp)
        mod_name = f"_validate_{command_name}"
        py_file = tmp_path / f"{mod_name}.py"
        py_file.write_text(source, encoding="utf-8")
        sys.path.insert(0, str(tmp_path))
        try:
            mod = importlib.import_module(mod_name)
            check_fn = getattr(mod, info.name, None)
            if not check_fn or not callable(check_fn):
                return {
                    "valid": False,
                    "last_lines": "",
                    "facilities": facilities,
                    "error": f"Function {info.name!r} not found or not callable",
                }
            ok, last_lines, err = await _run_check_async(check_fn, info)
            return {
                "valid": ok,
                "last_lines": last_lines,
                "facilities": facilities,
                "error": err,
            }
        except Exception as e:
            return {
                "valid": False,
                "last_lines": "",
                "facilities": facilities,
                "error": str(e),
            }
        finally:
            sys.path.pop(0)
            if mod_name in sys.modules:
                del sys.modules[mod_name]
