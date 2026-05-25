"""Shared mutable state (loaded at startup, updated at runtime)."""
import asyncio

premium: set = set()
banned: set = set()
# Admin-banned BIN prefixes (6 digits), synced from DB
banned_bins: set = set()
processing: dict = {}
stop_proc: dict = {}
last_check: dict = {}
# Per-command rate limit: (uid, trigger) -> timestamp
last_check_cmd: dict = {}
# cmd string -> {name, mode} for checker routing (refreshed from DB)
dynamic_route_map: dict = {}
# admin_id -> {"flow": str, **kwargs} for multi-step admin flows
admin_wizard: dict = {}

bot_username: str = ""
proxy_list: list = []
proxy_index: int = 0
proxy_lock = asyncio.Lock()
# Per-user proxy rotation index (user_id -> index)
user_proxy_index: dict = {}
user_proxy_lock = asyncio.Lock()
