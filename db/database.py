"""
Async SQLite: users (credits, ban), command_config, usage_log, settings.
"""
import os
import aiosqlite
from pathlib import Path

# Default path; override via env DATABASE_PATH
DB_PATH = os.environ.get("DATABASE_PATH", "bot.db")
_db: aiosqlite.Connection | None = None


async def get_db() -> aiosqlite.Connection:
    global _db
    if _db is None:
        Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
        _db = await aiosqlite.connect(DB_PATH)
        _db.row_factory = aiosqlite.Row
        await init_schema(_db)
    return _db


async def init_schema(conn: aiosqlite.Connection):
    await conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            credits INTEGER NOT NULL DEFAULT 0,
            banned INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS command_config (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            trigger TEXT UNIQUE NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1,
            single_enabled INTEGER NOT NULL DEFAULT 1,
            mass_enabled INTEGER NOT NULL DEFAULT 1,
            single_cost INTEGER NOT NULL DEFAULT 1,
            mass_cost INTEGER NOT NULL DEFAULT 10,
            mass_limit INTEGER NOT NULL DEFAULT 50,
            rate_limit_seconds INTEGER NOT NULL DEFAULT 0,
            api_path TEXT,
            usage_count INTEGER NOT NULL DEFAULT 0,
            error_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS usage_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            command_name TEXT NOT NULL,
            mode TEXT NOT NULL,
            card_last4 TEXT,
            result_status TEXT,
            result_message TEXT,
            credits_used INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_usage_log_user ON usage_log(user_id);
        CREATE INDEX IF NOT EXISTS idx_usage_log_created ON usage_log(created_at);

        CREATE TABLE IF NOT EXISTS user_proxy (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            proxy TEXT NOT NULL,
            added_at TEXT DEFAULT (datetime('now')),
            UNIQUE(user_id, proxy),
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );
        CREATE INDEX IF NOT EXISTS idx_user_proxy_user ON user_proxy(user_id);

        CREATE TABLE IF NOT EXISTS redeem_code (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            credits INTEGER NOT NULL,
            max_uses INTEGER NOT NULL DEFAULT 1,
            uses_count INTEGER NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1,
            created_by INTEGER,
            created_at TEXT DEFAULT (datetime('now')),
            expires_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_redeem_code_code ON redeem_code(code);

        CREATE TABLE IF NOT EXISTS redeem_claim (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            credits_awarded INTEGER NOT NULL,
            claimed_at TEXT DEFAULT (datetime('now')),
            UNIQUE(code_id, user_id),
            FOREIGN KEY (code_id) REFERENCES redeem_code(id),
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );
        CREATE INDEX IF NOT EXISTS idx_redeem_claim_user ON redeem_claim(user_id);

        CREATE TABLE IF NOT EXISTS banned_bin (
            bin6 TEXT PRIMARY KEY NOT NULL
        );
    """)
    await conn.commit()
    cursor = await conn.execute("PRAGMA table_info(command_config)")
    cols = {row[1] for row in await cursor.fetchall()}
    if "display_name" not in cols:
        await conn.execute(
            "ALTER TABLE command_config ADD COLUMN display_name TEXT"
        )
        await conn.commit()
    for stat_col in ("stat_checks", "stat_live", "stat_charged"):
        cursor = await conn.execute("PRAGMA table_info(command_config)")
        cols2 = {row[1] for row in await cursor.fetchall()}
        if stat_col not in cols2:
            await conn.execute(
                f"ALTER TABLE command_config ADD COLUMN {stat_col} INTEGER NOT NULL DEFAULT 0"
            )
            await conn.commit()
    cursor = await conn.execute("PRAGMA table_info(command_config)")
    cols_mw = {row[1] for row in await cursor.fetchall()}
    if "mass_workers" not in cols_mw:
        await conn.execute(
            "ALTER TABLE command_config ADD COLUMN mass_workers INTEGER NOT NULL DEFAULT 10"
        )
        await conn.commit()
    cursor = await conn.execute("PRAGMA table_info(command_config)")
    cols_g = {row[1] for row in await cursor.fetchall()}
    if "gate_description" not in cols_g:
        await conn.execute(
            "ALTER TABLE command_config ADD COLUMN gate_description TEXT"
        )
        await conn.commit()
    cursor = await conn.execute("PRAGMA table_info(command_config)")
    cols_g2 = {row[1] for row in await cursor.fetchall()}
    if "gate_photo_file_id" not in cols_g2:
        await conn.execute(
            "ALTER TABLE command_config ADD COLUMN gate_photo_file_id TEXT"
        )
        await conn.commit()
    cursor = await conn.execute("PRAGMA table_info(command_config)")
    cols_fe = {row[1] for row in await cursor.fetchall()}
    if "free_enabled" not in cols_fe:
        await conn.execute(
            "ALTER TABLE command_config ADD COLUMN free_enabled INTEGER NOT NULL DEFAULT 0"
        )
        await conn.commit()
    cursor = await conn.execute("PRAGMA table_info(command_config)")
    cols_rp = {row[1] for row in await cursor.fetchall()}
    if "requires_proxy" not in cols_rp:
        await conn.execute(
            "ALTER TABLE command_config ADD COLUMN requires_proxy INTEGER NOT NULL DEFAULT 0"
        )
        await conn.commit()
    cursor = await conn.execute("PRAGMA table_info(users)")
    cols_u = {row[1] for row in await cursor.fetchall()}
    if "plan" not in cols_u:
        await conn.execute(
            "ALTER TABLE users ADD COLUMN plan TEXT NOT NULL DEFAULT 'free'"
        )
        await conn.commit()
    cursor = await conn.execute("PRAGMA table_info(users)")
    cols_u2 = {row[1] for row in await cursor.fetchall()}
    if "role" not in cols_u2:
        await conn.execute(
            "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user'"
        )
        await conn.commit()
    cursor = await conn.execute("PRAGMA table_info(redeem_code)")
    cols_r = {row[1] for row in await cursor.fetchall()}
    if "grants_pro" not in cols_r:
        await conn.execute(
            "ALTER TABLE redeem_code ADD COLUMN grants_pro INTEGER NOT NULL DEFAULT 0"
        )
        await conn.commit()
    cur = await conn.execute("SELECT COUNT(*) AS n FROM command_config")
    row = await cur.fetchone()
    if not row or row["n"] == 0:
        await conn.execute(
            """INSERT INTO command_config
               (name, trigger, enabled, single_enabled, mass_enabled, single_cost, mass_cost, mass_limit, display_name)
               VALUES (?, ?, 1, 1, 1, 1, 10, 50, ?)""",
            ("cashfree", "cf", "CashFree 1$"),
        )
        await conn.commit()
    try:
        from core.config import ADMIN_ID as ROOT_ADMIN_ID
    except Exception:
        ROOT_ADMIN_ID = 0
    if ROOT_ADMIN_ID:
        await conn.execute(
            "UPDATE users SET role = 'developer', updated_at = datetime('now') WHERE user_id = ?",
            (int(ROOT_ADMIN_ID),),
        )
        await conn.commit()


async def ensure_user(user_id: int, username: str = None, first_name: str = None):
    conn = await get_db()
    await conn.execute(
        """INSERT INTO users (user_id, username, first_name, credits, banned)
           VALUES (?, ?, ?, 0, 0)
           ON CONFLICT(user_id) DO UPDATE SET
             username = excluded.username,
             first_name = excluded.first_name,
             updated_at = datetime('now')""",
        (user_id, username or "", first_name or ""),
    )
    await conn.commit()
    try:
        from core.config import ADMIN_ID as ROOT_ADMIN_ID
    except Exception:
        ROOT_ADMIN_ID = 0
    if int(user_id) == int(ROOT_ADMIN_ID or 0):
        await conn.execute(
            "UPDATE users SET role = 'developer', updated_at = datetime('now') WHERE user_id = ?",
            (int(user_id),),
        )
        await conn.commit()


async def get_user_role(user_id: int) -> str:
    await ensure_user(user_id)
    conn = await get_db()
    cur = await conn.execute("SELECT role FROM users WHERE user_id = ?", (user_id,))
    row = await cur.fetchone()
    r = (row["role"] if row else "user") or "user"
    r = str(r).strip().lower()
    if r not in ("user", "admin", "developer"):
        r = "user"
    return r


async def set_user_role(user_id: int, role: str) -> bool:
    r = (role or "user").strip().lower()
    if r not in ("user", "admin", "developer"):
        return False
    await ensure_user(user_id)
    conn = await get_db()
    await conn.execute(
        "UPDATE users SET role = ?, updated_at = datetime('now') WHERE user_id = ?",
        (r, user_id),
    )
    await conn.commit()
    return True


async def is_developer(user_id: int, admin_id: int = 0) -> bool:
    if admin_id and int(user_id) == int(admin_id):
        return True
    return (await get_user_role(user_id)) == "developer"


async def is_admin(user_id: int, admin_id: int = 0) -> bool:
    if await is_developer(user_id, admin_id=admin_id):
        return True
    return (await get_user_role(user_id)) == "admin"


async def get_user_credits(user_id: int) -> int:
    await ensure_user(user_id)
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT credits FROM users WHERE user_id = ?", (user_id,)
    )
    row = await cursor.fetchone()
    return row["credits"] if row else 0


async def get_user_plan(user_id: int) -> str:
    """'admin' | 'pro' | 'free'. Admin check via config.ADMIN_ID elsewhere."""
    await ensure_user(user_id)
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT plan FROM users WHERE user_id = ?", (user_id,)
    )
    row = await cursor.fetchone()
    p = (row["plan"] or "free").strip().lower()
    return p if p in ("pro", "free") else "free"


async def set_user_plan(user_id: int, plan: str) -> None:
    p = (plan or "free").strip().lower()
    if p not in ("pro", "free"):
        return
    await ensure_user(user_id)
    conn = await get_db()
    await conn.execute(
        "UPDATE users SET plan = ?, updated_at = datetime('now') WHERE user_id = ?",
        (p, user_id),
    )
    await conn.commit()


async def can_use_checker(user_id: int, cfg: dict, admin_id: int) -> bool:
    """Admin: always. Pro: yes. Free: only if cfg.free_enabled."""
    if await is_admin(user_id, admin_id=admin_id):
        return True
    plan = await get_user_plan(user_id)
    if plan == "pro":
        return True
    return bool(cfg.get("free_enabled"))


async def add_credits(user_id: int, amount: int) -> int:
    await ensure_user(user_id)
    conn = await get_db()
    await conn.execute(
        """UPDATE users SET credits = MAX(0, credits + ?), updated_at = datetime('now')
           WHERE user_id = ?""",
        (amount, user_id),
    )
    await conn.commit()
    return await get_user_credits(user_id)


async def set_credits(user_id: int, amount: int) -> int:
    await ensure_user(user_id)
    conn = await get_db()
    await conn.execute(
        "UPDATE users SET credits = ?, updated_at = datetime('now') WHERE user_id = ?",
        (amount, user_id),
    )
    await conn.commit()
    return amount


async def deduct_credits(user_id: int, amount: int) -> bool:
    bal = await get_user_credits(user_id)
    if bal < amount:
        return False
    conn = await get_db()
    await conn.execute(
        "UPDATE users SET credits = credits - ?, updated_at = datetime('now') WHERE user_id = ?",
        (amount, user_id),
    )
    await conn.commit()
    return True


async def is_banned_db(user_id: int) -> bool:
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT banned FROM users WHERE user_id = ?", (user_id,)
    )
    row = await cursor.fetchone()
    return bool(row and row["banned"]) if row else False


async def set_banned(user_id: int, banned: bool):
    await ensure_user(user_id)
    conn = await get_db()
    await conn.execute(
        "UPDATE users SET banned = ?, updated_at = datetime('now') WHERE user_id = ?",
        (1 if banned else 0, user_id),
    )
    await conn.commit()


async def get_all_command_configs():
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT * FROM command_config ORDER BY name"
    )
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def get_command_config(name: str) -> dict | None:
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT * FROM command_config WHERE name = ?", (name,)
    )
    row = await cursor.fetchone()
    return dict(row) if row else None


async def get_command_by_trigger(trigger: str) -> dict | None:
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT * FROM command_config WHERE trigger = ? AND enabled = 1",
        (trigger.strip().lstrip("/"),),
    )
    row = await cursor.fetchone()
    return dict(row) if row else None


async def update_command_config(name: str, **kwargs):
    conn = await get_db()
    allowed = {
        "enabled", "single_enabled", "mass_enabled", "free_enabled",
        "single_cost", "mass_cost", "mass_limit", "mass_workers", "rate_limit_seconds",
        "trigger", "api_path", "display_name", "requires_proxy",
        "gate_description", "gate_photo_file_id",
    }
    updates = []
    values = []
    for k, v in kwargs.items():
        if k in allowed:
            updates.append(f"{k} = ?")
            values.append(v)
    if not updates:
        return
    values.append(name)
    await conn.execute(
        f"UPDATE command_config SET {', '.join(updates)}, updated_at = datetime('now') WHERE name = ?",
        values,
    )
    await conn.commit()


async def increment_command_usage(name: str, is_error: bool = False):
    conn = await get_db()
    col = "error_count" if is_error else "usage_count"
    await conn.execute(
        f"UPDATE command_config SET {col} = {col} + 1, updated_at = datetime('now') WHERE name = ?",
        (name,),
    )
    await conn.commit()


async def bump_command_check_stats(name: str, status: str):
    """Per card: +1 checks; +1 live or charged when status matches."""
    s = (status or "").strip().upper()
    live_inc = 1 if s == "LIVE" else 0
    chg_inc = 1 if s == "CHARGED" else 0
    conn = await get_db()
    await conn.execute(
        """UPDATE command_config SET
           stat_checks = stat_checks + 1,
           stat_live = stat_live + ?,
           stat_charged = stat_charged + ?,
           updated_at = datetime('now')
           WHERE name = ?""",
        (live_inc, chg_inc, name),
    )
    await conn.commit()


async def sum_bot_check_stats() -> dict:
    """Totals across all gates."""
    conn = await get_db()
    cur = await conn.execute(
        """SELECT COALESCE(SUM(stat_checks), 0), COALESCE(SUM(stat_live), 0),
                  COALESCE(SUM(stat_charged), 0) FROM command_config"""
    )
    row = await cur.fetchone()
    return {"checks": int(row[0] or 0), "live": int(row[1] or 0), "charged": int(row[2] or 0)}


async def log_usage(user_id: int, command_name: str, mode: str, card_last4: str = None,
                    result_status: str = None, result_message: str = None, credits_used: int = 0):
    conn = await get_db()
    await conn.execute(
        """INSERT INTO usage_log (user_id, command_name, mode, card_last4, result_status, result_message, credits_used)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (user_id, command_name, mode, card_last4, result_status, result_message, credits_used),
    )
    await conn.commit()


async def get_all_users_with_credits():
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT user_id, username, first_name, credits, banned FROM users ORDER BY user_id"
    )
    rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def get_setting(key: str, default: str = None) -> str | None:
    conn = await get_db()
    cursor = await conn.execute("SELECT value FROM settings WHERE key = ?", (key,))
    row = await cursor.fetchone()
    return row["value"] if row and row["value"] is not None else default


