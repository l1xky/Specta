"""Load/save user lists and proxies from disk."""
import os

from core import state
from core.config import BAN_F, PREM_F, PROXY_F


def load_premium_banned():
    try:
        state.premium = set(open(PREM_F).read().split())
    except Exception:
        state.premium = set()
    try:
        state.banned = set(open(BAN_F).read().split())
    except Exception:
        state.banned = set()


def load_proxy_file():
    try:
        state.proxy_list = [
            l.strip()
            for l in open(PROXY_F).read().splitlines()
            if l.strip()
        ]
        print(f"[+] Loaded {len(state.proxy_list)} proxies")
    except Exception:
        state.proxy_list = []


def load_data():
    load_premium_banned()
    load_proxy_file()


def append_premium_line(uid: str):
    with open(PREM_F, "a") as f:
        f.write(f"{uid}\n")


def write_premium_file():
    with open(PREM_F, "w") as f:
        f.write("\n".join(state.premium))


def append_ban_line(uid: str):
    with open(BAN_F, "a") as f:
        f.write(f"{uid}\n")


def write_ban_file():
    with open(BAN_F, "w") as f:
        f.write("\n".join(state.banned))


def save_proxy_file():
    try:
        with open(PROXY_F, "w") as f:
            f.write("\n".join(state.proxy_list))
    except Exception:
        pass


def remove_proxy_file():
    try:
        os.remove(PROXY_F)
    except Exception:
        pass
