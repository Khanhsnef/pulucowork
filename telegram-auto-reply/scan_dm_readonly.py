import argparse
import asyncio
import json
import logging
import os
import re
import statistics
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.errors import FloodWaitError
from telethon.tl.types import User

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("tg-dm-scanner")

API_ID = int(os.getenv("TG_API_ID", "0"))
API_HASH = os.getenv("TG_API_HASH", "").strip()
SESSION_PATH = str(BASE_DIR / os.getenv("TG_SESSION_NAME", "khanh_userbot"))

OUTPUT_CONTEXT = BASE_DIR / "contact_context.json"
OUTPUT_STYLE = BASE_DIR / "style_profile.txt"


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def detect_pronoun_hint(outgoing_texts: list[str], incoming_texts: list[str]) -> str:
    """Suy luận cặp xưng hô của chủ tài khoản từ tin nhắn đã gửi (outgoing) và nhận (incoming)."""
    if not outgoing_texts:
        return ""

    out_joined = " \n ".join(outgoing_texts).lower()
    in_joined = " \n ".join(incoming_texts).lower()

    def count_word(text: str, words: list[str]) -> int:
        total = 0
        for w in words:
            total += len(re.findall(rf"(?<!\w){re.escape(w)}(?!\w)", text))
        return total

    # Chủ tài khoản gọi đối phương là sếp / anh / chị / em / bạn / mày
    c_out_em = count_word(out_joined, ["em", "e"])
    c_out_anh = count_word(out_joined, ["anh", "a"])
    c_out_chi = count_word(out_joined, ["chị", "chi", "c"])
    c_out_minh = count_word(out_joined, ["mình", "minh", "mk"])
    c_out_ban = count_word(out_joined, ["bạn", "ban", "b"])
    c_out_tao = count_word(out_joined, ["tao", "t"])
    c_out_may = count_word(out_joined, ["mày", "may", "m"])
    c_out_sep = count_word(out_joined, ["sếp", "sep", "boss"])
    c_out_da = count_word(out_joined, ["dạ", "ạ", "vâng"])

    c_in_em = count_word(in_joined, ["em", "e"])
    c_in_anh = count_word(in_joined, ["anh", "a"])
    c_in_chi = count_word(in_joined, ["chị", "chi"])

    # Ưu tiên các mẫu câu rõ ràng trước
    if c_out_sep >= 1 and (c_out_em >= 1 or c_out_da >= 1):
        return 'Chủ tài khoản xưng "em", gọi đối phương là "sếp/anh" (lịch sự, dùng dạ/ạ).'

    if c_out_tao >= 1 and c_out_may >= 1:
        return 'Chủ tài khoản xưng "tao", gọi đối phương là "mày" (thân thiết, suồng sã).'

    # Nếu đối phương tự xưng "em" và gọi chủ tài khoản là "anh"
    if c_in_em >= 2 and c_in_anh >= 1 and c_out_anh >= 1:
        return 'Chủ tài khoản xưng "anh", gọi đối phương là "em".'

    # Chủ tài khoản gọi đối phương là "chị" và tự xưng "em"
    if c_out_em >= 1 and c_out_chi >= 1 and c_out_chi >= c_out_anh:
        return 'Chủ tài khoản xưng "em", gọi đối phương là "chị" (lịch sự).'

    # Chủ tài khoản gọi đối phương là "anh" và tự xưng "em" (hoặc dùng dạ/ạ)
    if c_out_em >= 1 and c_out_anh >= 1:
        if c_out_da >= 1 or (c_in_anh >= c_in_em and c_in_em == 0):
            return 'Chủ tài khoản xưng "em", gọi đối phương là "anh" (lịch sự).'
        if c_out_anh > c_out_em:
            return 'Chủ tài khoản xưng "em", gọi đối phương là "anh".'
        return 'Chủ tài khoản xưng "anh", gọi đối phương là "em".'

    if c_out_minh >= 1 and c_out_ban >= 1:
        return 'Chủ tài khoản xưng "mình", gọi đối phương là "bạn".'

    if c_out_minh >= 2:
        return 'Chủ tài khoản thường xưng "mình".'

    if c_out_em >= 2 and c_out_da >= 1:
        return 'Chủ tài khoản xưng "em" (lịch sự, có dùng dạ/ạ).'

    if c_out_anh >= 2:
        return 'Chủ tài khoản xưng "anh", gọi đối phương là "em".'

    return ""