async def set_setting(key: str, value: str):
    conn = await get_db()
    await conn.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
        (key, value),
    )
    await conn.commit()


async def get_eye_group() -> dict | None:
    cid = (await get_setting("eye_chat_id", "") or "").strip()
    if not cid:
        return None
    ttl = (await get_setting("eye_title", "") or "").strip()
    try:
        cnt = int((await get_setting("eye_forward_count", "0") or "0").strip() or 0)
    except ValueError:
        cnt = 0
    return {"chat_id": cid, "title": ttl, "count": cnt}


async def set_eye_group(chat_id: int, title: str = "") -> None:
    await set_setting("eye_chat_id", str(chat_id))
    await set_setting("eye_title", (title or "").strip())
    if (await get_setting("eye_forward_count", None)) is None:
        await set_setting("eye_forward_count", "0")


async def clear_eye_group() -> None:
    await set_setting("eye_chat_id", "")
    await set_setting("eye_title", "")
    await set_setting("eye_forward_count", "0")


async def inc_eye_forward_count() -> int:
    grp = await get_eye_group()
    if not grp:
        return 0
    nxt = int(grp.get("count", 0) or 0) + 1
    await set_setting("eye_forward_count", str(nxt))
    return nxt


async def add_command_config(
    name: str,
    trigger: str,
    single_enabled: bool = True,
    mass_enabled: bool = True,
    single_cost: int = 1,
    mass_cost: int = 10,
    mass_limit: int = 50,
    api_path: str = None,
    requires_proxy: bool = False,
):
    conn = await get_db()
    await conn.execute(
        """INSERT INTO command_config
           (name, trigger, enabled, single_enabled, mass_enabled, single_cost, mass_cost, mass_limit, api_path, requires_proxy)
           VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?, ?)""",
        (
            name,
            trigger.strip().lstrip("/"),
            1 if single_enabled else 0,
            1 if mass_enabled else 0,
            single_cost,
            mass_cost,
            mass_limit,
            api_path or "",
            1 if requires_proxy else 0,
        ),
    )
    await conn.commit()


