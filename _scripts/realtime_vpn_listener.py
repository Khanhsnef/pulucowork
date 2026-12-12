#!/usr/bin/env python3
"""On-Demand VPN Realtime Listener for @DMAIChat_Bot (Cross-Platform: Windows & macOS).

Zero Metabase queries when idle! Long-polls @DMAIChat_Bot on Oracle VPS
(/api/webhook?action=rt_poll_job&wait=22).

Smart Network & Auto-Pritunl Lifecycle:
  1. When a job arrives, probes bi.ahamove.com FIRST:
     - If already reachable (office Wi-Fi on macOS/Windows OR user manually turned VPN on):
       fetches immediately and NEVER touches or disconnects VPN.
     - If blocked (HTTP 403 outside company network) and AUTO_PRITUNL_VPN=true (default):
       silently connects Pritunl profile (auto-detected 'ahamove-vpn' on Windows/macOS),
       fetches all pending jobs in the batch, then IMMEDIATELY disconnects Pritunl in `finally:`
       BEFORE pushing results back to Oracle VPS over normal internet.

Usage:
  py _scripts/realtime_vpn_listener.py
  pythonw _scripts/realtime_vpn_listener.py
  py _scripts/realtime_vpn_listener.py --test-vpn-cycle
"""

import argparse
import ctypes
import datetime
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOT_DIR = ROOT / "projects" / "dmai-chat-bot"
sys.path.insert(0, str(BOT_DIR))

BASE_WEBHOOK_URL = "https://bot.snef.dpdns.org/api/webhook"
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


# ── CROSS-PLATFORM PRITUNL AUTO-CONNECT / AUTO-DISCONNECT ────────────────────
def _auto_vpn_enabled() -> bool:
    val = os.environ.get("AUTO_PRITUNL_VPN", "true").strip().lower()
    return val not in ("0", "false", "no", "off", "disabled")


