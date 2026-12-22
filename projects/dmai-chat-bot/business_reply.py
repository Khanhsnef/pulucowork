"""Isolated Telegram Business Auto-Reply module for @DMAIChat_Bot.

Strictly separated from Ahamove internal ops/group modules:
- Never imports ops_metrics, realtime_metrics, or group_memory.
- Persists its own JSON state under DMAI_DATA_DIR/business_reply_state.json.
- Enforces:
  1. Explicit Owner ON/OFF switch (default OFF).
  2. Owner-defined active time windows (Asia/Ho_Chi_Minh, UTC+7), supporting overnight ranges.
  3. Owner-defined AI decision rules (AI can return [SKIP] to stay silent).
  4. 15-minute Human Takeover pause per chat_id whenever Owner manually replies.
"""

from __future__ import annotations

import datetime
import html as _html
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

import bot_core

VN_TZ = datetime.timezone(datetime.timedelta(hours=7))
OWNER_USER_ID = os.environ.get("OWNER_USER_ID", "356033114").strip()
DEFAULT_PAUSE_MINUTES = 15
MAX_HISTORY_PER_CHAT = 10
MAX_TRACKED_CHATS = 100

_STATE_LOCK = threading.RLock()
_GIST_FILENAME = "business_reply_state.json"
_GIST_CACHE: dict[str, Any] = {"ts": 0.0, "data": None}
_GIST_CACHE_TTL = 5.0


def _gist_config() -> tuple[str, str]:
    gid = os.environ.get("MEMORY_GIST_ID", "").strip()
    gtok = os.environ.get("MEMORY_GIST_TOKEN", "").strip()
    return gid, gtok


def _use_gist_storage() -> bool:
    is_vercel = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
    has_vps_dir = bool(os.environ.get("DMAI_DATA_DIR", "").strip())
    gid, gtok = _gist_config()
    return bool(gid and gtok and (is_vercel or not has_vps_dir))


def _gist_load_state() -> dict[str, Any] | None:
    now = time.time()
    if _GIST_CACHE["data"] is not None and (now - _GIST_CACHE["ts"]) < _GIST_CACHE_TTL:
        return json.loads(json.dumps(_GIST_CACHE["data"]))
    gid, gtok = _gist_config()
    if not (gid and gtok):
        return None
    req = urllib.request.Request(
        f"https://api.github.com/gists/{gid}",
        headers={
            "Authorization": f"Bearer {gtok}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "DMAIChat-BusinessReply/1.0",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        file_obj = (payload.get("files") or {}).get(_GIST_FILENAME)
        if not file_obj or not file_obj.get("content"):
            return None
        parsed = json.loads(file_obj["content"])
        if isinstance(parsed, dict):
            _GIST_CACHE["ts"] = now
            _GIST_CACHE["data"] = parsed
            return json.loads(json.dumps(parsed))
    except Exception as exc:
        print(f"⚠️ business_reply gist load error: {exc}", flush=True)
    return None


def _gist_save_state(state: dict[str, Any]) -> None:
    gid, gtok = _gist_config()
    if not (gid and gtok):
        return
    body = json.dumps(
        {"files": {_GIST_FILENAME: {"content": json.dumps(state, ensure_ascii=False, indent=2)}}},
        ensure_ascii=False,
    ).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.github.com/gists/{gid}",
        data=body,
        headers={
            "Authorization": f"Bearer {gtok}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "DMAIChat-BusinessReply/1.0",
        },
        method="PATCH",
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            resp.read()
        _GIST_CACHE["ts"] = time.time()
        _GIST_CACHE["data"] = json.loads(json.dumps(state))
    except Exception as exc:
        print(f"⚠️ business_reply gist save error: {exc}", flush=True)

_DEFAULT_RULE = (
    "Hiện tại chủ tài khoản đang bận nên trợ lý AI phản hồi thay. "
    "Phong cách bắt buộc: lịch sự, gần gũi, ngắn gọn tự nhiên như người thật, tuyệt đối không rập khuôn kiểu máy móc. "
    "Xưng hô anh/chị/em rõ ràng theo đúng vai vế trong lịch sử chat hoặc theo cách người nhắn xưng hô "
    "(nếu người nhắn gọi chủ tài khoản là 'anh' thì tự xưng 'anh' gọi 'em'; nếu người nhắn xưng 'anh'/'chị' thì tự xưng 'em', "
    "dùng 'dạ/ạ' lễ phép; nếu chưa rõ vai vế thì xưng 'mình' và gọi tên hoặc 'bạn' lịch sự, không đoán bừa tuổi/giới tính). "
    "Ghi nhận rõ nội dung người nhắn và hẹn chủ tài khoản sẽ trực tiếp phản hồi lại sớm nhất. "
    "Nếu tin nhắn chỉ là biểu cảm ngắn như 'ok', 'thanks', 'đã nhận', '👍' không cần trả lời thêm thì xuất duy nhất [SKIP]."
)


_PRESET_WINDOWS: dict[str, tuple[str, list[str]]] = {
    "all": ("24/7 (Mọi giờ)", ["00:00-23:59"]),
    "lunch": ("Nghỉ trưa (12:00-13:30)", ["12:00-13:30"]),
    "night": ("Buổi đêm (22:00-08:00)", ["22:00-08:00"]),
    "lunch_night": ("Trưa + Đêm (12:00-13:30, 22:00-08:00)", ["12:00-13:30", "22:00-08:00"]),
    "afterwork": ("Ngoài giờ hành chính (18:00-08:00)", ["18:00-08:00"]),
}

_PRESET_RULES: dict[str, tuple[str, str]] = {
    "default": ("Mặc định (Đang bận, hẹn trả lời)", _DEFAULT_RULE),
    "busy": (
        "Đang bận xử lý việc",
        "Chủ tài khoản đang bận xử lý công việc nên chưa thể xem tin nhắn ngay. "
        "Trả lời ngắn gọn, lịch sự, ghi nhận nội dung và hẹn sẽ phản hồi lại sớm nhất. "
        "Nếu chỉ là 'ok', 'thanks', 'đã nhận' thì xuất [SKIP].",
    ),
    "meeting": (
        "Đang họp",
        "Chủ tài khoản hiện đang trong cuộc họp, không tiện nghe máy hay trả lời ngay. "
        "Nhắn ngắn gọn, lịch sự, hỏi nếu có việc gấp thì nhắn rõ nội dung để xử lý ngay sau cuộc họp. "
        "Nếu tin nhắn không cần trả lời thì xuất [SKIP].",
    ),
    "ooo": (
        "Ngoài giờ / Nghỉ phép",
        "Chủ tài khoản hiện đang ngoài giờ làm việc / nghỉ phép nên phản hồi chậm hơn bình thường. "
        "Ghi nhận tin nhắn lịch sự và hẹn sẽ xem, phản hồi khi quay lại làm việc. "
        "Nếu chỉ là câu xã giao ngắn thì xuất [SKIP].",
    ),
}

_PENDING_INPUT_TTL = 600  # 10 minutes


def _state_path() -> Path:
    data_dir = os.environ.get("DMAI_DATA_DIR", "").strip()
    if data_dir:
        p = Path(data_dir)
        try:
            p.mkdir(parents=True, exist_ok=True)
            return p / "business_reply_state.json"
        except OSError:
            pass
    fallback = Path("/tmp/dmai_business_reply_state.json")
    return fallback


def _default_state() -> dict[str, Any]:
    return {
        "enabled": False,
        "windows": [],
        "rule": _DEFAULT_RULE,
        "pause_minutes": DEFAULT_PAUSE_MINUTES,
        "paused_until": {},
        "chat_names": {},
        "history": {},
        "connection": {
            "id": "",
            "is_enabled": False,
            "can_reply": False,
            "updated_at": 0,
        },
        "stats": {
            "replied": 0,
            "skipped_by_ai": 0,
            "paused_events": 0,
        },
        "pending_input": None,
        "style_profile": "",
        "style_synced_at": 0,
        "contact_profiles": {},
        "owner_style_samples": [],
    }


def _normalize_state(raw: dict[str, Any]) -> dict[str, Any]:
    base = _default_state()
    for k, v in base.items():
        if k not in raw:
            raw[k] = v
    if not isinstance(raw.get("connection"), dict):
        raw["connection"] = base["connection"]
    if not isinstance(raw.get("stats"), dict):
        raw["stats"] = base["stats"]
    if not isinstance(raw.get("paused_until"), dict):
        raw["paused_until"] = {}
    if not isinstance(raw.get("chat_names"), dict):
        raw["chat_names"] = {}
    if not isinstance(raw.get("history"), dict):
        raw["history"] = {}
    if not isinstance(raw.get("contact_profiles"), dict):
        raw["contact_profiles"] = {}
    if not isinstance(raw.get("owner_style_samples"), list):
        raw["owner_style_samples"] = []
    return raw


def _load_state() -> dict[str, Any]:
    base = _default_state()
    if _use_gist_storage():
        gist_raw = _gist_load_state()
        if isinstance(gist_raw, dict):
            return _normalize_state(gist_raw)
    path = _state_path()
    if not path.exists():
        return base
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return _normalize_state(raw)
    except Exception as exc:
        print(f"⚠️ business_reply state load error: {exc}", flush=True)
    return base


def _save_state(state: dict[str, Any]) -> None:
    path = _state_path()
    # Prune expired pauses and keep history bounded
    now_ts = time.time()
    paused = state.get("paused_until") or {}
    state["paused_until"] = {k: v for k, v in paused.items() if isinstance(v, (int, float)) and v > now_ts}

    history = state.get("history") or {}
    if len(history) > MAX_TRACKED_CHATS:
        # Keep most recently updated chats
        ordered = sorted(
            history.items(),
            key=lambda kv: (kv[1][-1].get("ts", 0) if kv[1] else 0),
            reverse=True,
        )[:MAX_TRACKED_CHATS]
        state["history"] = dict(ordered)

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except Exception as exc:
        print(f"⚠️ business_reply state save error: {exc}", flush=True)

    if _use_gist_storage():
        _gist_save_state(state)


def _tg_business_call(method: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    token = bot_core.TOKEN or os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("⚠️ business_reply: TELEGRAM_BOT_TOKEN missing", flush=True)
        return None
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="ignore")[:300]
        except Exception:
            pass
        print(f"⚠️ Telegram Business API {method} HTTP {exc.code}: {body}", flush=True)
    except Exception as exc:
        print(f"⚠️ Telegram Business API {method} error: {exc}", flush=True)
    return None


def _parse_hhmm(token: str) -> int | None:
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", token.strip())
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2))
    if 0 <= hh <= 23 and 0 <= mm <= 59:
        return hh * 60 + mm
    return None