async def delete_command_config(name: str):
    conn = await get_db()
    await conn.execute("DELETE FROM command_config WHERE name = ?", (name,))
    await conn.commit()


async def command_name_exists(name: str) -> bool:
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT 1 FROM command_config WHERE name = ?", (name,)
    )
    return await cursor.fetchone() is not None


async def trigger_exists(trigger: str, exclude_name: str = None) -> bool:
    t = trigger.strip().lstrip("/").lower()
    conn = await get_db()
    if exclude_name:
        cursor = await conn.execute(
            "SELECT 1 FROM command_config WHERE lower(trigger) = ? AND name != ?",
            (t, exclude_name),
        )
    else:
        cursor = await conn.execute(
            "SELECT 1 FROM command_config WHERE lower(trigger) = ?", (t,)
        )
    return await cursor.fetchone() is not None


async def get_all_user_ids(active_only: bool = True):
    conn = await get_db()
    if active_only:
        cursor = await conn.execute(
            "SELECT user_id FROM users WHERE banned = 0"
        )
    else:
        cursor = await conn.execute("SELECT user_id FROM users")
    rows = await cursor.fetchall()
    return [r[0] for r in rows]


# ── User proxies (per-user pool for checkers) ───────────────────────────────
async def user_has_proxy(user_id: int, proxy: str) -> bool:
    """True if user already has this proxy."""
    conn = await get_db()
    p = (proxy or "").strip()
    if not p:
        return False
    cursor = await conn.execute(
        "SELECT 1 FROM user_proxy WHERE user_id = ? AND proxy = ?",
        (user_id, p),
    )
    return (await cursor.fetchone()) is not None


