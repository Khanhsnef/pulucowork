"""2-Layer Zalo Delivery Adapter & Broadcast State Store for @DMAIChat_Bot.

Supports 3 modes seamlessly without changing Telegram Maker-Checker UX:
- "dry_run": Simulates Zalo delivery and logs results (default when no bridge/OA is configured).
- "bridge":  Calls standalone zalo-driver-bridge (zca-js) for regular Zalo community groups.
- "oa_gmf":  Calls official Zalo OA GMF API v3.0 (/v3.0/oa/group/message).
"""

import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any

import group_memory

ZALO_GROUPS_FILENAME = "zalo_groups.json"
ZALO_BROADCASTS_FILENAME = "zalo_broadcasts.json"
MAX_STORED_BROADCASTS = 40

ZALO_ADAPTER_MODE = os.environ.get("ZALO_ADAPTER_MODE", "").strip().lower()
ZALO_BRIDGE_URL = os.environ.get("ZALO_BRIDGE_URL", "").strip().rstrip("/")
ZALO_BRIDGE_SECRET = os.environ.get("ZALO_BRIDGE_SECRET", "").strip()
ZALO_OA_ACCESS_TOKEN = os.environ.get("ZALO_OA_ACCESS_TOKEN", "").strip()


def _load_local_env_fallback() -> None:
    """Load ZALO_* env vars from local .env files if not already set in os.environ."""
    global ZALO_ADAPTER_MODE, ZALO_BRIDGE_URL, ZALO_BRIDGE_SECRET, ZALO_OA_ACCESS_TOKEN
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
                    if k == "ZALO_ADAPTER_MODE" and not ZALO_ADAPTER_MODE and v:
                        ZALO_ADAPTER_MODE = v.lower()
                    elif k == "ZALO_BRIDGE_URL" and not ZALO_BRIDGE_URL and v:
                        ZALO_BRIDGE_URL = v.rstrip("/")
                    elif k == "ZALO_BRIDGE_SECRET" and not ZALO_BRIDGE_SECRET and v:
                        ZALO_BRIDGE_SECRET = v
                    elif k == "ZALO_OA_ACCESS_TOKEN" and not ZALO_OA_ACCESS_TOKEN and v:
                        ZALO_OA_ACCESS_TOKEN = v
        except Exception:
            pass


_load_local_env_fallback()


def get_adapter_mode() -> str:
    """Resolve active adapter mode: explicit override -> oa_gmf -> bridge -> dry_run."""
    if ZALO_ADAPTER_MODE in ("dry_run", "bridge", "oa_gmf"):
        return ZALO_ADAPTER_MODE
    if ZALO_OA_ACCESS_TOKEN:
        return "oa_gmf"
    if ZALO_BRIDGE_URL:
        return "bridge"
    return "dry_run"


# ── ZALO TARGET GROUP REGISTRY ────────────────────────────────────────────────
def _normalize_alias(raw: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_-]+", "_", (raw or "").strip().lower())
    return cleaned.strip("_") or "group"


def list_zalo_groups() -> dict[str, dict[str, Any]]:
    data = group_memory._read_json_file(ZALO_GROUPS_FILENAME, {}, force=True)
    return data if isinstance(data, dict) else {}


def upsert_zalo_group(
    alias: str,
    group_id: str,
    name: str,
    region: str = "",
    mention_all_default: bool = False,
) -> dict[str, Any]:
    groups = list_zalo_groups()
    key = _normalize_alias(alias)
    item = {
        "alias": key,
        "group_id": str(group_id).strip(),
        "name": (name or alias).strip(),
        "region": region.strip(),
        "mention_all_default": bool(mention_all_default),
        "updated_at": int(time.time()),
    }
    groups[key] = item
    group_memory._patch_gist_files({ZALO_GROUPS_FILENAME: groups})
    return item


def delete_zalo_group(alias: str) -> bool:
    groups = list_zalo_groups()
    key = _normalize_alias(alias)
    if key not in groups:
        return False
    del groups[key]
    group_memory._patch_gist_files({ZALO_GROUPS_FILENAME: groups})
    return True


def sync_groups_from_bridge() -> tuple[bool, list[dict[str, Any]] | str]:
    """Fetch joined Zalo groups from the running zalo-driver-bridge server."""
    if not ZALO_BRIDGE_URL:
        return False, "Chưa cấu hình ZALO_BRIDGE_URL trên Vercel."
    url = f"{ZALO_BRIDGE_URL}/groups"
    headers = {"Accept": "application/json", "User-Agent": "DMAIChat_Bot/3.3"}
    if ZALO_BRIDGE_SECRET:
        headers["X-Bridge-Secret"] = ZALO_BRIDGE_SECRET
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if not data.get("ok"):
            return False, str(data.get("error") or "Bridge trả về lỗi")
        return True, data.get("groups") or []
    except urllib.error.HTTPError as e:
        return False, f"Bridge HTTP {e.code}"
    except Exception as exc:
        return False, f"Không kết nối được Bridge: {exc}"


