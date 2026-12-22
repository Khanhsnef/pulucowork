#!/usr/bin/env python3
"""Read-only Telegram history analyzer for DMAI Business Auto-Reply.

Connects via the local Telethon userbot session, scans recent 1-on-1 private
chats (read-only, never sends messages or marks read), extracts:
  1. Per-contact addressing map (anh / chị / em / bạn / mình)
  2. Recent conversation context snippets (last 6 turns per contact)
  3. Owner's authentic writing style profile synthesized by Gemini

Outputs to /tmp/dmai_style_sync.json and optionally merges into the live
GitHub Gist state (business_reply_state.json) used by @DMAIChat_Bot.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.tl.types import User

USERBOT_DIR = Path("/Users/ts-1148/Desktop/Pulu-workspace/telegram-auto-reply")
DEFAULT_OUT = Path("/tmp/dmai_style_sync.json")
GIST_FILENAME = "business_reply_state.json"

# Regex patterns to detect Vietnamese addressing in Owner's outgoing messages
# Format: (pattern, owner_self, owner_calls_peer)
_PAIR_PATTERNS: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"\b(?:dạ\s+)?(?:em|e)\b.{0,45}\b(?:anh|a)\b", re.I), "em", "anh"),
    (re.compile(r"\b(?:anh|a)\b.{0,45}\b(?:em|e)\b", re.I), "em", "anh"),  # disambiguated below
    (re.compile(r"\b(?:dạ\s+)?(?:em|e)\b.{0,45}\b(?:chị|c|chỉ)\b", re.I), "em", "chị"),
    (re.compile(r"\b(?:chị|c)\b.{0,45}\b(?:em|e)\b", re.I), "em", "chị"),  # disambiguated below
    (re.compile(r"\b(?:mình|mk|tớ)\b.{0,45}\b(?:bạn|b|cậu)\b", re.I), "mình", "bạn"),
]

# Explicit cue patterns (higher precision)
_OWNER_IS_JUNIOR_TO_ANH = re.compile(
    r"(?:\bdạ\s+(?:anh|a)\b|\b(?:em|e)\s+(?:cảm ơn|cám ơn|gửi|nhờ|hỏi|xin|đã|sẽ|đang|chào|báo|check|xem|nhận)\b.{0,35}\b(?:anh|a)\b|\b(?:anh|a)\s+[A-ZÀ-Ỹ][a-zà-ỹ]+\b|\b(?:anh|a)\s+ơi\b|\bnha\s+(?:anh|a)\b|\bnhé\s+(?:anh|a)\b|\bạ\b)",
    re.I,
)
_OWNER_IS_JUNIOR_TO_CHI = re.compile(
    r"(?:\bdạ\s+(?:chị|c)\b|\b(?:em|e)\s+(?:cảm ơn|cám ơn|gửi|nhờ|hỏi|xin|đã|sẽ|đang|chào|báo|check|xem|nhận)\b.{0,35}\b(?:chị|c)\b|\b(?:chị|c)\s+[A-ZÀ-Ỹ][a-zà-ỹ]+\b|\b(?:chị|c)\s+ơi\b|\bnha\s+(?:chị|c)\b|\bnhé\s+(?:chị|c)\b)",
    re.I,
)
_OWNER_IS_SENIOR_ANH = re.compile(
    r"(?:\b(?:anh|a)\s+(?:đã|sẽ|đang|gửi|nhờ|báo|check|xem|nhận|cảm ơn|bận|họp|chào)\b|\b(?:em|e)\s+ơi\b|\bnha\s+(?:em|e)\b|\bnhé\s+(?:em|e)\b|\boke\s+(?:em|e)\b|\bok\s+(?:em|e)\b|\bcảm ơn\s+(?:em|e)\b|\bthanks\s+(?:em|e)\b)",
    re.I,
)
_PEER_CALLS_OWNER_ANH = re.compile(
    r"(?:\bdạ\s+(?:anh|a)\b|\b(?:anh|a)\s+ơi\b|\b(?:em|e)\s+(?:gửi|nhờ|hỏi|báo|cảm ơn|chào|đã|sẽ|đang)\b|\bnha\s+(?:anh|a)\b|\bnhé\s+(?:anh|a)\b|\b(?:anh|a)\s+khánh\b|\b(?:anh|a)\s+k\b)",
    re.I,
)
_PEER_CALLS_OWNER_EM = re.compile(
    r"(?:\b(?:anh|a|chị|c)\s+(?:đã|sẽ|đang|gửi|nhờ|báo|check|xem|nhận|cảm ơn)\b|\b(?:em|e)\s+ơi\b|\bnha\s+(?:em|e)\b|\bnhé\s+(?:em|e)\b|\bok\s+(?:em|e)\b|\boke\s+(?:em|e)\b|\bcảm ơn\s+(?:em|e)\b)",
    re.I,
)
_PEER_SELF_CHI = re.compile(r"\b(?:chị|c)\s+(?:đã|sẽ|đang|gửi|nhờ|báo|check|xem|nhận|cảm ơn|bận|họp)\b", re.I)
_PEER_SELF_ANH = re.compile(r"\b(?:anh|a)\s+(?:đã|sẽ|đang|gửi|nhờ|báo|check|xem|nhận|cảm ơn|bận|họp)\b", re.I)
_OWNER_POLITE_A = re.compile(r"\b(?:dạ|ạ|vâng)\b", re.I)
_OWNER_BAN_MINH = re.compile(r"\b(?:mình|bạn|cậu|tớ)\b", re.I)


def detect_addressing(owner_msgs: list[str], peer_msgs: list[str]) -> dict[str, Any]:
    """Infer how Owner addresses Peer and refers to self from actual messages."""
    scores: Counter[tuple[str, str]] = Counter()

    for m in owner_msgs:
        if _OWNER_IS_JUNIOR_TO_CHI.search(m):
            scores[("em", "chị")] += 3
        if _OWNER_IS_JUNIOR_TO_ANH.search(m):
            # Only boost em->anh if 'anh'/'a' is present (not just 'ạ')
            if re.search(r"\b(?:anh|a)\b", m, re.I):
                scores[("em", "anh")] += 3
        if _OWNER_IS_SENIOR_ANH.search(m):
            scores[("anh", "em")] += 3
        if _OWNER_BAN_MINH.search(m):
            scores[("mình", "bạn")] += 1

    for m in peer_msgs:
        if _PEER_CALLS_OWNER_ANH.search(m):
            scores[("anh", "em")] += 3
        if _PEER_SELF_CHI.search(m):
            scores[("em", "chị")] += 3
        elif _PEER_SELF_ANH.search(m):
            scores[("em", "anh")] += 3
        elif _PEER_CALLS_OWNER_EM.search(m):
            # Peer calls owner 'em', check if peer mentioned chị or anh
            if re.search(r"\bchị\b", m, re.I):
                scores[("em", "chị")] += 2
            else:
                scores[("em", "anh")] += 2

    polite_count = sum(1 for m in owner_msgs if _OWNER_POLITE_A.search(m))
    uses_polite = polite_count >= 1

    if not scores:
        return {
            "self": "",
            "peer": "",
            "confidence": 0,
            "polite": uses_polite,
        }

    (self_p, peer_p), top_score = scores.most_common(1)[0]
    return {
        "self": self_p,
        "peer": peer_p,
        "confidence": int(top_score),
        "polite": uses_polite,
    }


def _call_gemini(prompt: str, system_prompt: str, api_key: str, model: str = "gemini-2.5-flash") -> str:
    models = [model, "gemini-2.5-flash", "gemini-2.0-flash"]
    seen = []
    for m in models:
        if m and m not in seen:
            seen.append(m)

    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.3},
    }
    encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    for m in seen:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={api_key}"
        req = urllib.request.Request(
            url,
            data=encoded,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                cands = data.get("candidates") or []
                if cands:
                    parts = (cands[0].get("content") or {}).get("parts") or []
                    text = "".join(p.get("text", "") for p in parts).strip()
                    if text:
                        return text
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")[:200]
            print(f"Gemini {m} HTTP {exc.code}: {body}", file=sys.stderr)
        except Exception as exc:
            print(f"Gemini {m} error: {exc}", file=sys.stderr)
    return ""


async def scan_telegram_history(
    max_dialogs: int = 80,
    msgs_per_chat: int = 30,
    api_id_override: int = 0,
    api_hash_override: str = "",
) -> dict[str, Any]:
    load_dotenv(USERBOT_DIR / ".env")
    api_id = api_id_override or int(os.getenv("TG_API_ID", "0"))
    api_hash = api_hash_override.strip() or os.getenv("TG_API_HASH", "").strip()
    session_name = os.getenv("TG_SESSION_NAME", "khanh_userbot").strip()
    session_path = str(USERBOT_DIR / session_name)
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not api_id or not api_hash:
        raise RuntimeError("Missing TG_API_ID or TG_API_HASH in telegram-auto-reply/.env")

    client = TelegramClient(session_path, api_id, api_hash)
    await client.connect()
    if not await client.is_user_authorized():
        if sys.stdin.isatty():
            print("Phien Telethon chua dang nhap. Nhap so dien thoai (VD: +84...) va ma OTP tu Telegram:")
            await client.start()
        else:
            await client.disconnect()
            raise RuntimeError("Telethon session is not authorized. Run interactively in Terminal to enter phone & OTP.")

    me = await client.get_me()
    owner_name = f"{me.first_name or ''} {me.last_name or ''}".strip() or (me.username or "Owner")
    print(f"Connected as: {owner_name} (id={me.id})")

    contact_profiles: dict[str, dict[str, Any]] = {}
    seeded_history: dict[str, list[dict[str, Any]]] = {}
    owner_samples: list[str] = []
    scanned_chats = 0
    total_owner_msgs = 0

    async for dialog in client.iter_dialogs(limit=250):
        if scanned_chats >= max_dialogs:
            break
        entity = dialog.entity
        if not isinstance(entity, User):
            continue
        if entity.bot or entity.is_self or entity.id == 777000 or entity.deleted:
            continue

        peer_first = (entity.first_name or "").strip()
        peer_last = (entity.last_name or "").strip()
        peer_uname = (entity.username or "").strip()
        peer_name = f"{peer_first} {peer_last}".strip() or (f"@{peer_uname}" if peer_uname else str(entity.id))

        raw_msgs = []
        async for m in client.iter_messages(entity, limit=msgs_per_chat):
            txt = (m.message or "").strip()
            if not txt:
                continue
            raw_msgs.append({
                "role": "owner" if m.out else "peer",
                "text": txt[:300],
                "ts": int(m.date.timestamp()) if m.date else int(time.time()),
            })

        if not raw_msgs:
            continue

        scanned_chats += 1
        raw_msgs.reverse()  # chronological order

        owner_msgs = [m["text"] for m in raw_msgs if m["role"] == "owner"]
        peer_msgs = [m["text"] for m in raw_msgs if m["role"] == "peer"]
        total_owner_msgs += len(owner_msgs)

        addr = detect_addressing(owner_msgs, peer_msgs)
        chat_key = str(entity.id)

        # Keep up to 3 representative owner messages for style analysis
        good_samples = [t for t in owner_msgs if 8 <= len(t) <= 220 and not t.startswith("http")]
        if good_samples:
            # Pick diverse samples (short/medium/long)
            for s in good_samples[-3:]:
                owner_samples.append(f"[{addr['self'] or '?'} -> {addr['peer'] or '?'}] {s}")

        contact_profiles[chat_key] = {
            "name": peer_name,
            "self": addr["self"],
            "peer": addr["peer"],
            "confidence": addr["confidence"],
            "polite": addr["polite"],
            "updated_at": int(time.time()),
        }
        seeded_history[chat_key] = raw_msgs[-6:]

    await client.disconnect()

    # Synthesize authentic style profile via Gemini
    style_profile = ""
    if gemini_key and owner_samples:
        sample_block = "\n".join(owner_samples[:120])
        sys_prompt = (
            "Bạn là chuyên gia phân tích ngôn ngữ và phong cách giao tiếp cá nhân (stylometry). "
            "Hãy phân tích danh sách tin nhắn thực tế của chủ tài khoản Telegram dưới đây và rút ra một "
            "Bản hướng dẫn phong cách (Style Guide) ngắn gọn, cụ thể, dùng làm System Prompt cho AI trợ lý "
            "trả lời thay chủ tài khoản.\n"
            "Yêu cầu:\n"
            "- Viết bằng tiếng Việt, dạng gạch đầu dòng súc tích (tối đa 12 dòng).\n"
            "- Nêu rõ: (1) Giọng điệu & thái độ, (2) Độ dài & cấu trúc câu đặc trưng, "
            "(3) Các từ/cụm từ mở đầu, kết câu hay dùng (ví dụ: dạ, vâng, nha, nhé, ạ, oke, cảm ơn...), "
            "(4) Cách xưng hô anh/chị/em rõ ràng theo vai vế, "
            "(5) Những điều KHÔNG làm để tránh lộ giọng máy móc AI.\n"
            "- Tuyệt đối KHÔNG trích dẫn tên riêng, số điện thoại, link, hay thông tin nhạy cảm từ tin nhắn mẫu."
        )
        user_prompt = f"Các tin nhắn thực tế của chủ tài khoản ({owner_name}):\n\n{sample_block}"
        style_profile = _call_gemini(user_prompt, sys_prompt, gemini_key)

    return {
        "owner_id": str(me.id),
        "owner_name": owner_name,
        "synced_at": int(time.time()),
        "stats": {
            "scanned_chats": scanned_chats,
            "total_owner_msgs": total_owner_msgs,
            "detected_addressing": sum(1 for p in contact_profiles.values() if p.get("self") and p.get("peer")),
        },
        "style_profile": style_profile,
        "contact_profiles": contact_profiles,
        "seeded_history": seeded_history,
    }


def _ensure_gist_env() -> tuple[str, str]:
    gist_id = os.environ.get("MEMORY_GIST_ID", "").strip()
    gist_token = os.environ.get("MEMORY_GIST_TOKEN", "").strip()
    if gist_id and gist_token and gist_id != "[SENSITIVE]" and gist_token != "[SENSITIVE]":
        return gist_id, gist_token

    # Fallback: use gh CLI token + auto-discover DMAIChat_Bot Gist
    try:
        gh_token = subprocess.check_output(["gh", "auth", "token"], text=True, stderr=subprocess.DEVNULL).strip()
        if gh_token:
            req = urllib.request.Request(
                "https://api.github.com/gists?per_page=30",
                headers={
                    "Authorization": f"Bearer {gh_token}",
                    "Accept": "application/vnd.github+json",
                    "User-Agent": "dmai-style-sync",
                },
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                gists = json.loads(resp.read().decode("utf-8"))
            for g in gists:
                files = g.get("files") or {}
                if GIST_FILENAME in files or "DMAIChat_Bot" in (g.get("description") or ""):
                    return g["id"], gh_token
    except Exception as exc:
        print(f"Khong lay duoc Gist qua gh CLI: {exc}", file=sys.stderr)
    return "", ""


def push_to_gist(sync_data: dict[str, Any], new_rule: str | None = None) -> None:
    gist_id, gist_token = _ensure_gist_env()
    if not gist_id or not gist_token:
        raise RuntimeError("Missing MEMORY_GIST_ID or MEMORY_GIST_TOKEN in environment")

    headers = {
        "Authorization": f"Bearer {gist_token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "dmai-style-sync",
    }

    # 1. Load existing state from Gist
    req = urllib.request.Request(f"https://api.github.com/gists/{gist_id}", headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=15) as resp:
        gist = json.loads(resp.read().decode("utf-8"))

    files = gist.get("files") or {}
    existing_raw = (files.get(GIST_FILENAME) or {}).get("content") or "{}"
    try:
        state = json.loads(existing_raw)
    except Exception:
        state = {}

    if not isinstance(state, dict):
        state = {}

    # 2. Merge style_profile, contact_profiles, seeded history (without overwriting newer live messages)
    state["style_profile"] = sync_data.get("style_profile") or state.get("style_profile", "")
    state["style_synced_at"] = sync_data.get("synced_at", int(time.time()))

    existing_profiles = state.get("contact_profiles") or {}
    if not isinstance(existing_profiles, dict):
        existing_profiles = {}
    for cid, prof in (sync_data.get("contact_profiles") or {}).items():
        # Preserve manually pinned profiles if any
        if existing_profiles.get(cid, {}).get("pinned"):
            continue
        existing_profiles[cid] = prof
    state["contact_profiles"] = existing_profiles

    existing_hist = state.get("history") or {}
    if not isinstance(existing_hist, dict):
        existing_hist = {}
    existing_names = state.get("chat_names") or {}
    if not isinstance(existing_names, dict):
        existing_names = {}

    for cid, msgs in (sync_data.get("seeded_history") or {}).items():
        prof = existing_profiles.get(cid) or {}
        if prof.get("name") and cid not in existing_names:
            existing_names[cid] = prof["name"]
        if not existing_hist.get(cid):
            existing_hist[cid] = msgs
    state["history"] = existing_hist
    state["chat_names"] = existing_names

    if new_rule:
        state["rule"] = new_rule

    # 3. PATCH Gist
    payload = {
        "files": {
            GIST_FILENAME: {
                "content": json.dumps(state, ensure_ascii=False, indent=2),
            }
        }
    }
    patch_req = urllib.request.Request(
        f"https://api.github.com/gists/{gist_id}",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={**headers, "Content-Type": "application/json"},
        method="PATCH",
    )
    with urllib.request.urlopen(patch_req, timeout=20) as resp:
        if resp.status not in (200, 201):
            raise RuntimeError(f"Gist PATCH failed with HTTP {resp.status}")
    print(f"Successfully pushed style_profile + {len(existing_profiles)} contact profiles to Gist {gist_id}")


def _extract_export_text(text_field: Any) -> str:
    if isinstance(text_field, str):
        return text_field.strip()
    if isinstance(text_field, list):
        parts = []
        for item in text_field:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                parts.append(str(item.get("text") or ""))
        return "".join(parts).strip()
    return ""


def scan_telegram_desktop_export(export_path: Path, max_dialogs: int = 100, msgs_per_chat: int = 40) -> dict[str, Any]:
    """Parse Telegram Desktop JSON export (`result.json`) to learn style & addressing without OTP."""
    load_dotenv(USERBOT_DIR / ".env")
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    raw = json.loads(export_path.read_text(encoding="utf-8"))

    personal = raw.get("personal_information") or {}
    owner_id = str(personal.get("user_id") or os.environ.get("OWNER_USER_ID", "356033114")).strip()
    owner_name = f"{personal.get('first_name', '')} {personal.get('last_name', '')}".strip() or "Owner"
    owner_from_id = f"user{owner_id}"

    chats_list = (raw.get("chats") or {}).get("list") or []
    contact_profiles: dict[str, dict[str, Any]] = {}
    seeded_history: dict[str, list[dict[str, Any]]] = {}
    owner_samples: list[str] = []
    scanned_chats = 0
    total_owner_msgs = 0

    for chat in chats_list:
        if scanned_chats >= max_dialogs:
            break
        if chat.get("type") != "personal_chat":
            continue
        cid = str(chat.get("id") or "").strip()
        if not cid or cid == owner_id or cid == "777000":
            continue
        peer_name = str(chat.get("name") or cid).strip()

        raw_msgs = []
        for m in (chat.get("messages") or [])[-msgs_per_chat * 2:]:
            if m.get("type") != "message":
                continue
            txt = _extract_export_text(m.get("text"))
            if not txt:
                continue
            from_id = str(m.get("from_id") or "")
            is_owner = (from_id == owner_from_id) or (from_id == owner_id)
            ts = int(m.get("date_unixtime") or time.time())
            raw_msgs.append({"role": "owner" if is_owner else "peer", "text": txt[:300], "ts": ts})

        raw_msgs = raw_msgs[-msgs_per_chat:]
        if not raw_msgs:
            continue

        scanned_chats += 1
        owner_msgs = [m["text"] for m in raw_msgs if m["role"] == "owner"]
        peer_msgs = [m["text"] for m in raw_msgs if m["role"] == "peer"]
        total_owner_msgs += len(owner_msgs)

        addr = detect_addressing(owner_msgs, peer_msgs)
        good_samples = [t for t in owner_msgs if 8 <= len(t) <= 220 and not t.startswith("http")]
        for s in good_samples[-3:]:
            owner_samples.append(f"[{addr['self'] or '?'} -> {addr['peer'] or '?'}] {s}")

        contact_profiles[cid] = {
            "name": peer_name,
            "self": addr["self"],
            "peer": addr["peer"],
            "confidence": addr["confidence"],
            "polite": addr["polite"],
            "updated_at": int(time.time()),
        }
        seeded_history[cid] = raw_msgs[-6:]

    style_profile = ""
    if gemini_key and owner_samples:
        sample_block = "\n".join(owner_samples[:120])
        sys_prompt = (
            "Bạn là chuyên gia phân tích ngôn ngữ và phong cách giao tiếp cá nhân (stylometry). "
            "Hãy phân tích danh sách tin nhắn thực tế của chủ tài khoản Telegram dưới đây và rút ra một "
            "Bản hướng dẫn phong cách (Style Guide) ngắn gọn, cụ thể, dùng làm System Prompt cho AI trợ lý "
            "trả lời thay chủ tài khoản.\n"
            "Yêu cầu:\n"
            "- Viết bằng tiếng Việt, dạng gạch đầu dòng súc tích (tối đa 12 dòng).\n"
            "- Nêu rõ: (1) Giọng điệu & thái độ, (2) Độ dài & cấu trúc câu đặc trưng, "
            "(3) Các từ/cụm từ mở đầu, kết câu hay dùng (ví dụ: dạ, vâng, nha, nhé, ạ, oke, cảm ơn...), "
            "(4) Cách xưng hô anh/chị/em rõ ràng theo vai vế, "
            "(5) Những điều KHÔNG làm để tránh lộ giọng máy móc AI.\n"
            "- Tuyệt đối KHÔNG trích dẫn tên riêng, số điện thoại, link, hay thông tin nhạy cảm từ tin nhắn mẫu."
        )
        style_profile = _call_gemini(f"Các tin nhắn thực tế của chủ tài khoản ({owner_name}):\n\n{sample_block}", sys_prompt, gemini_key)

    return {
        "owner_id": owner_id,
        "owner_name": owner_name,
        "synced_at": int(time.time()),
        "stats": {
            "scanned_chats": scanned_chats,
            "total_owner_msgs": total_owner_msgs,
            "detected_addressing": sum(1 for p in contact_profiles.values() if p.get("self") and p.get("peer")),
        },
        "style_profile": style_profile,
        "contact_profiles": contact_profiles,
        "seeded_history": seeded_history,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync Telegram private chat style & addressing to DMAI Business Auto-Reply")
    parser.add_argument("--from-export", type=str, default="", help="Path to Telegram Desktop result.json export (no OTP needed)")
    parser.add_argument("--api-id", type=int, default=0, help="Telegram API ID (optional, defaults to telegram-auto-reply/.env)")
    parser.add_argument("--api-hash", type=str, default="", help="Telegram API Hash (optional, defaults to telegram-auto-reply/.env)")
    parser.add_argument("--max-dialogs", "--limit-chats", dest="max_dialogs", type=int, default=80, help="Max private 1-on-1 chats to scan (default: 80)")
    parser.add_argument("--msgs-per-chat", type=int, default=30, help="Messages per chat to inspect (default: 30)")
    parser.add_argument("--out", type=str, default=str(DEFAULT_OUT), help="Output JSON path")
    parser.add_argument("--push-gist", "--sync-gist", dest="push_gist", action="store_true", help="Push merged state to GitHub Gist")
    parser.add_argument("--set-rule", type=str, default="", help="Optional new AI rule to set in Gist")
    args = parser.parse_args()

    if args.from_export:
        result = scan_telegram_desktop_export(Path(args.from_export), max_dialogs=args.max_dialogs, msgs_per_chat=args.msgs_per_chat)
    else:
        result = asyncio.run(
            scan_telegram_history(
                max_dialogs=args.max_dialogs,
                msgs_per_chat=args.msgs_per_chat,
                api_id_override=args.api_id,
                api_hash_override=args.api_hash,
            )
        )
    out_path = Path(args.out)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    st = result["stats"]
    print(f"Scanned {st['scanned_chats']} private chats | {st['total_owner_msgs']} owner msgs | {st['detected_addressing']} contacts with clear addressing")
    print("\n--- EXTRACTED STYLE PROFILE ---")
    print(result["style_profile"])
    print("-------------------------------\n")

    if args.push_gist:
        push_to_gist(result, new_rule=args.set_rule or None)


if __name__ == "__main__":
    main()
