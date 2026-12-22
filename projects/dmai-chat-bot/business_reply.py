"""Telegram Business Auto-Reply module for @DMAIChat_Bot.

Strictly isolated from Group Assistant and Ops Metrics.
Stores its own state in a separate file (`biz_state.json`) inside the existing Gist.
Supports:
- Handling `business_connection` and `business_message` updates
- Human-like behavior: auto-read (`readBusinessMessage`), live `typing...` indicator,
  length-based typing delay, multi-bubble message splitting, smart `[SKIP]` on
  closing acknowledgements, non-text/media context awareness, and anti-AI-slop filtering
- Owner takeover: if the account owner replies manually in a chat, auto-reply pauses for that chat
- Owner controls via DM (`/biz`, `/biz on`, `/biz off`, `/biz pause`, `/biz resume`)
"""

import html as _html
import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

import bot_core
import group_memory

BIZ_STATE_FILE = "biz_state.json"
DEFAULT_TAKEOVER_PAUSE_SEC = 1800  # 30 minutes auto-pause when owner replies manually
MAX_HISTORY_TURNS = 10  # keep last 10 messages per DM chat for natural context

# Human-like timing & behavior tuning (safe within Vercel 60s maxDuration)
VN_TZ = timezone(timedelta(hours=7))
READ_DELAY_RANGE = (0.5, 1.2)
TYPING_CPS_RANGE = (28.0, 44.0)
MIN_TYPING_DELAY = 0.9
MAX_TYPING_DELAY = 3.6
INTER_BUBBLE_PAUSE = (0.35, 0.8)
MAX_BUBBLES = 3
SKIP_TOKEN = "[SKIP]"

DEFAULT_SYSTEM_PROMPT = (
    "Bạn đang đóng vai chính chủ tài khoản Telegram (Khanh) để nhắn tin trực tiếp với đồng nghiệp, đối tác hoặc bạn bè.\n"
    "Phong cách nhắn tin PHẢI giống người Việt thật 100%:\n"
    "- Ngắn gọn, tự nhiên, đời thường, không dài dòng văn vẻ.\n"
    "- Bắt nhịp xưng hô linh hoạt theo đối phương (họ gọi anh/em thì xưng anh/em; gọi bạn/mình thì xưng bạn/mình; mặc định dùng mình/bạn lịch sự, thân thiện).\n"
    "- TUYỆT ĐỐI KHÔNG dùng văn phong AI hay CSKH: cấm các câu như 'Chắc chắn rồi!', 'Tôi rất sẵn lòng hỗ trợ', 'Dưới đây là...', 'Xin chào! Tôi có thể giúp gì cho bạn?', 'Cảm ơn bạn đã liên hệ'.\n"
    "- TUYỆT ĐỐI KHÔNG dùng định dạng Markdown (không **in đậm**, không *in nghiêng*, không gạch đầu dòng '-', không đánh số '1. 2.').\n"
    "- KHÔNG bao giờ tự nhận mình là AI, trợ lý ảo hay bot.\n"
    "- Nếu nội dung cần trả lời có 2-3 ý nhỏ, tách thành 2 đến tối đa 3 tin nhắn ngắn liên tiếp bằng dấu || (ví dụ: 'Oke bạn nha || Để lát mình check lại rồi báo lại bạn sớm nhé'). Nếu chỉ có 1 ý ngắn thì giữ nguyên 1 tin, không cần tách.\n"
    "- Nếu không chắc thông tin cụ thể (lịch hẹn, số liệu nội bộ, phê duyệt, báo giá, quyết định quan trọng), trả lời khéo kiểu đang bận hoặc sẽ kiểm tra lại rồi nhắn sau — tuyệt đối không bịa số liệu hay hứa bừa.\n"
    "- Nếu tin nhắn mới nhất của đối phương CHỈ là câu kết thúc lịch sự không cần đáp lại (ví dụ: 'ok', 'oke ạ', 'dạ vâng', 'cảm ơn anh', hoặc chỉ thả 1 sticker cảm ơn/ok sau khi đã trao đổi xong), hãy trả về DUY NHẤT chuỗi: [SKIP] để chỉ đánh dấu đã xem mà không nhắn thừa."
)