def build_style_profile(all_outgoing: list[str], contacts: dict[str, dict[str, Any]]) -> str:
    if not all_outgoing:
        return "Chưa đủ tin nhắn đi để tổng hợp văn phong."

    lengths = [len(t) for t in all_outgoing]
    word_counts = [len(t.split()) for t in all_outgoing]
    median_chars = int(statistics.median(lengths))
    median_words = int(statistics.median(word_counts))
    avg_words = round(statistics.mean(word_counts), 1)

    lower_msgs = [t.lower() for t in all_outgoing]
    total = len(lower_msgs)

    markers = {
        "ok/oke/oki": r"(?<!\w)(ok|oke|okie|oki|okela)(?!\w)",
        "ạ/dạ/vâng": r"(?<!\w)(ạ|dạ|vâng)(?!\w)",
        "nhé/nha/nhe": r"(?<!\w)(nhé|nha|nhe)(?!\w)",
        "em/e": r"(?<!\w)(em|e)(?!\w)",
        "anh/a": r"(?<!\w)(anh|a)(?!\w)",
        "mình": r"(?<!\w)(mình|minh)(?!\w)",
    }
    marker_stats = []
    for label, pattern in markers.items():
        hits = sum(1 for m in lower_msgs if re.search(pattern, m))
        pct = round(hits * 100 / total, 1)
        marker_stats.append(f"- {label}: {pct}% ({hits}/{total} tin)")

    # Top tin nhắn ngắn hay dùng (<= 35 ký tự)
    short_counter = Counter(t for t in all_outgoing if 2 <= len(t) <= 35)
    top_short = [f'"{msg}" ({cnt} lần)' for msg, cnt in short_counter.most_common(12)]

    # Tỷ lệ có xưng hô xác định
    with_pronoun = sum(1 for c in contacts.values() if c.get("pronoun_hint"))

    lines = [
        f"Tổng số cuộc chat 1-1 đã quét (chỉ đọc): {len(contacts)}",
        f"Tổng số tin nhắn đi (outgoing) đã phân tích: {total}",
        f"Số liên hệ nhận diện được xưng hô: {with_pronoun}/{len(contacts)}",
        f"Độ dài tin nhắn đi trung vị: {median_words} từ (~{median_chars} ký tự) | trung bình: {avg_words} từ.",
        "Thói quen dùng từ đặc trưng:",
        *marker_stats,
        "Các câu phản hồi ngắn thường dùng: " + (", ".join(top_short) if top_short else "(không có)"),
        "",
        "Hướng dẫn áp dụng cho AI:",
        f"- Giữ câu trả lời ngắn gọn tương đương thói quen chủ tài khoản (~{max(6, min(median_words + 10, 35))} từ, tối đa 2-3 câu).",
        "- Ưu tiên tuân thủ cặp xưng hô riêng của từng liên hệ nếu có; không tự ý bịa thông tin công việc hay cam kết thay chủ tài khoản.",
    ]
    return "\n".join(lines)


