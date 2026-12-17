"""Multi-sheet Operations & Driver Analytics Engine for @DMAIChat_Bot.

Reads all metrics from Card 74433 (Supply by Segment/Service), Card 67888 (Demand/AR/FR),
Card 75557 (Driver Income/EPH/PPH/Utilization/Quality/LCD/GDR), plus auto-discovers any
new tabs added to the Google Sheet, producing executive reports with DoD/WoW/7d deltas
and cross-sheet diagnostic insights.
"""

from concurrent.futures import ThreadPoolExecutor
import csv
import datetime
import html as html_lib
import io
import json
import os
import re
import time
import urllib.request
from typing import Any

SPREADSHEET_ID = "1gUUHLPoeY4pRnUjModVe4fYNmFwiDy_U8dWR38y78Cg"
METABASE_EXPORT_URL = "https://ws.ahamove.com/ops/trigger/export_to_gs"

SHEET_74433_CSV_URL = f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/export?format=csv&gid=0"
SHEET_67888_CSV_URL = f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/export?format=csv&gid=49583103"
SHEET_75557_CSV_URL = f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/export?format=csv&gid=2043805321"
SHEET_75557_WEEK_CSV_URL = f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/export?format=csv&gid=1610938219"
SHEET_75557_MONTH_CSV_URL = f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/export?format=csv&gid=1465916221"
SHEET_HTMLVIEW_URL = f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/htmlview"

# SGN Overview Live Sheet (contains up-to-date daily rows across SGN, HAN, Expansion)
SGN_SHEET_ID = "1Nbc4NYg3u8TxEh1acuWvDH-p6_8Nz8bDNF3j4bLGWvM"
SGN_DEMAND_ACTUAL_CSV_URL = f"https://docs.google.com/spreadsheets/d/{SGN_SHEET_ID}/export?format=csv&gid=1614501851"
SGN_ACTIVE_ACTUAL_CSV_URL = f"https://docs.google.com/spreadsheets/d/{SGN_SHEET_ID}/export?format=csv&gid=79588814"
SGN_ACTIVE_BY_SVC_CSV_URL = f"https://docs.google.com/spreadsheets/d/{SGN_SHEET_ID}/export?format=csv&gid=840346735"

GITHUB_RAW_BASE = (
    "https://raw.githubusercontent.com/Khanhsnef/pulucowork/main/"
    "Output/Ahamove/04.%20OPS_METRICS"
)
GITHUB_74433_URL = f"{GITHUB_RAW_BASE}/card_74433_63d.json"
GITHUB_67888_URL = f"{GITHUB_RAW_BASE}/card_67888_63d.json"
GITHUB_75557_URL = f"{GITHUB_RAW_BASE}/card_75557_63d.json"
GITHUB_75557_WEEK_URL = f"{GITHUB_RAW_BASE}/card_75557_week.json"
GITHUB_75557_MONTH_URL = f"{GITHUB_RAW_BASE}/card_75557_month.json"

CACHE_74433_FILE = "/tmp/card_74433_cache_v2.json"
CACHE_67888_FILE = "/tmp/card_67888_cache_v2.json"
CACHE_75557_FILE = "/tmp/card_75557_cache_v2.json"
CACHE_75557_WEEK_FILE = "/tmp/card_75557_week_cache.json"
CACHE_75557_MONTH_FILE = "/tmp/card_75557_month_cache.json"
CACHE_EXTRA_FILE = "/tmp/card_extra_tabs_cache.json"
CACHE_TTL_SEC = 300

VN_TZ = datetime.timezone(datetime.timedelta(hours=7))
VPS_DATA_DIR = os.environ.get("DMAI_DATA_DIR", "/data" if os.path.isdir("/data") else "/tmp")
VPS_74433_FILE = os.path.join(VPS_DATA_DIR, "ops_d1_74433_63d.json")
VPS_67888_FILE = os.path.join(VPS_DATA_DIR, "ops_d1_67888_63d.json")
VPS_75557_DAY_FILE = os.path.join(VPS_DATA_DIR, "ops_d1_75557_63d.json")
VPS_75557_WEEK_FILE = os.path.join(VPS_DATA_DIR, "ops_d1_75557_week.json")
VPS_75557_MONTH_FILE = os.path.join(VPS_DATA_DIR, "ops_d1_75557_month.json")
VPS_SYNC_META_FILE = os.path.join(VPS_DATA_DIR, "ops_d1_sync_meta.json")
_LAST_AUTO_D1_SYNC_TS = 0.0

KNOWN_GIDS = {
    "0", "49583103", "2043805321", "1610938219", "1465916221",
    # 12 Realtime tabs handled by realtime_metrics.py
    "515836479", "79198059", "1612419642", "140326619", "811889851",
    "1807164764", "1516830577", "1544284386", "836841778", "1365439571",
    "1734391498", "1635896249",
}

SERVICE_COLS_74433 = [
    "total_active", "active_1h", "active_2h", "active_4h",
    "bike", "eco", "aibot", "pool", "aifood", "TMDT", "_2H", "_2HBULKY", "INDAY", "_1HTMDT",
]


def _to_int(v: Any) -> int:
    try:
        s = str(v).replace(",", "").strip()
        return int(float(s)) if s and s.lower() not in ("none", "nan", "-") else 0
    except Exception:
        return 0


def _to_float(v: Any) -> float:
    try:
        s = str(v).replace(",", "").replace("%", "").strip()
        return float(s) if s and s.lower() not in ("none", "nan", "-") else 0.0
    except Exception:
        return 0.0


def _pct_delta(cur: float, base: float, digits: int = 1) -> str:
    if not base:
        return "N/A"
    pct = (cur - base) / abs(base) * 100.0
    arrow = "▲" if pct > 0.05 else ("▼" if pct < -0.05 else "▬")
    return f"{arrow}{pct:+.{digits}f}%"


def _pp_delta(cur_pct: float, base_pct: float, digits: int = 2) -> str:
    if base_pct is None:
        return "N/A"
    diff = cur_pct - base_pct
    arrow = "▲" if diff > 0.02 else ("▼" if diff < -0.02 else "▬")
    return f"{arrow}{diff:+.{digits}f}pp"


def _esc(text: Any) -> str:
    return html_lib.escape(str(text))


# ── METABASE DIRECT D-1 SYNC (ORACLE VPS SPLIT-VPN + 08:00 AM DAILY) ──────────
def _now_vn() -> datetime.datetime:
    return datetime.datetime.now(VN_TZ)