# ---------------------------------------------------------------------------
# Isolated State Storage (reuses existing Gist backend via a dedicated file)
# ---------------------------------------------------------------------------
def _default_state() -> dict[str, Any]:
    return {
        "enabled": True,
        "takeover_pause_sec": DEFAULT_TAKEOVER_PAUSE_SEC,
        "system_prompt": DEFAULT_SYSTEM_PROMPT,
        "connections": {},  # biz_conn_id -> {user_id, user_chat_id, is_enabled, updated_at}
        "chats": {},  # str(chat_id) -> {name, username, paused_until, last_reply_at, history: [{role, text, ts}]}
    }


def load_biz_state() -> dict[str, Any]:
    state = _default_state()
    gist_id = group_memory._gist_id()
    token = group_memory._github_token()
    if not gist_id or not token:
        return state
    try:
        req = urllib.request.Request(
            f"https://api.github.com/gists/{gist_id}",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "dmai-chat-bot",
            },
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        files = data.get("files") or {}
        if BIZ_STATE_FILE in files and files[BIZ_STATE_FILE].get("content"):
            loaded = json.loads(files[BIZ_STATE_FILE]["content"])
            if isinstance(loaded, dict):
                state.update(loaded)
    except Exception:
        pass
    return state


def save_biz_state(state: dict[str, Any]) -> bool:
    gist_id = group_memory._gist_id()
    token = group_memory._github_token()
    if not gist_id or not token:
        return False
    try:
        payload = json.dumps(
            {"files": {BIZ_STATE_FILE: {"content": json.dumps(state, ensure_ascii=False, indent=2)}}}
        ).encode("utf-8")
        req = urllib.request.Request(
            f"https://api.github.com/gists/{gist_id}",
            data=payload,
            method="PATCH",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "User-Agent": "dmai-chat-bot",
            },
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            return 200 <= resp.status < 300
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Telegram Business API Helpers
# ---------------------------------------------------------------------------
def _tg_post(method: str, payload: dict[str, Any], timeout: int = 8) -> dict[str, Any] | None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        return None
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def _read_business_message(biz_conn_id: str, chat_id: int | str, message_id: int | None) -> bool:
    """Mark an incoming business message as read (double blue ticks)."""
    if not biz_conn_id or not message_id:
        return False
    res = _tg_post(
        "readBusinessMessage",
        {
            "business_connection_id": biz_conn_id,
            "chat_id": chat_id,
            "message_id": message_id,
        },
        timeout=5,
    )
    return bool(res and res.get("ok"))


def _send_typing_action(biz_conn_id: str, chat_id: int | str) -> bool:
    """Show live 'typing...' indicator inside the Telegram Business chat."""
    if not biz_conn_id:
        return False
    res = _tg_post(
        "sendChatAction",
        {
            "business_connection_id": biz_conn_id,
            "chat_id": chat_id,
            "action": "typing",
        },
        timeout=5,
    )
    return bool(res and res.get("ok"))


def _send_business_message(biz_conn_id: str, chat_id: int | str, text: str) -> bool:
    """Send a plain text message via Telegram Business Connection."""
    res = _tg_post(
        "sendMessage",
        {
            "business_connection_id": biz_conn_id,
            "chat_id": chat_id,
            "text": text,
        },
        timeout=10,
    )
    return bool(res and res.get("ok"))