async def scan_dms(max_chats: int, per_chat: int, keep_history: int, delay: float) -> None:
    if not API_ID or not API_HASH:
        raise SystemExit("Thiếu TG_API_ID hoặc TG_API_HASH trong .env.")

    client = TelegramClient(SESSION_PATH, API_ID, API_HASH)
    await client.connect()
    try:
        if not await client.is_user_authorized():
            raise SystemExit(
                f"Session {SESSION_PATH}.session chưa đăng nhập. Hãy chạy userbot_group.py trước để đăng nhập."
            )

        me = await client.get_me()
        log.info(
            "Kết nối thành công tài khoản %s (id=%s) ở chế độ CHỈ ĐỌC. Bắt đầu quét tối đa %s chat 1-1...",
            getattr(me, "first_name", ""),
            me.id,
            max_chats,
        )

        started = time.monotonic()
        contacts: dict[str, dict[str, Any]] = {}
        all_outgoing: list[str] = []
        scanned = 0
        skipped_bots_or_deleted = 0

        async for dialog in client.iter_dialogs():
            if scanned >= max_chats:
                break

            if not dialog.is_user:
                continue

            entity = dialog.entity
            if not isinstance(entity, User):
                continue
            if entity.bot or entity.deleted or entity.is_self:
                skipped_bots_or_deleted += 1
                continue

            scanned += 1
            user_id = entity.id
            full_name = " ".join(
                p for p in [getattr(entity, "first_name", "") or "", getattr(entity, "last_name", "") or ""] if p
            ).strip() or getattr(entity, "username", None) or str(user_id)
            username = getattr(entity, "username", None) or ""

            # Lấy tin nhắn gần nhất (chỉ đọc, không gọi send_read_acknowledge)
            messages = []
            while True:
                try:
                    messages = await client.get_messages(entity, limit=per_chat)
                    break
                except FloodWaitError as exc:
                    wait_s = exc.seconds + 2
                    log.warning("Dính FloodWait %ss tại chat %s/%s, tự động chờ...", wait_s, scanned, max_chats)
                    await asyncio.sleep(wait_s)
                except Exception as exc:
                    log.warning("Lỗi đọc chat %s (%s): %s", user_id, full_name, exc)
                    messages = []
                    break

            recent_lines: list[str] = []
            outgoing_texts: list[str] = []
            incoming_texts: list[str] = []

            for msg in reversed(messages):
                text = _normalize_text(getattr(msg, "raw_text", "") or "")
                if not text:
                    continue
                if msg.out:
                    outgoing_texts.append(text)
                    all_outgoing.append(text)
                    recent_lines.append(f"Chủ tài khoản: {text[:250]}")
                else:
                    incoming_texts.append(text)
                    recent_lines.append(f"{full_name}: {text[:250]}")

            pronoun_hint = detect_pronoun_hint(outgoing_texts, incoming_texts)
            last_date = (
                dialog.date.astimezone(timezone.utc).isoformat()
                if getattr(dialog, "date", None)
                else ""
            )

            contacts[str(user_id)] = {
                "user_id": user_id,
                "name": full_name,
                "username": username,
                "last_message_at": last_date,
                "sampled_messages": len(outgoing_texts) + len(incoming_texts),
                "outgoing_count": len(outgoing_texts),
                "incoming_count": len(incoming_texts),
                "pronoun_hint": pronoun_hint,
                "recent_messages": recent_lines[-keep_history:],
            }

            if scanned % 50 == 0:
                log.info("Tiến độ: %s/%s chat 1-1 (đã thu %s tin nhắn đi)...", scanned, max_chats, len(all_outgoing))

            if delay > 0:
                await asyncio.sleep(delay)

        elapsed = round(time.monotonic() - started, 1)
        style_text = build_style_profile(all_outgoing, contacts)

        payload = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "owner_id": me.id,
            "total_dm_scanned": len(contacts),
            "skipped_bots_or_deleted": skipped_bots_or_deleted,
            "per_chat_limit": per_chat,
            "history_keep": keep_history,
            "contacts": contacts,
        }

        OUTPUT_CONTEXT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        OUTPUT_STYLE.write_text(style_text, encoding="utf-8")

        log.info(
            "Hoàn tất quét CHỈ ĐỌC %s chat 1-1 trong %ss -> %s & %s",
            len(contacts),
            elapsed,
            OUTPUT_CONTEXT.name,
            OUTPUT_STYLE.name,
        )
    finally:
        await client.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description="Quét chỉ đọc N cuộc chat 1-1 gần nhất trên Telegram.")
    parser.add_argument("--limit", type=int, default=500, help="Số cuộc chat 1-1 gần nhất cần quét (mặc định: 500)")
    parser.add_argument("--per-chat", type=int, default=20, help="Số tin nhắn gần nhất mỗi cuộc chat (mặc định: 20)")
    parser.add_argument("--keep", type=int, default=10, help="Số tin nhắn lưu lại cho ngữ cảnh bot (mặc định: 10)")
    parser.add_argument("--delay", type=float, default=0.12, help="Độ trễ (giây) giữa mỗi chat để tránh FloodWait")
    args = parser.parse_args()

    asyncio.run(scan_dms(args.limit, args.per_chat, args.keep, args.delay))


if __name__ == "__main__":
    main()