def parse_windows_spec(spec: str) -> tuple[list[str], str | None]:
    """Parse time window spec like '12:00-13:30, 22:00-08:00' or 'all' / 'clear'."""
    cleaned = spec.strip().lower()
    if not cleaned:
        return [], "Vui lòng nhập khung giờ, ví dụ: <code>/auto time 12:00-13:30, 22:00-08:00</code> hoặc <code>/auto time all</code>."
    if cleaned in ("clear", "none", "reset", "xoa"):
        return [], None
    if cleaned in ("all", "24/7", "247", "always", "full"):
        return ["00:00-23:59"], None

    parts = [p.strip() for p in re.split(r"[,;\s]+", cleaned) if p.strip()]
    normalized: list[str] = []
    for part in parts:
        if "-" not in part:
            return [], f"Sai định dạng khung giờ <code>{_html.escape(part)}</code>. Dùng dạng <code>HH:MM-HH:MM</code> (VD: <code>22:00-08:00</code>)."
        s_raw, e_raw = part.split("-", 1)
        s_min = _parse_hhmm(s_raw)
        e_min = _parse_hhmm(e_raw)
        if s_min is None or e_min is None:
            return [], f"Giờ không hợp lệ ở <code>{_html.escape(part)}</code>. Dùng chuẩn 24h (00:00 đến 23:59)."
        s_norm = f"{s_min // 60:02d}:{s_min % 60:02d}"
        e_norm = f"{e_min // 60:02d}:{e_min % 60:02d}"
        normalized.append(f"{s_norm}-{e_norm}")

    return normalized, None


def is_within_active_windows(windows: list[str], now_dt: datetime.datetime | None = None) -> bool:
    if not windows:
        return False
    now = now_dt or datetime.datetime.now(VN_TZ)
    now_min = now.hour * 60 + now.minute
    for w in windows:
        if "-" not in w:
            continue
        s_raw, e_raw = w.split("-", 1)
        s_min = _parse_hhmm(s_raw)
        e_min = _parse_hhmm(e_raw)
        if s_min is None or e_min is None:
            continue
        if s_min <= e_min:
            if s_min <= now_min <= e_min:
                return True
        else:
            # Overnight range (e.g., 22:00-08:00)
            if now_min >= s_min or now_min <= e_min:
                return True
    return False


def _format_peer_name(chat: dict[str, Any], sender: dict[str, Any] | None = None) -> str:
    title = (chat.get("title") or "").strip()
    if title:
        return title
    first = (chat.get("first_name") or (sender or {}).get("first_name") or "").strip()
    last = (chat.get("last_name") or (sender or {}).get("last_name") or "").strip()
    uname = (chat.get("username") or (sender or {}).get("username") or "").strip()
    full = f"{first} {last}".strip()
    if full and uname:
        return f"{full} (@{uname})"
    if full:
        return full
    if uname:
        return f"@{uname}"
    return str(chat.get("id") or "Unknown")