async def add_user_proxy(user_id: int, proxy: str) -> bool:
    """Add proxy for user. Returns True if added, False if duplicate or invalid."""
    await ensure_user(user_id)
    proxy = (proxy or "").strip()
    if not proxy:
        return False
    conn = await get_db()
    try:
        await conn.execute(
            "INSERT INTO user_proxy (user_id, proxy) VALUES (?, ?)",
            (user_id, proxy),
        )
        await conn.commit()
        return True
    except aiosqlite.IntegrityError:
        await conn.rollback()
        return False


async def get_user_proxies(user_id: int) -> list:
    """Return list of proxy strings for user (order by added_at)."""
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT proxy FROM user_proxy WHERE user_id = ? ORDER BY added_at",
        (user_id,),
    )
    rows = await cursor.fetchall()
    return [r[0] for r in rows]


async def count_user_proxies(user_id: int) -> int:
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT COUNT(*) FROM user_proxy WHERE user_id = ?", (user_id,)
    )
    row = await cursor.fetchone()
    return row[0] if row else 0


async def remove_user_proxy(user_id: int, proxy: str) -> bool:
    conn = await get_db()
    await conn.execute(
        "DELETE FROM user_proxy WHERE user_id = ? AND proxy = ?",
        (user_id, proxy),
    )
    await conn.commit()
    return True


