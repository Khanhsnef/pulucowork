"""Realtime Operations Analytics Engine for @DMAIChat_Bot.

Hybrid data fetcher (Direct Metabase API -> Fallback ws.ahamove.com export_to_gs + Google Sheet)
for 12 live intraday Metabase cards covering BOTH Supply & Demand:
  [SUPPLY - 7 cards]
  - 72103: Current Active (Today to-date vs Previous Day)
  - 74720: Realtime Active (Online / Busy / Open App = Online + Busy & Enabled 1h/2h/4h)
  - 72095: Active Drivers by Block Hour (Today vs Yesterday vs Same Weekday Last Week)
  - 75589: Active Drivers by 10-Min Block (Short-term intraday supply trend)
  - 72096: Busy Rate by District (Old districts; >91% = Supply depleting vs Demand)
  - 72220: Overall Busy Rate
  - 77533: Intraday Active, Productivity (Prod), Capacity (Today vs Yesterday vs Last Week)

  [DEMAND & ASSIGNING - 5 cards]
  - 72090: Current Volume / Total Orders Created Today to-date vs Yesterday
  - 72209: Assigning Orders Distributed by Service (service_id)
  - 74726: Request / Orders by Sell Owner (Today vs Yesterday vs Same Weekday Last Week)
  - 72094: Volume Trend by Block Hour (Today vs Yesterday vs Same Weekday Last Week)
  - 75591: Volume Trend by 10-Min Block (Short-term intraday demand trend)

Supports per-city queries (SGN / HAN / ALL) and type filter (default: "Included WH&GHN",
overridable to "Exclude WH&GHN", "Include WH", "Include GHN", etc.).
"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import csv
import datetime
import html as html_lib
import io
import json
import os
import re
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.request
from typing import Any

# ── CONSTANTS & CONFIGURATION ─────────────────────────────────────────────────
VN_TZ = datetime.timezone(datetime.timedelta(hours=7))

METABASE_BASE_URL = os.environ.get("METABASE_URL", "https://bi.ahamove.com").rstrip("/")
METABASE_EXPORT_URL = "https://ws.ahamove.com/ops/trigger/export_to_gs"
DEFAULT_EXPORT_EMAIL = os.environ.get("METABASE_EXPORT_EMAIL", "khanhlp@ahamove.com")
DEFAULT_OPS_SPREADSHEET_ID = "1gUUHLPoeY4pRnUjModVe4fYNmFwiDy_U8dWR38y78Cg"

DEFAULT_CITY = "SGN"
SUPPORTED_CITIES = ("SGN", "HAN")
DEFAULT_TYPE_FILTER = "Included WH&GHN"
BUSY_ALERT_THRESHOLD = 91.0
BUSY_WARN_THRESHOLD = 85.0

CACHE_DIR = "/tmp" if os.environ.get("VERCEL") or os.path.isdir("/tmp") else os.path.join(os.path.dirname(__file__), ".cache")
REALTIME_CACHE_TTL_SEC = int(os.environ.get("REALTIME_CACHE_TTL_SEC", "60") or "60")
META_CACHE_TTL_SEC = 3600
SESSION_CACHE_TTL_SEC = 3600 * 6
TRIGGER_COOLDOWN_SEC = int(os.environ.get("REALTIME_TRIGGER_COOLDOWN_SEC", "90") or "90")
EXPORT_WAIT_SEC = float(os.environ.get("REALTIME_EXPORT_WAIT_SEC", "6") or "6")
GIST_SNAPSHOT_FILENAME = "realtime_ops_snapshot.json"
GIST_JOB_QUEUE_FILENAME = "realtime_job_queue.json"
VPN_BLOCK_TTL_SEC = 600
ONDEMAND_FRESH_SEC = int(os.environ.get("REALTIME_ONDEMAND_FRESH_SEC", "60") or "60")
ONDEMAND_WAIT_TIMEOUT_SEC = int(os.environ.get("REALTIME_ONDEMAND_WAIT_SEC", "28") or "28")
ONDEMAND_POLL_INTERVAL_SEC = 1.5
_GIST_ETAG_CACHE: dict[str, Any] = {"etag": None, "files": None}

# Stateful VPS mode (Oracle VPS / Docker): In-Memory Long-Poll Queue + Local Disk Snapshot (<50ms wakeup, 0 Gist latency!)
import threading
_IS_VPS_STATEFUL = bool(os.environ.get("VPS_STATEFUL", "").strip() in ("1", "true", "yes")) or (
    not bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV")) and os.path.isdir("/data")
)
if _IS_VPS_STATEFUL and not os.environ.get("REALTIME_ONDEMAND_WAIT_SEC"):
    ONDEMAND_WAIT_TIMEOUT_SEC = 75
_VPS_DATA_DIR = os.environ.get("DMAI_DATA_DIR", "/data" if os.path.isdir("/data") else CACHE_DIR)
_VPS_SNAPSHOT_FILE = os.path.join(_VPS_DATA_DIR, GIST_SNAPSHOT_FILENAME)
_MEM_LOCK = threading.Condition()
_MEM_JOBS: dict[str, dict[str, Any]] = {}
_MEM_SNAPSHOT_DOC: dict[str, Any] | None = None

# Container-Isolated On-Demand Split-VPN (Oracle VPS 24/7):
# Connects OpenVPN ONLY inside this container with --route-nopull + route solely for bi.ahamove.com,
# fetches requested Metabase cards, then immediately terminates OpenVPN in `finally:`.
_VPS_VPN_LOCK = threading.Lock()
_VPS_VPN_ACTIVE = False
_VPS_OVPN_DEFAULT_PATH = "/secrets/ahamove.ovpn"


def _vps_ovpn_path() -> str:
    return os.environ.get("VPS_OVPN_CONFIG", _VPS_OVPN_DEFAULT_PATH).strip()


def _vps_split_vpn_ready() -> bool:
    ovpn = _vps_ovpn_path()
    has_auth = bool(
        os.environ.get("METABASE_SESSION", "").strip()
        or os.environ.get("METABASE_API_KEY", "").strip()
        or (os.environ.get("METABASE_USERNAME", "").strip() and os.environ.get("METABASE_PASSWORD", "").strip())
    )
    return bool(ovpn and os.path.isfile(ovpn) and shutil.which("openvpn") and has_auth)

REALTIME_CARDS: dict[int, dict[str, Any]] = {
    72103: {
        "key": "current_active",
        "title": "Current Active (Today vs Prev Day)",
        "has_type": True,
    },
    74720: {
        "key": "open_app",
        "title": "Realtime Open App (Online / Busy / Enabled 1h-2h-4h)",
        "has_type": False,
    },
    72095: {
        "key": "block_hour",
        "title": "Active Drivers by Block Hour (Today vs D-1 vs W-1)",
        "has_type": True,
    },
    75589: {
        "key": "block_10m",
        "title": "Active Drivers by 10-Min Block",
        "has_type": True,
    },
    72096: {
        "key": "busy_district",
        "title": "Busy Rate by District (Old Districts)",
        "has_type": False,
    },
    72220: {
        "key": "busy_overall",
        "title": "Overall Busy Rate",
        "has_type": False,
    },
    77533: {
        "key": "prod_capacity",
        "title": "Intraday Active / Productivity / Capacity",
        "has_type": True,
    },
    72090: {
        "key": "current_volume",
        "title": "Current Volume (Total Orders Today vs Prev Day)",
        "has_type": True,
    },
    72209: {
        "key": "assigning_service",
        "title": "Assigning Orders by Service (service_id)",
        "has_type": True,
    },
    74726: {
        "key": "request_sell_owner",
        "title": "Orders by Sell Owner (Today vs D-1 vs W-1)",
        "has_type": True,
    },
    72094: {
        "key": "volume_block_hour",
        "title": "Volume Trend by Block Hour (Today vs D-1 vs W-1)",
        "has_type": True,
    },
    75591: {
        "key": "volume_block_10m",
        "title": "Volume Trend by 10-Min Block",
        "has_type": True,
    },
}

ALL_CARD_IDS = (72103, 74720, 72095, 75589, 72096, 72220, 77533, 72090, 72209, 74726, 72094, 75591)
BUSY_CARD_IDS = (72220, 72096, 74720, 72209)
DEMAND_CARD_IDS = (72090, 72209, 74726, 72094, 75591)
TREND_CARD_IDS = (72090, 72103, 72094, 72095, 75591, 75589, 77533)

# Common parameter name hints on Ahamove Metabase cards
CITY_PARAM_HINTS = ("city", "city_id", "region", "province", "area")
TYPE_PARAM_HINTS = ("type", "order_type", "wh_ghn", "wh", "filter_type", "service_group", "include_type")


# ── LOW-LEVEL HELPERS ─────────────────────────────────────────────────────────
def _now_vn() -> datetime.datetime:
    return datetime.datetime.now(VN_TZ)


def _now_vn_str() -> str:
    return _now_vn().strftime("%H:%M %d/%m/%Y")


def _esc(text: Any) -> str:
    return html_lib.escape(str(text))


def _ensure_cache_dir() -> None:
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
    except Exception:
        pass


def _cache_read(name: str, ttl: int) -> Any:
    path = os.path.join(CACHE_DIR, name)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        if time.time() - float(payload.get("ts", 0)) <= ttl:
            return payload.get("data")
    except Exception:
        pass
    return None


def _cache_write(name: str, data: Any) -> None:
    _ensure_cache_dir()
    path = os.path.join(CACHE_DIR, name)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"ts": time.time(), "data": data}, f, ensure_ascii=False)
    except Exception:
        pass


def _to_float(v: Any) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace(",", "").replace("%", "").strip()
    if not s or s.lower() in ("none", "null", "nan", "-", "n/a"):
        return None
    try:
        return float(s)
    except Exception:
        return None


def _to_int(v: Any) -> int:
    f = _to_float(v)
    return int(round(f)) if f is not None else 0


def _to_pct(v: Any) -> float | None:
    """Normalize a ratio (0..1.5) or percentage (0..100) into percentage 0..100."""
    if v is None:
        return None
    s = str(v).strip()
    has_pct = "%" in s
    f = _to_float(v)
    if f is None:
        return None
    if not has_pct and 0.0 < abs(f) <= 1.5:
        return f * 100.0
    return f


def _pct_delta(cur: float | None, base: float | None, digits: int = 1) -> str:
    if cur is None or base is None or base == 0:
        return "N/A"
    pct = (cur - base) / abs(base) * 100.0
    arrow = "▲" if pct > 0.05 else ("▼" if pct < -0.05 else "▬")
    return f"{arrow}{pct:+.{digits}f}%"


def _norm_key(k: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(k).strip().lower()).strip("_")


def _find_col(cols: list[str], exact: tuple[str, ...] = (), contains: tuple[str, ...] = (), exclude: tuple[str, ...] = ()) -> str | None:
    norm_map = {c: _norm_key(c) for c in cols}
    for e in exact:
        en = _norm_key(e)
        for c, nc in norm_map.items():
            if nc == en and not any(ex in nc for ex in exclude):
                return c
    for sub in contains:
        sn = _norm_key(sub)
        for c, nc in norm_map.items():
            if sn in nc and not any(ex in nc for ex in exclude):
                return c
    return None


def _busy_badge(rate_pct: float | None) -> str:
    if rate_pct is None:
        return "⚪"
    if rate_pct > BUSY_ALERT_THRESHOLD:
        return "🔴"
    if rate_pct >= BUSY_WARN_THRESHOLD:
        return "🟡"
    return "🟢"


def _busy_status_label(rate_pct: float | None) -> str:
    if rate_pct is None:
        return "Chưa rõ"
    if rate_pct > BUSY_ALERT_THRESHOLD:
        return "Cạn supply (>91%)"
    if rate_pct >= BUSY_WARN_THRESHOLD:
        return "Căng / Sát ngưỡng"
    return "Đủ khả năng xử lý"


# ── QUERY PARSING (CITY, TYPE FILTER, INTENT) ─────────────────────────────────
def parse_realtime_args(text: str, default_city: str = DEFAULT_CITY) -> dict[str, Any]:
    """Extract city list (SGN/HAN), type filter, and refresh flag from command args or natural text."""
    raw = (text or "").strip()
    low = raw.lower()

    # 1. Detect cities
    has_sgn = bool(re.search(r"\b(sgn|hcm|tphcm|tp\.?hcm|saigon|sài gòn|sai gon)\b", low))
    has_han = bool(re.search(r"\b(han|hn|hanoi|hà nội|ha noi)\b", low))
    has_all = bool(re.search(r"\b(all|nw|nationwide|toàn quốc|toan quoc|cả 2|ca 2|cả hai|ca hai|2 vùng|hai vùng)\b", low))

    if has_all or (has_sgn and has_han):
        cities = ["SGN", "HAN"]
    elif has_han:
        cities = ["HAN"]
    elif has_sgn:
        cities = ["SGN"]
    else:
        cities = [default_city]

    # 2. Detect type filter (default: Included WH&GHN)
    type_filter = DEFAULT_TYPE_FILTER
    if re.search(r"(exclude|loại trừ|loai tru|không tính|khong tinh|ko tính|ko tinh|bỏ wh|bo wh|ex[\s_-]*wh)", low):
        type_filter = "Exclude WH&GHN"
    elif re.search(r"(include[\s_-]*wh(?!\s*&|\s*ghn)|chỉ wh|chi wh|only wh|\bwh\b(?!.*ghn))", low):
        type_filter = "Include WH"
    elif re.search(r"(include[\s_-]*ghn|chỉ ghn|chi ghn|only ghn|\bghn\b(?!.*wh))", low):
        type_filter = "Include GHN"
    elif re.search(r"(included|include[\s_-]*wh\s*&\s*ghn|có wh|co wh)", low):
        type_filter = "Included WH&GHN"

    # 3. Refresh flag
    force_refresh = bool(re.search(r"\b(refresh|force|reload|mới nhất|moi nhat|update|cập nhật)\b", low))

    return {
        "cities": cities,
        "type_filter": type_filter,
        "force_refresh": force_refresh,
    }


def is_realtime_query(text: str) -> bool:
    """Detect whether a natural language message asks about live/intraday/current operations."""
    low = (text or "").lower()
    if any(str(cid) in low for cid in ALL_CARD_IDS):
        return True
    realtime_keywords = (
        "realtime", "real-time", "real time", "hiện tại", "hien tai", "bây giờ", "bay gio",
        "ngay lúc này", "ngay luc nay", "lúc này", "luc nay", "tức thời", "tuc thoi",
        "hôm nay", "hom nay", "today", "intraday", "đầu ngày", "dau ngay",
        "busy rate", "busy_rate", "tỉ lệ bận", "tỷ lệ bận", "ti le ban", "ty le ban",
        "open app", "open_app", "đang online", "dang online", "đang busy", "dang busy",
        "cạn supply", "can supply", "thiếu tài xế", "thieu tai xe", "quận nào", "quan nao",
        "khu vực nào", "khu vuc nao", "block 10", "10 phút", "10 phut", "block hour",
        "theo giờ", "theo gio", "productivity", "capacity", "current active",
        "tình hình hiện", "tinh hinh hien", "tình hình đang", "tinh hinh dang",
        "đang thế nào", "dang the nao", "đang sao", "dang sao", "đang chạy", "dang chay",
        "wh&ghn", "wh & ghn", "exclude wh", "included wh", "include wh", "include ghn",
        "assigning", "đơn treo", "don treo", "đang treo", "dang treo", "treo đơn", "treo don",
        "sell owner", "sell_owner", "sellowner", "customer group", "lên đơn", "len don",
        "volume hôm nay", "volume hom nay", "đơn hôm nay", "don hom nay",
    )
    return any(k in low for k in realtime_keywords)


# ── METABASE DIRECT AUTH & STATUS ─────────────────────────────────────────────
def get_realtime_mode() -> str:
    """Return active realtime data transport mode for health/diagnostics."""
    if os.environ.get("MAKE_METABASE_RELAY_URL", "").strip():
        return "make_ep_relay"
    if _vps_split_vpn_ready():
        return "vps_split_vpn"
    forced = os.environ.get("REALTIME_TRANSPORT_MODE", "auto").strip().lower()
    if forced == "sheet":
        return "sheet_forced"
    if forced == "gist":
        return "gist_snapshot"
    if os.environ.get("METABASE_API_KEY", "").strip():
        return "direct_api_key"
    if os.environ.get("METABASE_SESSION", "").strip():
        return "direct_session"
    if os.environ.get("METABASE_USERNAME", "").strip() and os.environ.get("METABASE_PASSWORD", "").strip():
        return "direct_login"
    if os.environ.get("MEMORY_GIST_ID", "").strip() and os.environ.get("MEMORY_GIST_TOKEN", "").strip():
        return "gist_snapshot"
    if os.environ.get("REALTIME_SHEET_ID", "").strip() or os.environ.get("REALTIME_SHEET_TABS_JSON", "").strip():
        return "sheet_fallback"
    return "hybrid_waiting_config"


def _get_direct_auth_headers(force_relogin: bool = False) -> dict[str, str] | None:
    if not _VPS_VPN_ACTIVE:
        if os.environ.get("REALTIME_TRANSPORT_MODE", "auto").strip().lower() in ("sheet", "gist"):
            return None
        if not force_relogin and _cache_read("dmai_mb_vpn_blocked.json", VPN_BLOCK_TTL_SEC):
            return None

    api_key = os.environ.get("METABASE_API_KEY", "").strip()
    if api_key:
        return {"x-api-key": api_key}

    env_session = os.environ.get("METABASE_SESSION", "").strip()
    if env_session and not force_relogin:
        return {"X-Metabase-Session": env_session}

    username = os.environ.get("METABASE_USERNAME", "").strip()
    password = os.environ.get("METABASE_PASSWORD", "").strip()
    if not (username and password):
        return None

    if not force_relogin:
        cached_sid = _cache_read("dmai_mb_session.json", SESSION_CACHE_TTL_SEC)
        if cached_sid:
            return {"X-Metabase-Session": str(cached_sid)}

    try:
        req = urllib.request.Request(
            f"{METABASE_BASE_URL}/api/session",
            data=json.dumps({"username": username, "password": password}).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "DMAIChat_Bot/3.5"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            if raw.lstrip().startswith("<"):
                _cache_write("dmai_mb_vpn_blocked.json", {"reason": "html_sso_or_vpn_gate"})
                print("⚠️ Metabase /api/session trả HTML (có thể bị VPN/SSO gate) -> chuyển sang fallback.")
                return None
            data = json.loads(raw)
        sid = data.get("id")
        if sid:
            _cache_write("dmai_mb_session.json", sid)
            return {"X-Metabase-Session": str(sid)}
    except Exception as exc:
        if any(k in str(exc).lower() for k in ("timed out", "timeout", "403", "refused", "unreachable")):
            _cache_write("dmai_mb_vpn_blocked.json", {"reason": str(exc)[:80]})
        print(f"⚠️ Metabase login error: {exc}")
    return None


def _metabase_request(
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    timeout: int = 20,
) -> Any:
    headers = _get_direct_auth_headers(force_relogin=False)
    if not headers:
        raise PermissionError("Chưa cấu hình METABASE_API_KEY / METABASE_SESSION / METABASE_USERNAME.")

    url = f"{METABASE_BASE_URL}{path}"
    data_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None
    req_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "DMAIChat_Bot/3.4",
        **headers,
    }
    oauth2_bi = os.environ.get("METABASE_OAUTH2_COOKIE", "").strip()
    if oauth2_bi:
        req_headers["Cookie"] = oauth2_bi if oauth2_bi.startswith("_oauth2_bi=") else f"_oauth2_bi={oauth2_bi}"

    for attempt in range(2):
        req = urllib.request.Request(url, data=data_bytes, headers=req_headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                if raw.lstrip().startswith("<"):
                    raise PermissionError("Metabase trả về HTML login (cần API Key hoặc Session hợp lệ).")
                return json.loads(raw)
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:200]
            if exc.code == 401 and attempt == 0:
                new_headers = _get_direct_auth_headers(force_relogin=True)
                if new_headers:
                    req_headers.update(new_headers)
                    continue
            raise RuntimeError(f"HTTP {exc.code}: {err_body}") from exc


def _load_card_filter_overrides() -> dict[str, dict[str, Any]]:
    raw = os.environ.get("REALTIME_CARD_FILTERS_JSON", "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _get_card_metadata(card_id: int) -> dict[str, Any]:
    """Fetch & cache Metabase card metadata to auto-detect exact filter parameter names/targets."""
    cache_key = f"dmai_rt_meta_{card_id}.json"
    cached = _cache_read(cache_key, META_CACHE_TTL_SEC)
    if isinstance(cached, dict):
        return cached
    try:
        meta = _metabase_request("GET", f"/api/card/{card_id}", timeout=12)
        if isinstance(meta, dict):
            compact = {
                "id": meta.get("id"),
                "name": meta.get("name"),
                "parameters": meta.get("parameters") or [],
                "template_tags": ((meta.get("dataset_query") or {}).get("native") or {}).get("template-tags") or {},
            }
            _cache_write(cache_key, compact)
            return compact
    except Exception as exc:
        print(f"⚠️ Card {card_id} metadata fetch warning: {exc}")
    return {}


def _match_param_role(name: str) -> str | None:
    nk = _norm_key(name)
    if nk in CITY_PARAM_HINTS or any(h in nk for h in ("city", "province", "region")):
        return "city"
    if nk in TYPE_PARAM_HINTS or any(h in nk for h in ("type", "wh", "ghn")):
        return "type"
    return None


# Verified exact parameter names & targets from live Metabase inspection (avoids 12 extra GET /api/card calls on Vercel cold start)
VERIFIED_CARD_PARAMS: dict[int, dict[str, Any]] = {
    72103: {"city": "city_id", "type": "type"},
    74720: {"city": "city", "type": None},
    72095: {"city": "city_id", "type": "type"},
    75589: {"city": "city_id", "type": "type"},
    72096: {"city": "city", "type": None},
    72220: {"city": "city", "type": None},
    77533: {"city": "city", "type": "type"},
    72090: {"city": "city", "type": "type"},
    72209: {"city": "city", "type": None},
    74726: {"city": "city", "type": "type"},
    72094: {"city": "city", "type": "type"},
    75591: {"city": "city", "type": "type"},
}


def _build_metabase_parameters(card_id: int, city: str, type_filter: str | None) -> list[dict[str, Any]]:
    """Build exact Metabase POST /api/card/{id}/query parameters (fast-path via VERIFIED_CARD_PARAMS)."""
    overrides = _load_card_filter_overrides().get(str(card_id), {})
    verified = VERIFIED_CARD_PARAMS.get(card_id)
    if verified and not overrides:
        params_fast: list[dict[str, Any]] = [
            {
                "type": "category",
                "target": ["variable", ["template-tag", verified["city"]]],
                "value": city,
            }
        ]
        if verified.get("type") and type_filter:
            params_fast.append(
                {
                    "type": "category",
                    "target": ["variable", ["template-tag", verified["type"]]],
                    "value": type_filter,
                }
            )
        return params_fast

    meta = _get_card_metadata(card_id)
    params_out: list[dict[str, Any]] = []
    seen_targets: set[str] = set()

    # 1. Inspect native template-tags first (most common in Ahamove SQL cards)
    template_tags = meta.get("template_tags") or {}
    if isinstance(template_tags, dict) and template_tags:
        city_tag_override = overrides.get("city_param")
        type_tag_override = overrides.get("type_param")
        for tag_key, tag_def in template_tags.items():
            if not isinstance(tag_def, dict):
                continue
            tag_name = str(tag_def.get("name") or tag_key)
            tag_type = str(tag_def.get("type") or "text").lower()
            role = None
            if city_tag_override and tag_name == city_tag_override:
                role = "city"
            elif type_tag_override and tag_name == type_tag_override:
                role = "type"
            else:
                role = _match_param_role(tag_name) or _match_param_role(str(tag_def.get("display-name") or ""))

            val = city if role == "city" else (type_filter if role == "type" and type_filter else None)
            if not val:
                continue

            if tag_type == "dimension":
                p_obj = {
                    "type": "string/=",
                    "target": ["dimension", ["template-tag", tag_name]],
                    "value": [val],
                }
            else:
                p_obj = {
                    "type": "category",
                    "target": ["variable", ["template-tag", tag_name]],
                    "value": val,
                }
            sig = json.dumps(p_obj["target"])
            if sig not in seen_targets:
                seen_targets.add(sig)
                params_out.append(p_obj)

    # 2. Inspect card-level parameters (GUI / newer Metabase format)
    card_params = meta.get("parameters") or []
    if isinstance(card_params, list):
        for p in card_params:
            if not isinstance(p, dict):
                continue
            slug = str(p.get("slug") or p.get("name") or "")
            role = _match_param_role(slug) or _match_param_role(str(p.get("name") or ""))
            val = city if role == "city" else (type_filter if role == "type" and type_filter else None)
            if not val:
                continue
            target = p.get("target")
            if not target:
                continue
            sig = json.dumps(target)
            if sig in seen_targets:
                continue
            seen_targets.add(sig)
            p_type = str(p.get("type") or "category")
            is_dim = isinstance(target, list) and target and target[0] == "dimension"
            params_out.append({
                "type": p_type,
                "target": target,
                "value": [val] if is_dim else val,
            })

    # 3. Fallback when metadata wasn't accessible: construct standard variable template-tags
    if not params_out:
        city_key = str(overrides.get("city_param") or "city")
        params_out.append({
            "type": "category",
            "target": ["variable", ["template-tag", city_key]],
            "value": city,
        })
        if type_filter and REALTIME_CARDS.get(card_id, {}).get("has_type", False):
            type_key = str(overrides.get("type_param") or "type")
            params_out.append({
                "type": "category",
                "target": ["variable", ["template-tag", type_key]],
                "value": type_filter,
            })

    return params_out


def fetch_card_direct(card_id: int, city: str, type_filter: str | None) -> list[dict[str, Any]]:
    """Query a Metabase card directly via POST /api/card/{id}/query/json with auto-retry on transient DB errors."""
    params = _build_metabase_parameters(card_id, city, type_filter)
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            res = _metabase_request("POST", f"/api/card/{card_id}/query/json", payload={"parameters": params}, timeout=25)
            if isinstance(res, list):
                return res
            if isinstance(res, dict) and "data" in res:
                cols = [c.get("name", f"col_{i}") for i, c in enumerate(res["data"].get("cols", []))]
                return [dict(zip(cols, row)) for row in res["data"].get("rows", [])]
            return []
        except Exception as exc:
            last_exc = exc
            err_s = str(exc)
            # Retry once after brief backoff if Postgres DB #65 drops transient connection (HTTP 500)
            if attempt == 0 and ("HTTP 500" in err_s or "PSQLException" in err_s or "timed out" in err_s.lower()):
                time.sleep(0.8)
                continue
            # Retry once with city-only parameter if card rejected type filter (HTTP 400)
            city_only = [p for p in params if _match_param_role(json.dumps(p.get("target", ""))) == "city"]
            if attempt == 0 and "HTTP 400" in err_s and city_only and len(city_only) < len(params):
                params = city_only
                continue
            raise exc
    raise last_exc or RuntimeError(f"Card {card_id} failed")


# ── FALLBACK LAYER: ws.ahamove.com export_to_gs + GOOGLE SHEET ────────────────
def _get_sheet_id() -> str:
    return (os.environ.get("REALTIME_SHEET_ID", "").strip() or DEFAULT_OPS_SPREADSHEET_ID)


def _discover_sheet_tabs(sheet_id: str) -> dict[str, str]:
    """Return {tab_name_lower: gid} from env mapping or Google Sheet htmlview."""
    tab_map: dict[str, str] = {}

    raw_env = os.environ.get("REALTIME_SHEET_TABS_JSON", "").strip()
    if raw_env:
        try:
            parsed = json.loads(raw_env)
            if isinstance(parsed, dict):
                for k, v in parsed.items():
                    tab_map[str(k).strip().lower()] = str(v).strip()
        except Exception:
            pass

    cache_key = f"dmai_rt_tabs_{sheet_id}.json"
    cached = _cache_read(cache_key, 300)
    if isinstance(cached, dict):
        tab_map.update(cached)
        return tab_map

    try:
        url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/htmlview"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            html_txt = resp.read().decode("utf-8", errors="ignore")
        found = {}
        for name, gid in re.findall(r'name:\s*"([^"]+)".*?gid:\s*"(\d+)"', html_txt):
            found[name.strip().lower()] = gid.strip()
        if found:
            _cache_write(cache_key, found)
            tab_map.update(found)
    except Exception as exc:
        print(f"⚠️ Sheet tab discovery warning ({sheet_id}): {exc}")

    return tab_map


def _resolve_tab_gid(tab_map: dict[str, str], card_id: int, city: str) -> str | None:
    c_low = city.lower()
    candidates = [
        f"{card_id}:{c_low}",
        f"{card_id}_{c_low}",
        f"{card_id}-{c_low}",
        f"{card_id} {c_low}",
        f"rt_{card_id}_{c_low}",
        f"{card_id}",
        f"rt_{card_id}",
    ]
    for cand in candidates:
        if cand in tab_map:
            return tab_map[cand]
    # Prefix match fallback (e.g. "72103_sgn_active")
    for name, gid in tab_map.items():
        if str(card_id) in name and c_low in name:
            return gid
    for name, gid in tab_map.items():
        if str(card_id) in name:
            return gid
    return None


def _trigger_export_to_gs(card_id: int, sheet_id: str, gid: str, city: str, type_filter: str | None) -> tuple[bool, str]:
    overrides = _load_card_filter_overrides().get(str(card_id), {})
    city_key = str(overrides.get("city_param") or "city")
    flt: dict[str, Any] = {city_key: city}
    if type_filter and REALTIME_CARDS.get(card_id, {}).get("has_type", False):
        type_key = str(overrides.get("type_param") or "type")
        flt[type_key] = type_filter

    payload = {
        "email": DEFAULT_EXPORT_EMAIL,
        "card_id": card_id,
        "source": "metabase",
        "filter": flt,
        "spreadsheet_url": f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit?gid={gid}#gid={gid}",
    }
    req = urllib.request.Request(
        METABASE_EXPORT_URL,
        data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "DMAIChat_Bot/3.4"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=18) as resp:
            return resp.status in (200, 201, 202, 204), resp.read().decode("utf-8", errors="ignore")[:80]
    except Exception as exc:
        return False, str(exc)[:80]


def _read_sheet_csv(sheet_id: str, gid: str) -> list[dict[str, Any]]:
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid}"
    req = urllib.request.Request(url, headers={"User-Agent": "DMAIChat_Bot/3.4"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        text = resp.read().decode("utf-8", errors="replace")
    if not text or text.lstrip().startswith("<"):
        raise PermissionError(f"Không đọc được CSV tab gid={gid} (có thể Sheet chưa mở quyền xem).")
    return [dict(r) for r in csv.DictReader(io.StringIO(text)) if any(str(v).strip() for v in r.values())]


def fetch_cards_via_sheet_fallback(
    card_ids: tuple[int, ...],
    city: str,
    type_filter: str | None,
    force_refresh: bool = False,
) -> tuple[dict[int, list[dict[str, Any]]], dict[int, str], list[str]]:
    """Trigger export_to_gs (with cooldown) and read CSV from matching Google Sheet tabs."""
    sheet_id = _get_sheet_id()
    tab_map = _discover_sheet_tabs(sheet_id)
    matched_gids: dict[int, str] = {}
    missing_cards: list[str] = []

    for cid in card_ids:
        gid = _resolve_tab_gid(tab_map, cid, city)
        if gid:
            matched_gids[cid] = gid
        else:
            missing_cards.append(str(cid))

    if not matched_gids:
        return {}, {}, [f"Chưa tìm thấy tab Sheet cho các card {', '.join(missing_cards)} ({city})."]

    # Trigger export_to_gs in parallel if cooldown expired or force_refresh
    trig_cache_key = f"dmai_rt_trig_{city}_{_norm_key(type_filter or 'default')}.json"
    need_trigger = force_refresh or (_cache_read(trig_cache_key, TRIGGER_COOLDOWN_SEC) is None)
    notes: list[str] = []

    if need_trigger:
        def _do_trig(item: tuple[int, str]) -> tuple[int, bool, str]:
            cid, gid = item
            ok, msg = _trigger_export_to_gs(cid, sheet_id, gid, city, type_filter)
            return cid, ok, msg

        with ThreadPoolExecutor(max_workers=len(matched_gids)) as pool:
            trig_res = list(pool.map(_do_trig, matched_gids.items()))
        if any(ok for _, ok, _ in trig_res):
            _cache_write(trig_cache_key, {"triggered_at": time.time()})
            time.sleep(EXPORT_WAIT_SEC)
        else:
            notes.append("export_to_gs không phản hồi thành công; đọc dữ liệu hiện có trên Sheet.")

    # Read CSV tabs in parallel
    data_map: dict[int, list[dict[str, Any]]] = {}
    src_map: dict[int, str] = {}

    def _do_read(item: tuple[int, str]) -> tuple[int, list[dict[str, Any]], str]:
        cid, gid = item
        try:
            rows = _read_sheet_csv(sheet_id, gid)
            return cid, rows, f"Sheet Fallback (gid={gid})"
        except Exception as exc:
            return cid, [], f"ERROR: {exc}"

    with ThreadPoolExecutor(max_workers=len(matched_gids)) as pool:
        for cid, rows, src in pool.map(_do_read, matched_gids.items()):
            if rows:
                data_map[cid] = rows
                src_map[cid] = src
            else:
                notes.append(f"Card {cid}: {src}")

    if missing_cards:
        notes.append(f"Thiếu tab Sheet cho card: {', '.join(missing_cards)}")

    return data_map, src_map, notes


# ── SECRET GIST REALTIME SNAPSHOT + ON-DEMAND JOB QUEUE (VPN-SAFE) ────────────
def _gist_snapshot_key(city: str, type_filter: str) -> str:
    return f"{city.upper()}|{type_filter}"


def _fetch_gist_files_etag() -> dict[str, Any]:
    """Lightweight conditional GET with ETag (304 Not Modified does not count against GitHub rate limit)."""
    import group_memory

    if not group_memory._gist_configured():
        return {}
    url = f"https://api.github.com/gists/{group_memory.MEMORY_GIST_ID}"
    headers = group_memory._gist_headers()
    if _GIST_ETAG_CACHE.get("etag"):
        headers["If-None-Match"] = _GIST_ETAG_CACHE["etag"]
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            etag = resp.headers.get("ETag")
            data = json.loads(resp.read().decode("utf-8"))
            files = data.get("files") or {}
            _GIST_ETAG_CACHE["etag"] = etag
            _GIST_ETAG_CACHE["files"] = files
            return files
    except urllib.error.HTTPError as exc:
        if exc.code == 304 and _GIST_ETAG_CACHE.get("files") is not None:
            return _GIST_ETAG_CACHE["files"]
        print(f"⚠️ Gist ETag GET HTTP {exc.code}")
        return _GIST_ETAG_CACHE.get("files") or {}
    except Exception as exc:
        print(f"⚠️ Gist ETag GET error: {exc}")
        return _GIST_ETAG_CACHE.get("files") or {}


def _read_job_queue(use_etag: bool = False) -> dict[str, Any]:
    import group_memory

    if use_etag and group_memory._gist_configured():
        files = _fetch_gist_files_etag()
        fobj = files.get(GIST_JOB_QUEUE_FILENAME)
        if not fobj or not fobj.get("content"):
            return {"jobs": {}}
        try:
            doc = json.loads(fobj["content"])
            return doc if isinstance(doc, dict) else {"jobs": {}}
        except Exception:
            return {"jobs": {}}
    doc = group_memory._read_json_file(GIST_JOB_QUEUE_FILENAME, {"jobs": {}}, force=True)
    return doc if isinstance(doc, dict) else {"jobs": {}}


def _vps_load_snapshot_doc() -> dict[str, Any]:
    global _MEM_SNAPSHOT_DOC
    if _MEM_SNAPSHOT_DOC is not None:
        return _MEM_SNAPSHOT_DOC
    if os.path.exists(_VPS_SNAPSHOT_FILE):
        try:
            with open(_VPS_SNAPSHOT_FILE, "r", encoding="utf-8") as f:
                doc = json.load(f)
            if isinstance(doc, dict):
                _MEM_SNAPSHOT_DOC = doc
                return doc
        except Exception:
            pass
    _MEM_SNAPSHOT_DOC = {"bundles": {}}
    return _MEM_SNAPSHOT_DOC


def _vps_save_snapshot_doc(doc: dict[str, Any]) -> bool:
    global _MEM_SNAPSHOT_DOC
    _MEM_SNAPSHOT_DOC = doc
    try:
        os.makedirs(_VPS_DATA_DIR, exist_ok=True)
        tmp = _VPS_SNAPSHOT_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, _VPS_SNAPSHOT_FILE)
        return True
    except Exception as exc:
        print(f"⚠️ VPS snapshot disk write error: {exc}")
        return False


def enqueue_ondemand_job(city: str, type_filter: str, card_ids: tuple[int, ...]) -> tuple[str | None, float]:
    """Enqueue pending on-demand fetch job (instant RAM CondVar wakeup on VPS, or Secret Gist on Vercel)."""
    now_ts = time.time()
    city_u = city.upper()
    job_key = _gist_snapshot_key(city_u, type_filter)
    job_id = f"rt_{int(now_ts * 1000)}_{city_u}"
    job_obj = {
        "job_id": job_id,
        "city": city_u,
        "type_filter": type_filter,
        "card_ids": list(card_ids),
        "status": "pending",
        "requested_at": now_ts,
        "requested_str": _now_vn_str(),
    }

    if _IS_VPS_STATEFUL:
        with _MEM_LOCK:
            for k in list(_MEM_JOBS.keys()):
                if now_ts - float(_MEM_JOBS[k].get("requested_at", 0)) > 600:
                    _MEM_JOBS.pop(k, None)
            _MEM_JOBS[job_key] = job_obj
            _MEM_LOCK.notify_all()
        return job_id, now_ts

    import group_memory

    if not group_memory._gist_configured():
        return None, 0.0

    doc = _read_job_queue(use_etag=False)
    jobs = doc.get("jobs")
    if not isinstance(jobs, dict):
        jobs = {}

    jobs = {
        k: v for k, v in jobs.items()
        if isinstance(v, dict) and (now_ts - float(v.get("requested_at", 0))) < 600
    }
    jobs[job_key] = job_obj
    doc["jobs"] = jobs
    doc["updated_ts"] = now_ts
    ok = group_memory._patch_gist_files({GIST_JOB_QUEUE_FILENAME: doc})
    if ok:
        _GIST_ETAG_CACHE["etag"] = None
    return (job_id if ok else None), now_ts


def get_pending_ondemand_jobs(wait_sec: float = 0.0) -> list[dict[str, Any]]:
    """Return active pending jobs (< 90s old) with atomic 45s claim lease on VPS so multiple laptops never duplicate work."""
    if _IS_VPS_STATEFUL:
        deadline = time.time() + max(0.0, min(wait_sec, 25.0))
        with _MEM_LOCK:
            while True:
                now_ts = time.time()
                pending = []
                for k, j in _MEM_JOBS.items():
                    if (now_ts - float(j.get("requested_at", 0))) >= 120:
                        continue
                    st = j.get("status")
                    claim_expired = (st == "claimed" and (now_ts - float(j.get("claimed_at", 0))) >= 75)
                    if st == "pending" or claim_expired:
                        j["status"] = "claimed"
                        j["claimed_at"] = now_ts
                        pending.append({"job_key": k, **j})
                if pending or now_ts >= deadline:
                    return pending
                _MEM_LOCK.wait(timeout=max(0.1, deadline - now_ts))

    now_ts = time.time()
    doc = _read_job_queue(use_etag=True)
    jobs = doc.get("jobs") or {}
    if not isinstance(jobs, dict):
        return []
    pending = []
    for k, j in jobs.items():
        if not isinstance(j, dict):
            continue
        if j.get("status") == "pending" and (now_ts - float(j.get("requested_at", 0))) < 90:
            pending.append({"job_key": k, **j})
    return pending


def save_gist_realtime_snapshots(
    snapshots: list[dict[str, Any]],
    completed_job_ids: list[str] | None = None,
) -> tuple[bool, dict[str, Any]]:
    """Save one or more {city, type_filter, fetched_at, cards} bundles (RAM+Disk on VPS, or Secret Gist on Vercel)."""
    now_ts = time.time()
    now_str = _now_vn_str()
    done_ids = set(completed_job_ids or [])

    if _IS_VPS_STATEFUL:
        with _MEM_LOCK:
            doc = _vps_load_snapshot_doc()
            bundles = doc.get("bundles")
            if not isinstance(bundles, dict):
                bundles = {}
            saved_keys: list[str] = []
            for snap in snapshots:
                if not isinstance(snap, dict):
                    continue
                city = str(snap.get("city") or DEFAULT_CITY).upper()
                tf = str(snap.get("type_filter") or DEFAULT_TYPE_FILTER)
                cards = snap.get("cards")
                if not isinstance(cards, dict) or not cards:
                    continue
                k = _gist_snapshot_key(city, tf)
                existing_cards = dict((bundles.get(k) or {}).get("cards") or {})
                existing_cards.update(cards)
                bundles[k] = {
                    "city": city,
                    "type_filter": tf,
                    "fetched_at": snap.get("fetched_at") or now_str,
                    "updated_ts": now_ts,
                    "card_count": len(existing_cards),
                    "cards": existing_cards,
                }
                saved_keys.append(k)
            doc["updated_at"] = now_str
            doc["updated_ts"] = now_ts
            doc["bundles"] = bundles
            ok = _vps_save_snapshot_doc(doc)
            for jk, jv in _MEM_JOBS.items():
                if jv.get("job_id") in done_ids or (jk in saved_keys and jv.get("status") in ("pending", "claimed")):
                    jv["status"] = "done"
                    jv["completed_ts"] = now_ts
            _MEM_LOCK.notify_all()
        return ok, {"saved_keys": saved_keys, "updated_at": now_str, "total_bundles": len(bundles), "storage": "vps_ram_disk"}

    import group_memory

    doc = group_memory._read_json_file(GIST_SNAPSHOT_FILENAME, {}, force=True)
    if not isinstance(doc, dict):
        doc = {}
    bundles = doc.get("bundles")
    if not isinstance(bundles, dict):
        bundles = {}

    saved_keys = []
    for snap in snapshots:
        if not isinstance(snap, dict):
            continue
        city = str(snap.get("city") or DEFAULT_CITY).upper()
        tf = str(snap.get("type_filter") or DEFAULT_TYPE_FILTER)
        cards = snap.get("cards")
        if not isinstance(cards, dict) or not cards:
            continue
        k = _gist_snapshot_key(city, tf)
        existing_cards = dict((bundles.get(k) or {}).get("cards") or {})
        existing_cards.update(cards)
        bundles[k] = {
            "city": city,
            "type_filter": tf,
            "fetched_at": snap.get("fetched_at") or now_str,
            "updated_ts": float(snap.get("updated_ts") or now_ts),
            "card_count": len(existing_cards),
            "cards": existing_cards,
        }
        saved_keys.append(k)

    doc["updated_at"] = now_str
    doc["updated_ts"] = now_ts
    doc["bundles"] = bundles

    patch_payload: dict[str, Any] = {GIST_SNAPSHOT_FILENAME: doc}

    if done_ids or saved_keys:
        qdoc = _read_job_queue(use_etag=False)
        qjobs = qdoc.get("jobs")
        if isinstance(qjobs, dict):
            changed = False
            for jk, jv in qjobs.items():
                if not isinstance(jv, dict):
                    continue
                if jv.get("job_id") in done_ids or (jk in saved_keys and jv.get("status") == "pending"):
                    jv["status"] = "done"
                    jv["completed_ts"] = now_ts
                    changed = True
            if changed:
                qdoc["updated_ts"] = now_ts
                patch_payload[GIST_JOB_QUEUE_FILENAME] = qdoc

    ok = group_memory._patch_gist_files(patch_payload)
    if ok:
        _GIST_ETAG_CACHE["etag"] = None
    return ok, {"saved_keys": saved_keys, "updated_at": now_str, "total_bundles": len(bundles), "storage": "secret_gist"}


def load_gist_realtime_bundle(
    city: str,
    type_filter: str,
    card_ids: tuple[int, ...],
    force_refresh: bool = False,
) -> dict[str, Any] | None:
    """Read latest VPN-synced realtime snapshot (from RAM+Disk on VPS, or Secret Gist on Vercel)."""
    if _IS_VPS_STATEFUL:
        with _MEM_LOCK:
            doc = _vps_load_snapshot_doc()
    else:
        try:
            import group_memory
            if not group_memory._gist_configured():
                return None
            doc = group_memory._read_json_file(GIST_SNAPSHOT_FILENAME, {}, force=force_refresh)
        except Exception as exc:
            print(f"⚠️ Gist realtime snapshot read error: {exc}")
            return None

    if not isinstance(doc, dict):
        return None
    bundles = doc.get("bundles") or {}
    if not isinstance(bundles, dict) or not bundles:
        return None

    city_u = city.upper()
    exact_match = True
    entry = bundles.get(_gist_snapshot_key(city_u, type_filter))
    if not entry:
        exact_match = False
        entry = bundles.get(_gist_snapshot_key(city_u, DEFAULT_TYPE_FILTER))
    if not entry:
        for k, v in bundles.items():
            if k.startswith(f"{city_u}|"):
                entry = v
                break
    if not entry or not isinstance(entry.get("cards"), dict):
        return None

    raw_cards = entry["cards"]
    picked_cards: dict[str, Any] = {}
    picked_sources: dict[str, str] = {}
    for cid in card_ids:
        scid = str(cid)
        if scid in raw_cards and raw_cards[scid]:
            picked_cards[scid] = raw_cards[scid]
            picked_sources[scid] = "VPN On-Demand Sync"

    if not picked_cards:
        return None

    upd_ts = float(entry.get("updated_ts") or doc.get("updated_ts") or 0.0)
    age_sec = max(0.0, time.time() - upd_ts) if upd_ts else 999999.0
    age_min = int(age_sec // 60)
    age_label = "vừa cập nhật" if age_sec < 60 else f"{age_min}p trước"
    return {
        "city": city_u,
        "type_filter": entry.get("type_filter") or type_filter,
        "fetched_at": entry.get("fetched_at") or doc.get("updated_at") or _now_vn_str(),
        "updated_ts": upd_ts,
        "age_sec": age_sec,
        "exact_match": exact_match,
        "elapsed_ms": 0,
        "mode": f"on_demand_vpn ({age_label})",
        "from_cache": False,
        "cards": picked_cards,
        "sources": picked_sources,
        "errors": {},
        "notes": [],
    }


def _resolve_split_vpn_ips() -> list[str]:
    """Resolve IPv4 addresses of internal Ahamove BI endpoints before starting OpenVPN."""
    hosts_raw = os.environ.get("VPS_VPN_SPLIT_HOSTS", "bi.ahamove.com,ws.ahamove.com")
    ips: set[str] = set()
    for h in (x.strip() for x in hosts_raw.split(",") if x.strip()):
        try:
            for info in socket.getaddrinfo(h, 443, socket.AF_INET):
                ips.add(info[4][0])
        except Exception:
            pass
    if not ips:
        ips.add("167.99.28.214")
    return sorted(ips)


@contextmanager
def vps_split_vpn_session(purpose: str = "metabase"):
    """Reusable, thread-safe container-isolated Split-VPN context manager.

    Acquires _VPS_VPN_LOCK, connects OpenVPN with --route-nopull strictly for internal
    Ahamove BI hosts (167.99.28.214), yields True when ready, and ALWAYS terminates
    OpenVPN cleanly in `finally:` so 0 idle VPN sessions remain.
    """
    global _VPS_VPN_ACTIVE
    if not _vps_split_vpn_ready():
        yield False
        return

    ovpn_path = _vps_ovpn_path()
    t0 = time.time()
    with _VPS_VPN_LOCK:
        split_ips = _resolve_split_vpn_ips()
        log_path = f"/tmp/dmai_split_vpn_{os.getpid()}.log"
        try:
            if os.path.exists(log_path):
                os.remove(log_path)
        except Exception:
            pass

        cmd = [
            "openvpn",
            "--config", ovpn_path,
            "--route-nopull",
            "--pull-filter", "ignore", "redirect-gateway",
            "--pull-filter", "ignore", "dhcp-option",
            "--verb", "3",
            "--log", log_path,
        ]
        for ip in split_ips:
            cmd.extend(["--route", ip, "255.255.255.255"])

        proc = None
        connected = False
        try:
            print(f"🔐 VPS Split-VPN starting [{purpose}] (routes={split_ips})...", flush=True)
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            deadline = time.time() + 18.0
            while time.time() < deadline:
                if proc.poll() is not None:
                    break
                if os.path.exists(log_path):
                    try:
                        with open(log_path, "r", encoding="utf-8", errors="ignore") as lf:
                            if "Initialization Sequence Completed" in lf.read():
                                connected = True
                                break
                    except Exception:
                        pass
                time.sleep(0.3)

            if not connected:
                err_tail = ""
                if os.path.exists(log_path):
                    try:
                        with open(log_path, "r", encoding="utf-8", errors="ignore") as lf:
                            err_tail = " | ".join(lf.read().splitlines()[-6:])
                    except Exception:
                        pass
                print(f"⚠️ VPS Split-VPN [{purpose}] failed in {time.time() - t0:.1f}s: {err_tail[:300]}", flush=True)
                yield False
                return

            print(f"🟢 VPS Split-VPN [{purpose}] connected in {time.time() - t0:.1f}s", flush=True)
            _VPS_VPN_ACTIVE = True
            yield True
        finally:
            _VPS_VPN_ACTIVE = False
            if proc is not None:
                try:
                    proc.terminate()
                    proc.wait(timeout=3.5)
                except Exception:
                    try:
                        proc.kill()
                        proc.wait(timeout=2.0)
                    except Exception:
                        pass
            try:
                if os.path.exists(log_path):
                    os.remove(log_path)
            except Exception:
                pass
            print(f"🔓 VPS Split-VPN [{purpose}] disconnected (total={time.time() - t0:.1f}s)", flush=True)


def _fetch_via_vps_split_vpn(
    city: str,
    type_filter: str,
    card_ids: tuple[int, ...],
    force_refresh: bool = False,
) -> dict[str, Any] | None:
    """Connect container-isolated Split-VPN ONLY for bi.ahamove.com, fetch requested cards,
    and terminate OpenVPN immediately in `finally:` so 0 idle VPN sessions remain."""
    global _VPS_VPN_ACTIVE
    if not _vps_split_vpn_ready():
        return None

    ovpn_path = _vps_ovpn_path()
    t0 = time.time()

    with _VPS_VPN_LOCK:
        # Re-check snapshot freshness after acquiring lock (deduplicates concurrent requests)
        if not force_refresh:
            recent = load_gist_realtime_bundle(city, type_filter, card_ids, force_refresh=True)
            if (
                recent is not None
                and recent.get("exact_match", False)
                and len(recent.get("cards") or {}) >= len(card_ids)
                and float(recent.get("age_sec", 999999)) <= ONDEMAND_FRESH_SEC
            ):
                recent["elapsed_ms"] = int((time.time() - t0) * 1000)
                return recent

        split_ips = _resolve_split_vpn_ips()
        log_path = "/tmp/dmai_split_vpn.log"
        try:
            if os.path.exists(log_path):
                os.remove(log_path)
        except Exception:
            pass

        cmd = [
            "openvpn",
            "--config", ovpn_path,
            "--route-nopull",
            "--pull-filter", "ignore", "redirect-gateway",
            "--pull-filter", "ignore", "dhcp-option",
            "--verb", "3",
            "--log", log_path,
        ]
        for ip in split_ips:
            cmd.extend(["--route", ip, "255.255.255.255"])

        proc = None
        cards_out: dict[str, list[dict[str, Any]]] = {}
        sources_out: dict[str, str] = {}
        errors_out: dict[str, str] = {}
        connected = False

        try:
            print(f"🔐 VPS Split-VPN starting for {city} ({len(card_ids)} cards, routes={split_ips})...", flush=True)
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            # Wait up to 18s for OpenVPN Initialization Sequence Completed
            deadline = time.time() + 18.0
            while time.time() < deadline:
                if proc.poll() is not None:
                    break
                if os.path.exists(log_path):
                    try:
                        with open(log_path, "r", encoding="utf-8", errors="ignore") as lf:
                            txt = lf.read()
                        if "Initialization Sequence Completed" in txt:
                            connected = True
                            break
                    except Exception:
                        pass
                time.sleep(0.35)

            if not connected:
                err_tail = ""
                if os.path.exists(log_path):
                    try:
                        with open(log_path, "r", encoding="utf-8", errors="ignore") as lf:
                            err_tail = " | ".join(lf.read().splitlines()[-6:])
                    except Exception:
                        pass
                print(f"⚠️ VPS Split-VPN failed to connect in {time.time() - t0:.1f}s: {err_tail[:300]}", flush=True)
                return None

            print(f"🟢 VPS Split-VPN connected in {time.time() - t0:.1f}s -> fetching {city}...", flush=True)
            _VPS_VPN_ACTIVE = True

            def _fetch_one(cid: int) -> tuple[int, list[dict[str, Any]], str | None]:
                try:
                    return cid, fetch_card_direct(cid, city, type_filter), None
                except Exception as exc:
                    return cid, [], str(exc)

            with ThreadPoolExecutor(max_workers=min(6, len(card_ids))) as pool:
                for cid, rows, err in pool.map(_fetch_one, card_ids):
                    scid = str(cid)
                    if err is None and rows is not None:
                        cards_out[scid] = rows
                        sources_out[scid] = "VPS Split-VPN Direct"
                    else:
                        errors_out[scid] = err or "empty"
                        print(f"⚠️ VPS Split-VPN Card {cid} error: {err}", flush=True)
        finally:
            _VPS_VPN_ACTIVE = False
            if proc is not None:
                try:
                    proc.terminate()
                    proc.wait(timeout=3.5)
                except Exception:
                    try:
                        proc.kill()
                        proc.wait(timeout=2.0)
                    except Exception:
                        pass
            try:
                if os.path.exists(log_path):
                    os.remove(log_path)
            except Exception:
                pass
            print(f"🔓 VPS Split-VPN disconnected (total={time.time() - t0:.1f}s, ok={len(cards_out)}/{len(card_ids)})", flush=True)

    if not cards_out:
        return None

    now_str = _now_vn_str()
    now_ts = time.time()
    save_gist_realtime_snapshots(
        [{
            "city": city.upper(),
            "type_filter": type_filter,
            "fetched_at": now_str,
            "updated_ts": now_ts,
            "cards": cards_out,
        }]
    )
    return {
        "city": city.upper(),
        "type_filter": type_filter,
        "fetched_at": now_str,
        "updated_ts": now_ts,
        "age_sec": 0.0,
        "exact_match": True,
        "elapsed_ms": int((time.time() - t0) * 1000),
        "mode": "vps_split_vpn_live",
        "from_cache": False,
        "cards": cards_out,
        "sources": sources_out,
        "errors": errors_out,
        "notes": [],
    }


# ── MAKE.COM RELAY -> ep.ahamove.com/bi/v1/metabase_card (24/7 ZERO-VPN) ─────
_EP_CARD_PARAM_SPEC: dict[int, tuple[str | None, bool]] = {
    # card_id: (city_param_name_or_None, pass_type_param)
    72103: ("city_id", True),
    72095: ("city_id", False),
    72096: ("city", False),
    72220: ("city", False),
    77533: ("city", False),
    72090: ("city", False),
    72209: ("city", False),
    72094: ("city", False),
    75591: (None, False),
    # Cards currently returning 500 on ep.ahamove.com without extra hidden params:
    74720: ("city", False),
    75589: ("city", True),
    74726: ("city", True),
}
_EP_SKIP_CARDS: set[int] = {74720, 75589, 74726}


def _fetch_via_make_relay(
    city: str,
    type_filter: str,
    card_ids: tuple[int, ...],
    force_refresh: bool = False,
) -> dict[str, Any] | None:
    """Fetch live intraday Metabase cards via Make.com Custom Webhook relay to ep.ahamove.com.
    Zero VPN, zero SSO, works 24/7 autonomously on GCP."""
    relay_url = os.environ.get("MAKE_METABASE_RELAY_URL", "").strip()
    if not relay_url:
        return None

    t0 = time.time()
    city_up = (city or DEFAULT_CITY).upper()
    cards_out: dict[str, list[dict[str, Any]]] = {}
    sources_out: dict[str, str] = {}
    errors_out: dict[str, str] = {}

    target_ids = [cid for cid in card_ids if cid not in _EP_SKIP_CARDS]
    if not target_ids:
        return None

    def _fetch_one(cid: int) -> tuple[int, list[dict[str, Any]], str | None]:
        city_key, use_type = _EP_CARD_PARAM_SPEC.get(cid, ("city", False))
        params: dict[str, str] = {"cardid": str(cid)}
        if city_key:
            params[city_key] = city_up
        if use_type and type_filter:
            params["type"] = type_filter
        inner_qs = urllib.parse.urlencode(params)
        sep = "&" if "?" in relay_url else "?"
        full_url = f"{relay_url}{sep}{urllib.parse.urlencode({'qs': inner_qs})}"
        req = urllib.request.Request(full_url, headers={"User-Agent": "DMAIChat_Bot/3.8"})
        try:
            with urllib.request.urlopen(req, timeout=22) as resp:
                raw = resp.read().decode("utf-8", errors="replace").strip()
                if not raw or raw == "Accepted" or raw.startswith("<"):
                    return cid, [], f"unexpected_body:{raw[:40]}"
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return cid, parsed, None
                if isinstance(parsed, dict) and isinstance(parsed.get("data"), list):
                    return cid, parsed["data"], None
                return cid, [], f"non_list:{str(parsed)[:80]}"
        except Exception as exc:
            return cid, [], str(exc)[:100]

    with ThreadPoolExecutor(max_workers=min(4, len(target_ids))) as pool:
        for cid, rows, err in pool.map(_fetch_one, target_ids):
            scid = str(cid)
            if err is None and rows is not None:
                cards_out[scid] = rows
                sources_out[scid] = "Make EP Relay Live"
            else:
                errors_out[scid] = err or "empty"
                print(f"⚠️ Make EP Relay Card {cid} error: {err}", flush=True)

    if not cards_out:
        return None

    now_str = _now_vn_str()
    now_ts = time.time()
    save_gist_realtime_snapshots(
        [{
            "city": city_up,
            "type_filter": type_filter,
            "fetched_at": now_str,
            "updated_ts": now_ts,
            "cards": cards_out,
            "sources": sources_out,
            "errors": errors_out,
        }]
    )
    print(
        f"🟢 Make EP Relay fetched {city_up} ({len(cards_out)}/{len(target_ids)} cards) in {time.time() - t0:.1f}s",
        flush=True,
    )
    return {
        "city": city_up,
        "type_filter": type_filter,
        "fetched_at": now_str,
        "updated_ts": now_ts,
        "age_sec": 0.0,
        "exact_match": True,
        "elapsed_ms": int((time.time() - t0) * 1000),
        "mode": "make_ep_relay_live",
        "from_cache": False,
        "cards": cards_out,
        "sources": sources_out,
        "errors": errors_out,
        "notes": [],
    }


def fetch_ondemand_via_gist_queue(
    city: str,
    type_filter: str,
    card_ids: tuple[int, ...],
    force_refresh: bool = False,
) -> dict[str, Any] | None:
    """Read VPS/Gist snapshot; if stale (>60s) or missing exact type_filter or force_refresh:
    0) Try Make.com -> ep.ahamove.com relay if configured (24/7 zero-VPN, zero-SSO),
    1) Try self-contained VPS Split-VPN On-Demand if configured,
    2) Otherwise enqueue an on-demand job for external Windows/macOS listener."""
    t0 = time.time()
    existing = load_gist_realtime_bundle(city, type_filter, card_ids, force_refresh=True)

    is_fresh = (
        existing is not None
        and existing.get("exact_match", False)
        and len(existing.get("cards") or {}) >= min(len(card_ids), max(1, len([c for c in card_ids if c not in _EP_SKIP_CARDS])))
        and float(existing.get("age_sec", 999999)) <= ONDEMAND_FRESH_SEC
    )
    if is_fresh and not force_refresh:
        existing["elapsed_ms"] = int((time.time() - t0) * 1000)
        return existing

    # Tier 0A: Make.com -> ep.ahamove.com Relay (24/7 zero-VPN, zero-SSO)
    if os.environ.get("MAKE_METABASE_RELAY_URL", "").strip():
        live_make = _fetch_via_make_relay(city, type_filter, card_ids, force_refresh=force_refresh)
        if live_make and live_make.get("cards"):
            return live_make

    # Tier 0B: Container-isolated VPS Split-VPN On-Demand (autonomous 24/7)
    if _vps_split_vpn_ready():
        live_vps = _fetch_via_vps_split_vpn(city, type_filter, card_ids, force_refresh=force_refresh)
        if live_vps and live_vps.get("cards"):
            return live_vps

    # Enqueue on-demand job so the VPN machine fetches ONLY what was just asked
    job_id, req_ts = enqueue_ondemand_job(city, type_filter, card_ids)
    if job_id:
        deadline = time.time() + ONDEMAND_WAIT_TIMEOUT_SEC
        if _IS_VPS_STATEFUL:
            # Instant Condition-Variable wait (<10ms latency after VPN listener pushes!)
            job_key = _gist_snapshot_key(city, type_filter)
            job_done = False
            with _MEM_LOCK:
                while time.time() < deadline:
                    j = _MEM_JOBS.get(job_key) or {}
                    if j.get("job_id") == job_id and j.get("status") == "done":
                        job_done = True
                        break
                    _MEM_LOCK.wait(timeout=max(0.1, deadline - time.time()))
            fresh = load_gist_realtime_bundle(city, type_filter, card_ids, force_refresh=True)
            if fresh and fresh.get("cards") and (job_done or (fresh.get("exact_match") and float(fresh.get("updated_ts", 0)) >= req_ts)):
                fresh["elapsed_ms"] = int((time.time() - t0) * 1000)
                fresh["mode"] = "on_demand_vps_live"
                return fresh
        else:
            while time.time() < deadline:
                time.sleep(ONDEMAND_POLL_INTERVAL_SEC)
                qdoc = _read_job_queue(use_etag=False)
                qjob = (qdoc.get("jobs") or {}).get(_gist_snapshot_key(city, type_filter)) or {}
                if qjob.get("job_id") == job_id and qjob.get("status") == "done":
                    fresh = load_gist_realtime_bundle(city, type_filter, card_ids, force_refresh=True)
                    if fresh and fresh.get("cards"):
                        fresh["elapsed_ms"] = int((time.time() - t0) * 1000)
                        fresh["mode"] = "on_demand_live"
                        return fresh
                    break
                cand = load_gist_realtime_bundle(city, type_filter, card_ids, force_refresh=True)
                if cand and cand.get("exact_match") and float(cand.get("updated_ts", 0)) >= req_ts:
                    cand["elapsed_ms"] = int((time.time() - t0) * 1000)
                    cand["mode"] = "on_demand_live"
                    return cand

    # Fallback gracefully to existing snapshot with clear offline note
    if existing and existing.get("cards"):
        existing["elapsed_ms"] = int((time.time() - t0) * 1000)
        age_m = int(float(existing.get("age_sec", 0)) // 60)
        existing["mode"] = f"offline_cache ({age_m}p trước — máy VPN chưa phản hồi)"
        return existing
    return None


def get_gist_snapshot_summary() -> dict[str, Any]:
    """Return compact metadata of the current realtime snapshot (VPS RAM+Disk or Secret Gist)."""
    if _IS_VPS_STATEFUL:
        with _MEM_LOCK:
            doc = _vps_load_snapshot_doc()
        bundles = doc.get("bundles") or {}
        return {
            "configured": True,
            "storage": "vps_ram_disk",
            "updated_at": doc.get("updated_at"),
            "keys": {k: {"fetched_at": v.get("fetched_at"), "cards": len(v.get("cards") or {})} for k, v in bundles.items()},
        }
    try:
        import group_memory
        if not group_memory._gist_configured():
            return {"configured": False}
        doc = group_memory._read_json_file(GIST_SNAPSHOT_FILENAME, {}, force=True)
        bundles = (doc.get("bundles") or {}) if isinstance(doc, dict) else {}
        return {
            "configured": True,
            "storage": "secret_gist",
            "updated_at": doc.get("updated_at") if isinstance(doc, dict) else None,
            "keys": {k: {"fetched_at": v.get("fetched_at"), "cards": len(v.get("cards") or {})} for k, v in bundles.items()},
        }
    except Exception as exc:
        return {"configured": False, "error": str(exc)[:120]}


# ── UNIFIED HYBRID ORCHESTRATOR ───────────────────────────────────────────────
def fetch_realtime_bundle(
    city: str = DEFAULT_CITY,
    type_filter: str = DEFAULT_TYPE_FILTER,
    card_ids: tuple[int, ...] = ALL_CARD_IDS,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Fetch requested realtime cards using 3-tier Hybrid mode:
    Tier 1: Direct Metabase API (when reachable / inside VPN)
    Tier 2: Secret Gist Live Snapshot (pushed from VPN-connected sync worker, <0.5s)
    Tier 3: ws.ahamove.com export_to_gs + Google Sheet CSV fallback
    """
    city = city.upper()
    cache_key = f"dmai_rt_bundle_{city}_{_norm_key(type_filter)}_{'_'.join(map(str, card_ids))}.json"
    if not force_refresh:
        cached = _cache_read(cache_key, REALTIME_CACHE_TTL_SEC)
        if isinstance(cached, dict) and cached.get("cards"):
            cached["from_cache"] = True
            return cached

    t0 = time.time()
    cards_data: dict[int, list[dict[str, Any]]] = {}
    sources: dict[int, str] = {}
    errors: dict[int, str] = {}
    mode_used = "unconfigured"

    # Tier 1: Direct Metabase API (parallel, skipped immediately if mode=gist/sheet or VPN-blocked cached)
    direct_headers = _get_direct_auth_headers(force_relogin=False)
    if direct_headers:
        mode_used = "direct_api"

        def _fetch_one_direct(cid: int) -> tuple[int, list[dict[str, Any]], str | None]:
            try:
                rows = fetch_card_direct(cid, city, type_filter)
                return cid, rows, None
            except Exception as exc:
                return cid, [], str(exc)

        # Cap concurrency to 6 workers (safe for Postgres DB #65 with auto-retry on 500, fast within Vercel 60s limit)
        with ThreadPoolExecutor(max_workers=min(6, len(card_ids))) as pool:
            for cid, rows, err in pool.map(_fetch_one_direct, card_ids):
                if err is None:
                    cards_data[cid] = rows
                    sources[cid] = "Metabase Direct API"
                else:
                    errors[cid] = err
                    print(f"⚠️ Direct API Card {cid} error: {err}")

        # If ALL direct calls failed due to VPN/firewall/HTML SSO gate, cache block flag so next queries hit Gist in <0.5s
        if not cards_data and errors:
            sample = next(iter(errors.values())).lower()
            if any(k in sample for k in ("403", "html login", "timed out", "timeout", "refused", "unreachable")):
                _cache_write("dmai_mb_vpn_blocked.json", {"reason": sample[:100]})

    # Tier 2: Secret Gist On-Demand Queue + Snapshot (only queries Metabase via VPN listener when asked!)
    if not cards_data:
        gist_bundle = fetch_ondemand_via_gist_queue(city, type_filter, card_ids, force_refresh=force_refresh)
        if gist_bundle and gist_bundle.get("cards"):
            _cache_write(cache_key, gist_bundle)
            return gist_bundle

    # Tier 3: Fallback to export_to_gs + Google Sheet only if NOT in VPS/Gist forced mode
    forced_mode = os.environ.get("REALTIME_TRANSPORT_MODE", "auto").strip().lower()
    missing_ids = tuple(cid for cid in card_ids if cid not in cards_data)
    fallback_notes: list[str] = []
    if missing_ids and forced_mode != "gist":
        fb_data, fb_src, fb_notes = fetch_cards_via_sheet_fallback(
            missing_ids, city, type_filter, force_refresh=force_refresh
        )
        for cid, rows in fb_data.items():
            cards_data[cid] = rows
            sources[cid] = fb_src[cid]
            errors.pop(cid, None)
        fallback_notes.extend(fb_notes)
        if fb_data:
            mode_used = "hybrid" if mode_used == "direct_api" else "sheet_fallback"
    elif missing_ids and forced_mode == "gist":
        fallback_notes.append(f"Máy VPN chưa trả kết quả trong {ONDEMAND_WAIT_TIMEOUT_SEC}s (kiểm tra DMAI_Realtime_VPN_Listener / VPN công ty).")

    bundle = {
        "city": city,
        "type_filter": type_filter,
        "fetched_at": _now_vn_str(),
        "elapsed_ms": int((time.time() - t0) * 1000),
        "mode": mode_used,
        "from_cache": False,
        "cards": {str(k): v for k, v in cards_data.items()},
        "sources": {str(k): v for k, v in sources.items()},
        "errors": {str(k): v for k, v in errors.items()},
        "notes": fallback_notes,
    }
    if cards_data:
        _cache_write(cache_key, bundle)
    return bundle