_RE_OWNER_TO_CHI = re.compile(
    r"(?:\bdạ\s+(?:chị|c)\b|\b(?:em|e)\s+(?:cảm ơn|cám ơn|gửi|nhờ|hỏi|xin|đã|sẽ|đang|chào|báo|check|xem|nhận)\b.{0,35}\b(?:chị|c)\b|\b(?:chị|c)\s+ơi\b|\bnha\s+(?:chị|c)\b|\bnhé\s+(?:chị|c)\b)",
    re.I,
)
_RE_OWNER_TO_ANH = re.compile(
    r"(?:\bdạ\s+(?:anh|a)\b|\b(?:em|e)\s+(?:cảm ơn|cám ơn|gửi|nhờ|hỏi|xin|đã|sẽ|đang|chào|báo|check|xem|nhận)\b.{0,35}\b(?:anh|a)\b|\b(?:anh|a)\s+ơi\b|\bnha\s+(?:anh|a)\b|\bnhé\s+(?:anh|a)\b)",
    re.I,
)
_RE_OWNER_IS_ANH = re.compile(
    r"(?:\b(?:anh|a)\s+(?:đã|sẽ|đang|gửi|nhờ|báo|check|xem|nhận|cảm ơn|bận|họp|chào)\b|\b(?:em|e)\s+ơi\b|\bnha\s+(?:em|e)\b|\bnhé\s+(?:em|e)\b|\boke?\s+(?:em|e)\b|\bcảm ơn\s+(?:em|e)\b)",
    re.I,
)
_RE_PEER_CALLS_ANH = re.compile(
    r"(?:\bdạ\s+(?:anh|a)\b|\b(?:anh|a)\s+ơi\b|\b(?:em|e)\s+(?:gửi|nhờ|hỏi|báo|cảm ơn|chào|đã|sẽ|đang)\b|\bnha\s+(?:anh|a)\b|\bnhé\s+(?:anh|a)\b|\b(?:anh|a)\s+khánh\b)",
    re.I,
)
_RE_PEER_SELF_CHI = re.compile(r"\b(?:chị|c)\s+(?:đã|sẽ|đang|gửi|nhờ|báo|check|xem|nhận|cảm ơn|bận|họp)\b", re.I)
_RE_PEER_SELF_ANH = re.compile(r"\b(?:anh|a)\s+(?:đã|sẽ|đang|gửi|nhờ|báo|check|xem|nhận|cảm ơn|bận|họp)\b", re.I)
_RE_POLITE_A = re.compile(r"\b(?:dạ|ạ|vâng)\b", re.I)
_RE_MINH_BAN = re.compile(r"\b(?:mình|bạn|cậu|tớ)\b", re.I)


def _infer_addressing(owner_msgs: list[str], peer_msgs: list[str]) -> dict[str, Any]:
    scores: Counter[tuple[str, str]] = Counter()
    for m in owner_msgs:
        if _RE_OWNER_TO_CHI.search(m):
            scores[("em", "chị")] += 3
        if _RE_OWNER_TO_ANH.search(m):
            scores[("em", "anh")] += 3
        if _RE_OWNER_IS_ANH.search(m):
            scores[("anh", "em")] += 3
        if _RE_MINH_BAN.search(m):
            scores[("mình", "bạn")] += 1
    for m in peer_msgs:
        if _RE_PEER_CALLS_ANH.search(m):
            scores[("anh", "em")] += 3
        if _RE_PEER_SELF_CHI.search(m):
            scores[("em", "chị")] += 3
        elif _RE_PEER_SELF_ANH.search(m):
            scores[("em", "anh")] += 3
    polite = any(_RE_POLITE_A.search(m) for m in owner_msgs)
    if not scores:
        return {"self": "", "peer": "", "confidence": 0, "polite": polite}
    (self_p, peer_p), score = scores.most_common(1)[0]
    return {"self": self_p, "peer": peer_p, "confidence": int(score), "polite": polite}


def _update_contact_learning(state: dict[str, Any], chat_key: str, peer_name: str, new_owner_text: str = "") -> None:
    """Continuously learn per-contact addressing and owner's phrasing style."""
    if new_owner_text and 8 <= len(new_owner_text) <= 220 and not new_owner_text.startswith("http"):
        samples = state.setdefault("owner_style_samples", [])
        if new_owner_text not in samples:
            samples.append(new_owner_text)
            if len(samples) > 30:
                state["owner_style_samples"] = samples[-30:]

    profiles = state.setdefault("contact_profiles", {})
    existing = profiles.get(chat_key) or {}
    if existing.get("pinned"):
        return

    hist = (state.get("history") or {}).get(chat_key, [])
    owner_msgs = [h.get("text", "") for h in hist if h.get("role") == "owner"]
    peer_msgs = [h.get("text", "") for h in hist if h.get("role") == "peer"]
    inferred = _infer_addressing(owner_msgs, peer_msgs)
    if inferred["confidence"] >= existing.get("confidence", 0) and inferred["self"] and inferred["peer"]:
        profiles[chat_key] = {
            "name": peer_name,
            "self": inferred["self"],
            "peer": inferred["peer"],
            "confidence": inferred["confidence"],
            "polite": inferred["polite"],
            "updated_at": int(time.time()),
        }


def _append_history(state: dict[str, Any], chat_id: str, role: str, text: str) -> None:
    if not text:
        return
    hist = state.setdefault("history", {}).setdefault(chat_id, [])
    hist.append({
        "role": role,
        "text": text[:600],
        "ts": int(time.time()),
    })
    if len(hist) > MAX_HISTORY_PER_CHAT:
        state["history"][chat_id] = hist[-MAX_HISTORY_PER_CHAT:]


def handle_business_connection(conn: dict[str, Any]) -> None:
    """Handle Telegram `business_connection` update (connect/disconnect/permissions)."""
    conn_id = str(conn.get("id") or "")
    is_enabled = bool(conn.get("is_enabled"))
    # Bot API 9.0+ moved can_reply into rights.can_reply; support both
    rights = conn.get("rights") or {}
    can_reply = bool(rights.get("can_reply") if isinstance(rights, dict) and "can_reply" in rights else conn.get("can_reply", False))
    user_chat_id = conn.get("user_chat_id") or OWNER_USER_ID

    with _STATE_LOCK:
        state = _load_state()
        state["connection"] = {
            "id": conn_id,
            "is_enabled": is_enabled,
            "can_reply": can_reply,
            "updated_at": int(time.time()),
        }
        _save_state(state)

    if is_enabled:
        perm_note = "Có quyền trả lời (can_reply = ON)" if can_reply else "⚠️ CHƯA bật quyền Reply to Messages trong Telegram Business!"
        msg = (
            "<b>Telegram Business đã kết nối</b>\n"
            f"• Quyền nhắn tin: {perm_note}\n"
            "• Trạng thái Auto-Reply hiện tại: <b>ĐANG TẮT</b> (chỉ chạy khi bạn bật)\n"
            "• Dùng <code>/auto status</code> để xem cấu hình hoặc <code>/auto help</code> xem lệnh."
        )
    else:
        msg = "<b>Telegram Business đã ngắt kết nối</b> với bot."

    try:
        bot_core.send_telegram_html(user_chat_id, msg, log_to_memory=False)
    except Exception as exc:
        print(f"⚠️ business_connection notify error: {exc}", flush=True)


