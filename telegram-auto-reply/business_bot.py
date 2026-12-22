import asyncio
import json
import logging
import os
import random
import time
import urllib.error
import urllib.request
from collections import deque
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("tg-business-bot")

BOT_TOKEN = os.getenv("TG_BOT_TOKEN", "").strip()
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
        "Bạn là trợ lý đại diện trả lời tin nhắn Telegram thay cho chủ tài khoản. "
        "Trả lời ngắn gọn, lịch sự, tự nhiên bằng tiếng Việt (tối đa 2-3 câu). "
        "Nếu là câu hỏi cần quyết định quan trọng, ghi nhận và báo sẽ phản hồi lại ngay khi rảnh."
    ),
).strip()

FALLBACK_TEMPLATE = os.getenv(
    "FALLBACK_REPLY",
    "Chào {sender}, mình đã nhận được tin nhắn và sẽ kiểm tra phản hồi lại ngay nhé.",
).strip()

COOLDOWN_SEC = int(os.getenv("COOLDOWN_SEC", "15"))
CONTEXT_MESSAGES = int(os.getenv("CONTEXT_MESSAGES", "6"))
EXCLUDE_USER_IDS = {
    int(uid.strip())
    for uid in os.getenv("BUSINESS_EXCLUDE_USER_IDS", "").split(",")
    if uid.strip().lstrip("-").isdigit()
}

API_BASE = f"https://api.telegram.org/bot{BOT_TOKEN}"

# Cache owner user_id theo business_connection_id để tránh bot tự trả lời tin nhắn do chính chủ gửi
CONNECTION_OWNER: dict[str, int] = {}
CHAT_HISTORY: dict[int, deque[str]] = {}
CONTACT_PROFILES: dict[int, dict[str, Any]] = {}
LAST_REPLIED: dict[int, float] = {}

CONTACT_CONTEXT_FILE = BASE_DIR / "contact_context.json"
STYLE_PROFILE_FILE = BASE_DIR / "style_profile.txt"


def load_pretrained_context() -> None:
    """Nạp trước lịch sử 1-1 và hồ sơ xưng hô từ file quét chỉ đọc (nếu có)."""
    global SYSTEM_PROMPT

    if STYLE_PROFILE_FILE.exists():
        try:
            style_text = STYLE_PROFILE_FILE.read_text(encoding="utf-8").strip()
            if style_text:
                SYSTEM_PROMPT = (
                    f"{SYSTEM_PROMPT}\n\n"
                    f"--- PHONG CÁCH NHẮN TIN THỰC TẾ CỦA CHỦ TÀI KHOẢN ---\n"
                    f"{style_text[:1500]}"
                )
                log.info("Đã nạp style_profile.txt vào SYSTEM_PROMPT.")
        except Exception as exc:
            log.warning("Không đọc được style_profile.txt: %s", exc)

    if CONTACT_CONTEXT_FILE.exists():
        try:
            data = json.loads(CONTACT_CONTEXT_FILE.read_text(encoding="utf-8"))
            contacts = data.get("contacts", {})
            loaded = 0
            for uid_str, info in contacts.items():
                try:
                    uid = int(uid_str)
                except ValueError:
                    continue
                CONTACT_PROFILES[uid] = info
                recent = info.get("recent_messages") or []
                if recent:
                    CHAT_HISTORY[uid] = deque(recent[-max(CONTEXT_MESSAGES, 1):], maxlen=max(CONTEXT_MESSAGES, 1))
                loaded += 1
            log.info("Đã nạp ngữ cảnh khởi động cho %s cuộc chat 1-1 từ contact_context.json.", loaded)
        except Exception as exc:
            log.warning("Không đọc được contact_context.json: %s", exc)


