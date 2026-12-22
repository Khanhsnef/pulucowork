import asyncio
import json
import logging
import os
import random
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from telethon import TelegramClient, events
from telethon.errors import FloodWaitError

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("tg-userbot")

API_ID = int(os.getenv("TG_API_ID", "0"))
API_HASH = os.getenv("TG_API_HASH", "").strip()
SESSION_PATH = str(BASE_DIR / os.getenv("TG_SESSION_NAME", "khanh_userbot"))

AI_PROVIDER = os.getenv("AI_PROVIDER", "gemini").strip().lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3-flash-preview").strip()
GEMINI_FALLBACK_MODELS = [
    m.strip()
    for m in os.getenv("GEMINI_FALLBACK_MODELS", "gemini-2.5-flash,gemini-2.5-flash-lite").split(",")
    if m.strip()
]
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1").strip()

SYSTEM_PROMPT = os.getenv(
    "AI_SYSTEM_PROMPT",
    (
        "Bạn là trợ lý đại diện trả lời tin nhắn trong nhóm Telegram thay cho chủ tài khoản. "
        "Trả lời ngắn gọn, lịch sự, tự nhiên bằng tiếng Việt (tối đa 2-3 câu). "
        "Nếu câu hỏi cần xác nhận trực tiếp hoặc liên quan đến quyết định quan trọng, "
        "hãy ghi nhận nội dung và hẹn chủ tài khoản phản hồi lại ngay khi rảnh."
    ),
).strip()

FALLBACK_TEMPLATE = os.getenv(
    "FALLBACK_REPLY",
    "Chào {sender}, mình đã nhận được tin nhắn và sẽ kiểm tra phản hồi lại ngay nhé.",
).strip()

TRIGGER_KEYWORDS = [
    kw.strip().lower()
    for kw in os.getenv("TRIGGER_KEYWORDS", "").split(",")
    if kw.strip()
]

COOLDOWN_SEC = int(os.getenv("COOLDOWN_SEC", "30"))
CONTEXT_MESSAGES = int(os.getenv("CONTEXT_MESSAGES", "5"))
STATE_FILE = BASE_DIR / "state.json"


def load_state() -> dict:
    default_state = {
        "enabled": True,
        "mode": os.getenv("DEFAULT_MODE", "draft").lower(),  # "draft" hoặc "auto"
        "provider": AI_PROVIDER if AI_PROVIDER in ("gemini", "openai") else "gemini",
        "allowed_groups": [],
    }
    if not STATE_FILE.exists():
        return default_state
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        default_state.update(data)
        return default_state
    except Exception as exc:
        log.warning("Không đọc được state.json, dùng cấu hình mặc định: %s", exc)
        return default_state


def save_state(state: dict) -> None:
    STATE_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


STATE = load_state()
LAST_REPLIED: dict[int, float] = {}
PENDING_DRAFTS: dict[int, dict] = {}
DRAFT_COUNTER = 0


def _call_gemini(prompt_body: str) -> Optional[str]:
    if not GEMINI_API_KEY:
        return None
    models_to_try = list(dict.fromkeys([GEMINI_MODEL, *GEMINI_FALLBACK_MODELS]))
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": prompt_body}]}],
        "generationConfig": {"temperature": 0.4},
    }
    encoded = json.dumps(payload).encode("utf-8")
    for model_name in models_to_try:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_name}:generateContent?key={GEMINI_API_KEY}"
        )
        req = urllib.request.Request(
            url,
            data=encoded,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
            if text:
                return text
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:180]
            log.warning("Lỗi gọi Gemini API (%s) HTTP %s: %s", model_name, exc.code, err_body)
        except Exception as exc:
            log.warning("Lỗi gọi Gemini API (%s): %s", model_name, exc)
    return None