def _run_quiet(cmd: list[str], timeout: float = 15.0) -> tuple[int, str, str]:
    kwargs: dict = {
        "capture_output": True,
        "text": True,
        "timeout": timeout,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    try:
        res = subprocess.run(cmd, **kwargs)
        return res.returncode, (res.stdout or ""), (res.stderr or "")
    except Exception as exc:
        return -1, "", str(exc)


def _find_pritunl_cli() -> str | None:
    custom = os.environ.get("PRITUNL_CLI_PATH", "").strip()
    if custom and os.path.exists(custom):
        return custom
    candidates = [
        r"C:\Program Files (x86)\Pritunl\pritunl-client.exe",
        r"C:\Program Files\Pritunl\pritunl-client.exe",
        "/Applications/Pritunl.app/Contents/Resources/pritunl-client",
        "/usr/local/bin/pritunl-client",
        "/opt/homebrew/bin/pritunl-client",
        "/usr/bin/pritunl-client",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return shutil.which("pritunl-client")


def _list_pritunl_profiles(cli: str) -> list[dict[str, str]]:
    rc, out, _ = _run_quiet([cli, "list"], timeout=10.0)
    if rc != 0 or not out:
        return []
    profiles: list[dict[str, str]] = []
    for raw in out.splitlines():
        line = raw.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 4:
            continue
        pid, name, ptype, state = cells[0], cells[1], cells[2], cells[3]
        if not pid or pid.upper() == "ID" or set(pid) <= {"-"}:
            continue
        profiles.append({"id": pid, "name": name, "type": ptype, "state": state})
    return profiles


def _pick_pritunl_profile(profiles: list[dict[str, str]]) -> dict[str, str] | None:
    if not profiles:
        return None
    wanted_id = os.environ.get("PRITUNL_PROFILE_ID", "").strip()
    if wanted_id:
        for p in profiles:
            if p["id"] == wanted_id:
                return p
    wanted_kw = os.environ.get("PRITUNL_PROFILE_MATCH", "ahamove").strip().lower()
    if wanted_kw:
        for p in profiles:
            if wanted_kw in p["name"].lower():
                return p
    return profiles[0] if len(profiles) == 1 else None


def _is_metabase_reachable(timeout: float = 4.0) -> bool:
    """Quick probe to check if bi.ahamove.com passes office/VPN IP gate (non-403)."""
    base = os.environ.get("METABASE_URL", "https://bi.ahamove.com").rstrip("/")
    sess = os.environ.get("METABASE_SESSION", "").strip()
    headers = {"User-Agent": "Mozilla/5.0"}
    if sess:
        headers["X-Metabase-Session"] = sess
    req = urllib.request.Request(f"{base}/api/user/current", headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status in (200, 302)
    except urllib.error.HTTPError as exc:
        # 401 = network is open, only session needs refresh; 403 = nginx IP/VPN gate
        return exc.code != 403
    except Exception:
        return False


def _connect_pritunl_if_needed() -> tuple[str, str, str] | None:
    """Connect Pritunl ONLY if bi.ahamove.com is blocked AND Pritunl is currently Inactive.

    Returns (cli_path, profile_id, profile_name) if this listener started the VPN
    (meaning caller MUST disconnect it in `finally:`), or None if VPN was not touched.
    """
    if _is_metabase_reachable(timeout=4.0):
        return None

    if not _auto_vpn_enabled():
        _log("ℹ️ bi.ahamove.com blocked (403) & AUTO_PRITUNL_VPN=false -> skipping auto-VPN.")
        return None

    cli = _find_pritunl_cli()
    if not cli:
        _log("⚠️ bi.ahamove.com blocked (403) and pritunl-client CLI not found on this machine.")
        return None

    profiles = _list_pritunl_profiles(cli)
    prof = _pick_pritunl_profile(profiles)
    if not prof:
        _log(f"⚠️ No matching Pritunl profile found (profiles={len(profiles)}).")
        return None

    if prof["state"].lower() == "active":
        # User already turned on VPN manually -> never disconnect it!
        return None

    pid, pname = prof["id"], prof["name"]
    t_vpn = time.time()
    _log(f"🔐 bi.ahamove.com requires VPN -> auto-connecting Pritunl [{pname}] ({pid})...")
    rc, _, err = _run_quiet([cli, "start", pid], timeout=15.0)
    if rc != 0:
        _log(f"⚠️ Pritunl start failed (rc={rc}): {err.strip()[:120]}")
        return None

    # Wait up to 20s until Pritunl shows Active AND bi.ahamove.com is reachable
    deadline = time.time() + 20.0
    connected_ok = False
    while time.time() < deadline:
        time.sleep(1.0)
        cur_profiles = _list_pritunl_profiles(cli)
        cur = next((p for p in cur_profiles if p["id"] == pid), None)
        if cur and cur["state"].lower() == "active":
            if _is_metabase_reachable(timeout=3.5):
                connected_ok = True
                break
    if connected_ok:
        _log(f"🟢 Pritunl [{pname}] connected & Metabase reachable in {time.time() - t_vpn:.1f}s")
    else:
        _log(f"⚠️ Pritunl [{pname}] started ({time.time() - t_vpn:.1f}s) but Metabase probe still pending; attempting fetch anyway.")
    return (cli, pid, pname)


def _disconnect_pritunl(vpn_handle: tuple[str, str, str] | None) -> None:
    """Disconnect Pritunl immediately when it was auto-started by this listener."""
    if not vpn_handle:
        return
    cli, pid, pname = vpn_handle
    t0 = time.time()
    rc, _, err = _run_quiet([cli, "stop", pid], timeout=15.0)
    if rc != 0:
        _log(f"⚠️ Pritunl stop warning (rc={rc}): {err.strip()[:120]}")
        return
    # Confirm Inactive quickly (up to 6s) so normal routing is restored before pushing to VPS
    deadline = time.time() + 6.0
    while time.time() < deadline:
        time.sleep(0.6)
        cur = next((p for p in _list_pritunl_profiles(cli) if p["id"] == pid), None)
        if not cur or cur["state"].lower() != "active":
            break
    _log(f"🔓 Pritunl [{pname}] disconnected in {time.time() - t0:.1f}s")


# ── VPS POLL & PUSH ──────────────────────────────────────────────────────────
def _poll_jobs(base_url: str, push_secret: str, long_poll_sec: float = 0.0) -> tuple[list[dict], bool]:
    qs = f"action=rt_poll_job&wait={int(long_poll_sec)}" if long_poll_sec > 0 else "action=rt_poll_job"
    req = urllib.request.Request(
        f"{base_url}?{qs}",
        headers={"X-Push-Secret": push_secret, "User-Agent": "DMAI-VPN-Listener/2.0"},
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
            "User-Agent": "DMAI-VPN-Listener/2.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        res = json.loads(resp.read().decode("utf-8", errors="replace"))
    return bool(res.get("ok"))


def _push_results_with_retry(
    base_url: str,
    push_secret: str,
    snapshots: list[dict],
    completed_job_ids: list[str],
    attempts: int = 3,
) -> bool:
    for idx in range(attempts):
        try:
            if _push_results(base_url, push_secret, snapshots, completed_job_ids):
                return True
        except Exception as exc:
            if idx + 1 < attempts:
                time.sleep(1.2 * (idx + 1))
            else:
                _log(f"❌ Push to VPS failed after {attempts} attempts: {exc}")
    return False


def _process_job_batch(jobs: list[dict], base_url: str, push_secret: str) -> None:
    """Process one or more pending jobs inside ONE minimal VPN window, then disconnect VPN BEFORE pushing."""
    import realtime_metrics as rm

    t_batch = time.time()
    vpn_handle = None
    fetched_snapshots: list[dict] = []
    completed_ids: list[str] = []

    try:
        vpn_handle = _connect_pritunl_if_needed()
        for job in jobs:
            job_id = str(job.get("job_id") or "")
            city = str(job.get("city") or "SGN").upper()
            tf = str(job.get("type_filter") or rm.DEFAULT_TYPE_FILTER)
            raw_cids = job.get("card_ids") or list(rm.ALL_CARD_IDS)
            card_ids = tuple(int(c) for c in raw_cids if int(c) in rm.REALTIME_CARDS) or rm.ALL_CARD_IDS

            _log(f"⚡ Job {job_id} received -> fetching {city} | {tf} | {len(card_ids)} cards...")
            bundle = rm.fetch_realtime_bundle(city=city, type_filter=tf, card_ids=card_ids, force_refresh=True)
            cards = bundle.get("cards") or {}
            if not cards:
                _log(
                    f"⚠️ Job {job_id} fetched 0 cards "
                    f"(mode={bundle.get('mode')}, errs={list((bundle.get('errors') or {}).keys())})"
                )
                continue

            fetched_snapshots.append({
                "city": city,
                "type_filter": tf,
                "fetched_at": bundle.get("fetched_at"),
                "updated_ts": time.time(),
                "cards": cards,
            })
            completed_ids.append(job_id)
    finally:
        # Disconnect VPN IMMEDIATELY after Metabase fetch, BEFORE pushing back to VPS
        if vpn_handle is not None:
            _disconnect_pritunl(vpn_handle)

    if not fetched_snapshots:
        return

    # Brief settle if network route just switched back from VPN -> normal internet
    if vpn_handle is not None:
        time.sleep(0.8)

    ok = _push_results_with_retry(base_url, push_secret, fetched_snapshots, completed_ids)
    elapsed = time.time() - t_batch
    summary = ", ".join(f"{s['city']}({len(s['cards'])}c)" for s in fetched_snapshots)
    _log(
        f"{'✅' if ok else '❌'} Batch {completed_ids} completed in {elapsed:.1f}s | "
        f"{summary} | auto_vpn={'yes' if vpn_handle else 'no'}"
    )


def _run_self_test(base_url: str, push_secret: str) -> None:
    """Verify full Auto-Connect -> Fetch SGN 12 cards -> Auto-Disconnect -> Push VPS lifecycle."""
    import realtime_metrics as rm

    _log("🧪 Running live Auto-Pritunl end-to-end test (SGN, 12 cards)...")
    test_job = {
        "job_id": f"selftest_{int(time.time() * 1000)}_SGN",
        "city": "SGN",
        "type_filter": rm.DEFAULT_TYPE_FILTER,
        "card_ids": list(rm.ALL_CARD_IDS),
    }
    _process_job_batch([test_job], base_url, push_secret)
    cli = _find_pritunl_cli()
    if cli:
        prof = _pick_pritunl_profile(_list_pritunl_profiles(cli))
        if prof:
            _log(f"🧪 Post-test Pritunl state: [{prof['name']}] -> {prof['state']}")


def main() -> None:
    _load_env()
    parser = argparse.ArgumentParser(description="On-Demand Cross-Platform VPN Listener for @DMAIChat_Bot.")
    parser.add_argument("--poll-interval", type=float, default=3.0, help="Seconds between job polls (default: 3.0s)")
    parser.add_argument("--base-url", default=os.environ.get("REALTIME_WEBHOOK_URL", BASE_WEBHOOK_URL))
    parser.add_argument("--test-vpn-cycle", action="store_true", help="Run 1 live test cycle and exit")
    args = parser.parse_args()

    push_secret = os.environ.get("REALTIME_PUSH_SECRET", "").strip()
    if not push_secret:
        _log("❌ Missing REALTIME_PUSH_SECRET in .env")
        sys.exit(1)

    if args.test_vpn_cycle:
        _run_self_test(args.base_url, push_secret)
        return

    if not _acquire_singleton_lock():
        _log("ℹ️ Listener already running (singleton PID active). Exiting duplicate.")
        sys.exit(0)

    cli = _find_pritunl_cli()
    prof = _pick_pritunl_profile(_list_pritunl_profiles(cli)) if cli else None
    vpn_info = f"auto_vpn={_auto_vpn_enabled()} ({prof['name'] if prof else 'none'})"
    _log(
        f"🚀 On-Demand VPN Listener v2.0 started (PID={os.getpid()}, os={sys.platform}, "
        f"url={args.base_url}, {vpn_info})"
    )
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
            handled_jobs = {jid: ts for jid, ts in handled_jobs.items() if now - ts < 600}

            new_jobs = []
            for job in jobs:
                jid = str(job.get("job_id") or "")
                if not jid or jid in handled_jobs:
                    continue
                handled_jobs[jid] = now
                new_jobs.append(job)

            if new_jobs:
                try:
                    _process_job_batch(new_jobs, args.base_url, push_secret)
                except Exception as exc:
                    _log(f"❌ Error processing batch {[j.get('job_id') for j in new_jobs]}: {exc}")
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
