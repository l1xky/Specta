# Mini App (Telegram Web App)

HTTPS URL required (Telegram). Local dev: tunnel (e.g. `cloudflared tunnel --url http://127.0.0.1:8090`).

## Env

- `WEBAPP_ENABLED` — set `1` to enable Mini App (default **off**). Without this, no Web App button and no embedded server.
- `WEB_APP_URL` — full base URL (e.g. `https://abc.trycloudflare.com/`) — used when `WEBAPP_ENABLED=1`.
- `TELEGRAM_BOT_TOKEN` — same token as the bot (for `initData` HMAC).
- `DATABASE_PATH` — same SQLite file as the bot (default `bot.db`).
- `WEBAPP_JWT_SECRET` — optional; defaults to derived secret from token.
- `WEBAPP_HOST` / `WEBAPP_PORT` — bind for `python -m webapp`.

## Run

**Same process as bot:** with `WEBAPP_ENABLED=1`, `main.py` can start the Mini App on `http://127.0.0.1:8090` unless `WEBAPP_EMBED=0`.

```bash
pip install -r requirements.txt
export WEB_APP_URL='https://your-tunnel-url/'   # after tunnel; see ../tunnel.sh
python main.py
```

**Standalone:** `python -m webapp` (same env).

Bot + web share `DATABASE_PATH` and token.

## API

- `POST /api/bootstrap` `{ "initData": "<tg.WebApp.initData>" }` → `{ token, user, tg }`
- `GET /api/me` `Authorization: Bearer <token>`
- `GET /api/commands` — enabled gates
- `GET /api/stats` — aggregate check stats + active user count