def _call_openai(prompt_body: str) -> Optional[str]:
    if not OPENAI_API_KEY:
        return None
    try:
        from openai import OpenAI

        oclient = OpenAI(api_key=OPENAI_API_KEY)
        resp = oclient.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt_body},
            ],
            temperature=0.4,
            max_tokens=300,
        )
        content = resp.choices[0].message.content
        if content:
            return content.strip()
    except Exception as exc:
        log.error("Lỗi gọi OpenAI API (%s): %s", OPENAI_MODEL, exc)
    return None


def generate_ai_reply(sender_name: str, group_title: str, context_lines: list[str], message_text: str) -> str:
    prompt_body = (
        f"Nhóm: {group_title}\n"
        f"Người hỏi: {sender_name}\n"
        f"Ngữ cảnh gần nhất:\n" + ("\n".join(context_lines) if context_lines else "(không có)") + "\n\n"
        f"Tin nhắn cần trả lời:\n{message_text}"
    )

    primary = STATE.get("provider", AI_PROVIDER)
    order = ("openai", "gemini") if primary == "openai" else ("gemini", "openai")

    for provider in order:
        reply = _call_gemini(prompt_body) if provider == "gemini" else _call_openai(prompt_body)
        if reply:
            return reply

    return FALLBACK_TEMPLATE.format(sender=sender_name)


def validate_env() -> None:
    if not API_ID or not API_HASH or API_HASH == "DIEN_API_HASH_VAO_DAY":
        raise SystemExit(
            "Thiếu TG_API_ID hoặc TG_API_HASH trong tệp .env. "
            "Hãy điền thông tin lấy từ my.telegram.org rồi chạy lại."
        )


client = TelegramClient(SESSION_PATH, API_ID, API_HASH)


# ================= LỆNH ĐIỀU KHIỂN TRONG SAVED MESSAGES =================

@client.on(events.NewMessage(chats="me", pattern=r"^/help$"))
async def cmd_help(event):
    await event.reply(
        "Lệnh điều khiển (gõ trong Saved Messages):\n"
        "/status - Xem trạng thái bot\n"
        "/auto on | /auto off - Bật hoặc tắt theo dõi nhóm\n"
        "/mode draft | /mode auto - Chọn duyệt tay hoặc tự gửi thẳng\n"
        "/ai gemini | /ai openai - Đổi AI ưu tiên (tự fallback nếu lỗi)\n"
        "/send <id> - Gửi bản nháp theo ID\n"
        "/send <id> <nội dung mới> - Sửa nội dung rồi gửi\n"
        "/skip <id> - Hủy bản nháp\n"
        "/clear_allow - Xóa whitelist (chạy mọi nhóm)\n\n"
        "Lệnh gõ trực tiếp trong nhóm (tin nhắn sẽ tự xóa):\n"
        "/allow - Chỉ định nhóm này được phép auto-reply\n"
        "/remove - Gỡ nhóm này khỏi whitelist"
    )


@client.on(events.NewMessage(chats="me", pattern=r"^/status$"))
async def cmd_status(event):
    primary = STATE.get("provider", AI_PROVIDER)
    if primary == "openai" and OPENAI_API_KEY:
        ai_provider = f"OpenAI ({OPENAI_MODEL}) -> fallback Gemini ({GEMINI_MODEL})" if GEMINI_API_KEY else f"OpenAI ({OPENAI_MODEL})"
    elif GEMINI_API_KEY:
        ai_provider = f"Gemini ({GEMINI_MODEL}) -> fallback OpenAI ({OPENAI_MODEL})" if OPENAI_API_KEY else f"Gemini ({GEMINI_MODEL})"
    elif OPENAI_API_KEY:
        ai_provider = f"OpenAI ({OPENAI_MODEL})"
    else:
        ai_provider = "Template cố định (chưa gắn AI key)"
    await event.reply(
        f"Trạng thái: {'ON' if STATE['enabled'] else 'OFF'}\n"
        f"Chế độ: {STATE['mode'].upper()}\n"
        f"AI Engine: {ai_provider}\n"
        f"Cooldown: {COOLDOWN_SEC}s\n"
        f"Whitelist groups: {STATE['allowed_groups'] or 'TẤT CẢ NHÓM'}\n"
        f"Bản nháp đang chờ duyệt: {len(PENDING_DRAFTS)}"
    )