async def remove_user_proxy_by_id(user_id: int, row_id: int) -> bool:
    conn = await get_db()
    await conn.execute(
        "DELETE FROM user_proxy WHERE user_id = ? AND id = ?",
        (user_id, row_id),
    )
    await conn.commit()
    return True


async def get_user_proxy_rows(user_id: int) -> list:
    """Return list of dicts {id, proxy, added_at} for user."""
    conn = await get_db()
    cursor = await conn.execute(
        "SELECT id, proxy, added_at FROM user_proxy WHERE user_id = ? ORDER BY added_at",
        (user_id,),
    )
    rows = await cursor.fetchall()
    return [{"id": r[0], "proxy": r[1], "added_at": r[2]} for r in rows]


async def clear_user_proxies(user_id: int) -> int:
    conn = await get_db()
    cursor = await conn.execute(
        "DELETE FROM user_proxy WHERE user_id = ?", (user_id,)
    )
    await conn.commit()
    return cursor.rowcount


# ── Redeem codes ─────────────────────────────────────────────────────────────
async def create_redeem_code(
    code: str,
    credits: int,
    max_uses: int = 1,
    created_by: int | None = None,
    expires_at: str | None = None,
    grants_pro: bool = False,
) -> int:
    """Create redeem code. Returns code row id. grants_pro=True → user gets Pro plan on redeem."""
    c = (code or "").strip().upper()
    if not c:
        raise ValueError("Code is required")
    if int(credits) <= 0:
        raise ValueError("Credits must be > 0")
    if int(max_uses) <= 0:
        raise ValueError("max_uses must be > 0")
    conn = await get_db()
    cur = await conn.execute(
        """INSERT INTO redeem_code (code, credits, max_uses, uses_count, active, created_by, expires_at, grants_pro)
           VALUES (?, ?, ?, 0, 1, ?, ?, ?)""",
        (c, int(credits), int(max_uses), created_by, expires_at, 1 if grants_pro else 0),
    )
    await conn.commit()
    return int(cur.lastrowid)


