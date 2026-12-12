#!/usr/bin/env python3
"""Persistent Threaded HTTP Server for @DMAIChat_Bot on Oracle Cloud VPS (Docker ARM64).

Wraps api.webhook.handler with ThreadingHTTPServer so Telegram webhooks,
AI requests, and VPN On-Demand Long-Poll connections run concurrently with
0 cold-start, no 60s serverless timeout, and instant In-Memory Queue wakeups.
"""

import os
import signal
import sys
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def _load_dotenv() -> None:
    for p in (ROOT_DIR / ".env", Path("/data/.env")):
        if p.exists():
            for raw in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    k = k.strip()
                    if k and not os.environ.get(k):
                        os.environ[k] = v.strip().strip('"').strip("'")


_load_dotenv()
os.environ.setdefault("VPS_STATEFUL", "1")
os.environ.setdefault("DMAI_DATA_DIR", "/data")
os.environ.setdefault("REALTIME_TRANSPORT_MODE", "gist")

from api.webhook import handler  # noqa: E402


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8090") or "8090")
    httpd = ReusableThreadingHTTPServer((host, port), handler)

    def _shutdown(signum, _frame):
        print(f"🛑 Received signal {signum}, shutting down @DMAIChat_Bot server...", flush=True)
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    print(f"🚀 @DMAIChat_Bot VPS Server listening on http://{host}:{port} (stateful RAM+Disk On-Demand Queue)", flush=True)
    try:
        httpd.serve_forever()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
