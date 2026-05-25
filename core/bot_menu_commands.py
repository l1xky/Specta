"""Push / menu suggestions (setMyCommands) so Telegram shows commands when user types /."""
from telebot import types

from db import get_all_command_configs

MAX_CMDS = 100

# (command_without_slash, description) — core user + admin commands
_STATIC: list[tuple[str, str]] = [
    ("start", "Home · welcome"),
    ("menu", "All commands · checkers & tools"),
    ("profile", "Account · credits · proxies"),
    ("credits", "Credit balance"),
    ("buy", "Top-up info"),
    ("redeem", "Redeem credit code"),
    ("manage", "Manage proxies"),
    ("add", "Add proxy · /add proxy …"),
    ("bin", "BIN lookup"),
    ("proxy", "Test a proxy URL"),
    ("fake", "Random fake address"),
    ("gen", "CC generator"),
    ("gates", "Browse checkers · photos & commands"),
    ("panel", "Admin panel (inline)"),
    ("admin", "Admin · /admin help"),
    ("addcommand", "Add checker (admin)"),
    ("getemojiids", "Emoji IDs from reply (admin)"),
    ("set", "Set premium emoji key (admin)"),
    ("addpremium", "Add premium user (admin)"),
    ("removepremium", "Remove premium (admin)"),
    ("premiumlist", "List premium users (admin)"),
    ("ban", "Ban user (admin)"),
    ("unban", "Unban user (admin)"),
    ("stats", "Bot stats (admin)"),
    ("clearreports", "Clear report files (admin)"),
    ("addcredits", "Add credits to user (admin)"),
    ("genredeem", "Create redeem code (admin)"),
    ("redeemcodes", "List redeem codes (admin)"),
    ("disableredeem", "Disable redeem code (admin)"),
    ("redeemstats", "Redeem code stats (admin)"),
    ("addproxy", "Add global proxy (admin)"),
    ("addproxies", "Bulk add proxies (admin)"),
    ("removeproxy", "Remove global proxy (admin)"),
    ("proxylist", "Global proxy pool (admin)"),
    ("testproxy", "Test proxy (admin)"),
    ("checkproxies", "Check global proxies (admin)"),
    ("clearproxies", "Clear global pool (admin)"),
    ("myproxy", "Show my proxy slot (admin)"),
]


def _valid_cmd(name: str) -> str | None:
    s = (name or "").strip().lstrip("/").lower()
    if not s or len(s) > 32:
        return None
    for ch in s:
        if not (ch.isdigit() or ch == "_" or ("a" <= ch <= "z")):
            return None
    return s


def _desc(s: str) -> str:
    t = (s or "").replace("\n", " ").strip()
    if len(t) < 1:
        t = " "
    return t[:256]


async def build_bot_command_list() -> list[types.BotCommand]:
    seen: set[str] = set()
    out: list[types.BotCommand] = []

    def add(cmd: str, description: str) -> None:
        c = _valid_cmd(cmd)
        if not c or c in seen:
            return
        seen.add(c)
        out.append(types.BotCommand(c, _desc(description)))

    for cmd, desc in _STATIC:
        if len(out) >= MAX_CMDS:
            break
        add(cmd, desc)

    configs = [x for x in await get_all_command_configs() if x.get("enabled")]
    for row in sorted(configs, key=lambda x: (x.get("name") or "").lower()):
        if len(out) >= MAX_CMDS:
            break
        t = _valid_cmd((row.get("trigger") or "").strip())
        if not t:
            continue
        label = (row.get("display_name") or row.get("name") or t).strip()[:60]
        se = bool(row.get("single_enabled"))
        me = bool(row.get("mass_enabled"))
        if se:
            bits = [f"{label}: single card"]
            if me:
                bits.append(f"/m{t} mass")
                bits.append(f"/{t}txt file")
            add(t, " · ".join(bits))
        elif me:
            mt = f"m{t}"
            if _valid_cmd(mt):
                add(mt, f"{label}: mass inline")
            elif _valid_cmd(f"{t}txt"):
                add(f"{t}txt", f"{label}: mass .txt")

    return out[:MAX_CMDS]


async def sync_bot_commands(bot) -> None:
    cmds = await build_bot_command_list()
    await bot.set_my_commands(cmds)