async def get_recent_redeem_codes(limit: int = 20) -> list[dict]:
    conn = await get_db()
    cur = await conn.execute(
        """SELECT id, code, credits, max_uses, uses_count, active, created_by, created_at, expires_at
           FROM redeem_code
           ORDER BY id DESC
           LIMIT ?""",
        (max(1, int(limit)),),
    )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def set_redeem_code_active(code: str, active: bool) -> bool:
    """Enable/disable code by text. Returns True if code found and updated."""
    c = (code or "").strip().upper()
    if not c:
        return False
    conn = await get_db()
    cur = await conn.execute(
        "UPDATE redeem_code SET active = ? WHERE code = ?",
        (1 if active else 0, c),
    )
    await conn.commit()
    return (cur.rowcount or 0) > 0


async def get_redeem_code_stats(code: str, claim_limit: int = 50) -> dict | None:
    """Return code metadata + recent claims for admin stats."""
    c = (code or "").strip().upper()
    if not c:
        return None
    conn = await get_db()
    cur = await conn.execute(
        """SELECT id, code, credits, max_uses, uses_count, active, created_by, created_at, expires_at
           FROM redeem_code WHERE code = ?""",
        (c,),
    )
    row = await cur.fetchone()
    if not row:
        return None
    code_id = int(row["id"])
    c2 = await conn.execute(
        """SELECT rc.user_id, rc.credits_awarded, rc.claimed_at, u.username, u.first_name
           FROM redeem_claim rc
           LEFT JOIN users u ON u.user_id = rc.user_id
           WHERE rc.code_id = ?
           ORDER BY rc.id DESC
           LIMIT ?""",
        (code_id, max(1, int(claim_limit))),
    )
    claims = [dict(r) for r in await c2.fetchall()]
    out = dict(row)
    out["claims"] = claims
    return out