def _compute_typing_delay(text: str, elapsed_sec: float = 0.0) -> float:
    """Compute realistic human typing duration proportional to message length."""
    cps = random.uniform(*TYPING_CPS_RANGE)
    jitter = random.uniform(0.25, 0.75)
    target = (len(text) / cps) + jitter
    remaining = target - max(0.0, elapsed_sec)
    if remaining <= 0.15:
        return 0.15
    return min(MAX_TYPING_DELAY, max(MIN_TYPING_DELAY, remaining))


def _send_human_bubbles(
    biz_conn_id: str,
    chat_id: int | str,
    bubbles: list[str],
    initial_elapsed_sec: float = 0.0,
) -> list[str]:
    """Send 1..N short message bubbles with realistic typing indicators and pacing."""
    sent_bubbles: list[str] = []
    for idx, bubble in enumerate(bubbles):
        if idx == 0:
            delay = _compute_typing_delay(bubble, elapsed_sec=initial_elapsed_sec)
        else:
            time.sleep(random.uniform(*INTER_BUBBLE_PAUSE))
            _send_typing_action(biz_conn_id, chat_id)
            delay = _compute_typing_delay(bubble, elapsed_sec=0.0)

        if delay > 0:
            # Refresh typing indicator if delay is longer than ~2.5s
            if delay > 2.5:
                time.sleep(1.8)
                _send_typing_action(biz_conn_id, chat_id)
                time.sleep(delay - 1.8)
            else:
                time.sleep(delay)

        if _send_business_message(biz_conn_id, chat_id, bubble):
            sent_bubbles.append(bubble)
        else:
            break
    return sent_bubbles


# ---------------------------------------------------------------------------
# Message Content & Time Context Helpers
# ---------------------------------------------------------------------------
def _vn_time_context() -> str:
    now = datetime.now(VN_TZ)
    weekdays = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ Nhật"]
    day_name = weekdays[now.weekday()]
    hour = now.hour
    if 5 <= hour < 11:
        period = "buổi sáng"
    elif 11 <= hour < 14:
        period = "buổi trưa"
    elif 14 <= hour < 18:
        period = "buổi chiều"
    elif 18 <= hour < 22:
        period = "buổi tối"
    else:
        period = "đêm muộn"
    return f"{day_name}, {now.strftime('%d/%m/%Y %H:%M')} ({period}, giờ Việt Nam)"


def _extract_incoming_content(message: dict[str, Any]) -> tuple[str, str]:
    """Extract readable text + media context from a Telegram message.

    Returns (content_for_llm, display_preview_for_owner).
    """
    text = (message.get("text") or message.get("caption") or "").strip()
    media_tag = ""
    if message.get("sticker"):
        emoji = (message["sticker"] or {}).get("emoji") or ""
        media_tag = f"[Gửi sticker {emoji}]".strip()
    elif message.get("photo"):
        media_tag = "[Gửi 1 ảnh]"
    elif message.get("voice"):
        dur = (message["voice"] or {}).get("duration") or 0
        media_tag = f"[Gửi tin nhắn thoại {dur}s]" if dur else "[Gửi tin nhắn thoại]"
    elif message.get("video") or message.get("video_note"):
        media_tag = "[Gửi 1 video]"
    elif message.get("document"):
        fname = (message["document"] or {}).get("file_name") or "tệp"
        media_tag = f"[Gửi file: {fname}]"
    elif message.get("audio"):
        media_tag = "[Gửi file âm thanh]"
    elif message.get("location"):
        media_tag = "[Gửi vị trí]"
    elif message.get("contact"):
        media_tag = "[Gửi danh bạ]"

    if text and media_tag:
        combined = f"{media_tag} {text}"
        return combined, combined
    if text:
        return text, text
    if media_tag:
        return media_tag, media_tag
    return "", ""