@client.on(events.NewMessage(chats="me", pattern=r"^/ai\s+(gemini|openai)$"))
async def cmd_ai_provider(event):
    provider = event.pattern_match.group(1).lower()
    STATE["provider"] = provider
    save_state(STATE)
    model_name = GEMINI_MODEL if provider == "gemini" else OPENAI_MODEL
    await event.reply(f"Đã đổi AI ưu tiên sang: {provider.upper()} ({model_name}).")


@client.on(events.NewMessage(chats="me", pattern=r"^/auto\s+(on|off)$"))
async def cmd_auto(event):
    mode = event.pattern_match.group(1).lower()
    STATE["enabled"] = mode == "on"
    save_state(STATE)
    await event.reply(f"Đã chuyển trạng thái theo dõi nhóm sang: {mode.upper()}")


@client.on(events.NewMessage(chats="me", pattern=r"^/mode\s+(auto|draft)$"))
async def cmd_mode(event):
    mode = event.pattern_match.group(1).lower()
    STATE["mode"] = mode
    save_state(STATE)
    desc = "tự động gửi thẳng vào nhóm" if mode == "auto" else "gửi bản nháp về đây chờ bạn duyệt"
    await event.reply(f"Đã đổi chế độ sang {mode.upper()} ({desc}).")


@client.on(events.NewMessage(chats="me", pattern=r"^/clear_allow$"))
async def cmd_clear_allow(event):
    STATE["allowed_groups"] = []
    save_state(STATE)
    await event.reply("Đã xóa whitelist. Bot sẽ theo dõi tất cả các nhóm.")


@client.on(events.NewMessage(chats="me", pattern=r"^/send\s+(\d+)(?:\s+([\s\S]+))?$"))
async def cmd_send_draft(event):
    draft_id = int(event.pattern_match.group(1))
    custom_text: Optional[str] = event.pattern_match.group(2)

    draft = PENDING_DRAFTS.pop(draft_id, None)
    if not draft:
        await event.reply(f"Không tìm thấy bản nháp #{draft_id}.")
        return

    text_to_send = custom_text.strip() if custom_text else draft["reply_text"]
    try:
        await client.send_message(
            draft["chat_id"],
            text_to_send,
            reply_to=draft["msg_id"],
        )
        await event.reply(f"Đã gửi phản hồi #{draft_id} vào nhóm [{draft['group_title']}].")
    except FloodWaitError as exc:
        await event.reply(f"Telegram yêu cầu chờ {exc.seconds}s (FloodWait).")
    except Exception as exc:
        await event.reply(f"Gửi thất bại: {exc}")


@client.on(events.NewMessage(chats="me", pattern=r"^/skip\s+(\d+)$"))
async def cmd_skip_draft(event):
    draft_id = int(event.pattern_match.group(1))
    if PENDING_DRAFTS.pop(draft_id, None):
        await event.reply(f"Đã bỏ qua bản nháp #{draft_id}.")
    else:
        await event.reply(f"Không tìm thấy bản nháp #{draft_id}.")


# ================= LỆNH GÕ TRỰC TIẾP TRONG NHÓM =================

@client.on(events.NewMessage(outgoing=True, pattern=r"^/allow$"))
async def cmd_allow_group(event):
    if not event.is_group:
        return
    chat = await event.get_chat()
    title = getattr(chat, "title", str(event.chat_id))
    if event.chat_id not in STATE["allowed_groups"]:
        STATE["allowed_groups"].append(event.chat_id)
        save_state(STATE)
    await event.delete()
    await client.send_message("me", f"Đã thêm nhóm [{title}] ({event.chat_id}) vào whitelist.")


