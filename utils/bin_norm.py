"""Normalize card/BIN input to 6-digit BIN prefix."""


def bin6_from_pan(pan: str) -> str | None:
    d = "".join(c for c in (pan or "") if c.isdigit())[:6]
    return d if len(d) == 6 else None


def bin6_from_cc_line(cc_line: str) -> str | None:
    pan = cc_line.split("|", 1)[0].strip() if "|" in cc_line else (cc_line or "").strip()
    return bin6_from_pan(pan)