async def redeem_code_for_user(user_id: int, code: str) -> dict:
    """
    Redeem code for user atomically.
    Returns:
      {"ok": True, "credits": int, "new_balance": int, "code": str}
      or {"ok": False, "reason": "..."} where reason in
      invalid|inactive|expired|exhausted|already
    """
    await ensure_user(user_id)
    c = (code or "").strip().upper()
    if not c:
        return {"ok": False, "reason": "invalid"}
    conn = await get_db()
    await conn.execute("BEGIN IMMEDIATE")
    try:
        cur = await conn.execute(
            """SELECT id, code, credits, max_uses, uses_count, active, expires_at, grants_pro
               FROM redeem_code WHERE code = ?""",
            (c,),
        )
        row = await cur.fetchone()
        if not row:
            await conn.rollback()
            return {"ok": False, "reason": "invalid"}
        code_id = int(row["id"])
        grants_pro = bool(row["grants_pro"] or 0)
        if not int(row["active"]):
            await conn.rollback()
            return {"ok": False, "reason": "inactive"}
        if row["expires_at"]:
            c2 = await conn.execute(
                "SELECT datetime('now') > datetime(?) AS expired",
                (row["expires_at"],),
            )
            exp = await c2.fetchone()
            if exp and int(exp["expired"]):
                await conn.rollback()
                return {"ok": False, "reason": "expired"}
        if int(row["uses_count"]) >= int(row["max_uses"]):
            await conn.rollback()
            return {"ok": False, "reason": "exhausted"}
        c3 = await conn.execute(
            "SELECT 1 FROM redeem_claim WHERE code_id = ? AND user_id = ?",
            (code_id, user_id),
        )
        if await c3.fetchone():
            await conn.rollback()
            return {"ok": False, "reason": "already"}

        credits = int(row["credits"])
        await conn.execute(
            "INSERT INTO redeem_claim (code_id, user_id, credits_awarded) VALUES (?, ?, ?)",
            (code_id, user_id, credits),
        )
        await conn.execute(
            """UPDATE redeem_code
               SET uses_count = uses_count + 1,
                   active = CASE WHEN uses_count + 1 >= max_uses THEN 0 ELSE active END
               WHERE id = ?""",
            (code_id,),
        )
        await conn.execute(
            "UPDATE users SET credits = credits + ?, updated_at = datetime('now') WHERE user_id = ?",
            (credits, user_id),
        )
        if grants_pro:
            await conn.execute(
                "UPDATE users SET plan = 'pro', updated_at = datetime('now') WHERE user_id = ?",
                (user_id,),
            )
        c4 = await conn.execute(
            "SELECT credits FROM users WHERE user_id = ?",
            (user_id,),
        )
        bal_row = await c4.fetchone()
        await conn.commit()
        return {
            "ok": True,
            "credits": credits,
            "new_balance": int(bal_row["credits"]) if bal_row else credits,
            "code": c,
        }
    except Exception:
        await conn.rollback()
        raise


async def load_banned_bins_state():
    """Fill state.banned_bins from DB (call after DB init)."""
    from core import state
    from utils.bin_norm import bin6_from_pan

    conn = await get_db()
    cur = await conn.execute("SELECT bin6 FROM banned_bin ORDER BY bin6")
    rows = await cur.fetchall()
    state.banned_bins = set()
    for r in rows:
        b = bin6_from_pan(str(r[0]))
        if b:
            state.banned_bins.add(b)


async def banned_bin_add(raw: str) -> tuple[bool, str | None]:
    """Insert banned BIN (6 digits). Returns (ok, normalized bin6 or None)."""
    from utils.bin_norm import bin6_from_pan

    b = bin6_from_pan("".join((raw or "").split()))
    if not b:
        return False, None
    conn = await get_db()
    await conn.execute(
        "INSERT OR IGNORE INTO banned_bin (bin6) VALUES (?)",
        (b,),
    )
    await conn.commit()
    from core import state

    state.banned_bins.add(b)
    return True, b


async def banned_bin_remove(raw: str) -> tuple[bool, str | None]:
    """Remove banned BIN. Returns (removed, bin6 or None)."""
    from utils.bin_norm import bin6_from_pan

    b = bin6_from_pan("".join((raw or "").split()))
    if not b:
        return False, None
    conn = await get_db()
    cur = await conn.execute("SELECT 1 FROM banned_bin WHERE bin6 = ?", (b,))
    if not await cur.fetchone():
        return False, b
    await conn.execute("DELETE FROM banned_bin WHERE bin6 = ?", (b,))
    await conn.commit()
    from core import state

    state.banned_bins.discard(b)
    return True, b


async def banned_bin_list_all() -> list[str]:
    conn = await get_db()
    cur = await conn.execute("SELECT bin6 FROM banned_bin ORDER BY bin6")
    rows = await cur.fetchall()
    return [str(r[0]) for r in rows]


async def close_db():
    global _db
    if _db:
        await _db.close()
        _db = None