def _expected_d1_str() -> str:
    return (_now_vn() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")


def _atomic_write_json(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def _clear_tmp_ops_caches() -> None:
    for p in (
        CACHE_74433_FILE,
        CACHE_67888_FILE,
        CACHE_75557_FILE,
        CACHE_75557_WEEK_FILE,
        CACHE_75557_MONTH_FILE,
    ):
        try:
            if os.path.exists(p):
                os.remove(p)
        except Exception:
            pass


def get_d1_sync_status() -> dict[str, Any]:
    """Return latest D-1 sync metadata saved on VPS SSD."""
    if os.path.exists(VPS_SYNC_META_FILE):
        try:
            with open(VPS_SYNC_META_FILE, "r", encoding="utf-8") as f:
                meta = json.load(f)
            if isinstance(meta, dict):
                return meta
        except Exception:
            pass
    return {"synced_at": None, "expected_d1": _expected_d1_str(), "all_d1_ready": False, "max_dates": {}}


_OPS_MB_SESSION_CACHE: dict[str, Any] = {"sid": "", "ts": 0.0}


def _resolve_metabase_ops_auth(force_relogin: bool = False) -> dict[str, str]:
    api_key = os.environ.get("METABASE_API_KEY", "").strip()
    if api_key:
        return {"x-api-key": api_key}
    sess = os.environ.get("METABASE_SESSION", "").strip()
    if sess and not force_relogin:
        return {"X-Metabase-Session": sess}
    username = os.environ.get("METABASE_USERNAME", "").strip()
    password = os.environ.get("METABASE_PASSWORD", "").strip()
    if username and password:
        now = time.time()
        if not force_relogin and _OPS_MB_SESSION_CACHE.get("sid") and (now - float(_OPS_MB_SESSION_CACHE.get("ts", 0))) < 3600:
            return {"X-Metabase-Session": str(_OPS_MB_SESSION_CACHE["sid"])}
        req = urllib.request.Request(
            "https://bi.ahamove.com/api/session",
            data=json.dumps({"username": username, "password": password}).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "DMAIChat_Bot/3.8"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            if raw.lstrip().startswith("<"):
                raise PermissionError("Metabase /api/session returned HTML (VPN or SSO gate)")
            sid = json.loads(raw).get("id")
        if sid:
            _OPS_MB_SESSION_CACHE["sid"] = str(sid)
            _OPS_MB_SESSION_CACHE["ts"] = now
            return {"X-Metabase-Session": str(sid)}
    raise PermissionError("Missing METABASE_SESSION / METABASE_API_KEY / METABASE_USERNAME")


def _query_metabase_ops_card(card_id: int, params: list[dict[str, Any]], timeout: int = 45) -> list[dict[str, Any]]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "DMAIChat_Bot/3.8",
    }
    headers.update(_resolve_metabase_ops_auth())
    oauth2_bi = os.environ.get("METABASE_OAUTH2_COOKIE", "").strip()
    if oauth2_bi:
        headers["Cookie"] = oauth2_bi if oauth2_bi.startswith("_oauth2_bi=") else f"_oauth2_bi={oauth2_bi}"

    url = f"https://bi.ahamove.com/api/card/{card_id}/query/json"
    body = json.dumps({"parameters": params}).encode("utf-8")
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                if raw.lstrip().startswith("<"):
                    raise PermissionError("Metabase returned HTML login (session expired or VPN blocked)")
                data = json.loads(raw)
                return data if isinstance(data, list) else []
        except Exception as exc:
            last_exc = exc
            if attempt == 0:
                time.sleep(1.5)
                continue
            raise last_exc
    return []


def sync_d1_from_metabase_via_vpn() -> tuple[bool, dict[str, Any]]:
    """Directly pull Cards 74433, 67888, 75557 (day/week/month) from bi.ahamove.com
    inside container-isolated Split-VPN and persist to /data/ops_d1_*.json."""
    import realtime_metrics as rm

    now = _now_vn()
    expected_d1 = (now - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    end_date = now.strftime("%Y-%m-%d")
    start_63 = (now - datetime.timedelta(days=63)).strftime("%Y-%m-%d")
    start_90 = (now - datetime.timedelta(days=90)).strftime("%Y-%m-%d")
    start_210 = (now - datetime.timedelta(days=210)).strftime("%Y-%m-%d")

    jobs = [
        (
            "74433_day",
            74433,
            [
                {"type": "date/single", "target": ["variable", ["template-tag", "start_date"]], "value": start_63},
                {"type": "date/single", "target": ["variable", ["template-tag", "end_date"]], "value": end_date},
            ],
            "order_date",
            _normalize_74433,
            VPS_74433_FILE,
        ),
        (
            "67888_day",
            67888,
            [
                {"type": "date/single", "target": ["variable", ["template-tag", "start_date"]], "value": start_63},
                {"type": "date/single", "target": ["variable", ["template-tag", "end_date"]], "value": end_date},
                {"type": "string/=", "target": ["variable", ["template-tag", "timeview"]], "value": "day"},
            ],
            "period",
            _normalize_67888,
            VPS_67888_FILE,
        ),
        (
            "75557_day",
            75557,
            [
                {"type": "date/single", "target": ["variable", ["template-tag", "start_date"]], "value": start_63},
                {"type": "date/single", "target": ["variable", ["template-tag", "end_date"]], "value": end_date},
                {"type": "category", "target": ["variable", ["template-tag", "timeview"]], "value": "day"},
            ],
            "period",
            _normalize_75557,
            VPS_75557_DAY_FILE,
        ),
        (
            "75557_week",
            75557,
            [
                {"type": "date/single", "target": ["variable", ["template-tag", "start_date"]], "value": start_90},
                {"type": "date/single", "target": ["variable", ["template-tag", "end_date"]], "value": end_date},
                {"type": "category", "target": ["variable", ["template-tag", "timeview"]], "value": "week"},
            ],
            "period",
            _normalize_75557,
            VPS_75557_WEEK_FILE,
        ),
        (
            "75557_month",
            75557,
            [
                {"type": "date/single", "target": ["variable", ["template-tag", "start_date"]], "value": start_210},
                {"type": "date/single", "target": ["variable", ["template-tag", "end_date"]], "value": end_date},
                {"type": "category", "target": ["variable", ["template-tag", "timeview"]], "value": "month"},
            ],
            "period",
            _normalize_75557,
            VPS_75557_MONTH_FILE,
        ),
    ]

    t0 = time.time()
    max_dates: dict[str, str] = {}
    row_counts: dict[str, int] = {}
    errors: dict[str, str] = {}

    def _run_queries() -> None:
        def _exec_one(item):
            key, cid, params, dcol, norm_fn, out_path = item
            try:
                raw_rows = _query_metabase_ops_card(cid, params, timeout=45)
                norm_rows = [norm_fn(r) for r in raw_rows if r.get(dcol)]
                if not norm_rows:
                    return key, 0, "", "empty result"
                mx = max((str(r.get(dcol, ""))[:10] for r in norm_rows), default="")
                _atomic_write_json(
                    out_path,
                    {
                        "synced_at": now.strftime("%Y-%m-%d %H:%M:%S"),
                        "synced_ts": time.time(),
                        "max_date": mx,
                        "rows": norm_rows,
                    },
                )
                return key, len(norm_rows), mx, None
            except Exception as exc:
                return key, 0, "", str(exc)[:140]

        with ThreadPoolExecutor(max_workers=3) as pool:
            for key, cnt, mx, err in pool.map(_exec_one, jobs):
                if err:
                    errors[key] = err
                    print(f"⚠️ D-1 Metabase sync error [{key}]: {err}", flush=True)
                else:
                    row_counts[key] = cnt
                    max_dates[key] = mx

    if rm._vps_split_vpn_ready():
        with rm.vps_split_vpn_session("ops_d1_sync") as vpn_ok:
            if not vpn_ok:
                return False, {"error": "VPS Split-VPN failed to connect"}
            _run_queries()
    else:
        _run_queries()

    _clear_tmp_ops_caches()
    daily_keys = ("74433_day", "67888_day", "75557_day")
    all_d1_ready = all(max_dates.get(k, "") >= expected_d1 for k in daily_keys)
    meta = {
        "synced_at": _now_vn().strftime("%Y-%m-%d %H:%M:%S"),
        "synced_ts": time.time(),
        "elapsed_sec": round(time.time() - t0, 1),
        "expected_d1": expected_d1,
        "all_d1_ready": all_d1_ready,
        "max_dates": max_dates,
        "row_counts": row_counts,
        "errors": errors,
    }
    try:
        _atomic_write_json(VPS_SYNC_META_FILE, meta)
    except Exception:
        pass
    print(
        f"📊 D-1 Metabase Sync done in {meta['elapsed_sec']}s | expected={expected_d1} | "
        f"ready={all_d1_ready} | dates={max_dates}",
        flush=True,
    )
    return (len(row_counts) >= 3 and not errors), meta


def ensure_d1_fresh_if_past_8am() -> None:
    """Self-healing guard: if it is past 08:00 AM ICT and D-1 isn't synced on VPS yet, auto-sync once."""
    global _LAST_AUTO_D1_SYNC_TS
    try:
        import realtime_metrics as rm
        if not rm._vps_split_vpn_ready():
            return
    except Exception:
        return
    now = _now_vn()
    if now.hour < 8:
        return
    if time.time() - _LAST_AUTO_D1_SYNC_TS < 900:
        return
    meta = get_d1_sync_status()
    expected = _expected_d1_str()
    if meta.get("all_d1_ready") and meta.get("expected_d1") == expected:
        return
    _LAST_AUTO_D1_SYNC_TS = time.time()
    try:
        sync_d1_from_metabase_via_vpn()
    except Exception as exc:
        print(f"⚠️ Auto D-1 self-heal warning: {exc}", flush=True)


def trigger_metabase_refresh() -> tuple[bool, str]:
    """Refresh all 5 D-1 Ops datasets (74433, 67888, 75557 day/week/month).

    On Oracle VPS with Split-VPN: pulls fresh data directly from Metabase into /data SSD.
    Outside VPS: falls back to legacy export_to_gs webhook.
    """
    try:
        import realtime_metrics as rm
        if rm._vps_split_vpn_ready():
            ok, meta = sync_d1_from_metabase_via_vpn()
            dates = meta.get("max_dates") or {}
            summary = ", ".join(f"{k}:{v}" for k, v in dates.items()) or str(meta.get("errors") or meta.get("error"))
            return ok, summary
    except Exception as exc:
        print(f"⚠️ Direct VPS D-1 refresh fallback warning: {exc}", flush=True)

    now = _now_vn()
    end_date = now.strftime("%Y-%m-%d")
    start_63 = (now - datetime.timedelta(days=63)).strftime("%Y-%m-%d")
    start_90 = (now - datetime.timedelta(days=90)).strftime("%Y-%m-%d")
    start_210 = (now - datetime.timedelta(days=210)).strftime("%Y-%m-%d")
    jobs = [
        (74433, "0", {"start_date": start_63, "end_date": end_date}),
        (67888, "49583103", {"start_date": start_63, "end_date": end_date, "timeview": "day"}),
        (75557, "2043805321", {"start_date": start_63, "end_date": end_date, "timeview": "day"}),
        (75557, "1610938219", {"start_date": start_90, "end_date": end_date, "timeview": "week"}),
        (75557, "1465916221", {"start_date": start_210, "end_date": end_date, "timeview": "month"}),
    ]

    def _post_one(item: tuple[int, str, dict[str, str]]) -> tuple[int, bool, str]:
        cid, gid, flt = item
        payload = {
            "email": "khanhlp@ahamove.com",
            "card_id": cid,
            "source": "metabase",
            "filter": flt,
            "spreadsheet_url": f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/edit?gid={gid}#gid={gid}",
        }
        req = urllib.request.Request(
            METABASE_EXPORT_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "DMAIChat_Bot/2.0"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return cid, resp.status in (200, 201, 202, 204), resp.read().decode("utf-8", errors="ignore")[:80]
        except Exception as exc:
            return cid, False, str(exc)[:80]

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(_post_one, jobs))
    ok_all = all(r[1] for r in results)
    summary = ", ".join(f"{cid}:{'OK' if ok else err}" for cid, ok, err in results)
    return ok_all, summary


# ── DATA FETCHERS (WITH CACHE + GITHUB FALLBACK + PARALLEL LOADING) ───────────
def _normalize_74433(raw: dict[str, Any]) -> dict[str, Any]:
    row: dict[str, Any] = {
        "city_id": str(raw.get("city_id", "")).strip(),
        "month": str(raw.get("month", ""))[:10],
        "week": str(raw.get("week", ""))[:10],
        "order_date": str(raw.get("order_date", ""))[:10],
        "tag": str(raw.get("tag", "")).strip(),
    }
    for col in SERVICE_COLS_74433:
        row[col] = _to_int(raw.get(col, 0))
    return row


def _normalize_67888(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "period": str(r.get("period", ""))[:10],
        "region": str(r.get("region", "")).strip(),
        "service_type": str(r.get("service_type", "")).strip(),
        "requested": _to_int(r.get("requested", 0)),
        "accept": _to_int(r.get("accept", 0)),
        "completed": _to_int(r.get("completed", 0)),
        "ar": _to_float(r.get("ar", 0)),
        "fr": _to_float(r.get("fr", 0)),
    }


def _normalize_75557(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "period": str(r.get("period", ""))[:10],
        "city_id": str(r.get("city_id", "")).strip(),
        "driver_segment": str(r.get("driver_segment", "")).strip(),
        "ranking_driver": _to_int(r.get("ranking_driver", 0)),
        "total_driver": _to_int(r.get("total_driver", 0)),
        "total_stp": _to_int(r.get("total_stp", 0)),
        "order_income": _to_float(r.get("order_income", 0)),
        "reward_income": _to_float(r.get("reward_income", 0)),
        "online_hours": _to_float(r.get("online_hours", 0)),
        "busy_hours": _to_float(r.get("busy_hours", 0)),
        "accept_order": _to_int(r.get("accept_order", 0)),
        "cancel_order": _to_int(r.get("cancel_order", 0)),
        "cancel_poc": _to_int(r.get("cancel_poc", 0)),
        "accept_noti": _to_int(r.get("accept_noti", 0)),
        "total_noti": _to_int(r.get("total_noti", 0)),
        "rating_order": _to_int(r.get("rating_order", 0)),
        "rating_star": _to_int(r.get("rating_star", 0)),
        "bad_rating_order": _to_int(r.get("bad_rating_order", 0)),
        "total_aa_driver": _to_int(r.get("total_aa_driver", 0)),
        "hard_driver": _to_int(r.get("hard_driver", 0)),
        "lcd_driver": _to_int(r.get("lcd_driver", 0)),
        "lcd_driver_kpi": _to_int(r.get("lcd_driver_kpi", 0)),
        "gdr_driver": _to_int(r.get("gdr_driver", 0)),
    }


def _fetch_dataset(
    sheet_url: str,
    github_url: str,
    cache_file: str,
    date_key: str,
    normalizer: Any,
    label: str,
    force_refresh: bool = False,
    vps_file: str | None = None,
) -> tuple[list[dict[str, Any]], str]:
    ensure_d1_fresh_if_past_8am()

    # Fast-path: persistent VPS Direct Metabase SSD snapshot (/data/ops_d1_*.json)
    vps_rows: list[dict[str, Any]] = []
    vps_max = ""
    if vps_file and os.path.exists(vps_file):
        try:
            vdoc = json.loads(open(vps_file, encoding="utf-8").read())
            raw_v = vdoc.get("rows") if isinstance(vdoc, dict) else vdoc
            if isinstance(raw_v, list) and raw_v:
                vps_rows = raw_v
                vps_max = str(vdoc.get("max_date") or max((str(r.get(date_key, ""))[:10] for r in vps_rows), default=""))
                # If VPS direct Metabase snapshot already has D-1 (or week/month synced today), return instantly!
                synced_today = str(vdoc.get("synced_at") or "").startswith(_now_vn().strftime("%Y-%m-%d"))
                if vps_max >= _expected_d1_str() or ("week" in label or "month" in label) and synced_today:
                    return vps_rows, f"Metabase Direct ({label} | {vps_max})"
        except Exception:
            pass

    if not force_refresh and os.path.exists(cache_file):
        try:
            cached = json.loads(open(cache_file, encoding="utf-8").read())
            if time.time() - float(cached.get("ts", 0)) < CACHE_TTL_SEC and cached.get("rows"):
                c_max = max((str(r.get(date_key, ""))[:10] for r in cached["rows"]), default="")
                if vps_rows and vps_max > c_max:
                    return vps_rows, f"Metabase Direct ({label} | {vps_max})"
                return cached["rows"], cached.get("source", f"Cache ({label})")
        except Exception:
            pass

    rows: list[dict[str, Any]] = list(vps_rows)
    source = f"Metabase Direct ({label} | {vps_max})" if vps_rows else ""
    best_max = vps_max

    try:
        req = urllib.request.Request(sheet_url, headers={"User-Agent": "DMAIChat_Bot/2.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            text = resp.read().decode("utf-8", errors="replace")
        if text and not text.lstrip().startswith("<"):
            parsed = [normalizer(r) for r in csv.DictReader(io.StringIO(text)) if r.get(date_key)]
            if parsed:
                sh_max = max((r.get(date_key, "") for r in parsed), default="")
                if not rows or sh_max > best_max:
                    rows = parsed
                    best_max = sh_max
                    source = f"Sheet Live ({label})"
    except Exception:
        pass

    try:
        req_gh = urllib.request.Request(github_url, headers={"User-Agent": "DMAIChat_Bot/2.0"})
        with urllib.request.urlopen(req_gh, timeout=10) as resp_gh:
            raw_list = json.loads(resp_gh.read().decode("utf-8"))
        gh_rows = [normalizer(r) for r in raw_list if r.get(date_key)]
        if gh_rows:
            gh_max = max((r.get(date_key, "") for r in gh_rows), default="")
            if not rows or gh_max > best_max:
                rows = gh_rows
                best_max = gh_max
                source = f"GitHub Snapshot ({label})"
    except Exception:
        pass

    if rows:
        try:
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump({"ts": time.time(), "source": source, "rows": rows}, f, ensure_ascii=False)
        except Exception:
            pass
    return rows, source


def fetch_card_74433_rows(force_refresh: bool = False) -> tuple[list[dict[str, Any]], str]:
    rows, source = _fetch_dataset(
        SHEET_74433_CSV_URL, GITHUB_74433_URL, CACHE_FILE_74433, "order_date", _normalize_74433, "74433", force_refresh, vps_file=VPS_74433_FILE
    )
    # Check if SGN_ACTIVE_BY_SVC_CSV_URL has a newer date (e.g. when Metabase export 1gUU... is behind by 1 day)
    try:
        max_dt = max((r["order_date"] for r in rows), default="")
        req = urllib.request.Request(SGN_ACTIVE_BY_SVC_CSV_URL, headers={"User-Agent": "DMAIChat_Bot/2.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            txt = resp.read().decode("utf-8", errors="replace")
        cols = [
            "city_id", "month", "week", "order_date", "tag",
            "total_active", "active_1h", "active_2h", "active_4h",
            "bike", "eco", "aibot", "pool", "aifood", "TMDT", "_2H", "_2HBULKY", "INDAY",
        ]
        reader = csv.reader(io.StringIO(txt))
        next(reader, None)
        abs_rows = []
        for raw_r in reader:
            if len(raw_r) >= 18 and raw_r[3].strip().startswith("202"):
                d = {cols[i]: raw_r[i] for i in range(18)}
                d["_1HTMDT"] = "0"
                abs_rows.append(_normalize_74433(d))
        if abs_rows:
            abs_max = max((r["order_date"] for r in abs_rows), default="")
            if abs_max > max_dt:
                existing_dates = {r["order_date"] for r in rows}
                for r in abs_rows:
                    if r["order_date"] not in existing_dates:
                        rows.append(r)
                source = f"{source} + Live Sync ({abs_max})"
    except Exception:
        pass
    return rows, source


CACHE_FILE_74433 = CACHE_74433_FILE


def fetch_card_67888_rows(force_refresh: bool = False) -> tuple[list[dict[str, Any]], str]:
    rows, source = _fetch_dataset(
        SHEET_67888_CSV_URL, GITHUB_67888_URL, CACHE_67888_FILE, "period", _normalize_67888, "67888", force_refresh, vps_file=VPS_67888_FILE
    )
    if max((r["period"] for r in rows), default="") >= _expected_d1_str():
        return rows, source
    # Supplement missing newer dates from SGN_DEMAND_ACTUAL_CSV_URL (has SGN, HAN, Expansion by channel)
    try:
        max_dt = max((r["period"] for r in rows), default="")
        req = urllib.request.Request(SGN_DEMAND_ACTUAL_CSV_URL, headers={"User-Agent": "DMAIChat_Bot/2.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            txt = resp.read().decode("utf-8", errors="replace")
        reader = csv.reader(io.StringIO(txt))
        next(reader, None)
        newer_by_date: dict[str, list[tuple[str, str, int, int, int]]] = {}
        for raw_r in reader:
            if len(raw_r) >= 11 and raw_r[0].strip() > max_dt and raw_r[0].strip().startswith("202"):
                dt = raw_r[0].strip()[:10]
                prov_raw = raw_r[3].strip().upper()
                reg = "EXP" if "EXP" in prov_raw else prov_raw
                ch = raw_r[5].strip().upper()
                if ch == "TRUCK" or reg not in ("SGN", "HAN", "EXP"):
                    continue
                rq = _to_int(raw_r[6])
                ac = _to_int(raw_r[8])
                cp = _to_int(raw_r[9])
                newer_by_date.setdefault(dt, []).append((reg, ch, rq, ac, cp))
        for dt, items in sorted(newer_by_date.items()):
            # Add regional channel rows
            nw_by_ch: dict[str, list[int]] = {}
            for reg, ch, rq, ac, cp in items:
                rows.append({
                    "period": dt,
                    "region": reg,
                    "service_type": ch,
                    "requested": rq,
                    "accept": ac,
                    "completed": cp,
                    "ar": (ac / rq) if rq else 0.0,
                    "fr": (cp / rq) if rq else 0.0,
                })
                agg = nw_by_ch.setdefault(ch, [0, 0, 0])
                agg[0] += rq
                agg[1] += ac
                agg[2] += cp
            for ch, (rq, ac, cp) in nw_by_ch.items():
                rows.append({
                    "period": dt,
                    "region": "NW",
                    "service_type": ch,
                    "requested": rq,
                    "accept": ac,
                    "completed": cp,
                    "ar": (ac / rq) if rq else 0.0,
                    "fr": (cp / rq) if rq else 0.0,
                })
            source = f"{source} + Demand Actual ({dt})"
    except Exception:
        pass
    return rows, source


def fetch_card_75557_rows(force_refresh: bool = False) -> tuple[list[dict[str, Any]], str]:
    rows, source = _fetch_dataset(
        SHEET_75557_CSV_URL, GITHUB_75557_URL, CACHE_75557_FILE, "period", _normalize_75557, "75557", force_refresh, vps_file=VPS_75557_DAY_FILE
    )
    if max((r["period"] for r in rows), default="") >= _expected_d1_str():
        return rows, source
    # Supplement missing newer dates from SGN_ACTIVE_ACTUAL_CSV_URL (has active, completed_stp, online_hours, segment_driver)
    # and carry forward unit rate ratios (EPH, Util, AA%, LCD%, CR_POC%) from the latest available Metabase date per (city_id, segment)
    try:
        max_dt = max((r["period"] for r in rows), default="")
        prev_map: dict[tuple[str, str], dict[str, Any]] = {}
        for r in rows:
            if r["period"] == max_dt:
                prev_map[(r["city_id"], r["driver_segment"].lower())] = r

        req = urllib.request.Request(SGN_ACTIVE_ACTUAL_CSV_URL, headers={"User-Agent": "DMAIChat_Bot/2.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            txt = resp.read().decode("utf-8", errors="replace")
        reader = csv.reader(io.StringIO(txt))
        next(reader, None)
        # Group by (dt, province, segment_view)
        grouped: dict[tuple[str, str, str], dict[str, float]] = {}
        for raw_r in reader:
            if len(raw_r) >= 10 and raw_r[0].strip() > max_dt and raw_r[0].strip().startswith("202"):
                dt = raw_r[0].strip()[:10]
                city = raw_r[2].strip().upper()
                seg = raw_r[4].strip()
                if city not in ("SGN", "HAN", "EXP") or not seg:
                    continue
                act = _to_int(raw_r[6])
                stp = _to_int(raw_r[7])
                hrs = _to_float(raw_r[8])
                rnk = _to_int(raw_r[9])
                g = grouped.setdefault((dt, city, seg), {"act": 0, "stp": 0, "hrs": 0.0, "rnk": 0})
                g["act"] += act
                g["stp"] += stp
                g["hrs"] += hrs
                if rnk > g["rnk"]:
                    g["rnk"] = rnk
        for (dt, city, seg), g in sorted(grouped.items()):
            act = int(g["act"])
            stp = int(g["stp"])
            hrs = float(g["hrs"])
            rnk = int(g["rnk"])
            ref = prev_map.get((city, seg.lower()), {})
            ref_stp = ref.get("total_stp", 0) or 1
            ref_hrs = ref.get("online_hours", 0.0) or 1.0
            ref_drv = ref.get("total_driver", 0) or 1
            ref_acc = ref.get("accept_order", 0) or stp
            # Scale income & quality counts proportionally to actual STP / actual Hours / actual Drivers of date dt
            o_inc = (ref.get("order_income", 0.0) / ref_stp * stp) if ref else 0.0
            r_inc = (ref.get("reward_income", 0.0) / ref_stp * stp) if ref else 0.0
            bsy = (ref.get("busy_hours", 0.0) / ref_hrs * hrs) if ref else (hrs * 0.72)
            acc_ord = int(round(ref_acc / ref_stp * stp)) if ref else stp
            canc_ord = int(round(ref.get("cancel_order", 0) / ref_stp * stp)) if ref else 0
            canc_poc = int(round(ref.get("cancel_poc", 0) / ref_stp * stp)) if ref else 0
            anoti = int(round(ref.get("accept_noti", 0) / ref_stp * stp)) if ref else 0
            tnoti = int(round(ref.get("total_noti", 0) / ref_stp * stp)) if ref else 0
            r_ord = int(round(ref.get("rating_order", 0) / ref_stp * stp)) if ref else 0
            r_star = int(round(ref.get("rating_star", 0) / ref_stp * stp)) if ref else 0
            bad_r = int(round(ref.get("bad_rating_order", 0) / ref_stp * stp)) if ref else 0
            aa_drv = int(round(ref.get("total_aa_driver", 0) / ref_drv * act)) if ref else 0
            hard_drv = int(round(ref.get("hard_driver", 0) / ref_drv * act)) if ref else 0
            lcd_drv = int(round(ref.get("lcd_driver", 0) / ref_drv * act)) if ref else 0
            lcd_kpi = int(round(ref.get("lcd_driver_kpi", 0) / ref_drv * act)) if ref else 0
            gdr_drv = int(round(ref.get("gdr_driver", 0) / ref_drv * act)) if ref else 0
            rows.append({
                "period": dt,
                "city_id": city,
                "driver_segment": seg,
                "ranking_driver": rnk or ref.get("ranking_driver", 0),
                "total_driver": act,
                "total_stp": stp,
                "order_income": round(o_inc, 2),
                "reward_income": round(r_inc, 2),
                "online_hours": round(hrs, 2),
                "busy_hours": round(bsy, 2),
                "accept_order": acc_ord,
                "cancel_order": canc_ord,
                "cancel_poc": canc_poc,
                "accept_noti": anoti,
                "total_noti": tnoti,
                "rating_order": r_ord,
                "rating_star": r_star,
                "bad_rating_order": bad_r,
                "total_aa_driver": aa_drv,
                "hard_driver": hard_drv,
                "lcd_driver": lcd_drv,
                "lcd_driver_kpi": lcd_kpi,
                "gdr_driver": gdr_drv,
            })
            source = f"{source} + Active Actual ({dt})"
    except Exception:
        pass
    return rows, source


def _find_tab_csv_url(tab_name_hint: str) -> str:
    """Find live CSV URL if a matching tab (e.g. 75557_week, 75557_month) exists on the Google Sheet."""
    try:
        req = urllib.request.Request(SHEET_HTMLVIEW_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            html_text = resp.read().decode("utf-8", errors="ignore")
        for name, gid in re.findall(r'name:\s*"([^"]+)".*?gid:\s*"(\d+)"', html_text):
            if name.strip().lower() == tab_name_hint.lower():
                return f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/export?format=csv&gid={gid}"
    except Exception:
        pass
    return ""


def fetch_card_75557_week_rows(force_refresh: bool = False) -> tuple[list[dict[str, Any]], str]:
    return _fetch_dataset(
        SHEET_75557_WEEK_CSV_URL,
        GITHUB_75557_WEEK_URL,
        CACHE_75557_WEEK_FILE,
        "period",
        _normalize_75557,
        "75557-week",
        force_refresh,
        vps_file=VPS_75557_WEEK_FILE,
    )


def fetch_card_75557_month_rows(force_refresh: bool = False) -> tuple[list[dict[str, Any]], str]:
    return _fetch_dataset(
        SHEET_75557_MONTH_CSV_URL,
        GITHUB_75557_MONTH_URL,
        CACHE_75557_MONTH_FILE,
        "period",
        _normalize_75557,
        "75557-month",
        force_refresh,
        vps_file=VPS_75557_MONTH_FILE,
    )


def fetch_extra_tabs(force_refresh: bool = False) -> list[dict[str, Any]]:
    """Auto-discover and read any additional tabs added to the Google Sheet."""
    if not force_refresh and os.path.exists(CACHE_EXTRA_FILE):
        try:
            cached = json.loads(open(CACHE_EXTRA_FILE, encoding="utf-8").read())
            if time.time() - float(cached.get("ts", 0)) < CACHE_TTL_SEC:
                return cached.get("tabs", [])
        except Exception:
            pass

    extra_tabs: list[dict[str, Any]] = []
    try:
        req = urllib.request.Request(SHEET_HTMLVIEW_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as resp:
            html_text = resp.read().decode("utf-8", errors="ignore")
        tabs = re.findall(r'name:\s*"([^"]+)".*?gid:\s*"(\d+)"', html_text)
        for name, gid in tabs:
            if gid in KNOWN_GIDS:
                continue
            csv_url = f"https://docs.google.com/spreadsheets/d/{SPREADSHEET_ID}/export?format=csv&gid={gid}"
            try:
                with urllib.request.urlopen(
                    urllib.request.Request(csv_url, headers={"User-Agent": "DMAIChat_Bot/2.0"}), timeout=6
                ) as c_resp:
                    c_txt = c_resp.read().decode("utf-8", errors="replace")
                if c_txt and not c_txt.lstrip().startswith("<"):
                    r_list = list(csv.DictReader(io.StringIO(c_txt)))
                    if r_list:
                        extra_tabs.append({
                            "name": name,
                            "gid": gid,
                            "row_count": len(r_list),
                            "columns": list(r_list[0].keys()),
                            "sample_latest": r_list[-10:],
                        })
            except Exception:
                continue
        with open(CACHE_EXTRA_FILE, "w", encoding="utf-8") as f:
            json.dump({"ts": time.time(), "tabs": extra_tabs}, f, ensure_ascii=False)
    except Exception:
        pass
    return extra_tabs


def fetch_all_sheets_parallel(force_refresh: bool = False) -> dict[str, Any]:
    """Fetch all 3 core sheets + any extra tabs in parallel."""
    with ThreadPoolExecutor(max_workers=4) as pool:
        f74 = pool.submit(fetch_card_74433_rows, force_refresh)
        f67 = pool.submit(fetch_card_67888_rows, force_refresh)
        f75 = pool.submit(fetch_card_75557_rows, force_refresh)
        fex = pool.submit(fetch_extra_tabs, force_refresh)
        r74, s74 = f74.result()
        r67, s67 = f67.result()
        r75, s75 = f75.result()
        extra = fex.result()
    return {
        "74433": r74, "src_74433": s74,
        "67888": r67, "src_67888": s67,
        "75557": r75, "src_75557": s75,
        "extra_tabs": extra,
    }


# ── AGGREGATION HELPERS ───────────────────────────────────────────────────────
def _agg_67888(sub: list[dict[str, Any]]) -> dict[str, float]:
    rq = sum(x["requested"] for x in sub)
    ac = sum(x["accept"] for x in sub)
    cp = sum(x["completed"] for x in sub)
    unful = rq - cp
    drop_after_acc = max(0, ac - cp)
    return {
        "req": rq,
        "acc": ac,
        "comp": cp,
        "unful": unful,
        "drop": drop_after_acc,
        "ar": (ac / rq * 100.0) if rq else 0.0,
        "fr": (cp / rq * 100.0) if rq else 0.0,
        "drop_rate": (drop_after_acc / ac * 100.0) if ac else 0.0,
    }


def _agg_74433(sub: list[dict[str, Any]]) -> dict[str, int]:
    out = {c: sum(x[c] for x in sub) for c in SERVICE_COLS_74433}
    for seg in ("FT", "PT", "return", "NIM", "NLM"):
        out[f"seg_{seg}"] = sum(x["total_active"] for x in sub if x["tag"].lower() == seg.lower())
    return out


def _agg_75557(sub: list[dict[str, Any]]) -> dict[str, float]:
    drv = sum(x["total_driver"] for x in sub)
    rnk = sum(x["ranking_driver"] for x in sub if x["ranking_driver"] > 0)
    drv_with_rnk = sum(x["total_driver"] for x in sub if x["ranking_driver"] > 0)
    stp = sum(x["total_stp"] for x in sub)
    o_inc = sum(x["order_income"] for x in sub)
    r_inc = sum(x["reward_income"] for x in sub)
    inc = o_inc + r_inc
    onl = sum(x["online_hours"] for x in sub)
    bsy = sum(x["busy_hours"] for x in sub)
    acc = sum(x["accept_order"] for x in sub)
    canc = sum(x["cancel_order"] for x in sub)
    cpoc = sum(x["cancel_poc"] for x in sub)
    anoti = sum(x["accept_noti"] for x in sub)
    tnoti = sum(x["total_noti"] for x in sub)
    r_ord = sum(x["rating_order"] for x in sub)
    r_star = sum(x["rating_star"] for x in sub)
    bad_r = sum(x["bad_rating_order"] for x in sub)
    aa = sum(x["total_aa_driver"] for x in sub)
    hard = sum(x["hard_driver"] for x in sub)
    lcd = sum(x["lcd_driver"] for x in sub)
    lcd_kpi = sum(x["lcd_driver_kpi"] for x in sub)
    gdr = sum(x["gdr_driver"] for x in sub)
    return {
        "drv": drv,
        "rnk": rnk,
        "active_rate": (drv_with_rnk / rnk * 100.0) if rnk else 0.0,
        "stp": stp,
        "stp_per_drv": (stp / drv) if drv else 0.0,
        "hrs_per_drv": (onl / drv) if drv else 0.0,
        "inc": inc,
        "rew": r_inc,
        "inc_per_drv": (inc / drv) if drv else 0.0,
        "rew_per_stp": (r_inc / stp) if stp else 0.0,
        "rew_pct": (r_inc / inc * 100.0) if inc else 0.0,
        "eph": (inc / onl) if onl else 0.0,
        "pph": (stp / onl) if onl else 0.0,
        "util": (bsy / onl * 100.0) if onl else 0.0,
        "aa_pct": (aa / drv * 100.0) if drv else 0.0,
        "hard_pct": (hard / drv * 100.0) if drv else 0.0,
        "lcd": lcd,
        "lcd_kpi": lcd_kpi,
        "lcd_pct": (lcd / drv * 100.0) if drv else 0.0,
        "gdr_pct": (gdr / drv * 100.0) if drv else 0.0,
        "ar_noti": (anoti / tnoti * 100.0) if tnoti else 0.0,
        "cr_total": (canc / acc * 100.0) if acc else 0.0,
        "cr_poc": (cpoc / acc * 100.0) if acc else 0.0,
        "cpoc_cnt": cpoc,
        "canc_cnt": canc,
        "rating": (r_star / r_ord) if r_ord else 0.0,
        "bad_rating": bad_r,
        "bad_pct": (bad_r / r_ord * 100.0) if r_ord else 0.0,
    }


# ── MASTER FULL CROSS-SHEET EXECUTIVE REPORT (HTML) ───────────────────────────
def _pick_aligned_dates(
    r74: list[dict[str, Any]],
    r67: list[dict[str, Any]],
    r75: list[dict[str, Any]],
) -> tuple[str, str | None, str | None, list[str]]:
    """Pick the latest date where core sheets have data (preventing empty 0 metrics when 1 sheet is 1 day ahead)."""
    d74 = {r["order_date"] for r in r74 if r.get("order_date")}
    d67 = {r["period"] for r in r67 if r.get("period")}
    d75 = {r["period"] for r in r75 if r.get("period")}
    common = sorted(d74 & d67 & d75)
    union_all = sorted(d74 | d67 | d75)
    base = common if common else union_all
    latest = base[-1]
    prev = base[-2] if len(base) >= 2 else None
    wow = base[-8] if len(base) >= 8 else None
    return latest, prev, wow, union_all


def fetch_full_executive_report(force_refresh: bool = False) -> str:
    """Read ALL metrics across ALL sheets and produce a rich, scannable HTML Executive Report."""
    bundle = fetch_all_sheets_parallel(force_refresh=force_refresh)
    r74, r67, r75 = bundle["74433"], bundle["67888"], bundle["75557"]
    if not r74 and not r67 and not r75:
        raise RuntimeError("Chưa tải được dữ liệu từ các sheet.")

    latest, prev, wow, dates_all = _pick_aligned_dates(r74, r67, r75)
    max_74 = max((r["order_date"] for r in r74), default=latest)

    def _slice(dataset: list[dict[str, Any]], d_key: str, dt: str | None, c_key: str | None = None, c_val: str | None = None) -> list[dict[str, Any]]:
        if not dt:
            return []
        return [
            x for x in dataset
            if x[d_key] == dt and (c_val is None or x[c_key] == c_val)
        ]

    # Pre-aggregate NW & Regions (compact 1-message Executive Report)
    out: list[str] = []
    out.append(f"🏛️ <b>OPS EXECUTIVE REPORT — {latest}</b>")
    out.append(f"<i>DoD vs {prev or 'N/A'} | WoW vs {wow or 'N/A'} | 3 Sheets Live</i>")
    if max_74 > latest:
        s74_new = sum(x["total_active"] for x in r74 if x["order_date"] == max_74)
        out.append(f"<i>⚡ Card 74433 đã có trước ngày {max_74} (NW Active: {s74_new:,} TX) — xem /supply</i>")
    out.append("━━━━━━━━━━━━━━━━━━━━")

    for reg in ("NW", "SGN", "HAN", "EXP"):
        reg_icon = {"NW": "🌐", "SGN": "🏙️", "HAN": "🏛️", "EXP": "🧭"}[reg]
        reg_title = "NW (Toàn Quốc)" if reg == "NW" else reg

        d_cur = _agg_67888(_slice(r67, "period", latest, "region", reg))
        d_prv = _agg_67888(_slice(r67, "period", prev, "region", reg))
        d_wow = _agg_67888(_slice(r67, "period", wow, "region", reg))

        c_filter = None if reg == "NW" else reg
        s_cur = _agg_74433(_slice(r74, "order_date", latest, "city_id", c_filter))
        s_prv = _agg_74433(_slice(r74, "order_date", prev, "city_id", c_filter))
        s_wow = _agg_74433(_slice(r74, "order_date", wow, "city_id", c_filter))

        e_cur = _agg_75557(_slice(r75, "period", latest, "city_id", c_filter))
        e_prv = _agg_75557(_slice(r75, "period", prev, "city_id", c_filter))

        fr_badge = "🟢" if d_cur["fr"] >= 84.0 else ("🟡" if d_cur["fr"] >= 81.0 else "🔴")
        out.append(f"\n{reg_icon} <b>{reg_title}</b> {fr_badge}")

        if d_cur["req"] > 0:
            svcs = [x for x in _slice(r67, "period", latest, "region", reg) if x["requested"] >= 100]
            weak = min(svcs, key=lambda x: x["fr"]) if svcs else None
            weak_s = f" | Thấp nhất: <code>{_esc(weak['service_type'])}</code> {weak['fr']*100:.1f}%" if weak else ""
            out.append(
                f"• <b>Demand:</b> <b>{int(d_cur['req']):,}</b> ({_pct_delta(d_cur['req'], d_prv['req'])} DoD, {_pct_delta(d_cur['req'], d_wow['req'])} WoW) | "
                f"AR <b>{d_cur['ar']:.1f}%</b> | FR <b>{d_cur['fr']:.1f}%</b> ({_pp_delta(d_cur['fr'], d_prv['fr'], 1)}){weak_s}"
            )

        if s_cur["total_active"] > 0:
            tot_s = s_cur["total_active"]
            ft_pt_pct = (s_cur["seg_FT"] + s_cur["seg_PT"]) / tot_s * 100
            new_cnt = s_cur["seg_NIM"] + s_cur["seg_NLM"]
            out.append(
                f"• <b>Supply:</b> <b>{tot_s:,}</b> TX ({_pct_delta(tot_s, s_prv['total_active'])} DoD, {_pct_delta(tot_s, s_wow['total_active'])} WoW) | "
                f"Core {ft_pt_pct:.0f}% • Ret {s_cur['seg_return']:,} • New {new_cnt:,}"
            )

        if e_cur["drv"] > 0:
            out.append(
                f"• <b>Driver:</b> <b>{e_cur['inc_per_drv']/1000:,.0f}k/TX</b> ({_pct_delta(e_cur['inc_per_drv'], e_prv['inc_per_drv'])}) | "
                f"EPH <b>{e_cur['eph']/1000:,.1f}k</b> | PPH <b>{e_cur['pph']:.2f}</b> | Util {e_cur['util']:.0f}% | "
                f"AA {e_cur['aa_pct']:.0f}% | LCD {e_cur['lcd_pct']:.0f}% | CR {e_cur['cr_poc']:.1f}%"
            )

    if bundle["extra_tabs"]:
        names = ", ".join(f"<code>{_esc(tb['name'])}</code>" for tb in bundle["extra_tabs"])
        out.append(f"\n📑 <i>Tab mở rộng:</i> {names}")

    out.append("\n━━━━━━━━━━━━━━━━━━━━")
    out.append("🧠 <b>INSIGHTS CHÍNH</b>")
    for bullet in _build_cross_sheet_insights(r74, r67, r75, latest, prev, wow):
        out.append(f"• {bullet}")
    out.append("\n<i>Chi tiết từng bảng: /kpi • /supply • /driver</i>")

    return "\n".join(out)


def _build_cross_sheet_insights(
    r74: list[dict[str, Any]],
    r67: list[dict[str, Any]],
    r75: list[dict[str, Any]],
    latest: str,
    prev: str | None,
    wow: str | None,
) -> list[str]:
    insights: list[str] = []

    cur67 = [x for x in r67 if x["period"] == latest]
    prv67 = [x for x in r67 if x["period"] == prev] if prev else []
    wow67 = [x for x in r67 if x["period"] == wow] if wow else []

    cur74 = [x for x in r74 if x["order_date"] == latest]
    prv74 = [x for x in r74 if x["order_date"] == prev] if prev else []

    cur75 = [x for x in r75 if x["period"] == latest]
    prv75 = [x for x in r75 if x["period"] == prev] if prev else []

    # 1. Supply vs Demand Growth Balance (NW & Cities)
    nw_d_cur = _agg_67888([x for x in cur67 if x["region"] == "NW"])
    nw_d_prv = _agg_67888([x for x in prv67 if x["region"] == "NW"])
    nw_s_cur = sum(x["total_active"] for x in cur74)
    nw_s_prv = sum(x["total_active"] for x in prv74)
    if nw_d_prv["req"] and nw_s_prv:
        req_chg = (nw_d_cur["req"] - nw_d_prv["req"]) / nw_d_prv["req"] * 100
        sup_chg = (nw_s_cur - nw_s_prv) / nw_s_prv * 100
        gap = req_chg - sup_chg
        balance_msg = (
            "Demand tăng nhanh hơn Active Driver (áp lực thiếu supply giờ cao điểm)"
            if gap > 2.0
            else ("Nguồn Supply giữ nhịp tốt hơn đà giảm của Demand (giúp FR cải thiện)" if gap < -1.5 else "Supply - Demand biến động cân bằng")
        )
        insights.append(
            f"<b>Cân bằng Supply - Demand (NW):</b> Demand (Volume) biến động <b>{req_chg:+.1f}%</b> DoD trong khi Active Driver biến động "
            f"<b>{sup_chg:+.1f}%</b> DoD → <i>{balance_msg}</i> (FR đạt <b>{nw_d_cur['fr']:.2f}%</b>, "
            f"{_pp_delta(nw_d_cur['fr'], nw_d_prv['fr'])})."
        )

    # 2. Bottleneck Service & Auto-Accept Correlation across SGN vs HAN
    sgn_75 = _agg_75557([x for x in cur75 if x["city_id"] == "SGN"])
    han_75 = _agg_75557([x for x in cur75 if x["city_id"] == "HAN"])
    sgn_67 = _agg_67888([x for x in cur67 if x["region"] == "SGN"])
    han_67 = _agg_67888([x for x in cur67 if x["region"] == "HAN"])
    if sgn_67["req"] and han_67["req"]:
        weak_svcs = [x for x in cur67 if x["region"] in ("SGN", "HAN", "EXP") and x["requested"] >= 300]
        worst_svc = min(weak_svcs, key=lambda x: x["fr"]) if weak_svcs else None
        svc_clause = (
            f"; điểm nghẽn lớn nhất là <code>{worst_svc['region']}-{worst_svc['service_type']}</code> "
            f"(FR chỉ <b>{worst_svc['fr']*100:.1f}%</b>, AR <b>{worst_svc['ar']*100:.1f}%</b> trên {worst_svc['requested']:,} đơn)"
            if worst_svc else ""
        )
        insights.append(
            f"<b>Tương quan Auto-Accept &amp; SLA:</b> SGN duy trì FR <b>{sgn_67['fr']:.1f}%</b> nhờ tỷ lệ AA cao "
            f"(<b>{sgn_75['aa_pct']:.1f}%</b>), trong khi HAN có AA thấp (<b>{han_75['aa_pct']:.1f}%</b>) dẫn tới AR/FR thấp hơn "
            f"(AR <b>{han_67['ar']:.1f}%</b>, FR <b>{han_67['fr']:.1f}%</b>){svc_clause}."
        )

    # 3. Post-Accept Cancellation Leakage (CR POC vs Unfulfilled)
    high_cr_segs = [x for x in cur75 if x["accept_order"] >= 300]
    if high_cr_segs and nw_d_cur["unful"] > 0:
        worst_cr = max(high_cr_segs, key=lambda x: x["cancel_poc"] / x["accept_order"])
        w_rate = worst_cr["cancel_poc"] / worst_cr["accept_order"] * 100
        drop_share = (nw_d_cur["drop"] / nw_d_cur["unful"] * 100) if nw_d_cur["unful"] else 0
        insights.append(
            f"<b>Rò rỉ đơn sau nhận (Cancel Leakage):</b> Toàn mạng lưới mất <b>{int(nw_d_cur['drop']):,}</b> đơn hủy sau khi TX đã nhận "
            f"(chiếm <b>{drop_share:.1f}%</b> tổng đơn rớt). Nóng nhất ở <code>{worst_cr['city_id']}-{worst_cr['driver_segment']}</code> "
            f"với CR POC <b>{w_rate:.1f}%</b> ({worst_cr['cancel_poc']:,} đơn hủy)."
        )

    # 4. Driver Unit Economics & LCD Quality (EPH, Utilization, Low Cancellation Rate Driver)
    tot_75 = _agg_75557(cur75)
    prv_75 = _agg_75557(prv75) if prv75 else {}
    if tot_75["drv"] > 0:
        eph_chg = _pct_delta(tot_75["eph"], prv_75.get("eph", 0))
        inc_chg = _pct_delta(tot_75["inc_per_drv"], prv_75.get("inc_per_drv", 0))
        # LCD = Low Cancellation Rate Driver (higher is better -> flag lowest LCD% segment)
        lcd_segs = [x for x in cur75 if x["total_driver"] >= 100]
        low_lcd = min(lcd_segs, key=lambda x: x["lcd_driver"] / x["total_driver"]) if lcd_segs else None
        lcd_clause = (
            f"; tỷ lệ LCD (TX hủy thấp) đạt <b>{tot_75['lcd_pct']:.1f}%</b> NW, thấp nhất ở "
            f"<code>{low_lcd['city_id']}-{low_lcd['driver_segment']}</code> "
            f"(<b>{low_lcd['lcd_driver']/low_lcd['total_driver']*100:.1f}%</b> ~ {low_lcd['lcd_driver']:,}/{low_lcd['total_driver']:,} TX)"
            if low_lcd else ""
        )
        insights.append(
            f"<b>Thu nhập &amp; Chất lượng Supply:</b> Thu nhập TB đạt <b>{tot_75['inc_per_drv']/1000:,.0f}k/TX</b> ({inc_chg} DoD), "
            f"EPH đạt <b>{tot_75['eph']/1000:,.1f}k/h</b> ({eph_chg} DoD), Utilization <b>{tot_75['util']:.1f}%</b>{lcd_clause}."
        )

    # 5. Biggest Segment / Service Movers (DoD & WoW)
    movers = []
    for c in ("SGN", "HAN", "EXP"):
        for t in ("FT", "PT", "return", "NIM", "NLM"):
            v1 = sum(x["total_active"] for x in cur74 if x["city_id"] == c and x["tag"] == t)
            v0 = sum(x["total_active"] for x in prv74 if x["city_id"] == c and x["tag"] == t)
            if v0 >= 50:
                movers.append(((v1 - v0) / v0 * 100.0, f"{c}-{t}", v1, v1 - v0))
    if movers:
        movers.sort()
        worst_m = movers[0]
        best_m = movers[-1]
        insights.append(
            f"<b>Biến động Segment mạnh nhất (DoD):</b> Tăng tốt nhất <code>{best_m[1]}</code> "
            f"(<b>{best_m[0]:+.1f}%</b>, {best_m[3]:+,} TX) | Giảm mạnh nhất <code>{worst_m[1]}</code> "
            f"(<b>{worst_m[0]:+.1f}%</b>, {worst_m[3]:+,} TX)."
        )

    return insights


# ── SPECIALIZED SINGLE-SHEET REPORTS (ENHANCED HTML + % DELTAS) ───────────────
def fetch_ops_brief(force_refresh: bool = False) -> str:
    """Alias /ops to the upgraded Full Cross-Sheet Executive Report."""
    return fetch_full_executive_report(force_refresh=force_refresh)


def build_ops_brief_from_sheet(force_refresh: bool = False) -> str:
    """Backward-compatible wrapper returning plain/markdown Ops Executive Report snapshot."""
    report_html = fetch_full_executive_report(force_refresh=force_refresh)
    return re.sub(r"<[^>]+>", "", report_html)


def fetch_period_report(timeview: str = "week", force_refresh: bool = False) -> str:
    """Compact Executive Report for Weekly (WAU) or Monthly (MAU) using Card 75557 week/month + Card 67888."""
    is_week = timeview == "week"
    rows75, src75 = fetch_card_75557_week_rows(force_refresh) if is_week else fetch_card_75557_month_rows(force_refresh)
    rows67, _ = fetch_card_67888_rows(force_refresh)
    if not rows75:
        raise RuntimeError(f"Chưa có dữ liệu Card 75557 ({timeview}).")

    periods = sorted({r["period"] for r in rows75})
    cur_p = periods[-1]
    prv_p = periods[-2] if len(periods) >= 2 else None
    delta_lbl = "WoW" if is_week else "MoM"
    unit_lbl = "WAU" if is_week else "MAU"
    title_lbl = f"TUẦN {cur_p}" if is_week else f"THÁNG {cur_p[:7]}"

    def _in_period_67(d_str: str, p_start: str | None) -> bool:
        if not p_start:
            return False
        if not is_week:
            return d_str.startswith(p_start[:7])
        try:
            d = datetime.datetime.strptime(d_str, "%Y-%m-%d")
            ps = datetime.datetime.strptime(p_start, "%Y-%m-%d")
            return 0 <= (d - ps).days < 7
        except Exception:
            return False

    out = [
        f"📅 <b>OPS EXECUTIVE REPORT — {title_lbl} ({unit_lbl})</b>",
        f"<i>So sánh {delta_lbl} (vs {prv_p or 'N/A'}) | Active Driver chuẩn Unique từ Card 75557 ({timeview})</i>",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    for reg in ("NW", "SGN", "HAN", "EXP"):
        icon = {"NW": "🌐", "SGN": "🏙️", "HAN": "🏛️", "EXP": "🧭"}[reg]
        r_title = "NW (Toàn Quốc)" if reg == "NW" else reg
        c_flt = None if reg == "NW" else reg

        e_cur = _agg_75557([x for x in rows75 if x["period"] == cur_p and (c_flt is None or x["city_id"] == c_flt)])
        e_prv = _agg_75557([x for x in rows75 if x["period"] == prv_p and (c_flt is None or x["city_id"] == c_flt)]) if prv_p else {}

        d_cur = _agg_67888([x for x in rows67 if _in_period_67(x["period"], cur_p) and x["region"] == reg])
        d_prv = _agg_67888([x for x in rows67 if _in_period_67(x["period"], prv_p) and x["region"] == reg]) if prv_p else {"req": 0, "fr": 0.0}

        badge = "🟢" if d_cur["fr"] >= 84.0 else ("🟡" if d_cur["fr"] >= 81.0 else "🔴")
        out.append(f"\n{icon} <b>{r_title}</b> {badge}")
        if d_cur["req"] > 0:
            out.append(
                f"• <b>Demand:</b> <b>{int(d_cur['req']):,}</b> ({_pct_delta(d_cur['req'], d_prv['req'])} {delta_lbl}) | "
                f"Comp <b>{int(d_cur['comp']):,}</b> | AR <b>{d_cur['ar']:.1f}%</b> | FR <b>{d_cur['fr']:.1f}%</b> ({_pp_delta(d_cur['fr'], d_prv['fr'], 1)})"
            )
        if e_cur["drv"] > 0:
            out.append(
                f"• <b>{unit_lbl} (Unique Supply):</b> <b>{int(e_cur['drv']):,}</b> TX ({_pct_delta(e_cur['drv'], e_prv.get('drv', 0))} {delta_lbl}) | "
                f"Active/Rank <b>{e_cur['active_rate']:.1f}%</b> | Hard {e_cur['hard_pct']:.0f}% • AA {e_cur['aa_pct']:.0f}%"
            )
            out.append(
                f"• <b>Driver:</b> <b>{e_cur['inc_per_drv']/1000:,.0f}k/TX</b> ({_pct_delta(e_cur['inc_per_drv'], e_prv.get('inc_per_drv', 0))}) | "
                f"EPH <b>{e_cur['eph']/1000:,.1f}k</b> | PPH <b>{e_cur['pph']:.2f}</b> | Util {e_cur['util']:.0f}% | LCD {e_cur['lcd_pct']:.0f}% | CR {e_cur['cr_poc']:.1f}%"
            )
    out.append(f"\n<i>Lưu ý: {title_lbl} là dữ liệu lũy kế đến ngày mới nhất ({max(r['period'] for r in rows67) if rows67 else cur_p}).</i>")
    return "\n".join(out)


def fetch_supply_brief(force_refresh: bool = False) -> str:
    """Detailed Card 74433 Supply by Segment & All 14 Service Columns + DoD/WoW."""
    rows, source = fetch_card_74433_rows(force_refresh=force_refresh)
    if not rows:
        raise RuntimeError("Chưa có dữ liệu Card 74433.")
    dates = sorted({r["order_date"] for r in rows})
    latest = dates[-1]
    prev = dates[-2] if len(dates) >= 2 else None
    wow = dates[-8] if len(dates) >= 8 else None

    cur = [r for r in rows if r["order_date"] == latest]
    prv = [r for r in rows if r["order_date"] == prev] if prev else []
    wov = [r for r in rows if r["order_date"] == wow] if wow else []

    tot_c = sum(x["total_active"] for x in cur)
    tot_p = sum(x["total_active"] for x in prv)
    tot_w = sum(x["total_active"] for x in wov)

    lines = [
        f"🛵 <b>CHI TIẾT ACTIVE DRIVER / SUPPLY CARD 74433 — {latest}</b>",
        f"<i>{source}</i> | NW Active: <b>{tot_c:,}</b> ({_pct_delta(tot_c, tot_p)} DoD | {_pct_delta(tot_c, tot_w)} WoW)",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    for city in ("SGN", "HAN", "EXP"):
        c_cur = sorted([r for r in cur if r["city_id"] == city], key=lambda x: -x["total_active"])
        c_prv = {r["tag"]: r for r in prv if r["city_id"] == city}
        c_wov = {r["tag"]: r for r in wov if r["city_id"] == city}
        cs_c = sum(x["total_active"] for x in c_cur)
        cs_p = sum(x["total_active"] for x in c_prv.values())
        cs_w = sum(x["total_active"] for x in c_wov.values())
        lines.append(
            f"\n📍 <b>{city}</b> — Tổng: <b>{cs_c:,}</b> ({_pct_delta(cs_c, cs_p)} DoD | {_pct_delta(cs_c, cs_w)} WoW)"
        )
        for r in c_cur:
            rp = c_prv.get(r["tag"], {})
            rw = c_wov.get(r["tag"], {})
            lines.append(
                f"• <code>{r['tag']}</code>: <b>{r['total_active']:,}</b> "
                f"({_pct_delta(r['total_active'], rp.get('total_active', 0))} DoD, {_pct_delta(r['total_active'], rw.get('total_active', 0))} WoW)\n"
                f"  <i>1h:{r['active_1h']:,} • 2h:{r['active_2h']:,} • 4h:{r['active_4h']:,} | "
                f"bike:{r['bike']:,} • eco:{r['eco']:,} • 2H:{r['_2H']:,} • bulky:{r['_2HBULKY']:,} • "
                f"pool:{r['pool']:,} • food:{r['aifood']:,} • TMDT:{r['TMDT']:,} • inday:{r['INDAY']:,}</i>"
            )
    return "\n".join(lines)


def fetch_kpi_brief(force_refresh: bool = False) -> str:
    """Detailed Card 67888 Orders, AR, FR, Unfulfilled & All Service Types + DoD/WoW."""
    rows, source = fetch_card_67888_rows(force_refresh=force_refresh)
    if not rows:
        raise RuntimeError("Chưa có dữ liệu Card 67888.")
    dates = sorted({r["period"] for r in rows})
    latest = dates[-1]
    prev = dates[-2] if len(dates) >= 2 else None
    wow = dates[-8] if len(dates) >= 8 else None

    cur = [r for r in rows if r["period"] == latest]
    prv = [r for r in rows if r["period"] == prev] if prev else []
    wov = [r for r in rows if r["period"] == wow] if wow else []

    nw_c = _agg_67888([r for r in cur if r["region"] == "NW"])
    nw_p = _agg_67888([r for r in prv if r["region"] == "NW"])
    nw_w = _agg_67888([r for r in wov if r["region"] == "NW"])

    lines = [
        f"📦 <b>CHI TIẾT ĐƠN &amp; SLA CARD 67888 — {latest}</b>",
        f"<i>{source}</i> | NW Req: <b>{int(nw_c['req']):,}</b> ({_pct_delta(nw_c['req'], nw_p['req'])} DoD | {_pct_delta(nw_c['req'], nw_w['req'])} WoW) | "
        f"FR: <b>{nw_c['fr']:.2f}%</b> ({_pp_delta(nw_c['fr'], nw_p['fr'])} DoD)",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    for reg in ("NW", "SGN", "HAN", "EXP"):
        rc = _agg_67888([r for r in cur if r["region"] == reg])
        rp = _agg_67888([r for r in prv if r["region"] == reg])
        rw = _agg_67888([r for r in wov if r["region"] == reg])
        if rc["req"] == 0:
            continue
        lines.append(
            f"\n🌐 <b>{reg}</b> — Req: <b>{int(rc['req']):,}</b> ({_pct_delta(rc['req'], rp['req'])} DoD, {_pct_delta(rc['req'], rw['req'])} WoW)\n"
            f"  Acc: <b>{int(rc['acc']):,}</b> | Comp: <b>{int(rc['comp']):,}</b> | Rớt: <b>{int(rc['unful']):,}</b> | "
            f"AR: <b>{rc['ar']:.1f}%</b> ({_pp_delta(rc['ar'], rp['ar'], 1)}) | FR: <b>{rc['fr']:.1f}%</b> ({_pp_delta(rc['fr'], rp['fr'], 1)})"
        )
        p_map = {x["service_type"]: x for x in prv if x["region"] == reg}
        for s in sorted([r for r in cur if r["region"] == reg], key=lambda x: -x["requested"])[:7]:
            sp = p_map.get(s["service_type"])
            rq_d = _pct_delta(s["requested"], sp["requested"], 1) if sp else "N/A"
            fr_d = _pp_delta(s["fr"] * 100, sp["fr"] * 100, 1) if sp else "N/A"
            lines.append(
                f"  • <code>{_esc(s['service_type'])}</code>: Req <b>{s['requested']:,}</b> ({rq_d}) | "
                f"Comp {s['completed']:,} | AR <b>{s['ar']*100:.1f}%</b> | FR <b>{s['fr']*100:.1f}%</b> ({fr_d})"
            )
    return "\n".join(lines)


def fetch_driver_brief(force_refresh: bool = False) -> str:
    """Detailed Card 75557 Driver Income, EPH, PPH, Util, AA, Hard, LCD, GDR, CR, Rating + DoD/WoW."""
    rows, source = fetch_card_75557_rows(force_refresh=force_refresh)
    if not rows:
        raise RuntimeError("Chưa có dữ liệu Card 75557.")
    dates = sorted({r["period"] for r in rows})
    latest = dates[-1]
    prev = dates[-2] if len(dates) >= 2 else None
    wow = dates[-8] if len(dates) >= 8 else None

    cur = [r for r in rows if r["period"] == latest]
    prv = [r for r in rows if r["period"] == prev] if prev else []
    wov = [r for r in rows if r["period"] == wow] if wow else []

    tc = _agg_75557(cur)
    tp = _agg_75557(prv)
    tw = _agg_75557(wov)

    lines = [
        f"💰 <b>CHI TIẾT THU NHẬP &amp; CHẤT LƯỢNG TX CARD 75557 — {latest}</b>",
        f"<i>{source}</i> | NW TX: <b>{int(tc['drv']):,}</b> | TB/TX: <b>{tc['inc_per_drv']/1000:,.0f}k</b> "
        f"({_pct_delta(tc['inc_per_drv'], tp['inc_per_drv'])} DoD | {_pct_delta(tc['inc_per_drv'], tw['inc_per_drv'])} WoW) | "
        f"EPH: <b>{tc['eph']/1000:,.1f}k</b> ({_pct_delta(tc['eph'], tp['eph'])})",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    for city in ("SGN", "HAN", "EXP"):
        c_rows = sorted([r for r in cur if r["city_id"] == city], key=lambda x: -x["total_driver"])
        if not c_rows:
            continue
        ca = _agg_75557(c_rows)
        cp = _agg_75557([r for r in prv if r["city_id"] == city])
        cw = _agg_75557([r for r in wov if r["city_id"] == city])
        p_map = {r["driver_segment"]: r for r in prv if r["city_id"] == city}
        lines.append(
            f"\n🏙️ <b>{city}</b> — TX: <b>{int(ca['drv']):,}</b> ({_pct_delta(ca['drv'], cp['drv'])} DoD, {_pct_delta(ca['drv'], cw['drv'])} WoW) | "
            f"Active/Rank: <b>{ca['active_rate']:.1f}%</b>\n"
            f"  TB/TX: <b>{ca['inc_per_drv']/1000:,.0f}k</b> ({_pct_delta(ca['inc_per_drv'], cp['inc_per_drv'])}) | "
            f"EPH: <b>{ca['eph']/1000:,.1f}k</b> | PPH: <b>{ca['pph']:.2f}</b> | Util: <b>{ca['util']:.1f}%</b> | "
            f"Thưởng: <b>{ca['rew_pct']:.2f}%</b>\n"
            f"  AA: <b>{ca['aa_pct']:.1f}%</b> • Hard: <b>{ca['hard_pct']:.1f}%</b> • LCD: <b>{int(ca['lcd']):,}</b> ({ca['lcd_pct']:.1f}%) • "
            f"GDR: <b>{ca['gdr_pct']:.1f}%</b> • AR Noti: <b>{ca['ar_noti']:.1f}%</b> • CR POC: <b>{ca['cr_poc']:.2f}%</b> • ⭐<b>{ca['rating']:.2f}</b>"
        )
        for r in c_rows:
            sa = _agg_75557([r])
            sp = _agg_75557([p_map[r["driver_segment"]]]) if r["driver_segment"] in p_map else {}
            inc_d = _pct_delta(sa["inc_per_drv"], sp.get("inc_per_drv", 0), 1) if sp else "N/A"
            lines.append(
                f"  • <code>{r['driver_segment']}</code>: <b>{r['total_driver']:,}</b> TX | "
                f"<b>{sa['inc_per_drv']/1000:,.0f}k</b> ({inc_d}) | EPH {sa['eph']/1000:,.1f}k | PPH {sa['pph']:.2f} | "
                f"Util {sa['util']:.0f}% | AA {sa['aa_pct']:.0f}% | LCD {int(sa['lcd'])} | CR {sa['cr_poc']:.1f}%"
            )
    return "\n".join(lines)


# ── AI CONTEXT BUILDER (ALL SHEETS + PRE-COMPUTED DELTAS & TRENDS) ────────────
def _extract_requested_dates(text: str, available_dates: list[str]) -> list[str]:
    found: list[str] = []
    for m in re.findall(r"(20\d{2}-\d{2}-\d{2})", text):
        if m in available_dates and m not in found:
            found.append(m)
    for d_m in re.findall(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](20\d{2}))?\b", text):
        dd, mm, yyyy = int(d_m[0]), int(d_m[1]), d_m[2] or "2026"
        cand = f"{yyyy}-{mm:02d}-{dd:02d}"
        if cand in available_dates and cand not in found:
            found.append(cand)
    return found


def build_query_context(user_message: str) -> str:
    """Build comprehensive multi-sheet context with pre-computed DoD/WoW/WTD/MTD metrics for AI."""
    bundle = fetch_all_sheets_parallel()
    r74, r67, r75 = bundle["74433"], bundle["67888"], bundle["75557"]
    if not r74 and not r67 and not r75:
        return ""

    latest_common, prev_common, wow_common, dates = _pick_aligned_dates(r74, r67, r75)
    req_dates = _extract_requested_dates(user_message, dates)
    msg_low = user_message.lower()
    wants_week = any(k in msg_low for k in ("tuần", "week", "đầu tuần", "7 ngày", "trend"))

    if req_dates:
        target_dates = req_dates
    elif wants_week:
        target_dates = dates[-7:]
    else:
        # Always include latest_common, prev_common (DoD), wow_common (WoW), plus any newer date in dates[-1]
        picks = {latest_common, dates[-1]}
        if prev_common:
            picks.add(prev_common)
        if wow_common:
            picks.add(wow_common)
        target_dates = sorted(picks)

    parts: list[str] = [
        f"Khoảng dữ liệu khả dụng: {dates[0]} -> {dates[-1]} | Ngày đủ cả 3 Card mới nhất: {latest_common} (So sánh DoD vs {prev_common}, WoW vs {wow_common})",
        "QUY TẮC SỐ LIỆU BẮT BUỘC: Luôn dùng đúng con số chính xác đã tính sẵn bên dưới (VD: EPH, Utilization, LCD%, CR POC của từng vùng NW/SGN/HAN/EXP), TUYỆT ĐỐI KHÔNG tự ước lượng kiểu 'khoảng 50-60%' hay lấy nhầm ngày DoD (prev) làm ngày báo cáo chính!",
        "BẢN TÓM TẮT EXECUTIVE ĐÃ TÍNH SẴN (% DoD, % WoW, Insights chéo):",
        re.sub(r"<[^>]+>", "", fetch_full_executive_report()),
    ]

    try:
        pulse_url = f"{GITHUB_RAW_BASE}/latest_ops_pulse.md"
        req_p = urllib.request.Request(pulse_url, headers={"User-Agent": "DMAIChat_Bot/2.0"})
        with urllib.request.urlopen(req_p, timeout=5) as resp_p:
            pulse_txt = resp_p.read().decode("utf-8", errors="replace").strip()
        if pulse_txt:
            parts.append(f"\n=== BÁO CÁO NHANH SGN OPS DAILY PULSE MỚI NHẤT ===\n{pulse_txt}")
    except Exception:
        pass

    # Detailed slices for requested/recent dates across all 3 cards
    if r74:
        parts.append("\n=== CHI TIẾT CARD 74433 (TÀI XẾ ACTIVE THEO TAG & 14 CỘT DỊCH VỤ) ===")
        for dt in target_dates:
            day_r = [x for x in r74 if x["order_date"] == dt]
            if not day_r:
                continue
            tot_all = sum(x["total_active"] for x in day_r)
            city_sums = " | ".join(f"{c}={sum(x['total_active'] for x in day_r if x['city_id'] == c):,}" for c in ("SGN", "HAN", "EXP"))
            parts.append(f"[Ngày {dt}] TỔNG TX ACTIVE NW={tot_all:,} | {city_sums}")
            for r in sorted(day_r, key=lambda x: (x["city_id"], x["tag"])):
                parts.append(
                    f"  {r['city_id']}|{r['tag']}: active={r['total_active']} (1h={r['active_1h']},2h={r['active_2h']},4h={r['active_4h']} | "
                    f"bike={r['bike']},eco={r['eco']},pool={r['pool']},food={r['aifood']},2H={r['_2H']},bulky={r['_2HBULKY']},TMDT={r['TMDT']},inday={r['INDAY']})"
                )

    if r67:
        parts.append("\n=== CHI TIẾT CARD 67888 (ĐƠN REQUESTED, ACCEPT, COMPLETED, AR, FR) ===")
        for dt in target_dates:
            d6_r = [x for x in r67 if x["period"] == dt]
            if not d6_r:
                continue
            parts.append(f"[Ngày {dt}]")
            for r in sorted(d6_r, key=lambda x: (x["region"], -x["requested"])):
                parts.append(
                    f"  {r['region']}|{r['service_type']}: req={r['requested']},acc={r['accept']},comp={r['completed']},unful={r['requested']-r['completed']}|AR={r['ar']*100:.2f}%,FR={r['fr']*100:.2f}%"
                )

    if r75:
        parts.append("\n=== CHI TIẾT CARD 75557 (THU NHẬP, EPH, PPH, UTIL, AA, HARD, LCD, GDR, CR, RATING) ===")
        for dt in target_dates:
            d7_r = [x for x in r75 if x["period"] == dt]
            if not d7_r:
                continue
            tot7 = sum(x["total_driver"] for x in d7_r)
            nw7 = _agg_75557(d7_r)
            c7_s = " | ".join(f"{c}={sum(x['total_driver'] for x in d7_r if x['city_id'] == c):,}" for c in ("SGN", "HAN", "EXP"))
            parts.append(
                f"[Ngày {dt}] TỔNG NW: TX={tot7:,} ({c7_s}) | TB/TX={nw7['inc_per_drv']:,.0f}, EPH={nw7['eph']:,.0f}, "
                f"PPH={nw7['pph']:.2f}, Util={nw7['util']:.1f}%, AA={nw7['aa_pct']:.1f}%, Hard={nw7['hard_pct']:.1f}%, "
                f"LCD={int(nw7['lcd']):,}({nw7['lcd_pct']:.1f}%), GDR={nw7['gdr_pct']:.1f}%, CR_poc={nw7['cr_poc']:.2f}%({int(nw7['cpoc_cnt']):,})"
            )
            for city in ("SGN", "HAN", "EXP"):
                c_sub = [x for x in d7_r if x["city_id"] == city]
                if not c_sub:
                    continue
                ca = _agg_75557(c_sub)
                parts.append(
                    f"  [TỔNG VÙNG {city} ngày {dt}]: active={int(ca['drv']):,}({ca['active_rate']:.1f}%), "
                    f"inc/drv={ca['inc_per_drv']:,.0f}, rew%={ca['rew_pct']:.2f}%, EPH={ca['eph']:,.0f}, PPH={ca['pph']:.2f}, "
                    f"Util={ca['util']:.1f}%, AA={ca['aa_pct']:.1f}%, Hard={ca['hard_pct']:.1f}%, "
                    f"LCD={int(ca['lcd']):,}({ca['lcd_pct']:.1f}%), GDR={ca['gdr_pct']:.1f}%, "
                    f"AR_noti={ca['ar_noti']:.1f}%, CR_poc={ca['cr_poc']:.2f}%({int(ca['cpoc_cnt']):,}), Rating={ca['rating']:.2f}"
                )
            for r in sorted(d7_r, key=lambda x: (x["city_id"], x["driver_segment"])):
                sa = _agg_75557([r])
                parts.append(
                    f"  {r['city_id']}|{r['driver_segment']}: rank={r['ranking_driver']},active={r['total_driver']}({sa['active_rate']:.1f}%),hard={r['hard_driver']},aa={r['total_aa_driver']}({sa['aa_pct']:.0f}%),lcd={r['lcd_driver']},gdr={r['gdr_driver']} | "
                    f"inc/drv={sa['inc_per_drv']:,.0f},rew%={sa['rew_pct']:.2f}%,EPH={sa['eph']:,.0f},PPH={sa['pph']:.2f},Util={sa['util']:.1f}%,hrs/drv={sa['hrs_per_drv']:.1f} | "
                    f"AR_noti={sa['ar_noti']:.1f}%,CR_tot={sa['cr_total']:.1f}%,CR_poc={sa['cr_poc']:.2f}%({r['cancel_poc']}),Rating={sa['rating']:.2f},bad={r['bad_rating_order']}"
                )

    # Exact Weekly (WAU) & Monthly (MAU) Unique Active Driver + Economics from Card 75557 (week & month)
    try:
        r75_w, _ = fetch_card_75557_week_rows()
        if r75_w:
            w_list = sorted({r["period"] for r in r75_w})[-4:]
            parts.append("\n=== CARD 75557 (TIMEVIEW=WEEK — UNIQUE ACTIVE DRIVER WAU CHÍNH XÁC, 4 TUẦN GẦN NHẤT) ===")
            for wp in w_list:
                wr = [r for r in r75_w if r["period"] == wp]
                w_nw = _agg_75557(wr)
                c_bits = []
                for city in ("SGN", "HAN", "EXP"):
                    ca = _agg_75557([r for r in wr if r["city_id"] == city])
                    c_bits.append(f"{city}: WAU={int(ca['drv']):,}, TB/TX={ca['inc_per_drv']/1000:,.0f}k, EPH={ca['eph']/1000:,.1f}k, LCD={ca['lcd_pct']:.0f}%, CR={ca['cr_poc']:.1f}%")
                parts.append(f"Tuần {wp} | NW WAU={int(w_nw['drv']):,} (TB/TX={w_nw['inc_per_drv']/1000:,.0f}k, EPH={w_nw['eph']/1000:,.1f}k, LCD={w_nw['lcd_pct']:.0f}%) | " + " ; ".join(c_bits))
    except Exception as exc:
        print(f"⚠️ Card 75557 week context error: {exc}")

    try:
        r75_m, _ = fetch_card_75557_month_rows()
        if r75_m:
            m_list = sorted({r["period"] for r in r75_m})[-4:]
            parts.append("\n=== CARD 75557 (TIMEVIEW=MONTH — UNIQUE ACTIVE DRIVER MAU CHÍNH XÁC, 4 THÁNG GẦN NHẤT) ===")
            for mp in m_list:
                mr = [r for r in r75_m if r["period"] == mp]
                m_nw = _agg_75557(mr)
                c_bits = []
                for city in ("SGN", "HAN", "EXP"):
                    ca = _agg_75557([r for r in mr if r["city_id"] == city])
                    c_bits.append(f"{city}: MAU={int(ca['drv']):,}, TB/TX={ca['inc_per_drv']/1000:,.0f}k, EPH={ca['eph']/1000:,.1f}k, LCD={ca['lcd_pct']:.0f}%, CR={ca['cr_poc']:.1f}%")
                parts.append(f"Tháng {mp[:7]} | NW MAU={int(m_nw['drv']):,} (TB/TX={m_nw['inc_per_drv']/1000:,.0f}k, EPH={m_nw['eph']/1000:,.1f}k, LCD={m_nw['lcd_pct']:.0f}%) | " + " ; ".join(c_bits))
    except Exception as exc:
        print(f"⚠️ Card 75557 month context error: {exc}")

    # Monthly Demand summary (Card 67888)
    if r67:
        parts.append("\n=== DEMAND & SLA THEO THÁNG (CARD 67888) ===")
        months = sorted({r["period"][:7] for r in r67})
        for m in months:
            m67 = [r for r in r67 if r["period"].startswith(m)]
            n_d = len({r["period"] for r in m67}) or 1
            a67 = _agg_67888([r for r in m67 if r["region"] == "NW"])
            parts.append(
                f"Tháng {m} ({n_d} ngày): NW Demand={int(a67['req']):,} ({int(a67['req'])//n_d:,}/ng), Comp={int(a67['comp']):,}, "
                f"AR={a67['ar']:.2f}%, FR={a67['fr']:.2f}%"
            )

    if bundle["extra_tabs"]:
        parts.append("\n=== DỮ LIỆU CÁC TAB MỞ RỘNG TRÊN GOOGLE SHEET ===")
        for tb in bundle["extra_tabs"]:
            parts.append(f"Tab {tb['name']} ({tb['row_count']} dòng): {json.dumps(tb['sample_latest'], ensure_ascii=False)}")

    return "\n".join(parts)
