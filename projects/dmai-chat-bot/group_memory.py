"""Cloud Group Memory, Owner Auth, and Vision OCR/Summary for @DMAIChat_Bot.

Persists group chat histories, group directory index, and DM draft states in a
private GitHub Secret Gist ($0 cost, Vercel serverless compatible, pure stdlib).
"""

import base64
import datetime
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

# ── CONFIGURATION ─────────────────────────────────────────────────────────────
VN_TZ = datetime.timezone(datetime.timedelta(hours=7))

OWNER_USER_ID = os.environ.get("OWNER_USER_ID", "356033114").strip()
OWNER_USERNAME = os.environ.get("OWNER_USERNAME", "lephuongkhanh").strip().lower().lstrip("@")
_DEFAULT_OPEN_GROUPS = "-1002639761589"
OPEN_GROUP_IDS: set[str] = {
    x.strip()
    for x in os.environ.get("OPEN_GROUP_IDS", _DEFAULT_OPEN_GROUPS).split(",")
    if x.strip()
}
MEMORY_GIST_ID = os.environ.get("MEMORY_GIST_ID", "").strip()
MEMORY_GIST_TOKEN = os.environ.get("MEMORY_GIST_TOKEN", "").strip()
GROUP_MAX_MESSAGES = int(os.environ.get("GROUP_MAX_MESSAGES", "350") or "350")
MAX_PENDING_DRAFTS = 15

INDEX_FILENAME = "groups_index.json"
STATE_FILENAME = "owner_state.json"
MENTIONS_FILENAME = "owner_mentions.json"
MAX_STORED_MENTIONS = 150

# Local fallback path for non-Vercel dev/test or VPS persistent Docker volume (/data/memory)
_IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
_DMAI_DATA_DIR = os.environ.get("DMAI_DATA_DIR", "").strip()
_LOCAL_DIR = (
    "/tmp/dmai_memory"
    if _IS_VERCEL
    else (
        os.path.join(_DMAI_DATA_DIR, "memory")
        if _DMAI_DATA_DIR
        else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".memory_cache")
    )
)

# Short in-memory cache for warm Vercel containers (read path optimization)
_GIST_FILES_CACHE: dict[str, Any] = {"ts": 0.0, "files": None}
_GIST_CACHE_TTL = 8.0


def _load_local_env_fallback() -> None:
    """Load MEMORY_GIST_* / OWNER_* from project or workspace .env if not in os.environ."""
    global OWNER_USER_ID, OWNER_USERNAME, MEMORY_GIST_ID, MEMORY_GIST_TOKEN
    candidates = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env.local"),
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env"),
    ]
    for path in candidates:
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                for raw in f:
                    line = raw.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k == "OWNER_USER_ID" and not os.environ.get("OWNER_USER_ID") and v:
                        OWNER_USER_ID = v
                    elif k == "OWNER_USERNAME" and not os.environ.get("OWNER_USERNAME") and v:
                        OWNER_USERNAME = v.lower().lstrip("@")
                    elif k == "MEMORY_GIST_ID" and not MEMORY_GIST_ID and v:
                        MEMORY_GIST_ID = v
                    elif k == "MEMORY_GIST_TOKEN" and not MEMORY_GIST_TOKEN and v:
                        MEMORY_GIST_TOKEN = v
        except Exception:
            pass


_load_local_env_fallback()


# ── OWNER AUTHENTICATION ──────────────────────────────────────────────────────
def is_owner_user(user: dict[str, Any] | None) -> bool:
    """Return True strictly if the Telegram user object matches the configured Owner."""
    if not user or not isinstance(user, dict):
        return False
    uid = str(user.get("id", "")).strip()
    uname = (user.get("username") or "").strip().lower().lstrip("@")
    if OWNER_USER_ID and uid == OWNER_USER_ID:
        return True
    if OWNER_USERNAME and uname and uname == OWNER_USERNAME:
        return True
    return False


def get_owner_chat_id() -> int | None:
    """Return numeric DM chat ID for the Owner."""
    if OWNER_USER_ID and OWNER_USER_ID.lstrip("-").isdigit():
        return int(OWNER_USER_ID)
    return None


def is_open_group(chat_id: Any) -> bool:
    """Return True if chat_id is explicitly whitelisted for all members to interact with the bot."""
    if chat_id is None:
        return False
    return str(chat_id).strip() in OPEN_GROUP_IDS


# ── GIST PERSISTENCE LAYER ────────────────────────────────────────────────────
def _gist_configured() -> bool:
    return bool(MEMORY_GIST_ID and MEMORY_GIST_TOKEN)


def _group_filename(chat_id: Any) -> str:
    return f"group_{str(chat_id)}.json"


