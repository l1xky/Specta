# Specta

<p align="center">
  <img src="docs/specta-logo.png" alt="Specta" width="220">
</p>

<p align="center">
  Telegram checker bot — gates, credits, admin panel, eye group forwards
</p>

<p align="center">
  <strong>Made by <a href="https://t.me/Developyer">@Developyer</a></strong>
</p>

<p align="center">
  Open source. Fork it, run it, send PRs.
</p>

---

## Important if you are deploying Specta for the first time

**Do not expect the sample gates to work out of the box.** Anything shipped in `commands/` (including the CashFree-style template) is there as structure only — real payment gateways in the wild go down, rotate, and patch constantly. In practice, **most bundled example gateways are dead** and there is **no live, useful gate** in the repo you can run in production.

What you need to do:

1. **Build or obtain your own checker** (`checker.py` with a working `check_*` function against a gateway you control).
2. In the bot: **`/admin` → Add command** (developer) — the auto upload pipeline parses, validates, and installs the gate under `commands/<name>/`.
3. Set trigger, costs, single/mass, and **Refresh routes** so the new `/command` goes live.

Without your own gateways, Specta is only a shell. The strength of the project is the **engine and panel**, not preloaded checkers.

---

## Why Specta stands out

Compared to typical one-file Telegram checkers, Specta is built to run like a real product:

| | Typical bots | Specta |
|---|--------------|--------|
| Gates | Hardcoded, edit code & restart | **Upload via admin** — routes refresh without redeploy |
| Mass checks | Basic loop | Live progress bar, ETA, per-user proxies, report files |
| Staff | Single admin ID | **Developer / Admin / User** roles, promote/demote |
| Hits in groups | Manual forward | **Eye group** — auto-copy CHARGED/LIVE/VBV to a set group |
| Callbacks | Anyone can press buttons | **Ownership** — inline actions tied to the user who opened the panel |
| UI | Plain text | **Premium custom emoji** in messages & inline buttons (when configured) |
| Extras | None | Credits, redeem codes, BIN bans, broadcast, optional Mini App |

You get a maintained async codebase, SQLite persistence, and an admin panel most hobby bots never ship.

---

## Features

- Async bot (`pyTelegramBotAPI`) with SQLite persistence
- Dynamic checker commands from `commands/<name>/` (upload via **Add command** in admin panel)
- Single + mass check flows with live stats and report files
- User credits, redeem codes, per-user proxies
- Role system: **Developer**, **Admin**, **User**
- Admin inline panel: users, BIN bans, broadcast, gate management
- Optional Telegram Mini App (`WEBAPP_ENABLED`)
- Premium custom emoji support in messages and inline buttons

## Quick start

### 1. Clone & install

```bash
git clone <your-repo-url>
cd specta
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
```

Edit `.env`:

| Variable | Required | Description |
|----------|----------|-------------|
| `TELEGRAM_BOT_TOKEN` | Yes | From [@BotFather](https://t.me/BotFather) — see [Premium bot token](#premium-bot-token--custom-emoji-look) below |
| `TELEGRAM_ADMIN_ID` | Yes | Your numeric Telegram user ID (developer) |
| `TELEGRAM_CHANNEL` | No | Channel username users must join (default `@SpectaChecker`) |
| `CONCURRENCY` | No | Parallel check workers (default `10`) |

Optional files (created at runtime if missing):

```bash
cp premium_users.txt.example premium_users.txt
cp banned_users.txt.example banned_users.txt
cp proxies.txt.example proxies.txt
```

### 3. Run

```bash
python main.py
```

On first run, `bot.db` is created and your `TELEGRAM_ADMIN_ID` is stored as **developer**.

## Project layout

| Path | Purpose |
|------|---------|
| `main.py` | Entry point |
| `core/` | Config, bot instance, checks, state |
| `handlers/` | Commands & callbacks |
| `commands/runner.py` | Single/mass check engine |
| `commands/<gate>/` | Per-gate checker (`checker.py`, `api.py`, `responses.json`) |
| `command_loader.py` | Dynamic `/trigger` routes from DB |
| `command_upload/` | Validate & install uploaded checkers |
| `db/` | SQLite schema & helpers |
| `services/` | Proxies, BIN lookup, reports |
| `utils/` | Formatters, keyboards, emojis |
| `webapp/` | Optional Mini App (FastAPI) |
| `docs/` | Docs & branding assets |

Example gate included: `commands/cf/` (template only — **not a working live gateway**; replace with your own via Add command).

## Admin & roles

| Role | Access |
|------|--------|
| **Developer** | Full panel + `/spromote` `/sdemote` + add command + eye group setup |
| **Admin** | Users/credits, BIN bans, broadcast, refresh routes |
| **User** | Public commands (subject to credits/plan) |

Commands:

- `/admin` — inline control panel
- `/spromote <user_id>` or reply `/spromote` — promote to admin
- `/sdemote <user_id>` or reply `/sdemote` — demote admin
- `/set eye` — in a group, set Eye Group for hit forwarding (developer/admin)

## Adding a checker (auto Add command)

1. `/admin` → **Add command** (developer only)
2. Upload your `checker.py` with `async def check_<name>(card, proxy=None)` — must hit a **gateway you maintain**
3. Upload `responses.json` with `live` / `charged` patterns
4. Set costs, triggers, enable single/mass, then **Refresh routes**

The `command_upload/` package validates the file and generates `api.py` automatically. See `docs/addcmd.md` and `command_upload/README.md`.

**Reminder:** Repo checkers are examples. New operators must add fresh gateways; dead gates will not magically work.

## Environment reference

See [.env.example](.env.example) for all options including Mini App and emoji settings.

## Premium bot token & custom emoji look

Specta can render **Telegram Premium custom emoji** (animated stickers in HTML) on results, menus, and inline buttons. That is what gives the bot a polished, “premium” look instead of flat Unicode.

### Use a bot token from a Premium-owned bot

Create the bot with [@BotFather](https://t.me/BotFather) while logged into Telegram with a **Telegram Premium** account, then put that token in `.env` as `TELEGRAM_BOT_TOKEN`.

When the **same Premium account** that owns the bot sends custom emoji to the bot, Specta can map those emoji IDs and use them across the UI. Non-Premium bots/tokens fall back to normal emoji only.

### Setup steps

1. Create the bot under a **Premium** Telegram account; copy the token into `.env`.
2. From that Premium account, send the custom emojis you want to the bot.
3. As developer, reply with `/getemojiids` to capture IDs.
4. Paste IDs into `PREMIUM_EMOJI` in `core/config.py` or assign per-key with `/set <key>` on a message.

Set `USE_PLAIN_EMOJI=1` in `.env` to force Unicode-only (no `<tg-emoji>` HTML) if you do not use Premium.

## Security notes

- **Never commit** `.env`, `bot.db`, `webapp_url.txt`, or user report files
- Rotate your bot token if it was ever exposed in code or chats
- `.gitignore` excludes runtime data by default

## Open source

Specta is **open source**. You may fork the repository, run your own instance, and submit improvements via pull requests. Please keep attribution to **[@Developyer](https://t.me/Developyer)** and respect Telegram’s platform rules.

## License

Provided as-is for educational and authorized use. You are responsible for complying with Telegram’s Terms of Service and applicable laws.

---

**Specta** · Made by [@Developyer](https://t.me/Developyer)