def resolve_zalo_link_from_bridge(link: str) -> tuple[bool, dict[str, Any] | str]:
    """Resolve a Zalo group/community invite link (https://zalo.me/g/...) into groupId & name."""
    if not ZALO_BRIDGE_URL:
        return False, "Chưa cấu hình ZALO_BRIDGE_URL trên Vercel."
    url = f"{ZALO_BRIDGE_URL}/resolve-link"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "DMAIChat_Bot/3.4",
    }
    if ZALO_BRIDGE_SECRET:
        headers["X-Bridge-Secret"] = ZALO_BRIDGE_SECRET
    req = urllib.request.Request(
        url,
        data=json.dumps({"link": str(link).strip()}, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if not data.get("ok") or not data.get("groupId"):
            return False, str(data.get("error") or "Không phân giải được link nhóm Zalo")
        return True, data
    except urllib.error.HTTPError as e:
        return False, f"Bridge HTTP {e.code}"
    except Exception as exc:
        return False, f"Không kết nối được Bridge: {exc}"


# ── BROADCAST DRAFT & HISTORY STORE ───────────────────────────────────────────
def _load_broadcasts() -> dict[str, dict[str, Any]]:
    data = group_memory._read_json_file(ZALO_BROADCASTS_FILENAME, {}, force=True)
    return data if isinstance(data, dict) else {}


def _save_broadcasts(data: dict[str, dict[str, Any]]) -> None:
    if len(data) > MAX_STORED_BROADCASTS:
        sorted_keys = sorted(data.keys(), key=lambda k: data[k].get("created_at", 0))
        for old_k in sorted_keys[:-MAX_STORED_BROADCASTS]:
            data.pop(old_k, None)
    group_memory._patch_gist_files({ZALO_BROADCASTS_FILENAME: data})


def create_broadcast_draft(
    creator_id: int,
    creator_name: str,
    source_chat_id: int,
    source_msg_id: int | None,
    target_aliases: list[str],
    text: str,
    photo_file_id: str | None = None,
    mention_all: bool = False,
) -> dict[str, Any]:
    now_ts = int(time.time())
    bid = f"z{now_ts}{os.getpid() % 100}"
    record: dict[str, Any] = {
        "bid": bid,
        "creator_id": int(creator_id),
        "creator_name": creator_name,
        "source_chat_id": int(source_chat_id),
        "source_msg_id": int(source_msg_id) if source_msg_id else None,
        "preview_msg_id": None,
        "target_aliases": [a.strip().lower() for a in target_aliases if a.strip()] or ["all"],
        "text": (text or "").strip(),
        "photo_file_id": photo_file_id,
        "mention_all": bool(mention_all),
        "status": "pending",
        "created_at": now_ts,
        "approved_by": None,
        "sent_at": None,
        "results": [],
    }
    store = _load_broadcasts()
    store[bid] = record
    _save_broadcasts(store)
    return record


def get_broadcast(bid: str) -> dict[str, Any] | None:
    return _load_broadcasts().get(bid)


def update_broadcast(bid: str, **fields: Any) -> dict[str, Any] | None:
    store = _load_broadcasts()
    rec = store.get(bid)
    if not rec:
        return None
    rec.update(fields)
    store[bid] = rec
    _save_broadcasts(store)
    return rec


def resolve_target_groups(target_aliases: list[str]) -> list[dict[str, Any]]:
    """Resolve alias list ('all', 'sgn', etc.) into concrete Zalo group dicts."""
    groups = list_zalo_groups()
    mode = get_adapter_mode()
    cleaned = [a.strip().lower() for a in (target_aliases or []) if a.strip()]

    if not groups:
        if mode == "dry_run":
            label = ", ".join(cleaned) if cleaned and cleaned != ["all"] else "Dry-Run Test"
            return [
                {
                    "alias": cleaned[0] if cleaned else "test",
                    "group_id": "dry_run_test",
                    "name": f"Group Zalo Test ({label})",
                    "region": "",
                    "mention_all_default": False,
                }
            ]
        return []

    if not cleaned or "all" in cleaned:
        return list(groups.values())

    matched: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for alias in cleaned:
        norm = _normalize_alias(alias)
        cand = groups.get(norm)
        if not cand:
            # Fuzzy fallback on alias, name, or region
            for g in groups.values():
                if (
                    alias in (g.get("alias") or "").lower()
                    or alias in (g.get("name") or "").lower()
                    or alias in (g.get("region") or "").lower()
                ):
                    cand = g
                    break
        if cand and cand["group_id"] not in seen_ids:
            seen_ids.add(cand["group_id"])
            matched.append(cand)
    return matched


# ── DELIVERY ENGINE (DRY_RUN / BRIDGE / OA_GMF) ───────────────────────────────
def send_to_zalo_group(
    group_id: str,
    text: str,
    image_b64: str | None = None,
    image_mime: str = "image/jpeg",
    mention_all: bool = False,
) -> tuple[bool, str]:
    """Deliver a message (+ optional image) to a single Zalo group using the active adapter."""
    mode = get_adapter_mode()

    if mode == "dry_run":
        img_note = " + ảnh" if image_b64 else ""
        all_note = " + @All" if mention_all else ""
        return True, f"DRY-RUN OK{img_note}{all_note} (chưa nối cổng Zalo thật)"

    if mode == "bridge":
        if not ZALO_BRIDGE_URL:
            return False, "Thiếu ZALO_BRIDGE_URL"
        url = f"{ZALO_BRIDGE_URL}/send"
        payload: dict[str, Any] = {
            "threadId": str(group_id),
            "text": text,
            "mentionAll": bool(mention_all),
        }
        if image_b64:
            payload["imageBase64"] = image_b64
            payload["imageMime"] = image_mime or "image/jpeg"

        headers = {"Content-Type": "application/json", "User-Agent": "DMAIChat_Bot/3.3"}
        if ZALO_BRIDGE_SECRET:
            headers["X-Bridge-Secret"] = ZALO_BRIDGE_SECRET

        req = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            if res.get("ok"):
                return True, "Đã gửi qua Pilot Bridge"
            return False, str(res.get("error") or "Bridge lỗi không rõ")
        except urllib.error.HTTPError as e:
            return False, f"Bridge HTTP {e.code}"
        except Exception as exc:
            return False, f"Lỗi kết nối Bridge: {exc}"

    if mode == "oa_gmf":
        if not ZALO_OA_ACCESS_TOKEN:
            return False, "Thiếu ZALO_OA_ACCESS_TOKEN"
        url = "https://openapi.zalo.me/v3.0/oa/group/message"
        msg_obj: dict[str, Any] = {"text": text}
        if image_b64:
            return (
                False,
                "OA GMF yêu cầu ảnh dạng public URL hoặc upload media OA; hiện chưa hỗ trợ gửi raw base64 trực tiếp.",
            )
        payload = {
            "recipient": {"group_id": str(group_id)},
            "message": msg_obj,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "access_token": ZALO_OA_ACCESS_TOKEN,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                res = json.loads(resp.read().decode("utf-8"))
            if int(res.get("error", -1)) == 0:
                return True, "Đã gửi qua Zalo OA GMF v3.0"
            return False, f"OA API error {res.get('error')}: {res.get('message', '')}"
        except urllib.error.HTTPError as e:
            return False, f"OA API HTTP {e.code}"
        except Exception as exc:
            return False, f"Lỗi gọi OA API: {exc}"

    return False, f"Mode không hợp lệ: {mode}"


def execute_broadcast(bid: str, approver_id: int, bot_token: str) -> dict[str, Any]:
    """Execute an approved broadcast draft across all its resolved Zalo target groups."""
    rec = get_broadcast(bid)
    if not rec:
        return {"ok": False, "error": "Không tìm thấy bản nháp thông báo này."}
    if rec.get("status") == "sent":
        return {"ok": False, "error": "Thông báo này đã được gửi trước đó."}

    targets = resolve_target_groups(rec.get("target_aliases") or ["all"])
    if not targets:
        return {
            "ok": False,
            "error": "Chưa có group Zalo nào khớp để gửi. Dùng /zalo_add <alias> | <group_id> | <tên nhóm> trước nhé.",
        }

    image_b64: str | None = None
    image_mime = "image/jpeg"
    if rec.get("photo_file_id"):
        image_b64, image_mime = group_memory.download_telegram_file_b64(bot_token, rec["photo_file_id"])
        if not image_b64:
            return {"ok": False, "error": "Không tải được ảnh đính kèm từ Telegram (file có thể quá 4.5MB hoặc hết hạn)."}

    mode = get_adapter_mode()
    results: list[dict[str, Any]] = []
    ok_count = 0
    for idx, grp in enumerate(targets):
        if idx > 0 and mode == "bridge":
            time.sleep(1.5)
        ok, detail = send_to_zalo_group(
            group_id=grp["group_id"],
            text=rec.get("text", ""),
            image_b64=image_b64,
            image_mime=image_mime,
            mention_all=bool(rec.get("mention_all")),
        )
        if ok:
            ok_count += 1
        results.append(
            {
                "alias": grp.get("alias"),
                "name": grp.get("name"),
                "group_id": grp.get("group_id"),
                "ok": ok,
                "detail": detail,
            }
        )

    if ok_count == len(targets):
        final_status = "sent"
    elif ok_count > 0:
        final_status = "partial"
    else:
        final_status = "failed"

    update_broadcast(
        bid,
        status=final_status,
        approved_by=int(approver_id),
        sent_at=int(time.time()),
        results=results,
    )
    return {
        "ok": ok_count > 0,
        "status": final_status,
        "mode": mode,
        "ok_count": ok_count,
        "total": len(targets),
        "results": results,
    }
