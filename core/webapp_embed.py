"""Run FastAPI Mini App in a daemon thread alongside the bot (one `main.py` process)."""
import threading


def start_embedded_webapp():
    from core.config import WEBAPP_EMBED, WEBAPP_HOST, WEBAPP_PORT
    if not WEBAPP_EMBED:
        return None
    try:
        import uvicorn
    except ImportError:
        print("[!] Mini App embed skipped: pip install -r requirements.txt (fastapi uvicorn PyJWT)")
        return None

    def run():
        uvicorn.run(
            "webapp.server:app",
            host=WEBAPP_HOST,
            port=WEBAPP_PORT,
            log_level="warning",
            access_log=False,
        )

    t = threading.Thread(target=run, daemon=True, name="miniapp")
    t.start()
    return t