def _gist_headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {MEMORY_GIST_TOKEN}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "DMAIChat_Bot/3.0",
        "Content-Type": "application/json",
    }


def _fetch_all_gist_files(force: bool = False) -> dict[str, dict[str, Any]]:
    """Fetch Gist file metadata/content map from GitHub API."""
    if not _gist_configured():
        return {}
    now = time.time()
    if not force and _GIST_FILES_CACHE["files"] is not None and (now - _GIST_FILES_CACHE["ts"]) < _GIST_CACHE_TTL:
        return _GIST_FILES_CACHE["files"]
    url = f"https://api.github.com/gists/{MEMORY_GIST_ID}"
    req = urllib.request.Request(url, headers=_gist_headers(), method="GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            files = data.get("files") or {}
            _GIST_FILES_CACHE["ts"] = now
            _GIST_FILES_CACHE["files"] = files
            return files
    except Exception as exc:
        print(f"⚠️ Gist GET error: {exc}")
        return _GIST_FILES_CACHE["files"] or {}


def _read_json_file(filename: str, default: Any, force: bool = False) -> Any:
    """Read a JSON file from Secret Gist (with raw_url fallback if truncated) or local cache."""
    if _gist_configured():
        files = _fetch_all_gist_files(force=force)
        file_obj = files.get(filename)
        if not file_obj:
            return default
        content = file_obj.get("content")
        if file_obj.get("truncated") and file_obj.get("raw_url"):
            try:
                req = urllib.request.Request(
                    file_obj["raw_url"],
                    headers={"Authorization": f"Bearer {MEMORY_GIST_TOKEN}", "User-Agent": "DMAIChat_Bot/3.0"},
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    content = resp.read().decode("utf-8")
            except Exception as exc:
                print(f"⚠️ Gist raw_url fetch error ({filename}): {exc}")
                return default
        if not content:
            return default
        try:
            return json.loads(content)
        except Exception:
            return default

    # Local fallback
    local_path = os.path.join(_LOCAL_DIR, filename)
    if os.path.exists(local_path):
        try:
            with open(local_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def _patch_gist_files(file_map: dict[str, Any]) -> bool:
    """Patch one or more JSON files in Secret Gist in a single HTTP request."""
    if _gist_configured():
        payload_files: dict[str, dict[str, str]] = {}
        for fname, obj in file_map.items():
            serialized = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
            payload_files[fname] = {"content": serialized}
        url = f"https://api.github.com/gists/{MEMORY_GIST_ID}"
        req = urllib.request.Request(
            url,
            data=json.dumps({"files": payload_files}, ensure_ascii=False).encode("utf-8"),
            headers=_gist_headers(),
            method="PATCH",
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("files"):
                    _GIST_FILES_CACHE["ts"] = time.time()
                    _GIST_FILES_CACHE["files"] = data["files"]
                return True
        except Exception as exc:
            print(f"⚠️ Gist PATCH error: {exc}")
            return False

    # Local fallback
    try:
        os.makedirs(_LOCAL_DIR, exist_ok=True)
        for fname, obj in file_map.items():
            with open(os.path.join(_LOCAL_DIR, fname), "w", encoding="utf-8") as f:
                json.dump(obj, f, ensure_ascii=False, indent=2)
        return True
    except Exception as exc:
        print(f"⚠️ Local memory write error: {exc}")
        return False


# ── TELEGRAM FILE DOWNLOAD + GEMINI VISION ────────────────────────────────────
def download_telegram_file_b64(token: str, file_id: str, max_bytes: int = 4_500_000) -> tuple[str | None, str]:
    """Download a Telegram file by file_id and return (base64_str, mime_type)."""
    if not token or not file_id:
        return None, "image/jpeg"
    try:
        meta_url = f"https://api.telegram.org/bot{token}/getFile?file_id={urllib.parse.quote(file_id)}"
        with urllib.request.urlopen(meta_url, timeout=8) as resp:
            meta = json.loads(resp.read().decode("utf-8"))
        if not meta.get("ok"):
            return None, "image/jpeg"
        result = meta.get("result") or {}
        file_path = result.get("file_path")
        file_size = result.get("file_size") or 0
        if not file_path or (file_size and file_size > max_bytes):
            return None, "image/jpeg"

        dl_url = f"https://api.telegram.org/file/bot{token}/{file_path}"
        with urllib.request.urlopen(dl_url, timeout=12) as resp:
            raw = resp.read()
        if len(raw) > max_bytes:
            return None, "image/jpeg"

        ext = os.path.splitext(file_path)[1].lower()
        mime_map = {
            ".png": "image/png",
            ".webp": "image/webp",
            ".gif": "image/gif",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
        }
        mime = mime_map.get(ext, "image/jpeg")
        return base64.b64encode(raw).decode("ascii"), mime
    except Exception as exc:
        print(f"⚠️ Telegram file download warning: {exc}")
        return None, "image/jpeg"


def extract_image_summary(token: str, file_id: str, gemini_api_key: str, caption: str = "") -> str | None:
    """Use Gemini 2.5 Flash Vision (fast, no-thinking) to OCR/summarize a group screenshot/photo."""
    if not token or not file_id or not gemini_api_key:
        return None
    b64, mime = download_telegram_file_b64(token, file_id)
    if not b64:
        return None

    prompt = (
        "Đọc nhanh và tóm tắt súc tích (tối đa 3-4 dòng tiếng Việt, dưới 380 ký tự) nội dung bức ảnh này "
        "để lưu làm ngữ cảnh chat công việc.\n"
        "Nếu là ảnh chụp màn hình chat, bảng số liệu KPI/SQL/Excel, biểu đồ hoặc thông báo: "
        "hãy trích xuất CHÍNH XÁC các con số, tên chỉ số, tên khu vực/dịch vụ, mốc thời gian và kết luận chính. "
        "Không rào đón."
    )
    if caption:
        prompt += f"\nCaption đi kèm ảnh: {caption}"

    for model_name in ("gemini-3.1-flash-lite", "gemini-2.5-flash", "gemini-3.5-flash-lite"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={gemini_api_key}"
        gen_cfg: dict[str, Any] = {
            "maxOutputTokens": 280,
            "temperature": 0.1,
        }
        if model_name == "gemini-2.5-flash":
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": mime, "data": b64}},
                    ]
                }
            ],
            "generationConfig": gen_cfg,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            candidates = res.get("candidates") or []
            if candidates and candidates[0].get("content", {}).get("parts"):
                parts = candidates[0]["content"]["parts"]
                text = "".join(p.get("text", "") for p in parts if not p.get("thought") and p.get("text")).strip()
                if text:
                    return re.sub(r"\s+", " ", text)[:420]
        except Exception as exc:
            print(f"⚠️ Vision OCR ({model_name}) warning: {exc}")
            continue
    return None


# ── MESSAGE NORMALIZATION & LOGGING ───────────────────────────────────────────
def _format_sender(user: dict[str, Any] | None) -> str:
    if not user:
        return "Unknown"
    first = (user.get("first_name") or "").strip()
    last = (user.get("last_name") or "").strip()
    full = f"{first} {last}".strip()
    uname = (user.get("username") or "").strip()
    if full and uname:
        return f"{full} (@{uname})"
    return full or (f"@{uname}" if uname else f"User#{user.get('id', '?')}")


def _extract_photo_file_id(message: dict[str, Any]) -> str | None:
    photos = message.get("photo")
    if isinstance(photos, list) and photos:
        # Prefer largest <= 1.2MB for sharp OCR of tables/screenshots
        for candidate in reversed(photos):
            if (candidate.get("file_size") or 0) <= 1_200_000:
                return candidate.get("file_id")
        return photos[-1].get("file_id")
    doc = message.get("document")
    if isinstance(doc, dict):
        mime = (doc.get("mime_type") or "").lower()
        if mime.startswith("image/"):
            return doc.get("file_id")
    return None


def _extract_media_tag(message: dict[str, Any]) -> str:
    if message.get("photo"):
        return "photo"
    if message.get("document"):
        doc = message["document"]
        fname = doc.get("file_name") or "file"
        return f"document:{fname[:60]}"
    if message.get("voice"):
        dur = message["voice"].get("duration", 0)
        return f"voice:{dur}s"
    if message.get("audio"):
        return f"audio:{(message['audio'].get('title') or 'audio')[:40]}"
    if message.get("video"):
        return "video"
    if message.get("video_note"):
        return "video_note"
    if message.get("sticker"):
        emoji = message["sticker"].get("emoji") or ""
        return f"sticker:{emoji}"
    if message.get("poll"):
        q = (message["poll"].get("question") or "")[:80]
        return f"poll:{q}"
    if message.get("location"):
        return "location"
    return ""


def _extract_forward_info(message: dict[str, Any]) -> str:
    fwd_origin = message.get("forward_origin")
    if isinstance(fwd_origin, dict):
        ftype = fwd_origin.get("type")
        if ftype == "user" and fwd_origin.get("sender_user"):
            return _format_sender(fwd_origin["sender_user"])
        if ftype == "hidden_user":
            return fwd_origin.get("sender_user_name") or "Hidden user"
        if ftype in ("chat", "channel"):
            ch = fwd_origin.get("sender_chat") or fwd_origin.get("chat") or {}
            return ch.get("title") or ch.get("username") or "Channel"
    if message.get("forward_from"):
        return _format_sender(message["forward_from"])
    if message.get("forward_from_chat"):
        return message["forward_from_chat"].get("title") or "Channel"
    if message.get("forward_sender_name"):
        return str(message["forward_sender_name"])
    return ""


def record_group_message(
    message: dict[str, Any],
    token: str = "",
    gemini_api_key: str = "",
    is_edited: bool = False,
    enable_eager_vision: bool = True,
) -> dict[str, Any] | None:
    """Silently log any group/supergroup message into Secret Gist."""
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    chat_type = chat.get("type", "")
    if not chat_id or chat_type not in ("group", "supergroup"):
        return None

    msg_id = message.get("message_id")
    if not msg_id:
        return None

    text = (message.get("text") or message.get("caption") or "").strip()
    photo_id = _extract_photo_file_id(message)
    media_tag = _extract_media_tag(message)

    # Skip pure service events (pin, join, left) that have no text/media
    if not text and not photo_id and not media_tag:
        return None

    ts = int(message.get("date") or time.time())
    dt_vn = datetime.datetime.fromtimestamp(ts, tz=VN_TZ)
    sender = message.get("from") or {}
    sender_label = _format_sender(sender)

    record: dict[str, Any] = {
        "id": int(msg_id),
        "ts": ts,
        "t": dt_vn.strftime("%m-%d %H:%M"),
        "uid": sender.get("id"),
        "u": sender_label,
        "txt": text[:1500] if text else "",
    }
    if is_owner_user(sender):
        record["is_owner"] = True
    if sender.get("is_bot"):
        record["is_bot"] = True
    if is_edited:
        record["edited"] = True

    thread_id = message.get("message_thread_id")
    if thread_id:
        record["thread_id"] = int(thread_id)

    reply_to = message.get("reply_to_message")
    if isinstance(reply_to, dict) and reply_to.get("message_id"):
        record["reply_id"] = int(reply_to["message_id"])
        record["reply_u"] = _format_sender(reply_to.get("from"))
        r_txt = (reply_to.get("text") or reply_to.get("caption") or "").strip()
        if r_txt:
            record["reply_txt"] = r_txt[:140]

    fwd = _extract_forward_info(message)
    if fwd:
        record["fwd"] = fwd[:80]

    if media_tag:
        record["media"] = media_tag
    if photo_id:
        record["photo_id"] = photo_id
        if enable_eager_vision and token and gemini_api_key and not is_edited:
            vision_summary = extract_image_summary(token, photo_id, gemini_api_key, caption=text)
            if vision_summary:
                record["vision"] = vision_summary

    # Read latest from Gist before patching to minimize concurrent overwrite risk
    gfile = _group_filename(chat_id)
    existing: list[dict[str, Any]] = _read_json_file(gfile, [], force=True)
    if not isinstance(existing, list):
        existing = []

    by_id: dict[int, dict[str, Any]] = {}
    for item in existing:
        if isinstance(item, dict) and item.get("id") is not None:
            by_id[int(item["id"])] = item

    # Preserve previously extracted vision text if edited message updates caption only
    prev = by_id.get(int(msg_id))
    if prev and prev.get("vision") and not record.get("vision"):
        record["vision"] = prev["vision"]

    by_id[int(msg_id)] = record
    merged = sorted(by_id.values(), key=lambda m: (m.get("ts", 0), m.get("id", 0)))
    if len(merged) > GROUP_MAX_MESSAGES:
        merged = merged[-GROUP_MAX_MESSAGES:]

    # Update groups_index.json in the same PATCH when needed
    patch_payload: dict[str, Any] = {gfile: merged}
    index: dict[str, Any] = _read_json_file(INDEX_FILENAME, {}, force=False)
    if not isinstance(index, dict):
        index = {}
    cid_str = str(chat_id)
    title = (chat.get("title") or f"Group {chat_id}").strip()
    old_meta = index.get(cid_str) or {}
    need_index_update = (
        cid_str not in index
        or old_meta.get("title") != title
        or old_meta.get("status") != "active"
        or (ts - int(old_meta.get("last_active_ts", 0))) >= 180
        or len(merged) % 5 == 0
    )
    if need_index_update:
        index[cid_str] = {
            "chat_id": int(chat_id),
            "title": title,
            "type": chat_type,
            "username": chat.get("username") or "",
            "status": "active",
            "last_active_ts": ts,
            "last_active_str": dt_vn.strftime("%Y-%m-%d %H:%M"),
            "msg_count": len(merged),
        }
        patch_payload[INDEX_FILENAME] = index

    _patch_gist_files(patch_payload)
    return record


def record_bot_outgoing_message(
    chat_id: Any,
    text: str,
    sent_result: dict[str, Any] | None = None,
    reply_to_message_id: int | None = None,
    as_owner_proxy: bool = False,
) -> None:
    """Record @DMAIChat_Bot's own reply inside a group so future context stays coherent."""
    try:
        cid_int = int(chat_id)
    except Exception:
        return
    if cid_int >= 0:
        return  # Only log group chats

    res = (sent_result or {}).get("result") or {}
    msg_id = res.get("message_id") or int(time.time() * 1000)
    ts = int(res.get("date") or time.time())
    dt_vn = datetime.datetime.fromtimestamp(ts, tz=VN_TZ)
    plain = re.sub(r"<[^>]+>", "", text or "").strip()
    if not plain:
        return

    record: dict[str, Any] = {
        "id": int(msg_id),
        "ts": ts,
        "t": dt_vn.strftime("%m-%d %H:%M"),
        "u": "Khanh (qua @DMAIChat_Bot)" if as_owner_proxy else "@DMAIChat_Bot",
        "is_bot": True,
        "txt": plain[:1500],
    }
    if as_owner_proxy:
        record["is_owner"] = True
    if reply_to_message_id:
        record["reply_id"] = int(reply_to_message_id)

    gfile = _group_filename(cid_int)
    existing: list[dict[str, Any]] = _read_json_file(gfile, [], force=True)
    if not isinstance(existing, list):
        existing = []
    by_id = {int(m["id"]): m for m in existing if isinstance(m, dict) and m.get("id") is not None}
    by_id[int(msg_id)] = record
    merged = sorted(by_id.values(), key=lambda m: (m.get("ts", 0), m.get("id", 0)))[-GROUP_MAX_MESSAGES:]
    _patch_gist_files({gfile: merged})


def update_group_membership(chat: dict[str, Any], status: str) -> dict[str, Any]:
    """Track when @DMAIChat_Bot is added to or removed from a group."""
    chat_id = chat.get("id")
    if not chat_id:
        return {}
    index: dict[str, Any] = _read_json_file(INDEX_FILENAME, {}, force=True)
    if not isinstance(index, dict):
        index = {}
    cid_str = str(chat_id)
    now_ts = int(time.time())
    dt_vn = datetime.datetime.fromtimestamp(now_ts, tz=VN_TZ)
    prev = index.get(cid_str) or {}
    meta = {
        "chat_id": int(chat_id),
        "title": (chat.get("title") or prev.get("title") or f"Group {chat_id}").strip(),
        "type": chat.get("type") or prev.get("type") or "group",
        "username": chat.get("username") or prev.get("username") or "",
        "status": "active" if status in ("member", "administrator", "creator") else "left",
        "last_active_ts": prev.get("last_active_ts") or now_ts,
        "last_active_str": prev.get("last_active_str") or dt_vn.strftime("%Y-%m-%d %H:%M"),
        "msg_count": prev.get("msg_count", 0),
    }
    index[cid_str] = meta
    _patch_gist_files({INDEX_FILENAME: index})
    return meta


# ── RETRIEVAL & FORMATTING FOR LLM ────────────────────────────────────────────
def list_groups(active_only: bool = True) -> list[dict[str, Any]]:
    index: dict[str, Any] = _read_json_file(INDEX_FILENAME, {}, force=True)
    if not isinstance(index, dict):
        return []
    items = list(index.values())
    if active_only:
        items = [g for g in items if g.get("status", "active") == "active"]
    items.sort(key=lambda g: g.get("last_active_ts", 0), reverse=True)
    return items


def get_group_meta(chat_id: Any) -> dict[str, Any] | None:
    index: dict[str, Any] = _read_json_file(INDEX_FILENAME, {}, force=False)
    if not isinstance(index, dict):
        return None
    return index.get(str(chat_id))


def find_group_by_query(query: str) -> dict[str, Any] | None:
    """Fuzzy-match a group from groups_index by title, chat_id, or keywords."""
    q = (query or "").strip().lower()
    if not q:
        return None
    groups = list_groups(active_only=True)
    if not groups:
        return None

    # 1. Direct chat_id match
    for g in groups:
        if str(g.get("chat_id")) in q:
            return g

    # 2. Exact / substring title match (longest title first for specificity)
    sorted_by_len = sorted(groups, key=lambda g: len(g.get("title", "")), reverse=True)
    for g in sorted_by_len:
        title_l = (g.get("title") or "").lower()
        if title_l and (title_l in q or q in title_l):
            return g

    # 3. Token overlap scoring
    q_tokens = set(re.findall(r"[a-z0-9à-ỹ]+", q))
    best_g = None
    best_score = 0.0
    for g in groups:
        t_tokens = set(re.findall(r"[a-z0-9à-ỹ]+", (g.get("title") or "").lower()))
        if not t_tokens:
            continue
        overlap = len(q_tokens & t_tokens)
        if overlap > 0:
            score = overlap / max(len(t_tokens), 1) + 0.05 * overlap
            if score > best_score:
                best_score = score
                best_g = g
    return best_g if best_score >= 0.45 else None


def get_group_messages(
    chat_id: Any,
    limit: int = 80,
    since_hours: float | None = None,
    today_only: bool = False,
    thread_id: int | None = None,
) -> list[dict[str, Any]]:
    """Fetch stored messages for a group with optional time/count/topic filters."""
    msgs: list[dict[str, Any]] = _read_json_file(_group_filename(chat_id), [], force=True)
    if not isinstance(msgs, list):
        return []

    if thread_id is not None:
        thread_msgs = [m for m in msgs if m.get("thread_id") == int(thread_id)]
        if thread_msgs:
            msgs = thread_msgs

    if today_only:
        now_vn = datetime.datetime.now(VN_TZ)
        start_of_day = now_vn.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        msgs = [m for m in msgs if m.get("ts", 0) >= start_of_day]
    elif since_hours is not None and since_hours > 0:
        cutoff = time.time() - since_hours * 3600.0
        msgs = [m for m in msgs if m.get("ts", 0) >= cutoff]

    if limit and len(msgs) > limit:
        msgs = msgs[-limit:]
    return msgs


def format_transcript(messages: list[dict[str, Any]], max_chars: int = 24000) -> str:
    """Format stored group messages into a clean, compact chronological transcript for LLM."""
    if not messages:
        return "(Chưa có tin nhắn nào được ghi nhận trong khoảng thời gian này.)"

    lines: list[str] = []
    for m in messages:
        t = m.get("t", "")
        u = m.get("u", "Unknown")
        owner_tag = " [KHANH/OWNER]" if m.get("is_owner") and not m.get("is_bot") else ""
        parts: list[str] = []

        if m.get("fwd"):
            parts.append(f"[Fwd từ {m['fwd']}]")
        if m.get("reply_u"):
            r_snippet = f": \"{m['reply_txt']}\"" if m.get("reply_txt") else ""
            parts.append(f"(reply {m['reply_u']}{r_snippet})")
        if m.get("txt"):
            parts.append(m["txt"])
        if m.get("media") and not m.get("vision"):
            parts.append(f"[{m['media']}]")
        if m.get("vision"):
            parts.append(f"[Nội dung ảnh: {m['vision']}]")

        body = " ".join(parts).strip() or "[media]"
        lines.append(f"[{t}] {u}{owner_tag}: {body}")

    # Keep most recent lines within max_chars
    kept: list[str] = []
    total = 0
    for line in reversed(lines):
        if total + len(line) + 1 > max_chars and kept:
            break
        kept.append(line)
        total += len(line) + 1
    kept.reverse()
    return "\n".join(kept)


# ── OWNER DM STATE & PENDING DRAFTS ───────────────────────────────────────────
def load_owner_state() -> dict[str, Any]:
    state = _read_json_file(STATE_FILENAME, None, force=True)
    if not isinstance(state, dict):
        return {"active_dm_group": None, "pending_drafts": {}}
    state.setdefault("active_dm_group", None)
    state.setdefault("pending_drafts", {})
    return state


def save_owner_state(state: dict[str, Any]) -> None:
    drafts = state.get("pending_drafts") or {}
    if len(drafts) > MAX_PENDING_DRAFTS:
        sorted_ids = sorted(drafts.keys(), key=lambda k: drafts[k].get("created_at", 0))
        for old_k in sorted_ids[:-MAX_PENDING_DRAFTS]:
            drafts.pop(old_k, None)
    state["pending_drafts"] = drafts
    _patch_gist_files({STATE_FILENAME: state})


def set_active_dm_group(chat_id: int | None) -> None:
    state = load_owner_state()
    state["active_dm_group"] = int(chat_id) if chat_id is not None else None
    save_owner_state(state)


def get_active_dm_group() -> int | None:
    state = load_owner_state()
    val = state.get("active_dm_group")
    return int(val) if val is not None else None


def save_pending_draft(
    chat_id: int,
    group_title: str,
    draft_text: str,
    instruction: str = "",
    reply_to_message_id: int | None = None,
    thread_id: int | None = None,
) -> str:
    state = load_owner_state()
    draft_id = f"d{int(time.time())}{os.getpid() % 100}"
    state["pending_drafts"][draft_id] = {
        "chat_id": int(chat_id),
        "group_title": group_title,
        "draft": draft_text,
        "instruction": instruction,
        "reply_to_message_id": reply_to_message_id,
        "thread_id": thread_id,
        "created_at": int(time.time()),
    }
    state["active_dm_group"] = int(chat_id)
    save_owner_state(state)
    return draft_id


def get_pending_draft(draft_id: str) -> dict[str, Any] | None:
    state = load_owner_state()
    return (state.get("pending_drafts") or {}).get(draft_id)


def update_pending_draft(draft_id: str, new_draft_text: str) -> dict[str, Any] | None:
    state = load_owner_state()
    draft = (state.get("pending_drafts") or {}).get(draft_id)
    if not draft:
        return None
    draft["draft"] = new_draft_text
    draft["created_at"] = int(time.time())
    save_owner_state(state)
    return draft


def delete_pending_draft(draft_id: str) -> None:
    state = load_owner_state()
    if draft_id in (state.get("pending_drafts") or {}):
        del state["pending_drafts"][draft_id]
        save_owner_state(state)


# ── @OWNER MENTION LOGGING & TASK REMINDER TRACKER ────────────────────────────
def message_mentions_owner(message: dict[str, Any]) -> bool:
    """Return True if a group message tags @lephuongkhanh or uses a Telegram text_mention of Owner."""
    if not isinstance(message, dict):
        return False
    text = (message.get("text") or message.get("caption") or "").strip()
    if OWNER_USERNAME and text:
        if re.search(rf"@{re.escape(OWNER_USERNAME)}\b", text, flags=re.IGNORECASE):
            return True

    entities = (message.get("entities") or []) + (message.get("caption_entities") or [])
    for ent in entities:
        if not isinstance(ent, dict):
            continue
        etype = ent.get("type")
        if etype == "text_mention":
            user = ent.get("user") or {}
            if is_owner_user(user):
                return True
        elif etype == "mention" and text and OWNER_USERNAME:
            off = int(ent.get("offset", 0))
            length = int(ent.get("length", 0))
            chunk = text[off : off + length].strip().lower().lstrip("@")
            if chunk == OWNER_USERNAME:
                return True
    return False


def build_telegram_message_link(chat_id: Any, msg_id: Any, chat_username: str = "") -> str:
    """Build a direct Telegram jump link to a message (works for public groups & all supergroups)."""
    if not chat_id or not msg_id:
        return ""
    if chat_username:
        return f"https://t.me/{chat_username.lstrip('@')}/{msg_id}"
    cid_str = str(chat_id)
    if cid_str.startswith("-100"):
        return f"https://t.me/c/{cid_str[4:]}/{msg_id}"
    return ""


def record_owner_mention(
    message: dict[str, Any],
    recorded_msg: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Log any group message tagging @lephuongkhanh into owner_mentions.json with surrounding context."""
    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if not chat_id or chat.get("type") not in ("group", "supergroup"):
        return None
    msg_id = message.get("message_id")
    if not msg_id:
        return None

    ts = int(message.get("date") or time.time())
    dt_vn = datetime.datetime.fromtimestamp(ts, tz=VN_TZ)
    sender = message.get("from") or {}
    text = (message.get("text") or message.get("caption") or "").strip()
    group_title = (chat.get("title") or f"Group {chat_id}").strip()
    mid = f"m_{chat_id}_{msg_id}"

    # Capture 3 immediately preceding messages from the group so AI understands vague tags like "anh check cái này"
    surrounding: list[str] = []
    try:
        recent = _read_json_file(_group_filename(chat_id), [], force=False)
        if isinstance(recent, list):
            prior = [m for m in recent if isinstance(m, dict) and int(m.get("id", 0)) < int(msg_id)][-3:]
            for pm in prior:
                p_txt = (pm.get("txt") or "").strip()
                p_vis = (pm.get("vision") or "").strip()
                body = " ".join(x for x in [p_txt[:180], f"[Ảnh: {p_vis[:180]}]" if p_vis else ""] if x)
                if body:
                    surrounding.append(f"[{pm.get('t', '')}] {pm.get('u', '')}: {body}")
    except Exception:
        pass

    reply_ctx = ""
    reply_to = message.get("reply_to_message")
    if isinstance(reply_to, dict):
        r_u = _format_sender(reply_to.get("from"))
        r_t = (reply_to.get("text") or reply_to.get("caption") or "").strip()
        if r_t:
            reply_ctx = f"{r_u}: {r_t[:220]}"

    vision_txt = (recorded_msg or {}).get("vision") or ""

    item: dict[str, Any] = {
        "mid": mid,
        "chat_id": int(chat_id),
        "group_title": group_title,
        "msg_id": int(msg_id),
        "ts": ts,
        "t": dt_vn.strftime("%m-%d %H:%M"),
        "sender": _format_sender(sender),
        "text": text[:1200],
        "status": "pending",
        "reminded_count": 0,
        "last_reminded_ts": 0,
    }
    if message.get("message_thread_id"):
        item["thread_id"] = int(message["message_thread_id"])
    if reply_ctx:
        item["reply_ctx"] = reply_ctx
    if surrounding:
        item["surrounding"] = surrounding
    if vision_txt:
        item["vision"] = vision_txt[:360]
    link = build_telegram_message_link(chat_id, msg_id, chat.get("username") or "")
    if link:
        item["link"] = link

    existing: list[dict[str, Any]] = _read_json_file(MENTIONS_FILENAME, [], force=True)
    if not isinstance(existing, list):
        existing = []
    by_mid = {m["mid"]: m for m in existing if isinstance(m, dict) and m.get("mid")}

    # Preserve status / reminder counters if message was edited
    prev = by_mid.get(mid)
    if prev:
        item["status"] = prev.get("status", "pending")
        item["reminded_count"] = prev.get("reminded_count", 0)
        item["last_reminded_ts"] = prev.get("last_reminded_ts", 0)
        if prev.get("vision") and not item.get("vision"):
            item["vision"] = prev["vision"]

    by_mid[mid] = item
    merged = sorted(by_mid.values(), key=lambda m: (m.get("ts", 0), m.get("msg_id", 0)))[-MAX_STORED_MENTIONS:]
    _patch_gist_files({MENTIONS_FILENAME: merged})
    return item


def auto_resolve_mentions_by_owner_reply(chat_id: Any, message: dict[str, Any]) -> int:
    """If Owner directly replies to a pending tagged message, automatically mark that mention as done."""
    reply_to = message.get("reply_to_message")
    if not isinstance(reply_to, dict) or not reply_to.get("message_id"):
        return 0
    target_mid = f"m_{chat_id}_{reply_to['message_id']}"
    existing: list[dict[str, Any]] = _read_json_file(MENTIONS_FILENAME, [], force=False)
    if not isinstance(existing, list) or not existing:
        return 0

    changed = 0
    now_ts = int(time.time())
    for item in existing:
        if item.get("mid") == target_mid and item.get("status") == "pending":
            item["status"] = "done"
            item["done_at"] = now_ts
            item["done_reason"] = "replied_directly"
            changed += 1

    if changed:
        _patch_gist_files({MENTIONS_FILENAME: existing})
    return changed


def get_mentions(
    status: str | None = "pending",
    since_hours: float | None = None,
    max_reminded_count: int | None = None,
) -> list[dict[str, Any]]:
    """Return logged @owner mentions filtered by status, timeframe, and reminder cap."""
    existing: list[dict[str, Any]] = _read_json_file(MENTIONS_FILENAME, [], force=True)
    if not isinstance(existing, list):
        return []

    out = []
    cutoff = (time.time() - since_hours * 3600.0) if (since_hours and since_hours > 0) else None
    for item in existing:
        if not isinstance(item, dict):
            continue
        if status and item.get("status", "pending") != status:
            continue
        if cutoff and item.get("ts", 0) < cutoff:
            continue
        if max_reminded_count is not None and int(item.get("reminded_count", 0)) >= max_reminded_count:
            continue
        out.append(item)
    return out


def mark_mentions_reminded(mids: list[str]) -> None:
    if not mids:
        return
    mid_set = set(mids)
    existing: list[dict[str, Any]] = _read_json_file(MENTIONS_FILENAME, [], force=True)
    if not isinstance(existing, list):
        return
    now_ts = int(time.time())
    changed = False
    for item in existing:
        if item.get("mid") in mid_set:
            item["reminded_count"] = int(item.get("reminded_count", 0)) + 1
            item["last_reminded_ts"] = now_ts
            changed = True
    if changed:
        _patch_gist_files({MENTIONS_FILENAME: existing})


def mark_mentions_done(mids: list[str] | None = None) -> int:
    """Mark specified mention IDs (or all pending mentions if mids is None) as done."""
    existing: list[dict[str, Any]] = _read_json_file(MENTIONS_FILENAME, [], force=True)
    if not isinstance(existing, list):
        return 0
    mid_set = set(mids) if mids is not None else None
    now_ts = int(time.time())
    count = 0
    for item in existing:
        if item.get("status", "pending") != "pending":
            continue
        if mid_set is None or item.get("mid") in mid_set:
            item["status"] = "done"
            item["done_at"] = now_ts
            count += 1
    if count:
        _patch_gist_files({MENTIONS_FILENAME: existing})
    return count
