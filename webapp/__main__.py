import os

import uvicorn

if __name__ == "__main__":
    host = os.environ.get("WEBAPP_HOST", "0.0.0.0")
    port = int(os.environ.get("WEBAPP_PORT", "8090"))
    uvicorn.run("webapp.server:app", host=host, port=port, reload=False)
