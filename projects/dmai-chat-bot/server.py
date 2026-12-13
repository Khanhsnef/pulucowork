#!/usr/bin/env python3
"""Persistent Threaded HTTP Server for @DMAIChat_Bot on Oracle Cloud VPS (Docker ARM64).

Wraps api.webhook.handler with ThreadingHTTPServer so Telegram webhooks,
AI requests, Split-VPN On-Demand fetches, and the Daily 08:00 AM ICT D-1 Ops
auto-sync run 24/7 with zero cold-start and zero laptop dependency.
"""

import datetime
import os
import signal
import sys
import threading
import time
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
import ops_metrics  # noqa: E402
import realtime_metrics  # noqa: E402

VN_TZ = datetime.timezone(datetime.timedelta(hours=7))


def _start_daily_d1_scheduler() -> None:
    """Background scheduler: guarantees all D-1 Ops datasets (74433, 67888, 75557 day/week/month)
    are synced directly from Metabase via VPS Split-VPN every day at 08:00 AM ICT (with auto-retry
    at 08:15 & 08:30 if Ahamove DWH ETL lags, plus immediate boot catch-up if past 08:00 AM)."""
    target_hour = int(os.environ.get("OPS_D1_SYNC_HOUR_ICT", "8") or "8")
    target_min = int(os.environ.get("OPS_D1_SYNC_MINUTE_ICT", "0") or "0")

    def _run_sync_with_verify(reason: str) -> bool:
        try:
            print(f"🕗 Starting D-1 Ops sync ({reason})...", flush=True)
            ok, meta = ops_metrics.sync_d1_from_metabase_via_vpn()
            ready = bool(meta.get("all_d1_ready"))
            print(
                f"🕗 D-1 Ops sync ({reason}) finished: ok={ok} | all_d1_ready={ready} | "
                f"dates={meta.get('max_dates')}",
                flush=True,
            )
            return ready
        except Exception as exc:
            print(f"⚠️ D-1 Ops sync ({reason}) error: {exc}", flush=True)
            return False

    def _loop() -> None:
        # 1. Boot catch-up check (after brief 5s startup settle)
        time.sleep(5.0)
        if realtime_metrics._vps_split_vpn_ready():
            now = datetime.datetime.now(VN_TZ)
            meta = ops_metrics.get_d1_sync_status()
            expected_d1 = (now - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
            past_target = (now.hour, now.minute) >= (target_hour, target_min)
            if past_target and not (meta.get("all_d1_ready") and meta.get("expected_d1") == expected_d1):
                _run_sync_with_verify(f"boot_catchup_{expected_d1}")

        # 2. Daily 08:00 AM ICT schedule + 08:15 / 08:30 retries if D-1 not yet landed
        last_completed_day = ""
        retry_slots = [(target_hour, target_min), (target_hour, target_min + 15), (target_hour, target_min + 30)]
        attempted_slots: set[tuple[str, int, int]] = set()

        while True:
            try:
                now = datetime.datetime.now(VN_TZ)
                today_str = now.strftime("%Y-%m-%d")
                expected_d1 = (now - datetime.timedelta(days=1)).strftime("%Y-%m-%d")

                # Reset slot memory each new day
                attempted_slots = {s for s in attempted_slots if s[0] == today_str}

                if last_completed_day != today_str and realtime_metrics._vps_split_vpn_ready():
                    meta = ops_metrics.get_d1_sync_status()
                    if meta.get("all_d1_ready") and meta.get("expected_d1") == expected_d1:
                        last_completed_day = today_str
                    else:
                        for hh, mm in retry_slots:
                            slot_key = (today_str, hh, mm)
                            if (now.hour, now.minute) >= (hh, mm) and slot_key not in attempted_slots:
                                attempted_slots.add(slot_key)
                                if _run_sync_with_verify(f"daily_{hh:02d}:{mm:02d}_ICT"):
                                    last_completed_day = today_str
                                break
            except Exception as exc:
                print(f"⚠️ D-1 scheduler tick error: {exc}", flush=True)
            time.sleep(30.0)

    t = threading.Thread(target=_loop, name="ops-d1-daily-scheduler", daemon=True)
    t.start()
    print(f"🕗 Daily D-1 Ops auto-sync scheduler active ({target_hour:02d}:{target_min:02d} AM GMT+7)", flush=True)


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

    _start_daily_d1_scheduler()
    print(
        f"🚀 @DMAIChat_Bot VPS Server listening on http://{host}:{port} "
        f"(realtime={realtime_metrics.get_realtime_mode()})",
        flush=True,
    )
    try:
        httpd.serve_forever()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