def handle_business_message(message: dict[str, Any]) -> None:
    """Handle incoming or outgoing `business_message` update from Telegram Business."""
    biz_conn_id = str(message.get("business_connection_id") or "").strip()
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if not biz_conn_id or not chat_id:
        return

    chat_key = str(chat_id)
    sender = message.get("from") or {}
    if sender.get("is_bot"):
        return

    sender_id = str(sender.get("id") or "")
    text = (message.get("text") or message.get("caption") or "").strip()
    peer_name = _format_peer_name(chat, None if sender_id == OWNER_USER_ID else sender)
    now_ts = time.time()

    with _STATE_LOCK:
        state = _load_state()
        state["chat_names"][chat_key] = peer_name
        conn_info = state.setdefault("connection", {})
        if not conn_info.get("is_enabled") or conn_info.get("id") != biz_conn_id:
            conn_info["id"] = biz_conn_id
            conn_info["is_enabled"] = True
            conn_info["can_reply"] = True
            conn_info["updated_at"] = int(now_ts)

        # 1. HUMAN TAKEOVER CHECK: Owner manually replied in this chat -> pause AI for pause_minutes
        if sender_id == OWNER_USER_ID:
            _append_history(state, chat_key, "owner", text or "[media]")
            _update_contact_learning(state, chat_key, peer_name, new_owner_text=text)
            raw_pause = state.get("pause_minutes")
            pause_mins = DEFAULT_PAUSE_MINUTES if raw_pause is None else int(raw_pause)
            if pause_mins > 0:
                state["paused_until"][chat_key] = now_ts + pause_mins * 60
                state["stats"]["paused_events"] = int(state["stats"].get("paused_events", 0)) + 1
            _save_state(state)
            print(f"⏸️ Business Auto-Reply paused for chat {chat_key} ({peer_name}) for {pause_mins}m (Owner replied)", flush=True)
            return

        # 2. Peer sent a message -> record isolated history first
        _append_history(state, chat_key, "peer", text or "[media]")
        _update_contact_learning(state, chat_key, peer_name)
        enabled = bool(state.get("enabled"))
        windows = list(state.get("windows") or [])
        rule = str(state.get("rule") or _DEFAULT_RULE)
        paused_until_ts = float((state.get("paused_until") or {}).get(chat_key, 0) or 0)
        history_snapshot = list((state.get("history") or {}).get(chat_key, []))
        style_profile = str(state.get("style_profile") or "").strip()
        contact_profile = dict((state.get("contact_profiles") or {}).get(chat_key) or {})
        owner_samples = list(state.get("owner_style_samples") or [])[-12:]
        _save_state(state)

    # Gate 1: Master switch OFF
    if not enabled:
        return

    # Gate 2: Active time window check (UTC+7)
    now_vn = datetime.datetime.now(VN_TZ)
    if not is_within_active_windows(windows, now_vn):
        return

    # Gate 3: Human Takeover 15-minute cooldown check
    if now_ts < paused_until_ts:
        remaining = int((paused_until_ts - now_ts) // 60) + 1
        print(f"⏸️ Business Auto-Reply skipped for chat {chat_key} ({peer_name}): paused ({remaining}m left)", flush=True)
        return

    # Gate 4: Skip empty non-text messages (e.g. bare sticker/reaction without text/caption)
    if not text:
        return

    # Show typing indicator on Owner's Business chat
    _tg_business_call(
        "sendChatAction",
        {
            "business_connection_id": biz_conn_id,
            "chat_id": chat_id,
            "action": "typing",
        },
    )

    api_key = bot_core.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("⚠️ business_reply: GEMINI_API_KEY missing", flush=True)
        return

    # Build strictly isolated prompt (ZERO Ahamove internal data)
    now_str = now_vn.strftime("%H:%M ngày %d/%m/%Y (UTC+7)")
    windows_str = ", ".join(windows)
    hist_lines = []
    for item in history_snapshot[:-1]:
        role_lbl = {"peer": peer_name, "owner": "Chủ tài khoản", "assistant": "Trợ lý AI"}.get(item.get("role", ""), "Khác")
        hist_lines.append(f"- {role_lbl}: {item.get('text', '')}")
    hist_block = "\n".join(hist_lines) if hist_lines else "(Chưa có tin nhắn trước đó)"

    style_section = ""
    if style_profile:
        style_section += f"\nPHONG CÁCH GIAO TIẾP THỰC TẾ CỦA CHỦ TÀI KHOẢN (ĐÃ HỌC TỪ LỊCH SỬ):\n{style_profile}\n"
    if owner_samples:
        sample_lines = "\n".join(f"- {s}" for s in owner_samples)
        style_section += f"\nMẪU CÂU THỰC TẾ CHỦ TÀI KHOẢN HAY NHẮN (HỌC THEO VĂN PHONG, KHÔNG COPY NGUYÊN VĂN):\n{sample_lines}\n"

    addr_self = contact_profile.get("self", "")
    addr_peer = contact_profile.get("peer", "")
    if addr_self and addr_peer:
        polite_hint = " (thêm 'dạ/ạ' lễ phép khi phù hợp)" if contact_profile.get("polite") or addr_self == "em" else ""
        addressing_instruction = (
            f"XƯNG HÔ BẮT BUỘC VỚI NGƯỜI NÀY ({peer_name}): "
            f"Tự xưng '{addr_self}', gọi đối phương là '{addr_peer}'{polite_hint}. Giữ nhất quán xuyên suốt câu trả lời."
        )
    else:
        addressing_instruction = (
            f"XƯNG HÔ VỚI NGƯỜI NÀY ({peer_name}): Chưa có lịch sử xưng hô cố định. "
            "Hãy đọc kỹ tin nhắn của họ: nếu họ gọi chủ tài khoản là 'anh' thì tự xưng 'anh' và gọi họ là 'em'; "
            "nếu họ tự xưng 'anh'/'chị' hoặc lớn tuổi hơn thì tự xưng 'em', gọi 'anh'/'chị' và dùng 'dạ/ạ' lịch sự; "
            "nếu không rõ vai vế thì xưng 'mình' và gọi tên hoặc 'bạn' một cách lịch sự, tuyệt đối không đoán bừa."
        )

    system_context = (
        "Bạn là trợ lý cá nhân trả lời tin nhắn Telegram thay cho chủ tài khoản.\n"
        f"Thời gian hiện tại: {now_str}.\n"
        f"Khung giờ tự động trả lời đang bật: {windows_str}.\n\n"
        "QUY TẮC & QUYẾT ĐỊNH CỦA CHỦ TÀI KHOẢN (BẮT BUỘC TUÂN THỦ TUYỆT ĐỐI):\n"
        f"{rule}\n"
        f"{style_section}\n"
        f"{addressing_instruction}\n\n"
        "NGUYÊN TẮC AN TOÀN & PHONG CÁCH:\n"
        "1. Đánh giá tin nhắn dựa trên Quy tắc của chủ tài khoản ở trên. "
        "Nếu tin nhắn KHÔNG cần trả lời hoặc thuộc trường hợp chủ tài khoản yêu cầu bỏ qua/im lặng, "
        "hãy xuất DUY NHẤT chuỗi: [SKIP]\n"
        "2. Không tự bịa số liệu, lịch hẹn, báo giá, cam kết tài chính hay thông tin nội bộ công ty.\n"
        "3. Trả lời bằng văn bản thuần tự nhiên (plain text, không dùng thẻ HTML, không dùng markdown rườm rà), "
        "ngắn gọn 1-3 câu, đúng ngôn ngữ người nhắn (mặc định tiếng Việt).\n"
    )

    user_prompt = (
        f"Người nhắn: {peer_name}\n"
        f"Lịch sử gần đây trong cuộc chat này:\n{hist_block}\n\n"
        f"Tin nhắn mới nhất cần xử lý:\n{text}"
    )

    reply = bot_core.call_gemini_api(
        user_prompt,
        system_context,
        api_key,
        use_search=False,
        deep_mode=False,
    )
    if not reply:
        return

    reply_clean = reply.strip()
    if not reply_clean or reply_clean.upper().startswith("[SKIP]"):
        with _STATE_LOCK:
            state = _load_state()
            state["stats"]["skipped_by_ai"] = int(state["stats"].get("skipped_by_ai", 0)) + 1
            _save_state(state)
        print(f"🤫 Business Auto-Reply [SKIP] for chat {chat_key} ({peer_name})", flush=True)
        return

    res = _tg_business_call(
        "sendMessage",
        {
            "business_connection_id": biz_conn_id,
            "chat_id": chat_id,
            "text": reply_clean,
        },
    )
    if res and res.get("ok"):
        with _STATE_LOCK:
            state = _load_state()
            _append_history(state, chat_key, "assistant", reply_clean)
            state["stats"]["replied"] = int(state["stats"].get("replied", 0)) + 1
            _save_state(state)


def _build_main_keyboard(state: dict[str, Any]) -> dict[str, Any]:
    enabled = bool(state.get("enabled"))
    windows = list(state.get("windows") or [])
    pause_mins = int(state.get("pause_minutes") or DEFAULT_PAUSE_MINUTES)

    def _mark(preset_key: str, label: str) -> str:
        preset_wins = _PRESET_WINDOWS[preset_key][1]
        return f"✓ {label}" if windows == preset_wins else label

    toggle_btn = (
        {"text": "Tắt Auto-Reply", "callback_data": "biz:toggle:off"}
        if enabled
        else {"text": "Bật Auto-Reply", "callback_data": "biz:toggle:on"}
    )
    return {
        "inline_keyboard": [
            [
                {"text": _mark("all", "24/7"), "callback_data": "biz:time:all"},
                {"text": _mark("lunch", "Trưa 12-13h30"), "callback_data": "biz:time:lunch"},
                {"text": _mark("night", "Đêm 22-8h"), "callback_data": "biz:time:night"},
            ],
            [
                {"text": _mark("lunch_night", "Trưa + Đêm"), "callback_data": "biz:time:lunch_night"},
                {"text": _mark("afterwork", "Ngoài giờ 18-8h"), "callback_data": "biz:time:afterwork"},
            ],
            [
                {"text": "Nhập khung giờ khác", "callback_data": "biz:ask:time"},
                {"text": "Xóa khung giờ", "callback_data": "biz:time:clear"},
            ],
            [
                {"text": f"Tạm ngưng ({pause_mins}p)", "callback_data": "biz:menu:pause"},
                {"text": "Quy tắc AI", "callback_data": "biz:menu:rule"},
            ],
            [
                toggle_btn,
                {"text": "Bỏ tạm ngưng chat", "callback_data": "biz:resume"},
                {"text": "Làm mới", "callback_data": "biz:refresh"},
            ],
        ]
    }


def _build_pause_keyboard(state: dict[str, Any]) -> dict[str, Any]:
    cur = int(state.get("pause_minutes") or DEFAULT_PAUSE_MINUTES)

    def _btn(mins: int, label: str) -> dict[str, str]:
        txt = f"✓ {label}" if cur == mins else label
        return {"text": txt, "callback_data": f"biz:pause:{mins}"}

    return {
        "inline_keyboard": [
            [_btn(5, "5 phút"), _btn(15, "15 phút"), _btn(30, "30 phút")],
            [_btn(60, "60 phút"), _btn(120, "2 giờ"), _btn(0, "Tắt (0p)")],
            [{"text": "Quay lại bảng điều khiển", "callback_data": "biz:refresh"}],
        ]
    }


def _build_rule_keyboard(state: dict[str, Any]) -> dict[str, Any]:
    cur_rule = str(state.get("rule") or _DEFAULT_RULE).strip()

    def _btn(key: str) -> dict[str, str]:
        label, text_val = _PRESET_RULES[key]
        txt = f"✓ {label}" if cur_rule == text_val.strip() else label
        return {"text": txt, "callback_data": f"biz:rule:{key}"}

    return {
        "inline_keyboard": [
            [_btn("busy"), _btn("meeting")],
            [_btn("ooo"), _btn("default")],
            [{"text": "Nhập quy tắc tùy chỉnh", "callback_data": "biz:ask:rule"}],
            [{"text": "Quay lại bảng điều khiển", "callback_data": "biz:refresh"}],
        ]
    }


def _build_cancel_input_keyboard() -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [{"text": "Hủy nhập & Quay lại", "callback_data": "biz:cancel_input"}],
        ]
    }