@client.on(events.NewMessage(outgoing=True, pattern=r"^/remove$"))
async def cmd_remove_group(event):
    if not event.is_group:
        return
    chat = await event.get_chat()
    title = getattr(chat, "title", str(event.chat_id))
    if event.chat_id in STATE["allowed_groups"]:
        STATE["allowed_groups"].remove(event.chat_id)
        save_state(STATE)
    await event.delete()
    await client.send_message("me", f"Đã gỡ nhóm [{title}] ({event.chat_id}) khỏi whitelist.")


# ================= LẮNG NGHE TIN NHẮN TRONG NHÓM =================

@client.on(events.NewMessage(incoming=True))
async def group_message_handler(event):
    global DRAFT_COUNTER

    if not STATE["enabled"] or not event.is_group:
        return

    if not event.raw_text:
        return

    allowed = STATE["allowed_groups"]
    if allowed and event.chat_id not in allowed:
        return

    text_lower = event.raw_text.lower()
    has_keyword = any(kw in text_lower for kw in TRIGGER_KEYWORDS)

    # Kích hoạt khi bị tag @username, bị reply tin nhắn của bạn, hoặc khớp từ khóa
    if not (event.mentioned or has_keyword):
        return

    now = time.monotonic()
    if now - LAST_REPLIED.get(event.chat_id, 0) < COOLDOWN_SEC:
        return
    LAST_REPLIED[event.chat_id] = now

    sender = await event.get_sender()
    if getattr(sender, "bot", False):
        return

    chat = await event.get_chat()
    group_title = getattr(chat, "title", str(event.chat_id))
    sender_name = getattr(sender, "first_name", "bạn") or "bạn"

    # Lấy vài tin nhắn gần nhất làm ngữ cảnh cho AI
    context_lines = []
    if CONTEXT_MESSAGES > 0 and (GEMINI_API_KEY or OPENAI_API_KEY):
        try:
            history = await client.get_messages(event.chat_id, limit=CONTEXT_MESSAGES + 1)
            for msg in reversed(history[1:]):
                if msg.raw_text:
                    s = await msg.get_sender()
                    s_name = getattr(s, "first_name", "User") if s else "User"
                    context_lines.append(f"{s_name}: {msg.raw_text[:200]}")
        except Exception as exc:
            log.debug("Không lấy được ngữ cảnh nhóm: %s", exc)

    reply_text = await asyncio.to_thread(
        generate_ai_reply,
        sender_name,
        group_title,
        context_lines,
        event.raw_text,
    )

    if STATE["mode"] == "draft":
        DRAFT_COUNTER += 1
        draft_id = DRAFT_COUNTER
        PENDING_DRAFTS[draft_id] = {
            "chat_id": event.chat_id,
            "msg_id": event.id,
            "group_title": group_title,
            "reply_text": reply_text,
        }
        await client.send_message(
            "me",
            f"[DRAFT #{draft_id}] Nhóm: {group_title}\n"
            f"Từ: {sender_name}\n"
            f"Hỏi: {event.raw_text}\n\n"
            f"Đề xuất trả lời:\n{reply_text}\n\n"
            f"Gõ: /send {draft_id} | /send {draft_id} <nội dung sửa> | /skip {draft_id}",
        )
        log.info("Đã tạo bản nháp #%s cho nhóm %s", draft_id, group_title)
        return

    # Chế độ AUTO: chờ ngẫu nhiên 2-4 giây rồi gửi trực tiếp
    await asyncio.sleep(random.uniform(2.0, 4.0))
    try:
        await event.reply(reply_text)
        log.info("Đã tự phản hồi trong nhóm %s cho %s", group_title, sender_name)
    except FloodWaitError as exc:
        log.warning("Dính FloodWait %ss tại nhóm %s", exc.seconds, group_title)
        await client.send_message("me", f"Cảnh báo FloodWait {exc.seconds}s ở nhóm {group_title}.")


def main():
    validate_env()
    log.info("Đang khởi chạy Telegram Userbot (mode=%s)...", STATE["mode"])
    client.start()
    log.info("Đã kết nối. Gõ /help trong Saved Messages để xem lệnh điều khiển.")
    client.run_until_disconnected()


if __name__ == "__main__":
    main()
