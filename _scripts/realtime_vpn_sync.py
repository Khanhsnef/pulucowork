#!/usr/bin/env python3
"""VPN-Safe Realtime Ops Sync Worker for @DMAIChat_Bot.

Runs on an office/VPN-connected machine to fetch all 12 Metabase realtime cards
for SGN & HAN and push a compact snapshot to @DMAIChat_Bot on Vercel
(/api/webhook?action=rt_push), which persists it to the private Secret Gist.

Usage:
  py _scripts/realtime_vpn_sync.py --once
  py _scripts/realtime_vpn_sync.py --daemon --interval 180
  py _scripts/realtime_vpn_sync.py --once --cities SGN,HAN --types "Included WH&GHN,Exclude WH&GHN"
"""

import argparse
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOT_DIR = ROOT / "projects" / "dmai-chat-bot"
sys.path.insert(0, str(BOT_DIR))

DEFAULT_PUSH_URL = "https://dmai-chat-bot.vercel.app/api/webhook?action=rt_push"
VN_TZ = datetime.timezone(datetime.timedelta(hours=7))
LOG_FILE = BOT_DIR / ".cache" / "vpn_sync.log"


def _log(msg: str) -> None:
    print(msg, flush=True)
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        ts = datetime.datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{ts}] {msg}\n"
        existing = LOG_FILE.read_text(encoding="utf-8", errors="ignore").splitlines() if LOG_FILE.exists() else []
        existing.append(line.rstrip("\n"))
        LOG_FILE.write_text("\n".join(existing[-250:]) + "\n", encoding="utf-8")
    except Exception:
        pass


def _load_env() -> None:
    for env_path in (ROOT / ".env", BOT_DIR / ".env"):
        if env_path.exists():
            for raw in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip() and not os.environ.get(k.strip()):
                        os.environ[k.strip()] = v.strip().strip('"').strip("'")


def sync_once(cities: list[str], type_filters: list[str], push_url: str, push_secret: str) -> bool:
    import realtime_metrics as rm

    snapshots = []
    t0 = time.time()
    for city in cities:
        for tf in type_filters:
            bundle = rm.fetch_realtime_bundle(city=city, type_filter=tf, card_ids=rm.ALL_CARD_IDS, force_refresh=True)
            cards = bundle.get("cards") or {}
            _log(
                f"{city} | {tf}: {len(cards)}/{len(rm.ALL_CARD_IDS)} cards ({bundle.get('elapsed_ms', 0)}ms, mode={bundle.get('mode')})"
            )
            if cards:
                snapshots.append({
                    "city": city,
                    "type_filter": tf,
                    "fetched_at": bundle.get("fetched_at"),
                    "updated_ts": time.time(),
                    "cards": cards,
                })

    if not snapshots:
        _log("⚠️ No realtime cards fetched (check VPN connection or METABASE_SESSION).")
        return False

    body = json.dumps({"snapshots": snapshots}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    req = urllib.request.Request(
        push_url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Push-Secret": push_secret,
            "User-Agent": "DMAI-VPN-Sync/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            res = json.loads(resp.read().decode("utf-8", errors="replace"))
        elapsed = time.time() - t0
        _log(
            f"✅ Pushed {len(body)/1024:.1f} KB -> Vercel Secret Gist in {elapsed:.1f}s | "
            f"saved={res.get('saved_keys')} | updated_at={res.get('updated_at')}"
        )
        return bool(res.get("ok"))
    except urllib.error.HTTPError as exc:
        err = exc.read().decode("utf-8", errors="replace")[:200]
        _log(f"❌ Push HTTP {exc.code}: {err}")
        return False
    except Exception as exc:
        _log(f"❌ Push error: {exc}")
        return False


def main() -> None:
    _load_env()
    parser = argparse.ArgumentParser(description="Sync 12 realtime Metabase cards from VPN machine to @DMAIChat_Bot.")
    parser.add_argument("--once", action="store_true", help="Run a single sync cycle and exit")
    parser.add_argument("--scheduled", action="store_true", help="Run once only during ops hours (06:00-22:59 VN), for Scheduled Task")
    parser.add_argument("--daemon", action="store_true", help="Run continuously during ops hours (07:00-22:30 VN)")
    parser.add_argument("--interval", type=int, default=180, help="Sync interval in seconds for daemon mode (default: 180s)")
    parser.add_argument("--cities", default="SGN,HAN", help="Comma-separated cities (default: SGN,HAN)")
    parser.add_argument("--types", default="Included WH&GHN", help="Comma-separated type filters")
    parser.add_argument("--push-url", default=os.environ.get("REALTIME_PUSH_URL", DEFAULT_PUSH_URL))
    args = parser.parse_args()

    push_secret = os.environ.get("REALTIME_PUSH_SECRET", "").strip()
    if not push_secret:
        print("❌ Missing REALTIME_PUSH_SECRET in .env or environment.")
        sys.exit(1)

    cities = [c.strip().upper() for c in args.cities.split(",") if c.strip()]
    type_filters = [t.strip() for t in args.types.split(",") if t.strip()]

    if args.scheduled:
        now_vn = datetime.datetime.now(VN_TZ)
        if not (6 <= now_vn.hour <= 22):
            sys.exit(0)
        ok = sync_once(cities, type_filters, args.push_url, push_secret)
        sys.exit(0 if ok else 1)

    if args.daemon and not args.once:
        print(f"🚀 Starting VPN Realtime Sync Daemon | cities={cities} | types={type_filters} | interval={args.interval}s")
        while True:
            now_vn = datetime.datetime.now(VN_TZ)
            if 6 <= now_vn.hour <= 22:
                sync_once(cities, type_filters, args.push_url, push_secret)
            else:
                print(f"  [{now_vn.strftime('%H:%M')}] Outside ops hours (06:00-22:59 VN), sleeping...")
            time.sleep(max(30, args.interval))
    else:
        ok = sync_once(cities, type_filters, args.push_url, push_secret)
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
