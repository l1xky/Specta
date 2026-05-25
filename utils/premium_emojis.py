"""
pe(key, fallback) — line prefix.

Premium HTML (<tg-emoji>) is ON by default when USE_PLAIN_EMOJI is not set.
If Telegram returns ENTITY_TEXT_INVALID, bot_app retries with tg-emoji stripped to inner Unicode.
/set <key> in bot saves custom emoji ID to overrides (overrides config for that key).
"""
import json
import os
import re

from core.config import PREMIUM_EMOJI, USE_PREMIUM_EMOJI_HTML

_OVERRIDES_PATH = os.path.join(os.path.dirname(__file__), "..", "db", "premium_emoji_overrides.json")
_OVERRIDES: dict = {}
_OVERRIDES_LOADED = False


def _load_overrides() -> dict:
    global _OVERRIDES, _OVERRIDES_LOADED
    if _OVERRIDES_LOADED:
        return _OVERRIDES
    try:
        if os.path.isfile(_OVERRIDES_PATH):
            with open(_OVERRIDES_PATH, "r", encoding="utf-8") as f:
                out = json.load(f)
                if isinstance(out, dict):
                    _OVERRIDES.clear()
                    _OVERRIDES.update(out)
        _OVERRIDES_LOADED = True
    except Exception:
        _OVERRIDES_LOADED = True
    return _OVERRIDES


def get_effective_emoji_id(key: str) -> str:
    """Return emoji ID for key: override first, then PREMIUM_EMOJI. Empty string if none."""
    if not key:
        return ""
    ov = _load_overrides()
    if key in ov and ov[key]:
        return str(ov[key]).strip()
    raw = PREMIUM_EMOJI.get(key)
    return str(raw).strip() if raw and str(raw).strip() else ""


def set_emoji_override(key: str, emoji_id: str) -> bool:
    """Save override for key. emoji_id must be non-empty. Returns True on success."""
    global _OVERRIDES_LOADED
    key = (key or "").strip().lower()
    emoji_id = str(emoji_id or "").strip()
    if not key or not emoji_id or not emoji_id.isdigit():
        return False
    if key not in PREMIUM_EMOJI:
        return False
    _load_overrides()
    _OVERRIDES[key] = emoji_id
    _OVERRIDES_LOADED = True
    try:
        os.makedirs(os.path.dirname(_OVERRIDES_PATH), exist_ok=True)
        with open(_OVERRIDES_PATH, "w", encoding="utf-8") as f:
            json.dump(_OVERRIDES, f, indent=2)
        return True
    except Exception:
        return False

_TG_EMOJI_RE = re.compile(
    r'<tg-emoji\s+emoji-id="[^"]*">(.*?)</tg-emoji>',
    re.DOTALL | re.IGNORECASE,
)


def strip_custom_emoji_html(html: str) -> str:
    """Replace <tg-emoji>...</tg-emoji> with inner text (Unicode fallback). Idempotent."""
    if not html or "<tg-emoji" not in html.lower():
        return html

    def repl(m: re.Match) -> str:
        inner = (m.group(1) or "").strip()
        if inner in ("\u2060", ""):
            return ""
        return inner

    return _TG_EMOJI_RE.sub(repl, html)

# When premium HTML off and caller passes fallback="", use these
_UNICODE = {
    "charged": "💳",
    "live": "✅",
    "vbv": "🔐",
    "ccn": "⚠️",
    "dead": "❌",
    "error": "⚠️",
    "money": "💸",
    "refresh": "🔄",
    "chart": "📊",
    "diamond": "💎",
    "globe": "🌐",
    "rocket": "🚀",
    "folder": "📁",
    "warn": "⚠️",
    "user": "👤",
    "clock": "🕐",
    "robot": "🤖",
    "pin": "📌",
    "brand": "💠",
    "world": "🌍",
    "bank": "🏦",
    "zap": "⚡",
    "timer": "⏱",
    "mailbox": "📭",
    "target": "🎯",
    "ban": "🚫",
    "bell": "🔔",
    "eagle": "🦅",
}


def pe(key: str, fallback: str = "") -> str:
    if not USE_PREMIUM_EMOJI_HTML:
        return fallback if fallback else _UNICODE.get(key, "")
    eid = get_effective_emoji_id(key)
    if not eid or not eid.isdigit():
        return fallback if fallback else _UNICODE.get(key, "")
    inner = fallback if fallback else _UNICODE.get(key, "\u2060")
    return f'<tg-emoji emoji-id="{eid}">{inner}</tg-emoji>'
