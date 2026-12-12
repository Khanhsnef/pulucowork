#!/usr/bin/env python3
"""On-Demand VPN Realtime Listener for @DMAIChat_Bot.

Zero Metabase queries when idle! Polls @DMAIChat_Bot on Vercel every ~3s
(/api/webhook?action=rt_poll_job, backed by ETag 304 so GitHub rate limit is untouched).
The moment a user asks /rt, /demand, /busy, /trend or a realtime question on Telegram,
this listener picks up the pending job, queries ONLY the requested city/type/cards
from bi.ahamove.com over the office/VPN network, and pushes fresh data back in ~6-12s.

Usage:
  py _scripts/realtime_vpn_listener.py
  pythonw _scripts/realtime_vpn_listener.py --poll-interval 3
"""

import argparse
import ctypes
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

BASE_WEBHOOK_URL = "https://dmai-chat-bot.vercel.app/api/webhook"
VN_TZ = datetime.timezone(datetime.timedelta(hours=7))
CACHE_DIR = BOT_DIR / ".cache"
LOG_FILE = CACHE_DIR / "vpn_listener.log"
PID_FILE = CACHE_DIR / "vpn_listener.pid"


def _log(msg: str) -> None:
    ts = datetime.datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    try:
        print(line, flush=True)
    except Exception:
        pass
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        existing = LOG_FILE.read_text(encoding="utf-8", errors="ignore").splitlines() if LOG_FILE.exists() else []
        existing.append(line)
        LOG_FILE.write_text("\n".join(existing[-300:]) + "\n", encoding="utf-8")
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


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return False
        exit_code = ctypes.c_ulong()
        ok = ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
        ctypes.windll.kernel32.CloseHandle(handle)
        return bool(ok) and exit_code.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _acquire_singleton_lock() -> bool:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if PID_FILE.exists():
        try:
            old_pid = int(PID_FILE.read_text(encoding="utf-8").strip())
            if old_pid != os.getpid() and _pid_alive(old_pid):
                return False
        except Exception:
            pass
    PID_FILE.write_text(str(os.getpid()), encoding="utf-8")
    return True


def _poll_jobs(base_url: str, push_secret: str, long_poll_sec: float = 0.0) -> tuple[list[dict], bool]:
    qs = f"action=rt_poll_job&wait={int(long_poll_sec)}" if long_poll_sec > 0 else "action=rt_poll_job"
    req = urllib.request.Request(
        f"{base_url}?{qs}",
        headers={"X-Push-Secret": push_secret, "User-Agent": "DMAI-VPN-Listener/1.1"},
        method="GET",
    )
    timeout = max(10.0, long_poll_sec + 10.0)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    return (data.get("jobs") or []), bool(data.get("stateful_vps"))


def _push_results(base_url: str, push_secret: str, snapshots: list[dict], completed_job_ids: list[str]) -> bool:
    body = json.dumps(
        {"snapshots": snapshots, "completed_job_ids": completed_job_ids},
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}?action=rt_push",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-Push-Secret": push_secret,
            "User-Agent": "DMAI-VPN-Listener/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        res = json.loads(resp.read().decode("utf-8", errors="replace"))
    return bool(res.get("ok"))


def _process_job(job: dict, base_url: str, push_secret: str) -> None:
    import realtime_metrics as rm

    job_id = str(job.get("job_id") or "")
    city = str(job.get("city") or "SGN").upper()
    tf = str(job.get("type_filter") or rm.DEFAULT_TYPE_FILTER)
    raw_cids = job.get("card_ids") or list(rm.ALL_CARD_IDS)
    card_ids = tuple(int(c) for c in raw_cids if int(c) in rm.REALTIME_CARDS) or rm.ALL_CARD_IDS

    t0 = time.time()
    _log(f"⚡ Job {job_id} received -> fetching {city} | {tf} | {len(card_ids)} cards...")
    bundle = rm.fetch_realtime_bundle(city=city, type_filter=tf, card_ids=card_ids, force_refresh=True)
    cards = bundle.get("cards") or {}
    if not cards:
        _log(f"⚠️ Job {job_id} fetched 0 cards (mode={bundle.get('mode')}, errs={list((bundle.get('errors') or {}).keys())})")
        return

    snap = {
        "city": city,
        "type_filter": tf,
        "fetched_at": bundle.get("fetched_at"),
        "updated_ts": time.time(),
        "cards": cards,
    }
    ok = _push_results(base_url, push_secret, [snap], [job_id])
    elapsed = time.time() - t0
    _log(
        f"{'✅' if ok else '❌'} Job {job_id} completed in {elapsed:.1f}s | "
        f"{city} | {tf} | {len(cards)}/{len(card_ids)} cards pushed"
    )


def main() -> None:
    _load_env()
    parser = argparse.ArgumentParser(description="On-Demand VPN Listener for @DMAIChat_Bot (0 queries when idle).")
    parser.add_argument("--poll-interval", type=float, default=3.0, help="Seconds between job polls (default: 3.0s)")
    parser.add_argument("--base-url", default=os.environ.get("REALTIME_WEBHOOK_URL", BASE_WEBHOOK_URL))
    args = parser.parse_args()

    push_secret = os.environ.get("REALTIME_PUSH_SECRET", "").strip()
    if not push_secret:
        _log("❌ Missing REALTIME_PUSH_SECRET in .env")
        sys.exit(1)

    if not _acquire_singleton_lock():
        _log("ℹ️ Listener already running (singleton PID active). Exiting duplicate.")
        sys.exit(0)

    _log(f"🚀 On-Demand VPN Listener started (PID={os.getpid()}, url={args.base_url}, poll={args.poll_interval}s)")
    handled_jobs: dict[str, float] = {}
    consecutive_errors = 0
    is_vps = "vercel.app" not in args.base_url.lower()

    while True:
        try:
            wait_sec = 22.0 if is_vps else 0.0
            jobs, server_stateful = _poll_jobs(args.base_url, push_secret, long_poll_sec=wait_sec)
            if server_stateful:
                is_vps = True
            consecutive_errors = 0
            now = time.time()
            # Prune handled job cache older than 10 min
            handled_jobs = {jid: ts for jid, ts in handled_jobs.items() if now - ts < 600}

            for job in jobs:
                jid = str(job.get("job_id") or "")
                if not jid or jid in handled_jobs:
                    continue
                handled_jobs[jid] = now
                try:
                    _process_job(job, args.base_url, push_secret)
                except Exception as exc:
                    _log(f"❌ Error processing job {jid}: {exc}")
        except Exception as exc:
            consecutive_errors += 1
            if consecutive_errors in (1, 10, 50):
                _log(f"⚠️ Poll warning ({consecutive_errors}): {str(exc)[:120]}")
            time.sleep(min(15.0, args.poll_interval * 2))
            continue

        if not is_vps:
            time.sleep(max(1.5, args.poll_interval))


if __name__ == "__main__":
    main()