# ── SCHEMA-RESILIENT PARSERS FOR EACH OF THE 7 CARDS ──────────────────────────
def _extract_period_label(row: dict[str, Any], cols: list[str]) -> str:
    p_col = _find_col(cols, exact=("period", "day_type", "date_type", "label", "compare", "category", "date", "time_period"), contains=("period", "day_type", "label", "date"))
    return str(row.get(p_col, "")).strip().lower() if p_col else ""


def _classify_period(label: str) -> str | None:
    l = label.lower()
    if any(k in l for k in ("today", "hôm nay", "hom nay", "current", "now", "t0", "d0")):
        return "today"
    if any(k in l for k in ("yesterday", "prev", "previous", "hôm qua", "hom qua", "d-1", "d_1", "last_day", "last day")):
        return "prev"
    if any(k in l for k in ("last_week", "last week", "week", "w-1", "w_1", "tuần trước", "tuan truoc", "d-7", "d_7", "lw", "wow")):
        return "lw"
    return None


def parse_card_72103(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """72103: Current Active (Today vs Prev Day)."""
    if not rows:
        return {}
    cols = list(rows[0].keys())
    today_val = prev_val = lw_val = pct_val = None

    # Wide format (single/aggregated row with today & prev columns)
    c_today = _find_col(cols, exact=("today", "current_active", "today_active", "active_today"), contains=("today", "current"))
    c_prev = _find_col(cols, exact=("prev_day", "previous_day", "yesterday", "prev_active", "yesterday_active"), contains=("prev", "yesterday", "d_1", "d1"))
    c_lw = _find_col(cols, exact=("last_week", "lw", "same_day_last_week"), contains=("last_week", "week", "d_7", "lw"))
    c_pct = _find_col(cols, exact=("dod", "pct_change", "growth", "diff_pct", "change"), contains=("pct", "dod", "growth", "ratio"))

    if c_today and c_prev:
        today_val = sum(_to_float(r.get(c_today)) or 0.0 for r in rows)
        prev_val = sum(_to_float(r.get(c_prev)) or 0.0 for r in rows)
        if c_lw:
            lw_val = sum(_to_float(r.get(c_lw)) or 0.0 for r in rows)
        if c_pct and len(rows) == 1:
            pct_val = _to_pct(rows[0].get(c_pct))
    else:
        # Long format (rows labeled Today / Yesterday / Last Week)
        v_col = _find_col(cols, exact=("active", "active_driver", "total_active", "drivers", "count", "value"), contains=("active", "driver", "cnt", "count", "val"))
        if v_col:
            buckets: dict[str, float] = {}
            dated_vals: list[tuple[str, float]] = []
            for r in rows:
                lbl = _extract_period_label(r, cols)
                val = _to_float(r.get(v_col))
                if val is None:
                    continue
                cls = _classify_period(lbl)
                if cls:
                    buckets[cls] = buckets.get(cls, 0.0) + val
                elif re.match(r"20\d{2}-\d{2}-\d{2}", lbl):
                    dated_vals.append((lbl[:10], val))
            today_val = buckets.get("today")
            prev_val = buckets.get("prev")
            lw_val = buckets.get("lw")
            if today_val is None and dated_vals:
                dated_vals.sort(key=lambda x: x[0])
                today_val = dated_vals[-1][1]
                if len(dated_vals) >= 2:
                    prev_val = dated_vals[-2][1]
                if len(dated_vals) >= 3:
                    lw_val = dated_vals[0][1]
        elif len(rows) == 1:
            # Fallback: pick first 2 numeric columns
            nums = [(_to_float(rows[0].get(c)), c) for c in cols]
            nums = [(v, c) for v, c in nums if v is not None]
            if nums:
                today_val = nums[0][0]
            if len(nums) >= 2:
                prev_val = nums[1][0]

    return {
        "today": int(round(today_val)) if today_val is not None else None,
        "prev": int(round(prev_val)) if prev_val is not None else None,
        "lw": int(round(lw_val)) if lw_val is not None else None,
        "dod_pct": pct_val,
        "raw_sample": rows[:4],
    }


def parse_card_74720(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """74720: Online / Busy / Open App (= Online + Busy) + Enabled 1h/2h/4h + segment breakdown.

    Verified schema: ['segment_view', 'open_app', 'online', 'busy', 'enable_1h', 'enable_2h', 'enable_4h']
    with a 'Total' summary row plus NIM / NLM / OLD / Return breakdown rows (must NOT double-count).
    """
    if not rows:
        return {}
    cols = list(rows[0].keys())
    c_seg = _find_col(cols, exact=("segment_view", "segment", "tag"), contains=("segment", "tag"))
    c_online = _find_col(cols, exact=("online", "online_driver", "online_drivers"), contains=("online",), exclude=("hour", "rate"))
    c_busy = _find_col(cols, exact=("busy", "busy_driver", "busy_drivers"), contains=("busy",), exclude=("rate", "pct", "hour"))
    c_open = _find_col(cols, exact=("open_app", "openapp", "realtime_active", "total", "total_open_app"), contains=("open_app", "openapp", "realtime_active", "total_active"))
    c_1h = _find_col(cols, exact=("enable_1h", "1h", "enabled_1h", "active_1h", "svc_1h"), contains=("1h",))
    c_2h = _find_col(cols, exact=("enable_2h", "2h", "enabled_2h", "active_2h", "svc_2h"), contains=("2h",))
    c_4h = _find_col(cols, exact=("enable_4h", "4h", "enabled_4h", "active_4h", "svc_4h"), contains=("4h",))

    online = busy = open_app = s1h = s2h = s4h = None
    segments: list[dict[str, Any]] = []

    if c_online or c_busy or c_open:
        total_rows = [r for r in rows if c_seg and str(r.get(c_seg, "")).strip().lower() in ("total", "all", "tổng")]
        non_total_rows = [r for r in rows if not (c_seg and str(r.get(c_seg, "")).strip().lower() in ("total", "all", "tổng"))]
        target_rows = total_rows if total_rows else rows

        if c_online:
            online = int(round(sum(_to_float(r.get(c_online)) or 0.0 for r in target_rows)))
        if c_busy:
            busy = int(round(sum(_to_float(r.get(c_busy)) or 0.0 for r in target_rows)))
        if c_open:
            open_app = int(round(sum(_to_float(r.get(c_open)) or 0.0 for r in target_rows)))
        if c_1h:
            s1h = int(round(sum(_to_float(r.get(c_1h)) or 0.0 for r in target_rows)))
        if c_2h:
            s2h = int(round(sum(_to_float(r.get(c_2h)) or 0.0 for r in target_rows)))
        if c_4h:
            s4h = int(round(sum(_to_float(r.get(c_4h)) or 0.0 for r in target_rows)))

        if c_seg and non_total_rows:
            for r in non_total_rows:
                seg_name = str(r.get(c_seg, "")).strip()
                if not seg_name:
                    continue
                segments.append({
                    "segment": seg_name,
                    "open_app": _to_int(r.get(c_open)) if c_open else (_to_int(r.get(c_online)) + _to_int(r.get(c_busy))),
                    "online": _to_int(r.get(c_online)) if c_online else 0,
                    "busy": _to_int(r.get(c_busy)) if c_busy else 0,
                    "enable_1h": _to_int(r.get(c_1h)) if c_1h else 0,
                    "enable_2h": _to_int(r.get(c_2h)) if c_2h else 0,
                    "enable_4h": _to_int(r.get(c_4h)) if c_4h else 0,
                })
            segments.sort(key=lambda x: -x["open_app"])
    else:
        # Long format: status/service column + count column
        k_col = _find_col(cols, exact=("status", "driver_status", "service", "service_type", "type", "state", "metric", "name"), contains=("status", "state", "service", "type", "metric", "group"))
        v_col = _find_col(cols, exact=("count", "drivers", "total", "active", "driver_count", "value"), contains=("count", "driver", "total", "active", "val", "num"))
        if k_col and v_col:
            for r in rows:
                k = str(r.get(k_col, "")).strip().lower()
                v = _to_int(r.get(v_col))
                if "online" in k:
                    online = (online or 0) + v
                elif "busy" in k:
                    busy = (busy or 0) + v
                elif "open" in k or "total" in k:
                    open_app = (open_app or 0) + v
                if "1h" in k:
                    s1h = (s1h or 0) + v
                if "2h" in k:
                    s2h = (s2h or 0) + v
                if "4h" in k:
                    s4h = (s4h or 0) + v

    if open_app is None and (online is not None or busy is not None):
        open_app = (online or 0) + (busy or 0)

    busy_ratio = (busy / open_app * 100.0) if (busy is not None and open_app) else None
    return {
        "online": online,
        "busy": busy,
        "open_app": open_app,
        "busy_ratio": busy_ratio,
        "enabled_1h": s1h,
        "enabled_2h": s2h,
        "enabled_4h": s4h,
        "segments": segments,
        "raw_sample": rows[:8],
    }


def _clean_time_label(raw: Any, is_10m: bool) -> tuple[str, int]:
    """Normalize labels like '12h12:10' -> ('12:10', 730) or 11 -> ('11:00', 660) for sorting/filtering."""
    s = str(raw).strip()
    m_hm = re.search(r"(\d{1,2}):(\d{2})", s)
    if m_hm:
        hh, mm = int(m_hm.group(1)), int(m_hm.group(2))
        return f"{hh:02d}:{mm:02d}", hh * 60 + mm
    if s.isdigit():
        hh = int(s)
        return (f"{hh:02d}:00", hh * 60) if not is_10m else (s, hh * 60)
    return s, -1


def _parse_block_series(rows: list[dict[str, Any]], is_10m: bool = False) -> dict[str, Any]:
    """Generic parser for Block Hour (72095 Supply / 72094 Volume) & 10-Min Block (75589 Supply / 75591 Volume).

    Verified schemas:
      - 72094: ['period', 'hour', 'total_requested']
      - 72095: ['hour', 'period', 'active_driver']
      - 75591: ['hour', 'time_block', 'period', 'total_requested']
      - 75589: ['hour', 'time_block', 'period', 'active_driver']
    """
    if not rows:
        return {}
    cols = list(rows[0].keys())
    if is_10m:
        t_col = _find_col(
            cols,
            exact=("time_block", "block_10m", "minute_block", "block", "slot", "time", "hour"),
            contains=("time_block", "block", "minute", "slot", "time"),
        )
    else:
        t_col = _find_col(
            cols,
            exact=("hour", "block_hour", "hour_of_day", "time_block", "block", "time"),
            contains=("hour", "block", "time"),
        )
    if not t_col:
        t_col = cols[0]

    c_today = _find_col(cols, exact=("today", "current", "today_active", "active_today", "today_volume", "today_order", "today_orders"), contains=("today", "current", "d0"))
    c_prev = _find_col(cols, exact=("yesterday", "prev_day", "previous_day", "d_1", "prev"), contains=("yesterday", "prev", "d_1", "last_day"))
    c_lw = _find_col(cols, exact=("last_week", "lw", "same_day_last_week", "w_1", "d_7"), contains=("last_week", "week", "lw", "d_7", "w_1"))

    points: list[dict[str, Any]] = []
    if c_today:
        for r in rows:
            lbl, mins = _clean_time_label(r.get(t_col, ""), is_10m)
            if not lbl:
                continue
            points.append({
                "block": lbl,
                "mins": mins,
                "today": _to_float(r.get(c_today)),
                "prev": _to_float(r.get(c_prev)) if c_prev else None,
                "lw": _to_float(r.get(c_lw)) if c_lw else None,
            })
    else:
        # Long format: (block, period_label, value)
        p_col = _find_col(cols, exact=("period", "day_type", "date_type", "date", "label", "series"), contains=("period", "day", "date", "label", "series"), exclude=("block", "hour", "minute"))
        v_col = _find_col(
            cols,
            exact=("active", "active_driver", "total_active", "drivers", "volume", "orders", "total_order", "total_orders", "request", "requested", "total_requested", "count", "value"),
            contains=("active", "driver", "volume", "order", "request", "count", "cnt", "val"),
        )
        if p_col and v_col:
            by_block: dict[str, dict[str, Any]] = {}
            all_p = sorted({str(r.get(p_col, "")).strip()[:10] for r in rows if re.match(r"20\d{2}-\d{2}-\d{2}", str(r.get(p_col, "")).strip())})
            date_role = {}
            if all_p:
                date_role[all_p[-1]] = "today"
                if len(all_p) >= 2:
                    date_role[all_p[-2]] = "prev"
                if len(all_p) >= 3:
                    date_role[all_p[0]] = "lw"

            for r in rows:
                lbl, mins = _clean_time_label(r.get(t_col, ""), is_10m)
                if not lbl:
                    continue
                p_raw = str(r.get(p_col, "")).strip()
                role = _classify_period(p_raw) or date_role.get(p_raw[:10])
                val = _to_float(r.get(v_col))
                if not role or val is None:
                    continue
                if lbl not in by_block:
                    by_block[lbl] = {"block": lbl, "mins": mins, "today": None, "prev": None, "lw": None}
                by_block[lbl][role] = (by_block[lbl][role] or 0.0) + val
            points = list(by_block.values())

    # Sort chronologically if minutes parsed cleanly
    if points and all(p.get("mins", -1) >= 0 for p in points):
        points.sort(key=lambda x: x["mins"])

    # Filter out future scheduled-order hours/blocks (> current VN time)
    now = _now_vn()
    now_mins = now.hour * 60 + now.minute
    cur_slot_mins = (now.hour * 60 + (now.minute // 10) * 10) if is_10m else (now.hour * 60)

    valid_today = [
        p for p in points
        if p.get("today") is not None and p["today"] > 0 and (p.get("mins", -1) < 0 or p["mins"] <= now_mins)
    ]
    if not valid_today:
        valid_today = [p for p in points if p.get("today") is not None and p["today"] > 0]

    # Separate completed blocks vs currently-in-progress partial block for fair DoD/WoW comparison
    completed = [p for p in valid_today if p.get("mins", -1) < 0 or p["mins"] < cur_slot_mins]
    in_progress = next((p for p in valid_today if p.get("mins") == cur_slot_mins), None)

    latest = completed[-1] if completed else (valid_today[-1] if valid_today else (points[-1] if points else None))
    recent = completed[-6:] if completed else (valid_today[-6:] if valid_today else points[-6:])

    momentum = None
    if len(completed) >= 2:
        p_cur = completed[-1]["today"]
        p_prev_slot = completed[-2]["today"]
        if p_prev_slot:
            momentum = (p_cur - p_prev_slot) / p_prev_slot * 100.0
    elif len(valid_today) >= 2:
        p_cur = valid_today[-1]["today"]
        p_prev_slot = valid_today[-2]["today"]
        if p_prev_slot:
            momentum = (p_cur - p_prev_slot) / p_prev_slot * 100.0

    return {
        "latest": latest,
        "in_progress": in_progress,
        "recent": recent,
        "momentum_pct": momentum,
        "total_points": len(points),
    }


def parse_card_72096(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """72096: Busy Rate by District (Old districts, Alert > 91%).

    Verified schema: ['district', 'BUSY', 'ONLINE', 'busy_rate']
    """
    if not rows:
        return {}
    cols = list(rows[0].keys())
    d_col = _find_col(cols, exact=("district", "district_name", "old_district", "quan", "area", "ward"), contains=("district", "quan", "area", "zone", "name"))
    r_col = _find_col(cols, exact=("busy_rate", "busy_pct", "rate", "busy_ratio"), contains=("busy_rate", "busy_pct", "rate", "ratio", "pct"))
    b_col = _find_col(cols, exact=("busy", "busy_driver", "busy_drivers"), contains=("busy",), exclude=("rate", "pct", "ratio"))
    o_col = _find_col(cols, exact=("online", "online_driver", "online_drivers"), contains=("online",), exclude=("rate", "pct", "ratio"))
    t_col = _find_col(cols, exact=("total_active", "active", "total_driver", "open_app", "total"), contains=("total", "active", "open_app", "driver"), exclude=("busy", "online"))

    if not d_col:
        d_col = cols[0]

    districts: list[dict[str, Any]] = []
    for r in rows:
        d_name = str(r.get(d_col, "")).strip()
        if not d_name:
            continue
        busy_cnt = _to_int(r.get(b_col)) if b_col else None
        online_cnt = _to_int(r.get(o_col)) if o_col else None
        tot_cnt = _to_int(r.get(t_col)) if t_col else ((busy_cnt or 0) + (online_cnt or 0) if (busy_cnt is not None and online_cnt is not None) else None)
        rate = _to_pct(r.get(r_col)) if r_col else None
        if rate is None and busy_cnt is not None and tot_cnt:
            rate = busy_cnt / tot_cnt * 100.0
        if rate is None:
            continue
        districts.append({
            "district": d_name,
            "busy_rate": round(rate, 2),
            "busy": busy_cnt,
            "online": online_cnt,
            "total": tot_cnt,
            "alert": rate > BUSY_ALERT_THRESHOLD,
            "warn": BUSY_WARN_THRESHOLD <= rate <= BUSY_ALERT_THRESHOLD,
        })

    districts.sort(key=lambda x: -x["busy_rate"])
    hot = [d for d in districts if d["alert"]]
    warn = [d for d in districts if d["warn"]]
    cool = [d for d in districts if not d["alert"] and not d["warn"]]
    return {
        "districts": districts,
        "hot_over_91": hot,
        "warn_85_91": warn,
        "ok_under_85": cool,
        "total_districts": len(districts),
    }


def parse_card_72220(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """72220: Overall Busy Rate. Verified schema: ['?column?'] (ratio 0..1)."""
    if not rows:
        return {}
    cols = list(rows[0].keys())
    r_col = _find_col(cols, exact=("busy_rate", "busy_pct", "rate", "overall_busy_rate"), contains=("busy", "rate", "pct", "ratio"))
    b_col = _find_col(cols, exact=("busy", "busy_driver", "busy_drivers"), contains=("busy",), exclude=("rate", "pct", "ratio"))
    t_col = _find_col(cols, exact=("total_active", "active", "open_app", "total"), contains=("total", "active", "open_app", "driver"), exclude=("busy",))

    rate = None
    if r_col:
        vals = [_to_pct(r.get(r_col)) for r in rows]
        vals = [v for v in vals if v is not None]
        if vals:
            rate = vals[-1]
    elif b_col and t_col:
        b_sum = sum(_to_float(r.get(b_col)) or 0.0 for r in rows)
        t_sum = sum(_to_float(r.get(t_col)) or 0.0 for r in rows)
        if t_sum:
            rate = b_sum / t_sum * 100.0
    elif len(rows) >= 1:
        for c in cols:
            v = _to_pct(rows[-1].get(c))
            if v is not None and 0 <= v <= 100:
                rate = v
                break

    return {
        "busy_rate": round(rate, 2) if rate is not None else None,
        "alert": (rate > BUSY_ALERT_THRESHOLD) if rate is not None else False,
        "raw_sample": rows[-3:],
    }


def parse_card_77533(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """77533: Active, Productivity (prod), Capacity (Today vs Yesterday vs Same Weekday Last Week).

    Verified schema: ['sort_order', 'metric', 'today', 'yesterday', 'lastweek']
      - Section '1. Active'   (sort_order 1->2): NIM, NLM, Return, FT, PT, Other(EXP), Total
      - Section '2. Prod'     (sort_order 3->4): NIM, NLM, Return, FT, PT, Other(EXP), Total
      - Section '3. Capacity' (sort_order 5->6): NIM, NLM, Return, FT, PT, Other(EXP), Total
    """
    if not rows:
        return {}
    cols = list(rows[0].keys())
    out: dict[str, dict[str, float | None]] = {
        "today": {"active": None, "prod": None, "capacity": None},
        "prev": {"active": None, "prod": None, "capacity": None},
        "lw": {"active": None, "prod": None, "capacity": None},
    }
    by_segment: dict[str, dict[str, dict[str, float | None]]] = {"active": {}, "prod": {}, "capacity": {}}

    c_metric = _find_col(cols, exact=("metric", "name", "segment"), contains=("metric",))
    c_today = _find_col(cols, exact=("today",), contains=("today",))
    c_prev = _find_col(cols, exact=("yesterday", "prev_day"), contains=("yesterday", "prev"))
    c_lw = _find_col(cols, exact=("lastweek", "last_week", "lw"), contains=("lastweek", "last_week", "week"))

    if c_metric and c_today:
        cur_section: str | None = None
        for r in rows:
            m_raw = str(r.get(c_metric, "")).strip()
            m_low = m_raw.lower()
            t_v = _to_float(r.get(c_today))
            p_v = _to_float(r.get(c_prev)) if c_prev else None
            lw_v = _to_float(r.get(c_lw)) if c_lw else None

            if t_v is None and p_v is None and lw_v is None:
                if "active" in m_low:
                    cur_section = "active"
                elif "prod" in m_low:
                    cur_section = "prod"
                elif "cap" in m_low:
                    cur_section = "capacity"
                continue

            if not cur_section:
                so = _to_int(r.get("sort_order"))
                if so in (1, 2):
                    cur_section = "active"
                elif so in (3, 4):
                    cur_section = "prod"
                elif so in (5, 6):
                    cur_section = "capacity"

            if not cur_section:
                continue

            if m_low == "total":
                out["today"][cur_section] = t_v
                out["prev"][cur_section] = p_v
                out["lw"][cur_section] = lw_v
            else:
                by_segment[cur_section][m_raw] = {"today": t_v, "prev": p_v, "lw": lw_v}
    else:
        # Fallback for long format (one row per period)
        c_act = _find_col(cols, exact=("active", "active_driver", "active_drivers", "total_active"), contains=("active", "driver"), exclude=("rate", "pct"))
        c_prd = _find_col(cols, exact=("prod", "productivity", "avg_prod"), contains=("prod",))
        c_cap = _find_col(cols, exact=("capacity", "cap", "total_capacity"), contains=("cap",))
        p_col = _find_col(cols, exact=("period", "day_type", "date_type", "label", "date", "timeframe"), contains=("period", "day", "date", "label", "type"))
        for r in rows:
            p_raw = str(r.get(p_col, "")).strip() if p_col else ""
            role = _classify_period(p_raw)
            if not role:
                continue
            if c_act and _to_float(r.get(c_act)) is not None:
                out[role]["active"] = _to_float(r.get(c_act))
            if c_prd and _to_float(r.get(c_prd)) is not None:
                out[role]["prod"] = _to_float(r.get(c_prd))
            if c_cap and _to_float(r.get(c_cap)) is not None:
                out[role]["capacity"] = _to_float(r.get(c_cap))

    return {
        "periods": out,
        "by_segment": by_segment,
        "raw_sample": rows[:24],
    }


def parse_card_72090(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """72090: Current Volume / Total Orders Created Today to-date vs Previous Day."""
    if not rows:
        return {}
    cols = list(rows[0].keys())
    today_val = prev_val = lw_val = pct_val = None

    c_today = _find_col(cols, exact=("today", "current_volume", "today_volume", "today_order", "today_orders", "current_order", "current_orders"), contains=("today", "current"))
    c_prev = _find_col(cols, exact=("prev_day", "previous_day", "yesterday", "prev_volume", "prev_order", "yesterday_orders"), contains=("prev", "yesterday", "d_1", "d1"))
    c_lw = _find_col(cols, exact=("last_week", "lw", "same_day_last_week"), contains=("last_week", "week", "d_7", "lw"))
    c_pct = _find_col(cols, exact=("dod", "pct_change", "growth", "diff_pct", "change"), contains=("pct", "dod", "growth", "ratio"))

    if c_today and c_prev:
        today_val = sum(_to_float(r.get(c_today)) or 0.0 for r in rows)
        prev_val = sum(_to_float(r.get(c_prev)) or 0.0 for r in rows)
        if c_lw:
            lw_val = sum(_to_float(r.get(c_lw)) or 0.0 for r in rows)
        if c_pct and len(rows) == 1:
            pct_val = _to_pct(rows[0].get(c_pct))
    else:
        v_col = _find_col(
            cols,
            exact=("volume", "orders", "total_order", "total_orders", "request", "requested", "order_count", "count", "value"),
            contains=("volume", "order", "request", "cnt", "count", "val"),
        )
        if v_col:
            buckets: dict[str, float] = {}
            dated_vals: list[tuple[str, float]] = []
            for r in rows:
                lbl = _extract_period_label(r, cols)
                val = _to_float(r.get(v_col))
                if val is None:
                    continue
                cls = _classify_period(lbl)
                if cls:
                    buckets[cls] = buckets.get(cls, 0.0) + val
                elif re.match(r"20\d{2}-\d{2}-\d{2}", lbl):
                    dated_vals.append((lbl[:10], val))
            today_val = buckets.get("today")
            prev_val = buckets.get("prev")
            lw_val = buckets.get("lw")
            if today_val is None and dated_vals:
                dated_vals.sort(key=lambda x: x[0])
                today_val = dated_vals[-1][1]
                if len(dated_vals) >= 2:
                    prev_val = dated_vals[-2][1]
                if len(dated_vals) >= 3:
                    lw_val = dated_vals[0][1]
        elif len(rows) == 1:
            nums = [(_to_float(rows[0].get(c)), c) for c in cols]
            nums = [(v, c) for v, c in nums if v is not None]
            if nums:
                today_val = nums[0][0]
            if len(nums) >= 2:
                prev_val = nums[1][0]

    return {
        "today": int(round(today_val)) if today_val is not None else None,
        "prev": int(round(prev_val)) if prev_val is not None else None,
        "lw": int(round(lw_val)) if lw_val is not None else None,
        "dod_pct": pct_val,
        "raw_sample": rows[:4],
    }


def parse_card_72209(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """72209: Assigning (Pending) Orders Distributed by Service (service_id).

    Verified schema: ['service_id', 'distance', 'assigning', 'avg_wait_time']
    """
    if not rows:
        return {}
    cols = list(rows[0].keys())
    s_col = _find_col(cols, exact=("service_id", "service", "service_type", "service_name", "name"), contains=("service", "svc", "type", "name"))
    v_col = _find_col(
        cols,
        exact=("assigning", "assigning_orders", "assigning_order", "total_assigning", "orders", "order_count", "count", "total", "cnt"),
        contains=("assign", "order", "cnt", "count", "total", "num", "val"),
        exclude=("pct", "ratio", "rate", "share", "wait", "time", "dist"),
    )
    w_col = _find_col(cols, exact=("avg_wait_time", "wait_time", "avg_wait"), contains=("wait",))
    d_col = _find_col(cols, exact=("distance", "avg_distance"), contains=("dist",))
    if not s_col:
        s_col = cols[0]

    by_svc: dict[str, dict[str, Any]] = {}
    for r in rows:
        svc = str(r.get(s_col, "")).strip()
        if not svc:
            continue
        cnt = _to_int(r.get(v_col)) if v_col else 0
        wait = _to_float(r.get(w_col)) if w_col else None
        dist = str(r.get(d_col, "")).strip() if d_col and r.get(d_col) is not None else ""
        if svc not in by_svc:
            by_svc[svc] = {"service_id": svc, "assigning": cnt, "avg_wait_time": wait, "distance": dist}
        else:
            by_svc[svc]["assigning"] += cnt

    items = list(by_svc.values())
    items.sort(key=lambda x: -x["assigning"])
    total = sum(x["assigning"] for x in items)
    return {
        "total_assigning": total,
        "services": items,
        "raw_sample": rows[:15],
    }


def parse_card_74726(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """74726: Request / Orders by Sell Owner / Customer Group (Today vs Yesterday vs Same Weekday Last Week).

    Verified schema: ['type', 'customer_group', 'total_request']
    """
    if not rows:
        return {}
    cols = list(rows[0].keys())
    o_col = _find_col(
        cols,
        exact=("customer_group", "sell_owner", "sellowner", "owner", "sales_owner", "pic", "group_name", "account_owner"),
        contains=("customer", "sell", "owner", "group", "pic", "account", "channel"),
    )
    if not o_col:
        o_col = cols[0]

    c_today = _find_col(cols, exact=("today", "current", "today_order", "today_orders", "today_request", "today_vol"), contains=("today", "current", "d0"))
    c_prev = _find_col(cols, exact=("yesterday", "prev_day", "previous_day", "d_1", "prev"), contains=("yesterday", "prev", "d_1", "last_day"))
    c_lw = _find_col(cols, exact=("lastweek", "last_week", "lw", "same_day_last_week", "w_1", "d_7"), contains=("lastweek", "last_week", "week", "lw", "d_7", "w_1"))

    by_owner: dict[str, dict[str, Any]] = {}
    if c_today:
        for r in rows:
            owner = str(r.get(o_col, "")).strip() or "Unknown"
            item = by_owner.setdefault(owner, {"owner": owner, "today": 0.0, "prev": 0.0, "lw": 0.0, "has_prev": False, "has_lw": False})
            t_v = _to_float(r.get(c_today))
            if t_v is not None:
                item["today"] += t_v
            if c_prev:
                p_v = _to_float(r.get(c_prev))
                if p_v is not None:
                    item["prev"] += p_v
                    item["has_prev"] = True
            if c_lw:
                lw_v = _to_float(r.get(c_lw))
                if lw_v is not None:
                    item["lw"] += lw_v
                    item["has_lw"] = True
    else:
        p_col = _find_col(
            cols,
            exact=("type", "period", "day_type", "date_type", "date", "label", "timeframe"),
            contains=("type", "period", "day", "date", "label"),
            exclude=("owner", "sell", "customer", "group"),
        )
        v_col = _find_col(
            cols,
            exact=("total_request", "total_requested", "orders", "request", "requested", "volume", "total_order", "total_orders", "count", "value"),
            contains=("request", "order", "vol", "cnt", "count", "val"),
            exclude=("pct", "ratio", "rate"),
        )
        if p_col and v_col:
            all_dates = sorted({str(r.get(p_col, "")).strip()[:10] for r in rows if re.match(r"20\d{2}-\d{2}-\d{2}", str(r.get(p_col, "")).strip())})
            date_role = {}
            if all_dates:
                date_role[all_dates[-1]] = "today"
                if len(all_dates) >= 2:
                    date_role[all_dates[-2]] = "prev"
                if len(all_dates) >= 3:
                    date_role[all_dates[0]] = "lw"

            for r in rows:
                owner = str(r.get(o_col, "")).strip() or "Unknown"
                p_raw = str(r.get(p_col, "")).strip()
                role = _classify_period(p_raw) or date_role.get(p_raw[:10])
                val = _to_float(r.get(v_col))
                if not role or val is None:
                    continue
                item = by_owner.setdefault(owner, {"owner": owner, "today": 0.0, "prev": 0.0, "lw": 0.0, "has_prev": False, "has_lw": False})
                item[role] += val
                if role == "prev":
                    item["has_prev"] = True
                elif role == "lw":
                    item["has_lw"] = True

    owners: list[dict[str, Any]] = []
    for item in by_owner.values():
        t_v = int(round(item["today"]))
        p_v = int(round(item["prev"])) if item["has_prev"] else None
        lw_v = int(round(item["lw"])) if item["has_lw"] else None
        diff_dod = (t_v - p_v) if p_v is not None else None
        owners.append({
            "owner": item["owner"],
            "today": t_v,
            "prev": p_v,
            "lw": lw_v,
            "diff_dod": diff_dod,
            "pct_dod": ((t_v - p_v) / p_v * 100.0) if (p_v and p_v > 0) else None,
        })

    owners.sort(key=lambda x: -x["today"])
    tot_today = sum(x["today"] for x in owners)
    tot_prev = sum(x["prev"] for x in owners if x["prev"] is not None) if any(x["prev"] is not None for x in owners) else None
    tot_lw = sum(x["lw"] for x in owners if x["lw"] is not None) if any(x["lw"] is not None for x in owners) else None

    with_diff = [x for x in owners if x["diff_dod"] is not None]
    top_gainer = max(with_diff, key=lambda x: x["diff_dod"]) if with_diff else None
    top_loser = min(with_diff, key=lambda x: x["diff_dod"]) if with_diff else None

    return {
        "owners": owners,
        "total_today": tot_today,
        "total_prev": tot_prev,
        "total_lw": tot_lw,
        "top_gainer": top_gainer if (top_gainer and top_gainer["diff_dod"] > 0) else None,
        "top_loser": top_loser if (top_loser and top_loser["diff_dod"] < 0) else None,
        "raw_sample": rows[:15],
    }


def _parse_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    cards = bundle.get("cards") or {}
    return {
        "72103": parse_card_72103(cards.get("72103") or []),
        "74720": parse_card_74720(cards.get("74720") or []),
        "72095": _parse_block_series(cards.get("72095") or [], is_10m=False),
        "75589": _parse_block_series(cards.get("75589") or [], is_10m=True),
        "72096": parse_card_72096(cards.get("72096") or []),
        "72220": parse_card_72220(cards.get("72220") or []),
        "77533": parse_card_77533(cards.get("77533") or []),
        "72090": parse_card_72090(cards.get("72090") or []),
        "72209": parse_card_72209(cards.get("72209") or []),
        "74726": parse_card_74726(cards.get("74726") or []),
        "72094": _parse_block_series(cards.get("72094") or [], is_10m=False),
        "75591": _parse_block_series(cards.get("75591") or [], is_10m=True),
    }


# ── DIAGNOSTIC INSIGHTS ENGINE ────────────────────────────────────────────────
def _build_realtime_insights(parsed: dict[str, Any], city: str) -> list[str]:
    insights: list[str] = []
    p72103 = parsed["72103"]
    p74720 = parsed["74720"]
    p72095 = parsed["72095"]
    p75589 = parsed["75589"]
    p72096 = parsed["72096"]
    p72220 = parsed["72220"]
    p77533 = parsed["77533"]
    p72090 = parsed["72090"]
    p72209 = parsed["72209"]
    p74726 = parsed["74726"]
    p72094 = parsed["72094"]
    p75591 = parsed["75591"]

    # 1. Realtime Supply–Demand Balance (Volume 72090 vs Active 72103)
    if p72090.get("today") and p72090.get("prev") and p72103.get("today") and p72103.get("prev"):
        vol_chg = (p72090["today"] - p72090["prev"]) / p72090["prev"] * 100.0
        act_chg = (p72103["today"] - p72103["prev"]) / p72103["prev"] * 100.0
        gap = vol_chg - act_chg
        bal = (
            "Demand tăng nhanh hơn Supply (nguy cơ dồn đơn treo)"
            if gap > 2.5
            else ("Supply đang dư địa tốt hơn tốc độ Demand" if gap < -2.5 else "Demand – Supply đang cân bằng nhịp")
        )
        insights.append(
            f"<b>Cân bằng Demand – Supply ({city}):</b> Volume <b>{p72090['today']:,}</b> (<b>{vol_chg:+.1f}%</b> DoD) vs "
            f"Active <b>{p72103['today']:,}</b> TX (<b>{act_chg:+.1f}%</b> DoD) → <i>{bal}</i>."
        )

    # 2. Assigning Backlog (72209) + Busy Rate & District Supply Pressure (72220 / 72096)
    overall_br = p72220.get("busy_rate")
    hot_list = p72096.get("hot_over_91") or []
    tot_asg = p72209.get("total_assigning")
    asg_svcs = p72209.get("services") or []
    asg_clause = ""
    if tot_asg is not None and asg_svcs:
        top_svc = ", ".join(f"{s['service_id']} ({s['assigning']:,})" for s in asg_svcs[:3])
        asg_clause = f" | Đang treo <b>{tot_asg:,}</b> đơn Assigning (nhiều nhất: <code>{_esc(top_svc)}</code>)"

    if overall_br is not None:
        if overall_br > BUSY_ALERT_THRESHOLD:
            top_d = ", ".join(f"{d['district']} ({d['busy_rate']:.1f}%)" for d in hot_list[:4])
            insights.append(
                f"<b>Cảnh báo cạn Supply ({city}):</b> Busy rate chung <b>{overall_br:.1f}%</b> (&gt;91%), "
                f"<b>{len(hot_list)}</b> quận vượt ngưỡng đỏ" + (f" (<code>{_esc(top_d)}</code>)" if top_d else "") + f"{asg_clause}."
            )
        elif hot_list:
            top_d = ", ".join(f"{d['district']} ({d['busy_rate']:.1f}%)" for d in hot_list[:4])
            insights.append(
                f"<b>Thiếu Supply cục bộ ({city}):</b> Busy rate chung <b>{overall_br:.1f}%</b> còn xử lý được, "
                f"nhưng <b>{len(hot_list)}</b> quận vượt 91% (<code>{_esc(top_d)}</code>){asg_clause}."
            )
        else:
            insights.append(
                f"<b>Mật độ Supply ổn định ({city}):</b> Busy rate chung <b>{overall_br:.1f}%</b> (&le;91%), "
                f"chưa có quận cạn tài xế{asg_clause}."
            )
    elif asg_clause:
        insights.append(f"<b>Đơn đang treo Assigning ({city}):</b>{asg_clause.lstrip(' |')}.")

    # 3. Sell Owner Demand Movers (74726)
    gainer = p74726.get("top_gainer")
    loser = p74726.get("top_loser")
    if gainer or loser:
        mv_bits = []
        if gainer:
            mv_bits.append(f"tăng mạnh nhất <code>{_esc(gainer['owner'])}</code> (<b>{gainer['diff_dod']:+,}</b> đơn, {_pct_delta(gainer['today'], gainer['prev'])})")
        if loser:
            mv_bits.append(f"giảm mạnh nhất <code>{_esc(loser['owner'])}</code> (<b>{loser['diff_dod']:+,}</b> đơn, {_pct_delta(loser['today'], loser['prev'])})")
        insights.append("<b>Biến động Sell Owner (DoD):</b> " + " | ".join(mv_bits) + ".")

    # 4. Short-term 10-min & hourly momentum (Volume 72094/75591 + Active 72095/75589)
    m10_v = p75591.get("momentum_pct")
    m10_s = p75589.get("momentum_pct")
    lat_vh = p72094.get("latest")
    lat_sh = p72095.get("latest")
    if any(x is not None for x in (m10_v, m10_s, lat_vh, lat_sh)):
        bits = []
        if lat_vh and lat_vh.get("today") is not None:
            bits.append(
                f"Volume giờ <code>{_esc(lat_vh['block'])}</code> đạt <b>{int(lat_vh['today']):,}</b> đơn "
                f"({_pct_delta(lat_vh['today'], lat_vh.get('prev'))} DoD)"
            )
        if lat_sh and lat_sh.get("today") is not None:
            bits.append(
                f"Active giờ <code>{_esc(lat_sh['block'])}</code> đạt <b>{int(lat_sh['today']):,}</b> TX "
                f"({_pct_delta(lat_sh['today'], lat_sh.get('prev'))} DoD)"
            )
        if m10_v is not None:
            bits.append(f"nhịp 10p Volume <b>{m10_v:+.1f}%</b>")
        if m10_s is not None:
            bits.append(f"nhịp 10p Active <b>{m10_s:+.1f}%</b>")
        insights.append("<b>Xu hướng tức thời:</b> " + "; ".join(bits) + ".")

    # 5. Capacity decomposition (Active vs Productivity) from 77533
    per = (p77533.get("periods") or {})
    t_per, p_per, lw_per = per.get("today", {}), per.get("prev", {}), per.get("lw", {})
    if t_per.get("capacity") is not None and p_per.get("capacity"):
        cap_chg = (t_per["capacity"] - p_per["capacity"]) / p_per["capacity"] * 100.0
        act_chg = ((t_per["active"] - p_per["active"]) / p_per["active"] * 100.0) if (t_per.get("active") and p_per.get("active")) else None
        prd_chg = ((t_per["prod"] - p_per["prod"]) / p_per["prod"] * 100.0) if (t_per.get("prod") and p_per.get("prod")) else None
        driver_cause = ""
        if act_chg is not None and prd_chg is not None:
            if abs(act_chg) >= abs(prd_chg):
                driver_cause = f"chủ yếu do <b>Active Driver ({act_chg:+.1f}%)</b>"
            else:
                driver_cause = f"chủ yếu do <b>Productivity ({prd_chg:+.1f}%)</b>"
        insights.append(
            f"<b>Năng lực xử lý (Capacity):</b> Đạt <b>{t_per['capacity']:,.0f}</b> ({cap_chg:+.1f}% DoD, "
            f"{_pct_delta(t_per['capacity'], lw_per.get('capacity'))} WoW)" + (f", {driver_cause}." if driver_cause else ".")
        )

    return insights


def needs_wait_notice(arg_text: str = "", card_ids: tuple[int, ...] = ALL_CARD_IDS) -> bool:
    """Return True if answering this realtime query requires waiting for an upstream/VPN fetch."""
    req = parse_realtime_args(arg_text)
    if req["force_refresh"]:
        return True
    tf = req["type_filter"]
    for city in req["cities"]:
        cache_key = f"dmai_rt_bundle_{city}_{_norm_key(tf)}_{'_'.join(map(str, card_ids))}.json"
        cached = _cache_read(cache_key, REALTIME_CACHE_TTL_SEC)
        if isinstance(cached, dict) and cached.get("cards"):
            continue
        existing = load_gist_realtime_bundle(city, tf, card_ids, force_refresh=False)
        is_fresh = (
            existing is not None
            and existing.get("exact_match", False)
            and len(existing.get("cards") or {}) >= len(card_ids)
            and float(existing.get("age_sec", 999999)) <= ONDEMAND_FRESH_SEC
        )
        if not is_fresh:
            return True
    return False


# ── FORMATTED TELEGRAM HTML REPORTS ───────────────────────────────────────────
def _format_unconfigured_notice(bundle: dict[str, Any]) -> str:
    city = bundle["city"]
    errs = bundle.get("errors") or {}
    notes = bundle.get("notes") or []
    print(f"⚠️ Realtime fetch unavailable for {city} | errs={errs} | notes={notes}", flush=True)
    return (
        f"⚠️ <b>Hiện chưa thể lấy dữ liệu vận hành realtime cho {city}.</b>\n"
        "<i>Hệ thống cập nhật dữ liệu trong ngày đang tạm gián đoạn hoặc phản hồi chậm. "
        "Anh/chị vui lòng thử lại sau ít phút nhé.</i>"
    )


def _format_single_city_report(bundle: dict[str, Any]) -> str:
    if not bundle.get("cards"):
        return _format_unconfigured_notice(bundle)

    city = bundle["city"]
    tf = bundle["type_filter"]
    parsed = _parse_bundle(bundle)
    p72103 = parsed["72103"]
    p74720 = parsed["74720"]
    p72095 = parsed["72095"]
    p75589 = parsed["75589"]
    p72096 = parsed["72096"]
    p72220 = parsed["72220"]
    p77533 = parsed["77533"]
    p72090 = parsed["72090"]
    p72209 = parsed["72209"]
    p74726 = parsed["74726"]
    p72094 = parsed["72094"]
    p75591 = parsed["75591"]

    br = p72220.get("busy_rate")
    if br is None:
        br = p74720.get("busy_ratio")
    badge = _busy_badge(br)
    cache_tag = "cache" if bundle.get("from_cache") else f"{bundle.get('elapsed_ms', 0)}ms"

    out: list[str] = [
        f"⚡ <b>REALTIME OPS PULSE — {city}</b> {badge}",
        f"<i>{bundle['fetched_at']} | Filter: <code>{_esc(tf)}</code> | {bundle['mode']} ({cache_tag})</i>",
        "━━━━━━━━━━━━━━━━━━━━",
    ]

    # 1. DEMAND & ASSIGNING BLOCK (72090, 72209, 74726)
    has_demand = (p72090.get("today") is not None) or (p72209.get("total_assigning") is not None) or bool(p74726.get("owners"))
    if has_demand:
        if p72090.get("today") is not None:
            dod_v = (
                f"{p72090['dod_pct']:+.1f}%"
                if p72090.get("dod_pct") is not None
                else _pct_delta(p72090["today"], p72090.get("prev"))
            )
            prev_v = f" (D-1: {p72090['prev']:,})" if p72090.get("prev") is not None else ""
            out.append(f"📦 <b>Current Volume (72090):</b> <b>{p72090['today']:,}</b> đơn ({dod_v} DoD){prev_v}")

        if p72209.get("total_assigning") is not None:
            svcs = p72209.get("services") or []
            top_svcs = " • ".join(
                f"<code>{_esc(s['service_id'])}</code>:{s['assigning']:,}"
                + (f" ({s['avg_wait_time']:.0f}p)" if s.get("avg_wait_time") else "")
                for s in svcs[:4]
            )
            svc_line = f"\n  <i>Top treo (chờ TB): {top_svcs}</i>" if top_svcs else ""
            out.append(f"⏳ <b>Đơn đang treo Assigning (72209):</b> <b>{p72209['total_assigning']:,}</b> đơn{svc_line}")

        if p74726.get("owners"):
            top_o = p74726["owners"][:3]
            o_str = " | ".join(
                f"<code>{_esc(o['owner'])}</code>: <b>{o['today']:,}</b> ({_pct_delta(o['today'], o.get('prev'))})"
                for o in top_o
            )
            out.append(f"🏷️ <b>Top Sell Owner (74726):</b> {o_str}")

    # 2. SUPPLY & BUSY RATE BLOCK (72103, 74720, 72220, 72096)
    if p72103.get("today") is not None:
        dod_s = (
            f"{p72103['dod_pct']:+.1f}%"
            if p72103.get("dod_pct") is not None
            else _pct_delta(p72103["today"], p72103.get("prev"))
        )
        prev_s = f" (D-1: {p72103['prev']:,})" if p72103.get("prev") is not None else ""
        out.append(f"🛵 <b>Current Active (72103):</b> <b>{p72103['today']:,}</b> TX ({dod_s} DoD){prev_s}")

    if p74720.get("open_app") is not None:
        svc_bits = []
        if p74720.get("enabled_1h") is not None:
            svc_bits.append(f"1h: <b>{p74720['enabled_1h']:,}</b>")
        if p74720.get("enabled_2h") is not None:
            svc_bits.append(f"2h: <b>{p74720['enabled_2h']:,}</b>")
        if p74720.get("enabled_4h") is not None:
            svc_bits.append(f"4h: <b>{p74720['enabled_4h']:,}</b>")
        svc_line = f"\n  <i>Enabled: {' • '.join(svc_bits)}</i>" if svc_bits else ""
        out.append(
            f"📱 <b>Open App (74720):</b> <b>{p74720['open_app']:,}</b> TX "
            f"(Online: <b>{(p74720.get('online') or 0):,}</b> • Busy: <b>{(p74720.get('busy') or 0):,}</b>){svc_line}"
        )

    if br is not None:
        out.append(f"🔥 <b>Busy Rate chung (72220):</b> <b>{br:.1f}%</b> — <i>{_busy_status_label(br)}</i>")
    if p72096.get("districts"):
        hot = p72096["hot_over_91"]
        warn = p72096["warn_85_91"]
        out.append(
            f"🗺️ <b>Quận nóng (72096):</b> 🔴 &gt;91%: <b>{len(hot)}</b> quận | 🟡 85–91%: <b>{len(warn)}</b> | 🟢 &lt;85%: <b>{len(p72096['ok_under_85'])}</b>"
        )
        top_show = hot[:5] if hot else p72096["districts"][:5]
        for d in top_show:
            cnt_s = f" ({d['busy']}/{d['total']})" if (d.get("busy") is not None and d.get("total")) else ""
            out.append(f"  {_busy_badge(d['busy_rate'])} <code>{_esc(d['district'])}</code>: <b>{d['busy_rate']:.1f}%</b>{cnt_s}")

    # 3. Active / Prod / Capacity (77533)
    per = p77533.get("periods") or {}
    t_p, y_p, lw_p = per.get("today", {}), per.get("prev", {}), per.get("lw", {})
    if any(t_p.get(k) is not None for k in ("active", "prod", "capacity")):
        out.append("\n⚙️ <b>Active • Productivity • Capacity (77533):</b>")
        if t_p.get("active") is not None:
            out.append(
                f"  • Active: <b>{t_p['active']:,.0f}</b> ({_pct_delta(t_p['active'], y_p.get('active'))} DoD | {_pct_delta(t_p['active'], lw_p.get('active'))} WoW)"
            )
        if t_p.get("prod") is not None:
            out.append(
                f"  • Prod: <b>{t_p['prod']:.2f}</b> ({_pct_delta(t_p['prod'], y_p.get('prod'))} DoD | {_pct_delta(t_p['prod'], lw_p.get('prod'))} WoW)"
            )
        if t_p.get("capacity") is not None:
            out.append(
                f"  • Capacity: <b>{t_p['capacity']:,.0f}</b> ({_pct_delta(t_p['capacity'], y_p.get('capacity'))} DoD | {_pct_delta(t_p['capacity'], lw_p.get('capacity'))} WoW)"
            )

    # 4. Block Hour (72094 Volume / 72095 Active) & 10-Min Block (75591 Volume / 75589 Active)
    lat_vh, lat_sh = p72094.get("latest"), p72095.get("latest")
    lat_v10, lat_s10 = p75591.get("latest"), p75589.get("latest")
    if any((lat_vh, lat_sh, lat_v10, lat_s10)):
        out.append("\n⏱️ <b>Nhịp Demand vs Supply gần nhất:</b>")
        if lat_vh and lat_vh.get("today") is not None:
            out.append(
                f"  • <b>Volume giờ (72094)</b> <code>{_esc(lat_vh['block'])}</code>: <b>{int(lat_vh['today']):,}</b> đơn "
                f"({_pct_delta(lat_vh['today'], lat_vh.get('prev'))} DoD | {_pct_delta(lat_vh['today'], lat_vh.get('lw'))} WoW)"
            )
        if lat_sh and lat_sh.get("today") is not None:
            out.append(
                f"  • <b>Active giờ (72095)</b> <code>{_esc(lat_sh['block'])}</code>: <b>{int(lat_sh['today']):,}</b> TX "
                f"({_pct_delta(lat_sh['today'], lat_sh.get('prev'))} DoD | {_pct_delta(lat_sh['today'], lat_sh.get('lw'))} WoW)"
            )
        if lat_v10 and lat_v10.get("today") is not None:
            rec_v = " → ".join(f"{int(x['today']):,}" for x in (p75591.get("recent") or [])[-4:] if x.get("today") is not None)
            mom_v = f" ({p75591['momentum_pct']:+.1f}%)" if p75591.get("momentum_pct") is not None else ""
            out.append(f"  • <b>Volume 10p (75591)</b> <code>{_esc(lat_v10['block'])}</code>: <b>{int(lat_v10['today']):,}</b> đơn{mom_v} | <i>{rec_v}</i>")
        if lat_s10 and lat_s10.get("today") is not None:
            rec_s = " → ".join(f"{int(x['today']):,}" for x in (p75589.get("recent") or [])[-4:] if x.get("today") is not None)
            mom_s = f" ({p75589['momentum_pct']:+.1f}%)" if p75589.get("momentum_pct") is not None else ""
            out.append(f"  • <b>Active 10p (75589)</b> <code>{_esc(lat_s10['block'])}</code>: <b>{int(lat_s10['today']):,}</b> TX{mom_s} | <i>{rec_s}</i>")

    # 5. Insights
    insights = _build_realtime_insights(parsed, city)
    if insights:
        out.append("\n━━━━━━━━━━━━━━━━━━━━")
        out.append("🧠 <b>NHẬN ĐỊNH NHANH</b>")
        for ins in insights:
            out.append(f"• {ins}")

    if bundle.get("errors"):
        print(f"⚠️ Partial realtime cards missing for {city}: {sorted(bundle['errors'].keys())}", flush=True)
        out.append("\nℹ️ <i>Một vài chỉ số chi tiết đang được cập nhật bổ sung.</i>")

    out.append(f"\n<i>Chi tiết: /demand {city.lower()} • /busy {city.lower()} • /trend {city.lower()} • /rt {city.lower()} exclude</i>")
    return "\n".join(out)


def fetch_realtime_report(arg_text: str = "") -> str:
    """Build full 12-card Realtime Ops report for /rt, /realtime, /live."""
    req = parse_realtime_args(arg_text)
    cities = req["cities"]
    tf = req["type_filter"]
    force = req["force_refresh"]

    if len(cities) == 1:
        bundle = fetch_realtime_bundle(city=cities[0], type_filter=tf, card_ids=ALL_CARD_IDS, force_refresh=force)
        return _format_single_city_report(bundle)

    with ThreadPoolExecutor(max_workers=2) as pool:
        bundles = list(pool.map(lambda c: fetch_realtime_bundle(city=c, type_filter=tf, card_ids=ALL_CARD_IDS, force_refresh=force), cities))

    return "\n\n".join(_format_single_city_report(b) for b in bundles)


def fetch_demand_report(arg_text: str = "") -> str:
    """Focused Realtime Demand & Assigning report (72090, 72209, 74726, 72094, 75591) for /demand, /assigning."""
    req = parse_realtime_args(arg_text)
    city = req["cities"][0]
    tf = req["type_filter"]
    bundle = fetch_realtime_bundle(city=city, type_filter=tf, card_ids=DEMAND_CARD_IDS, force_refresh=req["force_refresh"])
    if not bundle.get("cards"):
        return _format_unconfigured_notice(bundle)

    parsed = _parse_bundle(bundle)
    p72090, p72209, p74726, p72094, p75591 = parsed["72090"], parsed["72209"], parsed["74726"], parsed["72094"], parsed["75591"]

    out = [
        f"📦 <b>REALTIME DEMAND &amp; ASSIGNING — {city}</b>",
        f"<i>{bundle['fetched_at']} | Filter: <code>{_esc(tf)}</code> | {bundle['mode']}</i>",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    if p72090.get("today") is not None:
        prev_s = f" (D-1: {p72090['prev']:,})" if p72090.get("prev") is not None else ""
        out.append(f"• <b>Current Volume (72090):</b> <b>{p72090['today']:,}</b> đơn ({_pct_delta(p72090['today'], p72090.get('prev'))} DoD){prev_s}")

    if p72209.get("total_assigning") is not None:
        out.append(f"\n⏳ <b>Đơn đang treo Assigning theo dịch vụ (72209 — Tổng: {p72209['total_assigning']:,} đơn):</b>")
        for s in (p72209.get("services") or [])[:12]:
            share = (s["assigning"] / p72209["total_assigning"] * 100.0) if p72209["total_assigning"] else 0.0
            wait_s = f" | chờ TB <b>{s['avg_wait_time']:.1f}p</b>" if s.get("avg_wait_time") is not None else ""
            dist_s = f" | {s['distance']}" if s.get("distance") else ""
            out.append(f"  • <code>{_esc(s['service_id'])}</code>: <b>{s['assigning']:,}</b> đơn ({share:.1f}%){wait_s}{dist_s}")

    if p74726.get("owners"):
        out.append(
            f"\n🏷️ <b>Đơn hàng theo Sell Owner (74726 — Tổng: {p74726['total_today']:,} đơn, "
            f"{_pct_delta(p74726['total_today'], p74726.get('total_prev'))} DoD, "
            f"{_pct_delta(p74726['total_today'], p74726.get('total_lw'))} WoW):</b>"
        )
        for o in p74726["owners"][:15]:
            diff_s = f" ({o['diff_dod']:+,})" if o.get("diff_dod") is not None else ""
            out.append(
                f"  • <code>{_esc(o['owner'])}</code>: <b>{o['today']:,}</b>{diff_s} | "
                f"{_pct_delta(o['today'], o.get('prev'))} DoD | {_pct_delta(o['today'], o.get('lw'))} WoW"
            )

    if p72094.get("recent"):
        out.append("\n🕐 <b>Volume theo Block Giờ (72094 — 5 block gần nhất):</b>")
        for pt in p72094["recent"][-5:]:
            val_s = f"{int(pt['today']):,}" if pt.get("today") is not None else "N/A"
            out.append(
                f"  • <code>{_esc(pt['block'])}</code>: <b>{val_s}</b> đơn "
                f"({_pct_delta(pt.get('today'), pt.get('prev'))} DoD | {_pct_delta(pt.get('today'), pt.get('lw'))} WoW)"
            )

    if p75591.get("recent"):
        out.append("\n⚡ <b>Volume theo Block 10 phút (75591 — 6 block gần nhất):</b>")
        for pt in p75591["recent"][-6:]:
            val_s = f"{int(pt['today']):,}" if pt.get("today") is not None else "N/A"
            out.append(
                f"  • <code>{_esc(pt['block'])}</code>: <b>{val_s}</b> đơn "
                f"({_pct_delta(pt.get('today'), pt.get('prev'))} DoD | {_pct_delta(pt.get('today'), pt.get('lw'))} WoW)"
            )

    return "\n".join(out)


def fetch_busy_report(arg_text: str = "") -> str:
    """Focused Busy Rate by District (72096) + Overall (72220) + Open App (74720) + Assigning (72209) report for /busy."""
    req = parse_realtime_args(arg_text)
    city = req["cities"][0]
    tf = req["type_filter"]
    bundle = fetch_realtime_bundle(city=city, type_filter=tf, card_ids=BUSY_CARD_IDS, force_refresh=req["force_refresh"])
    if not bundle.get("cards"):
        return _format_unconfigured_notice(bundle)

    parsed = _parse_bundle(bundle)
    p72220, p72096, p74720, p72209 = parsed["72220"], parsed["72096"], parsed["74720"], parsed["72209"]
    br = p72220.get("busy_rate") if p72220.get("busy_rate") is not None else p74720.get("busy_ratio")

    out = [
        f"🔥 <b>BUSY RATE BY DISTRICT — {city}</b> {_busy_badge(br)}",
        f"<i>{bundle['fetched_at']} | Ngưỡng cạn supply: &gt;91% | {bundle['mode']}</i>",
        "━━━━━━━━━━━━━━━━━━━━",
    ]
    if br is not None:
        out.append(f"• <b>Busy Rate chung (72220):</b> <b>{br:.1f}%</b> — <i>{_busy_status_label(br)}</i>")
    if p74720.get("open_app") is not None:
        out.append(
            f"• <b>Open App (74720):</b> <b>{p74720['open_app']:,}</b> TX "
            f"(Online: <b>{(p74720.get('online') or 0):,}</b> • Busy: <b>{(p74720.get('busy') or 0):,}</b>)"
        )
    if p72209.get("total_assigning") is not None:
        top_s = ", ".join(f"{s['service_id']}:{s['assigning']:,}" for s in (p72209.get("services") or [])[:4])
        out.append(f"• <b>Đơn đang treo (72209):</b> <b>{p72209['total_assigning']:,}</b> đơn" + (f" (<code>{_esc(top_s)}</code>)" if top_s else ""))

    dists = p72096.get("districts") or []
    if dists:
        out.append(
            f"\n📍 <b>Chi tiết {len(dists)} quận (72096)</b> "
            f"(🔴 {len(p72096['hot_over_91'])} | 🟡 {len(p72096['warn_85_91'])} | 🟢 {len(p72096['ok_under_85'])}):"
        )
        for d in dists[:25]:
            cnt_s = f" — {d['busy']}/{d['total']} TX" if (d.get("busy") is not None and d.get("total")) else ""
            out.append(f"  {_busy_badge(d['busy_rate'])} <code>{_esc(d['district'])}</code>: <b>{d['busy_rate']:.1f}%</b>{cnt_s}")
    else:
        out.append("\n<i>Chưa có dữ liệu phân theo quận từ Card 72096.</i>")

    return "\n".join(out)


def fetch_trend_report(arg_text: str = "") -> str:
    """Focused Volume + Active Block Hour (72094/72095), 10-Min Block (75591/75589) & Capacity (77533) for /trend."""
    req = parse_realtime_args(arg_text)
    city = req["cities"][0]
    tf = req["type_filter"]
    bundle = fetch_realtime_bundle(city=city, type_filter=tf, card_ids=TREND_CARD_IDS, force_refresh=req["force_refresh"])
    if not bundle.get("cards"):
        return _format_unconfigured_notice(bundle)

    parsed = _parse_bundle(bundle)
    p72094, p72095, p75591, p75589, p77533 = parsed["72094"], parsed["72095"], parsed["75591"], parsed["75589"], parsed["77533"]

    out = [
        f"⏱️ <b>REALTIME DEMAND &amp; SUPPLY TREND — {city}</b>",
        f"<i>{bundle['fetched_at']} | Filter: <code>{_esc(tf)}</code> | {bundle['mode']}</i>",
        "━━━━━━━━━━━━━━━━━━━━",
    ]

    per = p77533.get("periods") or {}
    t_p, y_p, lw_p = per.get("today", {}), per.get("prev", {}), per.get("lw", {})
    if any(t_p.get(k) is not None for k in ("active", "prod", "capacity")):
        out.append("⚙️ <b>Lũy kế đầu ngày → hiện tại (77533):</b>")
        if t_p.get("active") is not None:
            out.append(f"• Active: <b>{t_p['active']:,.0f}</b> ({_pct_delta(t_p['active'], y_p.get('active'))} DoD | {_pct_delta(t_p['active'], lw_p.get('active'))} WoW)")
        if t_p.get("prod") is not None:
            out.append(f"• Productivity: <b>{t_p['prod']:.2f}</b> ({_pct_delta(t_p['prod'], y_p.get('prod'))} DoD | {_pct_delta(t_p['prod'], lw_p.get('prod'))} WoW)")
        if t_p.get("capacity") is not None:
            out.append(f"• Capacity: <b>{t_p['capacity']:,.0f}</b> ({_pct_delta(t_p['capacity'], y_p.get('capacity'))} DoD | {_pct_delta(t_p['capacity'], lw_p.get('capacity'))} WoW)")

    if p72094.get("recent"):
        out.append("\n📦 <b>Volume theo Block Giờ (72094 — 5 block gần nhất):</b>")
        for pt in p72094["recent"][-5:]:
            val_s = f"{int(pt['today']):,}" if pt.get("today") is not None else "N/A"
            out.append(
                f"• <code>{_esc(pt['block'])}</code>: <b>{val_s}</b> đơn "
                f"({_pct_delta(pt.get('today'), pt.get('prev'))} DoD | {_pct_delta(pt.get('today'), pt.get('lw'))} WoW)"
            )

    if p72095.get("recent"):
        out.append("\n🛵 <b>Active theo Block Giờ (72095 — 5 block gần nhất):</b>")
        for pt in p72095["recent"][-5:]:
            val_s = f"{int(pt['today']):,}" if pt.get("today") is not None else "N/A"
            out.append(
                f"• <code>{_esc(pt['block'])}</code>: <b>{val_s}</b> TX "
                f"({_pct_delta(pt.get('today'), pt.get('prev'))} DoD | {_pct_delta(pt.get('today'), pt.get('lw'))} WoW)"
            )

    if p75591.get("recent"):
        out.append("\n⚡ <b>Volume Block 10p (75591 — 6 block gần nhất):</b>")
        for pt in p75591["recent"][-6:]:
            val_s = f"{int(pt['today']):,}" if pt.get("today") is not None else "N/A"
            out.append(
                f"• <code>{_esc(pt['block'])}</code>: <b>{val_s}</b> đơn "
                f"({_pct_delta(pt.get('today'), pt.get('prev'))} DoD | {_pct_delta(pt.get('today'), pt.get('lw'))} WoW)"
            )

    if p75589.get("recent"):
        out.append("\n⚡ <b>Active Block 10p (75589 — 6 block gần nhất):</b>")
        for pt in p75589["recent"][-6:]:
            val_s = f"{int(pt['today']):,}" if pt.get("today") is not None else "N/A"
            out.append(
                f"• <code>{_esc(pt['block'])}</code>: <b>{val_s}</b> TX "
                f"({_pct_delta(pt.get('today'), pt.get('prev'))} DoD | {_pct_delta(pt.get('today'), pt.get('lw'))} WoW)"
            )

    return "\n".join(out)


# ── AI NATURAL-LANGUAGE CONTEXT BUILDER (PRE-COMPUTED DIAGNOSTIC MATRICES) ────
def _pct_num(cur: float | None, base: float | None) -> float | None:
    if cur is None or base is None or base == 0:
        return None
    return (cur - base) / base * 100.0


def _build_diagnostic_matrix(bundle: dict[str, Any]) -> str:
    """Pre-compute cross-card Supply-Demand ratios, Segment Active/Prod/Capacity matrix,
    Realtime Open App by Segment & 1h/2h/4h coverage, Sell Owner deltas, and synchronized
    Hourly / 10-Min Volume-vs-Active blocks so the LLM reasons over exact math instead of raw JSON."""
    city = bundle.get("city", DEFAULT_CITY)
    parsed = _parse_bundle(bundle)
    p72090 = parsed["72090"]
    p72209 = parsed["72209"]
    p74726 = parsed["74726"]
    p72094 = parsed["72094"]
    p75591 = parsed["75591"]
    p72103 = parsed["72103"]
    p74720 = parsed["74720"]
    p72095 = parsed["72095"]
    p75589 = parsed["75589"]
    p72096 = parsed["72096"]
    p72220 = parsed["72220"]
    p77533 = parsed["77533"]

    lines: list[str] = [
        f"\n================ BẢNG CHẨN ĐOÁN REALTIME — {city} ================",
        f"Thời điểm cập nhật: {bundle.get('fetched_at')} | Filter: {bundle.get('type_filter')}",
    ]

    # 1. Supply-Demand Balance & Pre-computed Ratios
    lines.append("\n[1. TỔNG QUAN CUNG – CẦU & ÁP LỰC ĐIỀU PHỐI (ĐÃ TÍNH SẴN)]")
    vol_t, vol_p = p72090.get("today"), p72090.get("prev")
    act_t, act_p = p72103.get("today"), p72103.get("prev")
    vol_dod = _pct_num(vol_t, vol_p)
    act_dod = _pct_num(act_t, act_p)

    if vol_t is not None:
        v_diff = f"{vol_t - vol_p:+,}" if vol_p is not None else "N/A"
        lines.append(f"- Current Volume (đơn lũy kế hôm nay): {vol_t:,} đơn (Hôm qua cùng giờ: {vol_p:,} | {v_diff} | {_pct_delta(vol_t, vol_p)} DoD)" if vol_p is not None else f"- Current Volume: {vol_t:,} đơn")
    if act_t is not None:
        a_diff = f"{act_t - act_p:+,}" if act_p is not None else "N/A"
        lines.append(f"- Current Active (TX lũy kế hôm nay): {act_t:,} TX (Hôm qua cùng giờ: {act_p:,} | {a_diff} | {_pct_delta(act_t, act_p)} DoD)" if act_p is not None else f"- Current Active: {act_t:,} TX")
    if vol_dod is not None and act_dod is not None:
        gap_pp = vol_dod - act_dod
        gap_note = (
            "Demand tăng nhanh hơn Supply -> áp lực nguồn cung tăng"
            if gap_pp > 3.0
            else ("Supply tăng nhanh hơn Demand -> nguồn cung thoáng/dư" if gap_pp < -3.0 else "Demand và Supply đang bám khá sát nhau")
        )
        lines.append(f"- Demand–Supply Elasticity Gap (%DoD Volume - %DoD Active): {gap_pp:+.1f} điểm % ({gap_note})")
    if vol_t is not None and act_t:
        lines.append(f"- Tỷ lệ Volume / Current Active hiện tại: {vol_t / act_t:.2f} đơn/TX")

    oa = p74720.get("open_app")
    onl = p74720.get("online")
    bsy = p74720.get("busy")
    br = p72220.get("busy_rate") if p72220.get("busy_rate") is not None else p74720.get("busy_ratio")
    asg_tot = p72209.get("total_assigning")
    if oa is not None:
        en_parts = []
        for lbl, val in (("1h", p74720.get("enabled_1h")), ("2h", p74720.get("enabled_2h")), ("4h", p74720.get("enabled_4h"))):
            if val is not None:
                pct = (val / oa * 100.0) if oa else 0.0
                en_parts.append(f"{lbl}={val:,} ({pct:.1f}%)")
        lines.append(
            f"- Realtime Open App: {oa:,} TX (Online rảnh: {onl or 0:,} | Busy đang chạy: {bsy or 0:,})"
            + (f" | Bật dịch vụ: {', '.join(en_parts)}" if en_parts else "")
        )
    if br is not None:
        lines.append(f"- Busy Rate chung toàn thành phố: {br:.1f}% ({_busy_status_label(br)}; ngưỡng cảnh báo cạn supply là >91%)")
    if asg_tot is not None:
        ratio_s = f" | Tỷ lệ Assigning/Online rảnh = {asg_tot / onl:.2f}" if onl else ""
        lines.append(f"- Tổng đơn đang treo (Assigning): {asg_tot:,} đơn{ratio_s}")
        for s in (p72209.get("services") or [])[:10]:
            share = (s["assigning"] / asg_tot * 100.0) if asg_tot else 0.0
            wait_s = f", chờ TB {s['avg_wait_time']:.1f} phút" if s.get("avg_wait_time") is not None else ""
            dist_s = f", cự ly {s['distance']}" if s.get("distance") else ""
            lines.append(f"  + {s['service_id']}: {s['assigning']:,} đơn ({share:.1f}%{wait_s}{dist_s})")

    # 2. Segment Active / Productivity / Capacity Matrix (Cumulative Today vs Yesterday vs Last Week)
    per = p77533.get("periods") or {}
    by_seg = p77533.get("by_segment") or {}
    seg_act = by_seg.get("active") or {}
    seg_prd = by_seg.get("prod") or {}
    seg_cap = by_seg.get("capacity") or {}
    if seg_act or any(per.get("today", {}).get(k) is not None for k in ("active", "prod", "capacity")):
        lines.append("\n[2. MA TRẬN ACTIVE • PRODUCTIVITY • CAPACITY THEO SEGMENT (LŨY KẾ ĐẦU NGÀY → HIỆN TẠI)]")
        tot_a_t = (per.get("today") or {}).get("active")
        tot_a_p = (per.get("prev") or {}).get("active")
        tot_a_lw = (per.get("lw") or {}).get("active")
        tot_p_t = (per.get("today") or {}).get("prod")
        tot_p_p = (per.get("prev") or {}).get("prod")
        tot_p_lw = (per.get("lw") or {}).get("prod")
        tot_c_t = (per.get("today") or {}).get("capacity")
        tot_c_p = (per.get("prev") or {}).get("capacity")
        tot_c_lw = (per.get("lw") or {}).get("capacity")

        if tot_a_t is not None or tot_p_t is not None or tot_c_t is not None:
            lines.append(
                f"- TỔNG TOÀN TP: "
                f"Active={tot_a_t:,.0f} (Hôm qua:{tot_a_p:,.0f} [{_pct_delta(tot_a_t, tot_a_p)} DoD], Tuần trước:{tot_a_lw:,.0f} [{_pct_delta(tot_a_t, tot_a_lw)} WoW]) | "
                f"Prod={tot_p_t:.2f} ({_pct_delta(tot_p_t, tot_p_p)} DoD, {_pct_delta(tot_p_t, tot_p_lw)} WoW) | "
                f"Capacity={tot_c_t:,.0f} ({_pct_delta(tot_c_t, tot_c_p)} DoD, {_pct_delta(tot_c_t, tot_c_lw)} WoW)"
                if all(v is not None for v in (tot_a_t, tot_a_p, tot_a_lw, tot_p_t, tot_c_t))
                else f"- TỔNG TOÀN TP: Active={tot_a_t} ({_pct_delta(tot_a_t, tot_a_p)} DoD, {_pct_delta(tot_a_t, tot_a_lw)} WoW) | Prod={tot_p_t} ({_pct_delta(tot_p_t, tot_p_p)} DoD) | Capacity={tot_c_t} ({_pct_delta(tot_c_t, tot_c_p)} DoD)"
            )

        all_segs = list(dict.fromkeys(list(seg_act.keys()) + list(seg_prd.keys()) + list(seg_cap.keys())))
        all_segs.sort(key=lambda s: -((seg_act.get(s) or {}).get("today") or 0.0))
        if all_segs:
            lines.append("Segment | Active Today (Share% | Diff DoD | %DoD | %WoW) | Prod Today (%DoD | %WoW) | Capacity Today (Share% | %DoD | %WoW)")
            for seg in all_segs:
                a = seg_act.get(seg) or {}
                p = seg_prd.get(seg) or {}
                c = seg_cap.get(seg) or {}
                at, ap, alw = a.get("today"), a.get("prev"), a.get("lw")
                pt, pp, plw = p.get("today"), p.get("prev"), p.get("lw")
                ct, cp, clw = c.get("today"), c.get("prev"), c.get("lw")

                a_share = f"{at / tot_a_t * 100.0:.1f}%" if (at is not None and tot_a_t) else "N/A"
                a_diff = f"{int(round(at - ap)):+,}" if (at is not None and ap is not None) else "N/A"
                a_str = f"{int(round(at)):,} ({a_share} | {a_diff} | {_pct_delta(at, ap)} | {_pct_delta(at, alw)})" if at is not None else "N/A"

                p_str = f"{pt:.2f} ({_pct_delta(pt, pp)} | {_pct_delta(pt, plw)})" if pt is not None else "N/A"

                c_share = f"{ct / tot_c_t * 100.0:.1f}%" if (ct is not None and tot_c_t) else "N/A"
                c_str = f"{int(round(ct)):,} ({c_share} | {_pct_delta(ct, cp)} | {_pct_delta(ct, clw)})" if ct is not None else "N/A"

                lines.append(f"  * {seg}: Active {a_str} | Prod {p_str} | Cap {c_str}")

    # 3. Realtime Open App by Segment & 1h/2h/4h Enabled Coverage
    rt_segs = p74720.get("segments") or []
    if rt_segs:
        lines.append("\n[3. REALTIME OPEN APP THEO SEGMENT & ĐỘ PHỦ BẬT DỊCH VỤ 1H/2H/4H (NGAY BÂY GIỜ)]")
        for s in rt_segs:
            s_oa = s.get("open_app") or 0
            s_on = s.get("online") or 0
            s_bs = s.get("busy") or 0
            s_br = (s_bs / s_oa * 100.0) if s_oa else 0.0
            s_sh = (s_oa / oa * 100.0) if oa else 0.0
            p1 = (s.get("enable_1h", 0) / s_oa * 100.0) if s_oa else 0.0
            p2 = (s.get("enable_2h", 0) / s_oa * 100.0) if s_oa else 0.0
            p4 = (s.get("enable_4h", 0) / s_oa * 100.0) if s_oa else 0.0
            lines.append(
                f"  * {s['segment']}: OpenApp={s_oa:,} ({s_sh:.1f}% share) | Online={s_on:,} | Busy={s_bs:,} (Busy%={s_br:.1f}%) "
                f"| Bật 1h={s.get('enable_1h', 0):,} ({p1:.0f}%), 2h={s.get('enable_2h', 0):,} ({p2:.0f}%), 4h={s.get('enable_4h', 0):,} ({p4:.0f}%)"
            )

    # 4. Busy Rate by District (Old Districts)
    dists = p72096.get("districts") or []
    if dists:
        hot = p72096.get("hot_over_91") or []
        warn = p72096.get("warn_85_91") or []
        ok_d = p72096.get("ok_under_85") or []
        lines.append(
            f"\n[4. BUSY RATE THEO QUẬN CŨ (Tổng {len(dists)} quận: Đỏ >91%={len(hot)} | Vàng 85-91%={len(warn)} | Xanh <85%={len(ok_d)})]"
        )
        for d in dists[:20]:
            flag = "ĐỎ >91% (CẠN SUPPLY)" if d["alert"] else ("VÀNG 85-91%" if d["warn"] else "Xanh")
            cnt_s = f" ({d['busy']}/{d['total']} TX)" if (d.get("busy") is not None and d.get("total")) else ""
            lines.append(f"  * {d['district']}: {d['busy_rate']:.1f}%{cnt_s} [{flag}]")

    # 5. Demand by Sell Owner
    owners = p74726.get("owners") or []
    if owners:
        lines.append(
            f"\n[5. DEMAND THEO SELL OWNER (Tổng: {p74726['total_today']:,} đơn | "
            f"{_pct_delta(p74726['total_today'], p74726.get('total_prev'))} DoD | "
            f"{_pct_delta(p74726['total_today'], p74726.get('total_lw'))} WoW)]"
        )
        for o in owners[:12]:
            diff_s = f"{o['diff_dod']:+,}" if o.get("diff_dod") is not None else "N/A"
            share = (o["today"] / p74726["total_today"] * 100.0) if p74726.get("total_today") else 0.0
            lines.append(
                f"  * {o['owner']}: {o['today']:,} đơn ({share:.1f}% share | {diff_s} | "
                f"{_pct_delta(o['today'], o.get('prev'))} DoD | {_pct_delta(o['today'], o.get('lw'))} WoW)"
            )

    # 6. Synchronized Hourly & 10-Min Demand vs Supply Trends
    rec_vh = {pt["block"]: pt for pt in (p72094.get("recent") or [])}
    rec_sh = {pt["block"]: pt for pt in (p72095.get("recent") or [])}
    h_blocks = sorted(set(rec_vh.keys()) | set(rec_sh.keys()))[-6:]
    if h_blocks:
        lines.append("\n[6. NHỊP DEMAND VS SUPPLY THEO BLOCK GIỜ GẦN NHẤT]")
        for blk in h_blocks:
            vh = rec_vh.get(blk) or {}
            sh = rec_sh.get(blk) or {}
            vt, st = vh.get("today"), sh.get("today")
            ratio_s = f" | Vol/Act={vt / st:.2f}" if (vt is not None and st) else ""
            v_s = f"Vol={int(vt):,} ({_pct_delta(vt, vh.get('prev'))} DoD, {_pct_delta(vt, vh.get('lw'))} WoW)" if vt is not None else "Vol=N/A"
            s_s = f"Act={int(st):,} ({_pct_delta(st, sh.get('prev'))} DoD, {_pct_delta(st, sh.get('lw'))} WoW)" if st is not None else "Act=N/A"
            lines.append(f"  * {blk}: {v_s} | {s_s}{ratio_s}")

    rec_v10 = {pt["block"]: pt for pt in (p75591.get("recent") or [])}
    rec_s10 = {pt["block"]: pt for pt in (p75589.get("recent") or [])}
    m_blocks = sorted(set(rec_v10.keys()) | set(rec_s10.keys()))[-6:]
    if m_blocks:
        mv = f" (Momentum Vol: {p75591['momentum_pct']:+.1f}%)" if p75591.get("momentum_pct") is not None else ""
        ms = f" (Momentum Act: {p75589['momentum_pct']:+.1f}%)" if p75589.get("momentum_pct") is not None else ""
        lines.append(f"\n[7. NHỊP DEMAND VS SUPPLY THEO BLOCK 10 PHÚT GẦN NHẤT{mv}{ms}]")
        for blk in m_blocks:
            v10 = rec_v10.get(blk) or {}
            s10 = rec_s10.get(blk) or {}
            vt, st = v10.get("today"), s10.get("today")
            ratio_s = f" | Vol/Act={vt / st:.2f}" if (vt is not None and st) else ""
            v_s = f"Vol={int(vt):,} ({_pct_delta(vt, v10.get('prev'))} DoD, {_pct_delta(vt, v10.get('lw'))} WoW)" if vt is not None else "Vol=N/A"
            s_s = f"Act={int(st):,} ({_pct_delta(st, s10.get('prev'))} DoD, {_pct_delta(st, s10.get('lw'))} WoW)" if st is not None else "Act=N/A"
            lines.append(f"  * {blk}: {v_s} | {s_s}{ratio_s}")

    return "\n".join(lines)


def build_realtime_ai_context(user_message: str) -> str:
    """Build rich, pre-computed realtime context across all 12 live Supply & Demand streams for AI reasoning."""
    req = parse_realtime_args(user_message, default_city=DEFAULT_CITY)
    cities = req["cities"]
    tf = req["type_filter"]
    force = req["force_refresh"]

    with ThreadPoolExecutor(max_workers=len(cities)) as pool:
        bundles = list(
            pool.map(
                lambda c: fetch_realtime_bundle(city=c, type_filter=tf, card_ids=ALL_CARD_IDS, force_refresh=force),
                cities,
            )
        )

    parts: list[str] = [
        "=== DỮ LIỆU VẬN HÀNH REALTIME (SUPPLY & DEMAND — HÔM NAY TÍNH ĐẾN HIỆN TẠI) ===",
        f"Thời điểm truy vấn: {_now_vn_str()} (GMT+7) | Khu vực: {', '.join(cities)} | Filter type: {tf}",
        "TỪ ĐIỂN NGHIỆP VỤ REALTIME BẮT BUỘC:",
        "- Current Active: số tài xế đã có đơn lũy kế hôm nay đến hiện tại (so với cùng giờ hôm qua).",
        "- Realtime Open App = Online (rảnh chờ đơn) + Busy (đang chạy đơn), kèm phân bổ theo segment (OLD, Return, NLM, NIM) và tỷ lệ bật dịch vụ 1h/2h/4h.",
        "- Active / Productivity (Prod = đơn/tài xế) / Capacity lũy kế đầu ngày chia theo Segment: FT (Full-time), PT (Part-time), NIM (New in Month), NLM (New last Month), Return (quay lại), Other(EXP).",
        "- Busy Rate theo quận cũ: NGƯỠNG CẢNH BÁO >91% = nguồn cung tài xế đang cạn dần so với Demand; 85–91% = bắt đầu căng; <=85% = còn dư địa xử lý.",
        "- Current Volume: tổng đơn được lên hôm nay tính đến hiện tại; Assigning: đơn đang treo chưa có tài xế nhận (kèm thời gian chờ TB); Sell Owner: cơ cấu đơn theo nhóm khách hàng/kênh bán.",
        "QUY TẮC BẮT BUỘC: Tuyệt đối KHÔNG đề cập tới mã Card ID (như 72103, 74720, 77533, 72090, 72209...), "
        "GID, Google Sheet, Gist, VPN hay tên biến kỹ thuật trong câu trả lời gửi người dùng.",
    ]

    any_loaded = False
    for b in bundles:
        city = b["city"]
        if not b.get("cards"):
            print(f"⚠️ AI realtime context unavailable for {city}: mode={b['mode']} errors={b.get('errors')} notes={b.get('notes')}", flush=True)
            parts.append(
                f"\n[{city}] HIỆN CHƯA LẤY ĐƯỢC DỮ LIỆU REALTIME. "
                "Tuyệt đối KHÔNG bịa số liệu và KHÔNG nêu mã Card ID hay lỗi kỹ thuật; chỉ báo lịch sự rằng dữ liệu vận hành realtime của khu vực này đang tạm gián đoạn, mời anh/chị thử lại sau ít phút."
            )
            continue

        any_loaded = True
        parts.append(_build_diagnostic_matrix(b))

    if not any_loaded:
        return "\n".join(parts)
    return "\n".join(parts)