def tg_api(method: str, payload: Optional[dict[str, Any]] = None, timeout: int = 35) -> dict[str, Any]:
    url = f"{API_BASE}/{method}"
    data = json.dumps(payload or {}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        log.error("Telegram API HTTP %s (%s): %s", exc.code, method, body[:300])
        return {"ok": False, "error_code": exc.code, "description": body}
    except Exception as exc:
        log.error("Telegram API error (%s): %s", method, exc)
        return {"ok": False, "description": str(exc)}


def get_owner_id(business_connection_id: str) -> Optional[int]:
    if business_connection_id in CONNECTION_OWNER:
        return CONNECTION_OWNER[business_connection_id]
    res = tg_api("getBusinessConnection", {"business_connection_id": business_connection_id}, timeout=15)
    if res.get("ok"):
        owner_id = res["result"]["user"]["id"]
        CONNECTION_OWNER[business_connection_id] = owner_id
        return owner_id
    return None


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
            log.warning("Lỗi gọi Gemini (%s) HTTP %s: %s", model_name, exc.code, err_body)
        except Exception as exc:
            log.warning("Lỗi gọi Gemini (%s): %s", model_name, exc)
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
        log.warning("Lỗi gọi OpenAI (%s): %s", OPENAI_MODEL, exc)
    return None


def generate_ai_reply(
    sender_name: str,
    history_lines: list[str],
    message_text: str,
    pronoun_hint: str = "",
) -> str:
    pronoun_block = f"Gợi ý xưng hô với người này: {pronoun_hint}\n" if pronoun_hint else ""
    prompt_body = (
        f"Người nhắn (chat 1-1): {sender_name}\n"
        f"{pronoun_block}"
        f"Lịch sử gần nhất:\n" + ("\n".join(history_lines) if history_lines else "(không có)") + "\n\n"
        f"Tin nhắn mới cần trả lời:\n{message_text}"
    )

    order = ("openai", "gemini") if AI_PROVIDER == "openai" else ("gemini", "openai")
    for provider in order:
        reply = _call_gemini(prompt_body) if provider == "gemini" else _call_openai(prompt_body)
        if reply:
            return reply
    return FALLBACK_TEMPLATE.format(sender=sender_name)


async def handle_business_message(msg: dict[str, Any]) -> None:
    bconn_id = msg.get("business_connection_id")
    if not bconn_id:
        return

    text = (msg.get("text") or msg.get("caption") or "").strip()
    if not text:
        return

    sender = msg.get("from") or {}
    sender_id = sender.get("id")
    chat = msg.get("chat") or {}
    chat_id = chat.get("id")
    if not sender_id or not chat_id:
        return

    if sender.get("is_bot"):
        return

    owner_id = await asyncio.to_thread(get_owner_id, bconn_id)
    history = CHAT_HISTORY.setdefault(chat_id, deque(maxlen=max(CONTEXT_MESSAGES, 1)))

    # Nếu chính chủ tài khoản nhắn ra -> chỉ lưu ngữ cảnh, không auto-reply
    if owner_id and sender_id == owner_id:
        history.append(f"Chủ tài khoản: {text[:250]}")
        return

    if sender_id in EXCLUDE_USER_IDS or chat_id in EXCLUDE_USER_IDS:
        log.info("Bỏ qua chat %s vì nằm trong BUSINESS_EXCLUDE_USER_IDS", chat_id)
        return

    now = time.monotonic()
    if now - LAST_REPLIED.get(chat_id, 0) < COOLDOWN_SEC:
        history.append(f"{sender.get('first_name', 'Khách')}: {text[:250]}")
        return
    LAST_REPLIED[chat_id] = now

    sender_name = sender.get("first_name") or sender.get("username") or "bạn"
    context_snapshot = list(history)
    history.append(f"{sender_name}: {text[:250]}")

    # Hiện trạng thái đang gõ trong chat Business
    await asyncio.to_thread(
        tg_api,
        "sendChatAction",
        {"business_connection_id": bconn_id, "chat_id": chat_id, "action": "typing"},
        10,
    )

    profile = CONTACT_PROFILES.get(chat_id) or CONTACT_PROFILES.get(sender_id) or {}
    pronoun_hint = profile.get("pronoun_hint", "")
    reply_text = await asyncio.to_thread(
        generate_ai_reply,
        sender_name,
        context_snapshot,
        text,
        pronoun_hint,
    )
    await asyncio.sleep(random.uniform(1.0, 2.5))

    res = await asyncio.to_thread(
        tg_api,
        "sendMessage",
        {
            "business_connection_id": bconn_id,
            "chat_id": chat_id,
            "text": reply_text,
            "reply_parameters": {"message_id": msg["message_id"]},
        },
        15,
    )
    if res.get("ok"):
        history.append(f"Chủ tài khoản (AI): {reply_text[:250]}")
        log.info("Đã trả lời Business chat %s (%s)", chat_id, sender_name)
    else:
        log.error("Gửi thất bại chat %s: %s", chat_id, res.get("description"))


async def poll_loop() -> None:
    if not BOT_TOKEN or BOT_TOKEN == "DIEN_BOT_TOKEN_TU_BOTFATHER":
        raise SystemExit(
            "Thiếu TG_BOT_TOKEN trong .env. Tạo bot qua @BotFather, bật Business Mode rồi dán token vào TG_BOT_TOKEN."
        )

    load_pretrained_context()
    me = await asyncio.to_thread(tg_api, "getMe", None, 15)
    if not me.get("ok"):
        raise SystemExit(f"Không xác thực được TG_BOT_TOKEN: {me.get('description')}")

    bot_username = me["result"].get("username")
    log.info(
        "Đã khởi chạy Telegram Business Bot @%s | AI=%s (%s -> %s)",
        bot_username,
        AI_PROVIDER,
        GEMINI_MODEL,
        ",".join(GEMINI_FALLBACK_MODELS),
    )

    offset = 0
    allowed_updates = ["business_connection", "business_message"]

    while True:
        res = await asyncio.to_thread(
            tg_api,
            "getUpdates",
            {"offset": offset, "timeout": 25, "allowed_updates": allowed_updates},
            35,
        )
        if not res.get("ok"):
            await asyncio.sleep(3)
            continue

        for update in res.get("result", []):
            offset = update["update_id"] + 1
            if "business_connection" in update:
                bc = update["business_connection"]
                CONNECTION_OWNER[bc["id"]] = bc["user"]["id"]
                log.info(
                    "Cập nhật Business Connection id=%s user=%s is_enabled=%s",
                    bc["id"],
                    bc["user"]["id"],
                    bc.get("is_enabled"),
                )
            elif "business_message" in update:
                asyncio.create_task(handle_business_message(update["business_message"]))


if __name__ == "__main__":
    try:
        asyncio.run(poll_loop())
    except KeyboardInterrupt:
        log.info("Đã dừng Telegram Business Bot.")
