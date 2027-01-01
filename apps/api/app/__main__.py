"""Run the API: python -m app"""

import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.main:create_app",
        factory=True,
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8100")),
        loop="app.core.loop:new_event_loop",
        access_log=False,
        proxy_headers=False,
        # Longer than the web server keeps idle connections, so it never reuses one that was just closed.
        timeout_keep_alive=75,
    )