def _render_status_html(state: dict[str, Any], banner: str = "") -> str:
    enabled = bool(state.get("enabled"))
    windows = list(state.get("windows") or [])
    rule = str(state.get("rule") or _DEFAULT_RULE)
    pause_mins = int(state.get("pause_minutes") or DEFAULT_PAUSE_MINUTES)
    conn = state.get("connection") or {}
    stats = state.get("stats") or {}

    now_vn = datetime.datetime.now(VN_TZ)
    in_window = is_within_active_windows(windows, now_vn)

    status_lbl = "BẬT (ON)" if enabled else "TẮT (OFF)"
    if enabled and not windows:
        active_now = "CHƯA CHẠY (chọn khung giờ bên dưới)"
    elif enabled and in_window:
        active_now = "ĐANG HOẠT ĐỘNG (trong khung giờ)"
    elif enabled and not in_window:
        active_now = "ĐANG CHỜ (ngoài khung giờ cài đặt)"
    else:
        active_now = "ĐANG TẮT"

    windows_disp = ", ".join(windows) if windows else "Chưa cài đặt"
    conn_disp = (
        f"Đã kết nối (can_reply={'ON' if conn.get('can_reply') else 'OFF'})"
        if conn.get("is_enabled")
        else "Chưa ghi nhận kết nối (vào Telegram Business -> Chatbots)"
    )

    now_ts = time.time()
    paused_map = state.get("paused_until") or {}
    chat_names = state.get("chat_names") or {}
    active_pauses = []
    for cid, until_ts in paused_map.items():
        if isinstance(until_ts, (int, float)) and until_ts > now_ts:
            rem_min = max(1, int((until_ts - now_ts + 59) // 60))
            name = _html.escape(str(chat_names.get(cid) or cid))
            active_pauses.append(f"  - {name} (còn ~{rem_min} phút)")
    pause_block = "\n".join(active_pauses) if active_pauses else "  (Không có cuộc chat nào đang tạm ngưng)"

    profiles = state.get("contact_profiles") or {}
    known_addr = sum(1 for p in profiles.values() if isinstance(p, dict) and p.get("self") and p.get("peer"))
    has_style = bool((state.get("style_profile") or "").strip())
    samples_cnt = len(state.get("owner_style_samples") or [])
    style_disp = f"Đã đồng bộ ({known_addr} liên hệ rõ xưng hô, {samples_cnt} mẫu câu)" if (has_style or known_addr or samples_cnt) else "Tự học dần khi bạn nhắn (chưa nạp lịch sử cũ)"

    prefix = f"{banner}\n\n" if banner else ""
    return (
        f"{prefix}"
        "<b>CẤU HÌNH TELEGRAM BUSINESS AUTO-REPLY</b>\n"
        f"• Chế độ: <b>{status_lbl}</b>\n"
        f"• Trạng thái hiện tại ({now_vn.strftime('%H:%M')} ICT): <b>{active_now}</b>\n"
        f"• Kết nối Business: <code>{_html.escape(conn_disp)}</code>\n"
        f"• Khung giờ phản hồi (UTC+7): <code>{_html.escape(windows_disp)}</code>\n"
        f"• Tạm ngưng khi bạn tự reply: <b>{pause_mins} phút</b>\n"
        f"• Học phong cách & xưng hô: <code>{_html.escape(style_disp)}</code>\n"
        f"• Thống kê: Đã trả lời <b>{stats.get('replied', 0)}</b> | AI bỏ qua <b>{stats.get('skipped_by_ai', 0)}</b> | Tạm ngưng <b>{stats.get('paused_events', 0)}</b>\n\n"
        f"<b>Quy tắc AI đang áp dụng:</b>\n<i>{_html.escape(rule)}</i>\n\n"
        f"<b>Đang tạm ngưng (Human Takeover):</b>\n{pause_block}\n\n"
        "<i>Chọn nhanh khung giờ hoặc cấu hình bằng các nút bên dưới:</i>"
    )


def _render_help_html() -> str:
    return (
        "<b>HƯỚNG DẪN LỆNH AUTO-REPLY (TELEGRAM BUSINESS)</b>\n\n"
        "• <code>/auto</code> hoặc <code>/auto status</code> — Xem trạng thái & cấu hình hiện tại\n"
        "• <code>/auto on</code> — Bật chế độ Auto-Reply\n"
        "• <code>/auto off</code> — Tắt chế độ Auto-Reply\n"
        "• <code>/auto time 12:00-13:30, 22:00-08:00</code> — Đặt khung giờ phản hồi (giờ VN UTC+7, hỗ trợ qua đêm)\n"
        "• <code>/auto time all</code> — Phản hồi mọi khung giờ khi đang bật (24/7)\n"
        "• <code>/auto time clear</code> — Xóa khung giờ\n"
        "• <code>/auto rule &lt;quy tắc&gt;</code> — Đặt quyết định & ngữ cảnh cho AI (khi nào trả lời, khi nào im lặng)\n"
        "• <code>/auto rule clear</code> — Khôi phục quy tắc mặc định\n"
        "• <code>/auto pause 15</code> — Đặt số phút AI tạm ngưng ở đoạn chat bạn vừa tự trả lời (mặc định 15p)\n"
        "• <code>/auto resume</code> — Bỏ tạm ngưng ngay cho tất cả các đoạn chat\n"
    )


def handle_auto_command(chat_id: int | str, arg: str, msg_id: int | None = None, thread_id: int | None = None) -> None:
    """Handle Owner-only /auto commands in DM."""
    raw = (arg or "").strip()
    sub, _, rest = raw.partition(" ")
    sub_low = sub.lower().strip()
    rest = rest.strip()

    def _send(html_text: str, reply_markup: dict[str, Any] | None = None) -> None:
        bot_core.send_telegram_html(
            chat_id,
            html_text,
            reply_to_message_id=msg_id,
            reply_markup=reply_markup,
            message_thread_id=thread_id,
            log_to_memory=False,
        )

    if sub_low in ("", "status", "st", "info"):
        with _STATE_LOCK:
            state = _load_state()
        _send(_render_status_html(state), reply_markup=_build_main_keyboard(state))
        return

    if sub_low in ("help", "h", "?"):
        with _STATE_LOCK:
            state = _load_state()
        _send(_render_help_html(), reply_markup=_build_main_keyboard(state))
        return

    if sub_low in ("on", "enable", "bat"):
        with _STATE_LOCK:
            state = _load_state()
            state["enabled"] = True
            state["pending_input"] = None
            windows = list(state.get("windows") or [])
            _save_state(state)
        if not windows:
            banner = "<b>Đã BẬT Auto-Reply.</b> Bạn chưa đặt khung giờ — bấm chọn nhanh khung giờ bên dưới để kích hoạt ngay."
        else:
            now_vn = datetime.datetime.now(VN_TZ)
            in_win = is_within_active_windows(windows, now_vn)
            note = "đang trong khung giờ, sẵn sàng phản hồi ngay" if in_win else "hiện ngoài khung giờ, sẽ tự chạy khi tới giờ"
            banner = f"<b>Đã BẬT Auto-Reply</b> ({note}). Bạn có thể đổi khung giờ, thời gian tạm ngưng hoặc quy tắc AI ngay bên dưới:"
        _send(_render_status_html(state, banner=banner), reply_markup=_build_main_keyboard(state))
        return

    if sub_low in ("off", "disable", "tat"):
        with _STATE_LOCK:
            state = _load_state()
            state["enabled"] = False
            state["pending_input"] = None
            _save_state(state)
        _send(
            _render_status_html(state, banner="<b>Đã TẮT chế độ Auto-Reply.</b> AI sẽ không tự động trả lời tin nhắn nào nữa."),
            reply_markup=_build_main_keyboard(state),
        )
        return

    if sub_low in ("time", "window", "windows", "gio", "schedule"):
        windows, err = parse_windows_spec(rest)
        if err:
            with _STATE_LOCK:
                state = _load_state()
            _send(err, reply_markup=_build_main_keyboard(state))
            return
        with _STATE_LOCK:
            state = _load_state()
            state["windows"] = windows
            state["pending_input"] = None
            _save_state(state)
        banner = (
            "Đã <b>xóa toàn bộ khung giờ</b>."
            if not windows
            else f"<b>Đã cập nhật khung giờ:</b> <code>{_html.escape(', '.join(windows))}</code>"
        )
        _send(_render_status_html(state, banner=banner), reply_markup=_build_main_keyboard(state))
        return

    if sub_low in ("rule", "rules", "prompt", "quytac"):
        if not rest:
            with _STATE_LOCK:
                state = _load_state()
            _send(
                f"<b>Quy tắc AI hiện tại:</b>\n<i>{_html.escape(str(state.get('rule') or _DEFAULT_RULE))}</i>\n\n"
                "Chọn nhanh kịch bản bên dưới hoặc bấm <b>Nhập quy tắc tùy chỉnh</b>:",
                reply_markup=_build_rule_keyboard(state),
            )
            return
        with _STATE_LOCK:
            state = _load_state()
            if rest.lower() in ("clear", "reset", "default"):
                state["rule"] = _DEFAULT_RULE
                banner = "Đã khôi phục <b>quy tắc AI mặc định</b>."
            else:
                state["rule"] = rest
                banner = "<b>Đã cập nhật quy tắc quyết định cho AI.</b>"
            state["pending_input"] = None
            _save_state(state)
        _send(_render_status_html(state, banner=banner), reply_markup=_build_main_keyboard(state))
        return

    if sub_low in ("pause", "cooldown", "ngung"):
        if not rest:
            with _STATE_LOCK:
                state = _load_state()
            _send(
                f"<b>Chọn thời gian tạm ngưng khi bạn tự trả lời</b> (hiện tại: <b>{state.get('pause_minutes', DEFAULT_PAUSE_MINUTES)} phút</b>):",
                reply_markup=_build_pause_keyboard(state),
            )
            return
        if not rest.isdigit():
            _send("Nhập số phút hợp lệ, ví dụ: <code>/auto pause 15</code> (nhập <code>0</code> để tắt tạm ngưng).")
            return
        mins = int(rest)
        if mins < 0 or mins > 1440:
            _send("Số phút tạm ngưng phải từ <code>0</code> đến <code>1440</code> (24 giờ).")
            return
        with _STATE_LOCK:
            state = _load_state()
            state["pause_minutes"] = mins
            state["pending_input"] = None
            _save_state(state)
        _send(
            _render_status_html(state, banner=f"Đã đặt thời gian tạm ngưng thành <b>{mins} phút</b>."),
            reply_markup=_build_main_keyboard(state),
        )
        return

    if sub_low in ("style", "phongcach", "profile"):
        with _STATE_LOCK:
            state = _load_state()
        sp = str(state.get("style_profile") or "").strip()
        profiles = state.get("contact_profiles") or {}
        known = [p for p in profiles.values() if isinstance(p, dict) and p.get("self") and p.get("peer")]
        top_lines = [
            f"  - {_html.escape(str(p.get('name') or ''))}: xưng <b>{_html.escape(p['self'])}</b> / gọi <b>{_html.escape(p['peer'])}</b>"
            for p in known[:12]
        ]
        addr_block = "\n".join(top_lines) if top_lines else "  (Chưa có liên hệ nào được lưu xưng hô)"
        sp_html = _html.escape(sp) if sp else "(Chưa nạp Style Profile từ lịch sử — bot vẫn đang tự học dần từ các tin bạn nhắn)"
        _send(
            "<b>HỒ SƠ PHONG CÁCH &amp; XƯNG HÔ AI</b>\n\n"
            f"<b>Phong cách đã học:</b>\n<i>{sp_html}</i>\n\n"
            f"<b>Xưng hô theo liên hệ ({len(known)} người):</b>\n{addr_block}",
            reply_markup=_build_main_keyboard(state),
        )
        return

    if sub_low in ("resume", "unpause"):
        with _STATE_LOCK:
            state = _load_state()
            count = len(state.get("paused_until") or {})
            state["paused_until"] = {}
            _save_state(state)
        _send(
            _render_status_html(state, banner=f"Đã bỏ tạm ngưng cho <b>{count}</b> cuộc chat."),
            reply_markup=_build_main_keyboard(state),
        )
        return

    _send(
        f"Không nhận diện được lệnh phụ <code>{_html.escape(sub)}</code>.\n"
        "Gõ <code>/auto help</code> để xem hướng dẫn."
    )


def handle_callback_query(callback_query: dict[str, Any]) -> bool:
    """Handle Owner-only inline button callbacks with `biz:` prefix. Returns True if handled."""
    data = (callback_query.get("data") or "").strip()
    if not data.startswith("biz:"):
        return False

    cb_id = callback_query.get("id")
    sender = callback_query.get("from") or {}
    if str(sender.get("id") or "") != OWNER_USER_ID:
        if cb_id:
            bot_core.answer_callback_query(cb_id, "")
        return True

    msg = callback_query.get("message") or {}
    chat_id = (msg.get("chat") or {}).get("id")
    msg_id = msg.get("message_id")
    if not chat_id or not msg_id:
        if cb_id:
            bot_core.answer_callback_query(cb_id, "")
        return True

    parts = data.split(":")
    action = parts[1] if len(parts) > 1 else ""
    value = parts[2] if len(parts) > 2 else ""

    def _refresh_panel(state: dict[str, Any], toast: str = "", banner: str = "") -> None:
        if cb_id:
            bot_core.answer_callback_query(cb_id, toast)
        bot_core.edit_telegram_html(
            chat_id,
            msg_id,
            _render_status_html(state, banner=banner),
            reply_markup=_build_main_keyboard(state),
        )

    if action == "refresh":
        with _STATE_LOCK:
            state = _load_state()
            state["pending_input"] = None
            _save_state(state)
        _refresh_panel(state, toast="Đã cập nhật")
        return True

    if action == "cancel_input":
        with _STATE_LOCK:
            state = _load_state()
            state["pending_input"] = None
            _save_state(state)
        _refresh_panel(state, toast="Đã hủy nhập")
        return True

    if action == "toggle":
        new_enabled = value == "on"
        with _STATE_LOCK:
            state = _load_state()
            state["enabled"] = new_enabled
            state["pending_input"] = None
            _save_state(state)
        banner = "<b>Đã BẬT Auto-Reply.</b>" if new_enabled else "<b>Đã TẮT Auto-Reply.</b>"
        _refresh_panel(state, toast="Đã BẬT" if new_enabled else "Đã TẮT", banner=banner)
        return True

    if action == "time":
        with _STATE_LOCK:
            state = _load_state()
            state["pending_input"] = None
            if value == "clear":
                state["windows"] = []
                toast = "Đã xóa khung giờ"
                banner = "Đã <b>xóa toàn bộ khung giờ</b>."
            elif value in _PRESET_WINDOWS:
                label, wins = _PRESET_WINDOWS[value]
                state["windows"] = list(wins)
                toast = f"Đã đặt: {label}"
                banner = f"<b>Đã đặt khung giờ:</b> <code>{_html.escape(', '.join(wins))}</code>"
            else:
                toast = "Khung giờ không hợp lệ"
                banner = ""
            _save_state(state)
        _refresh_panel(state, toast=toast, banner=banner)
        return True

    if action == "resume":
        with _STATE_LOCK:
            state = _load_state()
            count = len(state.get("paused_until") or {})
            state["paused_until"] = {}
            _save_state(state)
        _refresh_panel(
            state,
            toast=f"Đã bỏ tạm ngưng {count} chat",
            banner=f"Đã bỏ tạm ngưng cho <b>{count}</b> cuộc chat.",
        )
        return True

    if action == "menu" and value == "pause":
        with _STATE_LOCK:
            state = _load_state()
        if cb_id:
            bot_core.answer_callback_query(cb_id)
        cur = int(state.get("pause_minutes") or DEFAULT_PAUSE_MINUTES)
        bot_core.edit_telegram_html(
            chat_id,
            msg_id,
            "<b>CẤU HÌNH THỜI GIAN TẠM NGƯNG (HUMAN TAKEOVER)</b>\n"
            f"• Hiện tại: <b>{cur} phút</b>\n"
            "• Khi bạn tự nhắn trong một cuộc chat, AI sẽ tự động im lặng trong khoảng thời gian này.\n\n"
            "<i>Chọn mức thời gian bên dưới:</i>",
            reply_markup=_build_pause_keyboard(state),
        )
        return True

    if action == "pause" and value.isdigit():
        mins = int(value)
        with _STATE_LOCK:
            state = _load_state()
            state["pause_minutes"] = mins
            state["pending_input"] = None
            _save_state(state)
        _refresh_panel(
            state,
            toast=f"Tạm ngưng {mins} phút",
            banner=f"Đã đặt thời gian tạm ngưng thành <b>{mins} phút</b>.",
        )
        return True

    if action == "menu" and value == "rule":
        with _STATE_LOCK:
            state = _load_state()
        if cb_id:
            bot_core.answer_callback_query(cb_id)
        cur_rule = str(state.get("rule") or _DEFAULT_RULE)
        bot_core.edit_telegram_html(
            chat_id,
            msg_id,
            "<b>CẤU HÌNH QUY TẮC AI AUTO-REPLY</b>\n\n"
            f"<b>Quy tắc hiện tại:</b>\n<i>{_html.escape(cur_rule)}</i>\n\n"
            "<i>Chọn nhanh mẫu bên dưới hoặc bấm nhập quy tắc riêng:</i>",
            reply_markup=_build_rule_keyboard(state),
        )
        return True

    if action == "rule" and value in _PRESET_RULES:
        label, rule_text = _PRESET_RULES[value]
        with _STATE_LOCK:
            state = _load_state()
            state["rule"] = rule_text
            state["pending_input"] = None
            _save_state(state)
        _refresh_panel(
            state,
            toast=f"Đã chọn: {label}",
            banner=f"<b>Đã áp dụng quy tắc:</b> {_html.escape(label)}",
        )
        return True

    if action == "ask" and value in ("time", "rule"):
        with _STATE_LOCK:
            state = _load_state()
            state["pending_input"] = {
                "mode": value,
                "expires_at": int(time.time()) + _PENDING_INPUT_TTL,
            }
            _save_state(state)
        if cb_id:
            bot_core.answer_callback_query(cb_id, "Gửi tin nhắn mới để lưu")
        if value == "time":
            prompt_html = (
                "<b>NHẬP KHUNG GIỜ AUTO-REPLY (UTC+7)</b>\n"
                "Hãy nhắn trực tiếp khung giờ bạn muốn (hỗ trợ nhiều khung giờ và qua đêm):\n"
                "• Ví dụ 1: <code>12:00-13:30, 22:00-08:00</code>\n"
                "• Ví dụ 2: <code>09:00-11:30</code>\n"
                "• Hoặc gõ <code>all</code> để bật 24/7"
            )
        else:
            prompt_html = (
                "<b>NHẬP QUY TẮC AI TÙY CHỈNH</b>\n"
                "Hãy nhắn trực tiếp nội dung hướng dẫn cho AI.\n"
                "• Ví dụ: <i>Đang đi công tác Đà Nẵng tới thứ 6, khách hỏi báo giá thì hẹn thứ 2, còn lại nhắn ngắn gọn sẽ liên hệ lại.</i>\n"
                "• Gõ <code>default</code> để khôi phục mặc định."
            )
        bot_core.edit_telegram_html(
            chat_id,
            msg_id,
            prompt_html,
            reply_markup=_build_cancel_input_keyboard(),
        )
        return True

    if cb_id:
        bot_core.answer_callback_query(cb_id, "")
    return True


def try_handle_owner_dm_input(
    chat_id: int | str,
    text: str,
    msg_id: int | None = None,
    thread_id: int | None = None,
) -> bool:
    """Capture Owner's pending button-prompted input or plain-text `auto ...` shortcuts in DM.

    Returns True if the message was consumed by business_reply.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return False

    # 1. Check active pending_input (from clicking "Nhập khung giờ khác" / "Nhập quy tắc tùy chỉnh")
    now_ts = time.time()
    pending: dict[str, Any] | None = None
    with _STATE_LOCK:
        state = _load_state()
        raw_pending = state.get("pending_input")
        if isinstance(raw_pending, dict):
            if float(raw_pending.get("expires_at") or 0) > now_ts:
                pending = dict(raw_pending)
            else:
                state["pending_input"] = None
                _save_state(state)

    if pending:
        mode = pending.get("mode")
        if cleaned.lower() in ("hủy", "huy", "cancel"):
            with _STATE_LOCK:
                state = _load_state()
                state["pending_input"] = None
                _save_state(state)
            bot_core.send_telegram_html(
                chat_id,
                _render_status_html(state, banner="Đã hủy nhập cấu hình."),
                reply_to_message_id=msg_id,
                reply_markup=_build_main_keyboard(state),
                message_thread_id=thread_id,
                log_to_memory=False,
            )
            return True

        if mode == "time":
            windows, err = parse_windows_spec(cleaned)
            if err:
                bot_core.send_telegram_html(
                    chat_id,
                    f"{err}\n\n<i>Gửi lại khung giờ hoặc bấm Hủy bên dưới:</i>",
                    reply_to_message_id=msg_id,
                    reply_markup=_build_cancel_input_keyboard(),
                    message_thread_id=thread_id,
                    log_to_memory=False,
                )
                return True
            with _STATE_LOCK:
                state = _load_state()
                state["windows"] = windows
                state["pending_input"] = None
                _save_state(state)
            banner = (
                "Đã <b>xóa toàn bộ khung giờ</b>."
                if not windows
                else f"<b>Đã lưu khung giờ mới:</b> <code>{_html.escape(', '.join(windows))}</code>"
            )
            bot_core.send_telegram_html(
                chat_id,
                _render_status_html(state, banner=banner),
                reply_to_message_id=msg_id,
                reply_markup=_build_main_keyboard(state),
                message_thread_id=thread_id,
                log_to_memory=False,
            )
            return True

        if mode == "rule":
            with _STATE_LOCK:
                state = _load_state()
                if cleaned.lower() in ("clear", "reset", "default"):
                    state["rule"] = _DEFAULT_RULE
                    banner = "Đã khôi phục <b>quy tắc AI mặc định</b>."
                else:
                    state["rule"] = cleaned
                    banner = "<b>Đã lưu quy tắc AI mới.</b>"
                state["pending_input"] = None
                _save_state(state)
            bot_core.send_telegram_html(
                chat_id,
                _render_status_html(state, banner=banner),
                reply_to_message_id=msg_id,
                reply_markup=_build_main_keyboard(state),
                message_thread_id=thread_id,
                log_to_memory=False,
            )
            return True

    # 2. Support plain-text `auto`, `auto on`, `auto off`, `auto status`, `auto help` without leading `/`
    low = cleaned.lower()
    if low == "auto":
        handle_auto_command(chat_id, "", msg_id=msg_id, thread_id=thread_id)
        return True
    if low.startswith("auto "):
        first_sub = low.split(None, 2)[1]
        if first_sub in ("on", "off", "enable", "disable", "bat", "tat", "status", "st", "info", "help", "time", "gio", "rule", "pause", "resume"):
            handle_auto_command(chat_id, cleaned[5:].strip(), msg_id=msg_id, thread_id=thread_id)
            return True

    return False
