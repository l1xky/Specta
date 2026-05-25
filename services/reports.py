"""Save check results and send report documents."""
import os
import re
from io import BytesIO

from core.config import REPORTS_DIR
from utils.formatters import (
    report_caption_all,
    report_caption_ccn,
    report_caption_charged,
    report_caption_dead,
    report_caption_live,
    report_caption_vbv,
)
from utils.premium_emojis import pe
from utils.utils_helpers import date_str


def _safe_cmd(s: str) -> str:
    return re.sub(r"[^\w\-]", "_", s)[:40] or "cmd"


def save_result(uid, status, cc, result, command_name: str = "cf"):
    tag = _safe_cmd(command_name)
    base = os.path.join(REPORTS_DIR, f"{uid}_{tag}_{date_str()}")
    line = f"{cc} | {result}\n"
    with open(f"{base}_all.txt", "a") as f:
        f.write(f"[{status}] {line}")
    fmap = {
        "CHARGED": f"{base}_charged.txt",
        "LIVE": f"{base}_live.txt",
        "VBV": f"{base}_vbv.txt",
        "CCN": f"{base}_ccn.txt",
        "DEAD": f"{base}_dead.txt",
    }
    if status in fmap:
        with open(fmap[status], "a") as f:
            f.write(line)


async def send_report_files(bot, msg, uid, command_name: str = "cf", display_label: str = "Check"):
    tag = _safe_cmd(command_name)
    base = os.path.join(REPORTS_DIR, f"{uid}_{tag}_{date_str()}")
    files = [
        (report_caption_charged, f"{base}_charged.txt"),
        (report_caption_live, f"{base}_live.txt"),
        (report_caption_vbv, f"{base}_vbv.txt"),
        (report_caption_ccn, f"{base}_ccn.txt"),
        (report_caption_dead, f"{base}_dead.txt"),
        (report_caption_all, f"{base}_all.txt"),
    ]
    sent = False
    for cap_fn, path in files:
        if os.path.exists(path) and os.path.getsize(path) > 0:
            with open(path, "rb") as f:
                data = f.read()
            bio = BytesIO(data)
            bio.name = os.path.basename(path)
            caption = f"{cap_fn()} — {display_label} {date_str()}"
            await bot.send_document(
                msg.chat.id,
                bio,
                caption=caption,
            )
            sent = True
    if not sent:
        await bot.send_message(
            msg.chat.id,
            f'{pe("mailbox", "📭")} No results.',
            disable_web_page_preview=True,
        )
