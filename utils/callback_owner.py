def pack_cb(action: str, uid: int | str, max_len: int = 64) -> str:
    sfx = f"|{uid}"
    n = max(1, max_len - len(sfx))
    return f"{(action or '')[:n]}{sfx}"


def cb_action(data: str) -> str:
    return str(data or "").split("|", 1)[0]


def cb_owner_ok(data: str, uid: int | str) -> bool:
    d = str(data or "")
    if "|" not in d:
        return False
    return str(uid) == d.split("|")[-1]
