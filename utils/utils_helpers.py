"""Misc sync helpers: cooldown, strings, CC parsing."""
import html
import re
import time
from datetime import datetime

from core import state


def html_esc(s) -> str:
    """Safe text for Telegram HTML parse_mode."""
    if s is None:
        return ""
    return html.escape(str(s), quote=False)


def cooldown(uid):
    now = time.time()
    if uid in state.last_check and now - state.last_check[uid] < 8:
        return False, 8 - int(now - state.last_check[uid])
    return True, 0


def update_cd(uid):
    state.last_check[uid] = time.time()


def fmt_err(msg):
    if not msg:
        return ""
    return re.sub(r"<[^>]+>", "", str(msg)).strip().replace("\n", " ")


def parse_cc_list(text):
    ccs = []
    for line in text.strip().splitlines():
        line = line.strip()
        if "|" in line and len(line.split("|")) == 4:
            if line.split("|")[0].strip().isdigit():
                ccs.append(line)
    return ccs


def now_str():
    return datetime.now().strftime("%d-%m-%Y %H:%M:%S")


def date_str():
    return datetime.now().strftime("%d-%m-%Y")