def _clean_and_split_bubbles(raw_reply: str) -> tuple[bool, list[str]]:
    """Parse LLM output into (should_skip, bubbles) and strip AI-like formatting."""
    cleaned = (raw_reply or "").strip()
    if not cleaned:
        return True, []

    if cleaned.upper() == SKIP_TOKEN or cleaned.upper().startswith(SKIP_TOKEN):
        return True, []

    # Strip accidental label prefixes like "Khanh:" or "Trả lời:"
    cleaned = re.sub(r"^(?:Khanh|Trả lời|Reply)\s*:\s*", "", cleaned, flags=re.IGNORECASE).strip()

    # Strip markdown bold/italic wrappers while keeping inner text
    cleaned = re.sub(r"\*\*(.+?)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"__(.+?)__", r"\1", cleaned)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)

    # Split by explicit bubble delimiter `||`
    raw_parts = [p.strip() for p in cleaned.split("||") if p.strip()]
    bubbles: list[str] = []
    for part in raw_parts[:MAX_BUBBLES]:
        # Remove leading markdown bullets ("- ", "* ") if model slipped
        lines = [re.sub(r"^\s*[-*•]\s+", "", ln).strip() for ln in part.splitlines() if ln.strip()]
        text_part = " ".join(lines).strip()
        # Trim surrounding quotes if model wrapped the whole bubble in quotes
        if len(text_part) >= 2 and text_part[0] == text_part[-1] and text_part[0] in ('"', "'"):
            text_part = text_part[1:-1].strip()
        if text_part:
            bubbles.append(text_part)

    if not bubbles:
        return True, []
    return False, bubbles


# ---------------------------------------------------------------------------
# Gemini AI Reply Generator
# ---------------------------------------------------------------------------
def _generate_reply(
    sender_name: str,
    incoming_text: str,
    history: list[dict[str, Any]],
    system_prompt: str,
) -> str:
    hist_lines: list[str] = []
    for item in history[-MAX_HISTORY_TURNS:]:
        role = "Khanh (bạn)" if item.get("role") == "owner" else sender_name
        hist_lines.append(f"{role}: {item.get('text', '')}")
    hist_block = "\n".join(hist_lines) if hist_lines else "(Chưa có lịch sử trước đó)"

    prompt = (
        f"{system_prompt}\n\n"
        f"Thời điểm hiện tại: {_vn_time_context()}\n"
        f"Người đang nhắn: {sender_name}\n"
        f"Lịch sử hội thoại gần nhất:\n{hist_block}\n\n"
        f"Tin nhắn mới nhất từ {sender_name}:\n{incoming_text}\n\n"
        "Hãy viết câu trả lời tự nhiên như người thật (không thêm tiền tố tên, tách tối đa 3 bong bóng bằng || nếu phù hợp, hoặc trả về đúng [SKIP] nếu không cần nhắn thêm):"
    )
    reply = bot_core._call_gemini_text(prompt, temperature=0.72)
    return (reply or "").strip()


# ---------------------------------------------------------------------------
# Public Handlers (called by api/webhook.py)
# ---------------------------------------------------------------------------
def handle_business_connection(conn: dict[str, Any]) -> None:
    """Handle `business_connection` updates when owner links/unlinks the bot in Telegram Business."""
    biz_id = str(conn.get("id") or "")
    if not biz_id:
        return
    user = conn.get("user") or {}
    user_id = user.get("id")
    user_chat_id = conn.get("user_chat_id")
    is_enabled = bool(conn.get("is_enabled", False))
    rights = conn.get("rights") or {}
    can_reply = bool(rights.get("can_reply", conn.get("can_reply", False)))
    can_read = bool(rights.get("can_read_messages", False))

    state = load_biz_state()
    state["connections"][biz_id] = {
        "user_id": user_id,
        "user_chat_id": user_chat_id,
        "is_enabled": is_enabled,
        "can_reply": can_reply,
        "can_read_messages": can_read,
        "updated_at": int(time.time()),
    }
    save_biz_state(state)

    owner_dm = group_memory.get_owner_chat_id() or user_chat_id
    if owner_dm:
        status_str = "ĐÃ KẾT NỐI (Bật)" if is_enabled else "ĐÃ NGẮT KẾT NỐI (Tắt)"
        reply_perm = "Có quyền nhắn" if can_reply else "Chưa cấp quyền nhắn"
        read_perm = "Có quyền đọc (Seen)" if can_read else "Chưa bật quyền đọc"
        bot_core.send_telegram_html(
            owner_dm,
            f"🤝 <b>Telegram Business Auto-Reply</b>\n"
            f"Trạng thái: <b>{status_str}</b> | {reply_perm} | {read_perm}\n"
            f"Chế độ người thật: Seen + Typing động + Tách bong bóng + Smart Skip.\n"
            f"Gõ <code>/biz</code> bất cứ lúc nào để quản lý.",
            log_to_memory=False,
        )


def handle_business_message(message: dict[str, Any]) -> None:
    """Handle incoming or outgoing `business_message` updates."""
    biz_conn_id = str(message.get("business_connection_id") or "")
    if not biz_conn_id:
        return

    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    if chat_id is None:
        return
    chat_key = str(chat_id)
    message_id = message.get("message_id")

    sender = message.get("from") or {}
    sender_id = sender.get("id")
    content_for_llm, display_preview = _extract_incoming_content(message)

    state = load_biz_state()
    conn_info = state["connections"].get(biz_conn_id) or {}
    owner_user_id = conn_info.get("user_id")

    # Determine if this message was sent by the account owner themselves
    is_from_owner = (owner_user_id is not None and sender_id == owner_user_id) or group_memory.is_owner_user(sender)

    chat_entry = state["chats"].setdefault(
        chat_key,
        {
            "name": " ".join(filter(None, [chat.get("first_name"), chat.get("last_name")])).strip()
            or chat.get("username")
            or chat_key,
            "username": chat.get("username") or "",
            "paused_until": 0,
            "last_reply_at": 0,
            "history": [],
        },
    )

    now = int(time.time())

    # 1. Owner replied manually -> auto-pause AI for this chat (human takeover)
    if is_from_owner:
        pause_sec = int(state.get("takeover_pause_sec", DEFAULT_TAKEOVER_PAUSE_SEC))
        chat_entry["paused_until"] = now + pause_sec
        if content_for_llm:
            chat_entry["history"].append({"role": "owner", "text": content_for_llm[:500], "ts": now})
            chat_entry["history"] = chat_entry["history"][-MAX_HISTORY_TURNS:]
        save_biz_state(state)
        return

    # 2. Message from another user -> ignore empty/unsupported service messages
    if not content_for_llm:
        return

    sender_name = (
        " ".join(filter(None, [sender.get("first_name"), sender.get("last_name")])).strip()
        or sender.get("username")
        or chat_entry["name"]
    )
    chat_entry["name"] = sender_name
    if sender.get("username"):
        chat_entry["username"] = sender.get("username")

    # Check global toggle & per-chat pause
    if not state.get("enabled", True):
        return
    if int(chat_entry.get("paused_until", 0)) > now:
        chat_entry["history"].append({"role": "user", "text": content_for_llm[:500], "ts": now})
        chat_entry["history"] = chat_entry["history"][-MAX_HISTORY_TURNS:]
        save_biz_state(state)
        return

    # 3. Human-like Step 1: Natural reading delay + mark as read ("Seen")
    time.sleep(random.uniform(*READ_DELAY_RANGE))
    _read_business_message(biz_conn_id, chat_id, message_id)

    # 4. Human-like Step 2: Show live "typing..." while Gemini thinks
    _send_typing_action(biz_conn_id, chat_id)
    t0 = time.monotonic()

    system_prompt = state.get("system_prompt") or DEFAULT_SYSTEM_PROMPT
    raw_reply = _generate_reply(sender_name, content_for_llm, chat_entry.get("history") or [], system_prompt)
    llm_elapsed = time.monotonic() - t0

    should_skip, bubbles = _clean_and_split_bubbles(raw_reply)
    owner_dm = group_memory.get_owner_chat_id() or conn_info.get("user_chat_id")

    if should_skip or not bubbles:
        # Seen-only: save incoming message to history without sending unnecessary reply
        chat_entry["history"].append({"role": "user", "text": content_for_llm[:500], "ts": now})
        chat_entry["history"] = chat_entry["history"][-MAX_HISTORY_TURNS:]
        save_biz_state(state)
        if owner_dm:
            safe_name = _html.escape(sender_name)
            safe_in = _html.escape(display_preview[:250])
            bot_core.send_telegram_html(
                owner_dm,
                f"👀 <b>Business Seen (không rep thừa) — {safe_name}</b>\n"
                f"📩 <i>Họ:</i> {safe_in}",
                log_to_memory=False,
            )
        return

    # 5. Human-like Step 3: Send 1..3 bubbles with realistic typing pacing
    sent_bubbles = _send_human_bubbles(biz_conn_id, chat_id, bubbles, initial_elapsed_sec=llm_elapsed)
    if not sent_bubbles:
        return

    joined_reply = "\n".join(sent_bubbles)
    chat_entry["history"].append({"role": "user", "text": content_for_llm[:500], "ts": now})
    chat_entry["history"].append({"role": "owner", "text": joined_reply[:500], "ts": int(time.time())})
    chat_entry["history"] = chat_entry["history"][-MAX_HISTORY_TURNS:]
    chat_entry["last_reply_at"] = int(time.time())
    save_biz_state(state)

    # 6. Notify Owner in DM with quick Pause button
    if owner_dm:
        safe_name = _html.escape(sender_name)
        safe_in = _html.escape(display_preview[:250])
        safe_out = _html.escape(" | ".join(sent_bubbles)[:350])
        bot_core.send_telegram_html(
            owner_dm,
            f"💬 <b>Business Auto-Reply — {safe_name}</b>\n"
            f"📩 <i>Họ:</i> {safe_in}\n"
            f"↩️ <i>Đã rep ({len(sent_bubbles)} tin):</i> {safe_out}",
            reply_markup={
                "inline_keyboard": [
                    [
                        {"text": "⏸️ Tạm dừng chat này (2h)", "callback_data": f"biz_pause:{chat_key}:7200"},
                        {"text": "🛑 Tắt toàn bộ Auto-Reply", "callback_data": "biz_global:off"},
                    ]
                ]
            },
            log_to_memory=False,
        )


def handle_biz_command(chat_id: int | str, text: str) -> None:
    """Owner DM control command `/biz [on|off|status|resume|reset]`."""
    parts = text.strip().split(maxsplit=1)
    arg = parts[1].strip().lower() if len(parts) > 1 else "status"
    state = load_biz_state()

    if arg in ("on", "enable", "bat"):
        state["enabled"] = True
        save_biz_state(state)
        bot_core.send_telegram_html(
            chat_id,
            "✅ <b>Business Auto-Reply đã BẬT</b> (chế độ người thật: Seen + Typing + Multi-bubble + Smart Skip).",
            log_to_memory=False,
        )
        return

    if arg in ("off", "disable", "tat"):
        state["enabled"] = False
        save_biz_state(state)
        bot_core.send_telegram_html(chat_id, "🛑 <b>Business Auto-Reply đã TẮT.</b>", log_to_memory=False)
        return

    if arg in ("resume", "unpause"):
        for c in state.get("chats", {}).values():
            c["paused_until"] = 0
        save_biz_state(state)
        bot_core.send_telegram_html(chat_id, "▶️ Đã mở khóa Auto-Reply lại cho tất cả các cuộc chat đang tạm dừng.", log_to_memory=False)
        return

    if arg in ("reset_prompt", "reset"):
        state["system_prompt"] = DEFAULT_SYSTEM_PROMPT
        save_biz_state(state)
        bot_core.send_telegram_html(chat_id, "🔄 Đã cập nhật prompt Business Auto-Reply về bản người thật mới nhất.", log_to_memory=False)
        return

    # Status overview
    enabled_str = "🟢 ĐANG BẬT" if state.get("enabled", True) else "🔴 ĐANG TẮT"
    conns = state.get("connections") or {}
    active_conns = sum(1 for c in conns.values() if c.get("is_enabled"))
    now = int(time.time())
    chats = state.get("chats") or {}
    paused_chats = [c.get("name", k) for k, c in chats.items() if int(c.get("paused_until", 0)) > now]

    lines = [
        "🤝 <b>Telegram Business Auto-Reply — Trạng thái</b>",
        f"• Trạng thái chung: <b>{enabled_str}</b>",
        f"• Chế độ: <b>Người thật</b> (Seen, Typing động, Tách {MAX_BUBBLES} bong bóng, Smart Skip)",
        f"• Kết nối Business đang bật: <b>{active_conns}</b>",
        f"• Tự động dừng khi bạn tự nhắn: <b>{int(state.get('takeover_pause_sec', DEFAULT_TAKEOVER_PAUSE_SEC)) // 60} phút</b>",
        f"• Số chat đã tương tác: <b>{len(chats)}</b>",
    ]
    if paused_chats:
        lines.append(f"• Đang tạm dừng ({len(paused_chats)}): {_html.escape(', '.join(paused_chats[:5]))}")
    lines.append("\n<i>Lệnh nhanh: /biz on | /biz off | /biz resume | /biz reset</i>")

    toggle_btn = (
        {"text": "🛑 Tắt Auto-Reply", "callback_data": "biz_global:off"}
        if state.get("enabled", True)
        else {"text": "✅ Bật Auto-Reply", "callback_data": "biz_global:on"}
    )
    bot_core.send_telegram_html(
        chat_id,
        "\n".join(lines),
        reply_markup={"inline_keyboard": [[toggle_btn]]},
        log_to_memory=False,
    )


def handle_callback_query(callback: dict[str, Any]) -> bool:
    """Handle `biz_*` inline keyboard callbacks. Returns True if handled."""
    data = callback.get("data") or ""
    if not data.startswith("biz_"):
        return False

    cb_id = callback.get("id")
    msg = callback.get("message") or {}
    chat_id = (msg.get("chat") or {}).get("id")

    state = load_biz_state()

    if data == "biz_global:off":
        state["enabled"] = False
        save_biz_state(state)
        bot_core.answer_callback_query(cb_id, "Đã tắt Business Auto-Reply")
        if chat_id:
            bot_core.send_telegram_html(chat_id, "🛑 Đã tắt toàn bộ Business Auto-Reply.", log_to_memory=False)
        return True

    if data == "biz_global:on":
        state["enabled"] = True
        save_biz_state(state)
        bot_core.answer_callback_query(cb_id, "Đã bật Business Auto-Reply")
        if chat_id:
            bot_core.send_telegram_html(chat_id, "✅ Đã bật lại Business Auto-Reply.", log_to_memory=False)
        return True

    if data.startswith("biz_pause:"):
        parts = data.split(":")
        if len(parts) == 3:
            target_chat_key = parts[1]
            sec = int(parts[2])
            chat_entry = state["chats"].setdefault(target_chat_key, {"name": target_chat_key, "history": []})
            chat_entry["paused_until"] = int(time.time()) + sec
            save_biz_state(state)
            bot_core.answer_callback_query(cb_id, f"Đã tạm dừng {sec // 60} phút")
            if chat_id:
                bot_core.send_telegram_html(
                    chat_id,
                    f"⏸️ Đã tạm dừng Auto-Reply với <b>{_html.escape(chat_entry.get('name', target_chat_key))}</b> trong {sec // 60} phút.",
                    log_to_memory=False,
                )
            return True

    return False
