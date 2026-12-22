"""Vercel Serverless Webhook entrypoint for @DMAIChat_Bot (v3 Owner Group Assistant)."""

import hmac
import html as _html
import json
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import bot_core  # noqa: E402
import business_reply  # noqa: E402
import group_memory  # noqa: E402
import ops_metrics  # noqa: E402
import realtime_metrics  # noqa: E402


def _handle_my_chat_member(update_member: dict[str, Any]) -> None:
    """Silently register newly joined/left groups, guard against unauthorized adds, and notify Owner via DM."""
    chat = update_member.get("chat") or {}
    if chat.get("type") not in ("group", "supergroup"):
        return
    old_status = (update_member.get("old_chat_member") or {}).get("status", "")
    new_status = (update_member.get("new_chat_member") or {}).get("status", "")
    actor = update_member.get("from") or {}
    actor_label = _html.escape(group_memory._format_sender(actor))
    cid = chat.get("id")
    title = _html.escape((chat.get("title") or str(cid)).strip())
    owner_dm = group_memory.get_owner_chat_id()

    if old_status in ("left", "kicked", "") and new_status in ("member", "administrator"):
        added_by_owner = group_memory.is_owner_user(actor)
        if not added_by_owner:
            # Allow only if Owner is actually a member of this group (e.g., an Admin added the bot for Khanh);
            # otherwise leave immediately to prevent unauthorized use.
            if not bot_core.is_owner_in_chat(cid):
                bot_core.leave_chat(cid)
                if owner_dm:
                    bot_core.send_telegram_html(
                        owner_dm,
                        f"🛡️ <b>Đã chặn add trái phép:</b> {actor_label} vừa kéo bot vào nhóm <b>{title}</b> (<code>{cid}</code>) không có bạn.\n"
                        "Bot đã tự động rời khỏi nhóm đó ngay lập tức.",
                        log_to_memory=False,
                    )
                return

            # Owner IS in this group, but someone else added the bot -> stay silently & offer 1-tap Leave button in DM
            group_memory.update_group_membership(chat, new_status)
            bot_core.register_owner_group_commands(cid)
            if owner_dm:
                bot_core.send_telegram_html(
                    owner_dm,
                    f"👁️ {actor_label} vừa thêm bot vào nhóm <b>{title}</b> (<code>{cid}</code>) (bạn đang ở trong nhóm này).\n"
                    "Bot đang lắng nghe ngầm & im lặng hoàn toàn với người khác. Nếu không phải bạn nhờ add, bấm nút dưới để bot thoát ngay:",
                    reply_markup={
                        "inline_keyboard": [[{"text": "🚪 Rời khỏi nhóm này ngay", "callback_data": f"grp_leave:{cid}"}]]
                    },
                    log_to_memory=False,
                )
            return

        group_memory.update_group_membership(chat, new_status)
        bot_core.register_owner_group_commands(cid)
        if owner_dm:
            bot_core.send_telegram_html(
                owner_dm,
                f"👁️ Đã vào nhóm <b>{title}</b> (<code>{cid}</code>) — đang lắng nghe ngầm và im lặng hoàn toàn với người khác.",
                log_to_memory=False,
            )
    elif new_status in ("left", "kicked"):
        group_memory.update_group_membership(chat, new_status)
        if owner_dm:
            bot_core.send_telegram_html(
                owner_dm,
                f"👋 Bot vừa rời khỏi nhóm <b>{title}</b> (<code>{cid}</code>).",
                log_to_memory=False,
            )


def process_update(update: dict[str, Any]) -> None:
    """Process a single Telegram update (DM, Group, Callback, Membership)."""
    # 1. Inline keyboard callbacks (Business Auto-Reply isolated first, then DM draft approval / group picker)
    if update.get("callback_query"):
        if business_reply.handle_callback_query(update["callback_query"]):
            return
        bot_core.handle_callback_query(update["callback_query"])
        return

    # 2. Bot added to / removed from a group
    if update.get("my_chat_member"):
        _handle_my_chat_member(update["my_chat_member"])
        return

    # 2b. Telegram Business connection / message (strictly isolated module)
    if update.get("business_connection"):
        business_reply.handle_business_connection(update["business_connection"])
        return
    if update.get("business_message"):
        business_reply.handle_business_message(update["business_message"])
        return
    if update.get("edited_business_message") or update.get("deleted_business_messages"):
        return

    # 3. Regular or edited message
    is_edited = False
    message = update.get("message")
    if not message:
        message = update.get("edited_message")
        is_edited = True
    if not message:
        return

    chat = message.get("chat") or {}
    chat_id = chat.get("id")
    chat_type = chat.get("type", "")
    if not chat_id:
        return

    is_group = chat_type in ("group", "supergroup")
    text = (message.get("text") or message.get("caption") or "").strip()
    msg_id = message.get("message_id")
    thread_id = message.get("message_thread_id")

    # STEP A: SILENT GROUP OBSERVER — record ALL members' messages (text, photos + Vision, replies, forwards)
    # Skip logging Owner's direct meta-commands to @DMAIChat_Bot so summaries stay focused on real conversation.
    if is_group:
        text_low = text.lower()
        sender_is_owner = group_memory.is_owner_user(message.get("from"))
        is_owner_bot_meta = sender_is_owner and (
            text.startswith("/")
            or "@dmaichat_bot" in text_low
            or text_low.startswith(("bot ơi", "bot oi", "trợ lý ơi", "tro ly oi"))
        )
        recorded = None
        if not is_owner_bot_meta:
            try:
                recorded = group_memory.record_group_message(
                    message,
                    token=bot_core.TOKEN,
                    gemini_api_key=bot_core.GEMINI_API_KEY or "",
                    is_edited=is_edited,
                    enable_eager_vision=True,
                )
            except Exception as exc:
                print(f"⚠️ Group observer error: {exc}")

        # Log any message tagging @lephuongkhanh into owner_mentions.json for the 2-hour To-Do digest
        if not is_owner_bot_meta and group_memory.message_mentions_owner(message):
            try:
                group_memory.record_owner_mention(message, recorded_msg=recorded)
            except Exception as exc:
                print(f"⚠️ Owner mention logger error: {exc}")

        # If Owner directly replies to a previously tagged message, auto-mark that mention as done
        if sender_is_owner and not is_edited and message.get("reply_to_message"):
            try:
                group_memory.auto_resolve_mentions_by_owner_reply(chat_id, message)
            except Exception as exc:
                print(f"⚠️ Mention auto-resolve warning: {exc}")

    # Do not re-trigger responses on message edits
    if is_edited:
        return

    # STEP B: ACCESS GATE
    # Owner has full access everywhere; non-owner members may interact ONLY inside whitelisted OPEN_GROUP_IDS.
    is_owner = group_memory.is_owner_user(message.get("from"))
    is_open_grp = is_group and group_memory.is_open_group(chat_id)
    if not is_owner and not is_open_grp:
        return

    # Allow Owner to send a photo without caption in DM for direct Vision analysis
    if not text and is_owner and not is_group and group_memory._extract_photo_file_id(message):
        text = "Đọc và phân tích ngắn gọn nội dung bức ảnh này giúp tôi."

    if not text:
        return

    # STEP C: COMMAND & NATURAL MESSAGE ROUTING
    if text.startswith("/"):
        cmd = text.split()[0].split("@")[0].lower()
        arg = text.partition(" ")[2].strip()
        arg_low = arg.lower()
        force_refresh = arg_low == "refresh"

        # Strictly block Owner-only private commands from non-owner members even in open groups
        owner_only_cmds = {
            "/reply", "/rep", "/todo", "/mentions", "/tasks",
            "/groups", "/sendto", "/clear_group",
            "/mac", "/health", "/mac_clean", "/status", "/whoami",
            "/auto", "/autoreply", "/business",
        }
        if not is_owner and cmd in owner_only_cmds:
            return

        if cmd in ("/auto", "/autoreply", "/business"):
            business_reply.handle_auto_command(chat_id, arg, msg_id=msg_id, thread_id=thread_id)
            return

        if cmd in ("/rt", "/realtime", "/live", "/now"):
            bot_core.send_typing(chat_id, message_thread_id=thread_id)
            wait_id = (
                bot_core.send_realtime_wait_notice(chat_id, reply_to_message_id=msg_id, message_thread_id=thread_id)
                if realtime_metrics.needs_wait_notice(arg, realtime_metrics.ALL_CARD_IDS)
                else None
            )
            try:
                brief = realtime_metrics.fetch_realtime_report(arg)
                bot_core.deliver_after_wait(chat_id, wait_id, brief, reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
            except Exception as exc:
                print(f"⚠️ {cmd} error: {exc}", flush=True)
                bot_core.deliver_after_wait(
                    chat_id,
                    wait_id,
                    "⚠️ <b>Hiện chưa thể xử lý dữ liệu vận hành realtime.</b>\n<i>Anh/chị vui lòng thử lại sau ít phút nhé.</i>",
                    reply_to_message_id=msg_id,
                    message_thread_id=thread_id,
                    log_to_memory=False,
                )
            return

        if cmd in ("/demand", "/assigning", "/vol", "/volume"):
            bot_core.send_typing(chat_id, message_thread_id=thread_id)
            wait_id = (
                bot_core.send_realtime_wait_notice(chat_id, reply_to_message_id=msg_id, message_thread_id=thread_id)
                if realtime_metrics.needs_wait_notice(arg, realtime_metrics.DEMAND_CARD_IDS)
                else None
            )
            try:
                brief = realtime_metrics.fetch_demand_report(arg)
                bot_core.deliver_after_wait(chat_id, wait_id, brief, reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
            except Exception as exc:
                print(f"⚠️ {cmd} error: {exc}", flush=True)
                bot_core.deliver_after_wait(
                    chat_id,
                    wait_id,
                    "⚠️ <b>Hiện chưa thể lấy dữ liệu Demand &amp; Assigning realtime.</b>\n<i>Anh/chị vui lòng thử lại sau ít phút nhé.</i>",
                    reply_to_message_id=msg_id,
                    message_thread_id=thread_id,
                    log_to_memory=False,
                )
            return

        if cmd in ("/busy", "/district", "/quan"):
            bot_core.send_typing(chat_id, message_thread_id=thread_id)
            wait_id = (
                bot_core.send_realtime_wait_notice(chat_id, reply_to_message_id=msg_id, message_thread_id=thread_id)
                if realtime_metrics.needs_wait_notice(arg, realtime_metrics.BUSY_CARD_IDS)
                else None
            )
            try:
                brief = realtime_metrics.fetch_busy_report(arg)
                bot_core.deliver_after_wait(chat_id, wait_id, brief, reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
            except Exception as exc:
                print(f"⚠️ {cmd} error: {exc}", flush=True)
                bot_core.deliver_after_wait(
                    chat_id,
                    wait_id,
                    "⚠️ <b>Hiện chưa thể lấy dữ liệu Busy Rate theo khu vực.</b>\n<i>Anh/chị vui lòng thử lại sau ít phút nhé.</i>",
                    reply_to_message_id=msg_id,
                    message_thread_id=thread_id,
                    log_to_memory=False,
                )
            return

        if cmd in ("/trend", "/block", "/10m"):
            bot_core.send_typing(chat_id, message_thread_id=thread_id)
            wait_id = (
                bot_core.send_realtime_wait_notice(chat_id, reply_to_message_id=msg_id, message_thread_id=thread_id)
                if realtime_metrics.needs_wait_notice(arg, realtime_metrics.TREND_CARD_IDS)
                else None
            )
            try:
                brief = realtime_metrics.fetch_trend_report(arg)
                bot_core.deliver_after_wait(chat_id, wait_id, brief, reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
            except Exception as exc:
                print(f"⚠️ {cmd} error: {exc}", flush=True)
                bot_core.deliver_after_wait(
                    chat_id,
                    wait_id,
                    "⚠️ <b>Hiện chưa thể lấy dữ liệu xu hướng theo khung giờ &amp; Capacity.</b>\n<i>Anh/chị vui lòng thử lại sau ít phút nhé.</i>",
                    reply_to_message_id=msg_id,
                    message_thread_id=thread_id,
                    log_to_memory=False,
                )
            return

        if cmd in ("/report", "/ops", "/sgn"):
            bot_core.send_typing(chat_id, message_thread_id=thread_id)
            if arg_low in ("week", "weekly", "tuan", "tuần"):
                try:
                    report_html = ops_metrics.fetch_period_report("week")
                    bot_core.send_telegram_html(chat_id, report_html, reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
                except Exception as exc:
                    bot_core.send_telegram_msg(chat_id, f"⚠️ Không tạo được báo cáo tuần: `{exc}`", reply_to_message_id=msg_id, log_to_memory=False)
                return
            if arg_low in ("month", "monthly", "thang", "tháng"):
                try:
                    report_html = ops_metrics.fetch_period_report("month")
                    bot_core.send_telegram_html(chat_id, report_html, reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
                except Exception as exc:
                    bot_core.send_telegram_msg(chat_id, f"⚠️ Không tạo được báo cáo tháng: `{exc}`", reply_to_message_id=msg_id, log_to_memory=False)
                return
            refresh_note = ""
            if force_refresh:
                ok, info = ops_metrics.trigger_metabase_refresh()
                if not ok:
                    print(f"⚠️ Metabase ops refresh warning: {info}", flush=True)
                refresh_note = (
                    "✅ <i>Đã kích hoạt đồng bộ dữ liệu vận hành mới nhất.</i>\n\n"
                    if ok
                    else "⚠️ <i>Đang tạm dùng bản dữ liệu gần nhất do đồng bộ mới phản hồi chậm.</i>\n\n"
                )
            try:
                report_html = ops_metrics.fetch_full_executive_report(force_refresh=force_refresh)
                bot_core.send_telegram_html(chat_id, refresh_note + report_html, reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
            except Exception as exc:
                print(f"⚠️ {cmd} report error: {exc}", flush=True)
                bot_core.send_telegram_html(chat_id, "⚠️ <b>Hiện chưa thể tạo báo cáo tổng hợp.</b>\n<i>Anh/chị vui lòng thử lại sau ít phút nhé.</i>", reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
            return

        if cmd in ("/supply", "/active"):
            bot_core.send_typing(chat_id, message_thread_id=thread_id)
            try:
                brief = ops_metrics.fetch_supply_brief(force_refresh=force_refresh)
                bot_core.send_telegram_html(chat_id, brief, reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
            except Exception as exc:
                print(f"⚠️ {cmd} supply error: {exc}", flush=True)
                bot_core.send_telegram_html(chat_id, "⚠️ <b>Hiện chưa thể lấy chỉ số Nguồn cung tài xế.</b>\n<i>Anh/chị vui lòng thử lại sau ít phút nhé.</i>", reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
            return

        if cmd in ("/kpi", "/orders", "/perf"):
            bot_core.send_typing(chat_id, message_thread_id=thread_id)
            try:
                brief = ops_metrics.fetch_kpi_brief(force_refresh=force_refresh)
                bot_core.send_telegram_html(chat_id, brief, reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
            except Exception as exc:
                print(f"⚠️ {cmd} kpi error: {exc}", flush=True)
                bot_core.send_telegram_html(chat_id, "⚠️ <b>Hiện chưa thể lấy chỉ số Đơn hàng &amp; SLA.</b>\n<i>Anh/chị vui lòng thử lại sau ít phút nhé.</i>", reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
            return

        if cmd in ("/driver", "/income"):
            bot_core.send_typing(chat_id, message_thread_id=thread_id)
            try:
                brief = ops_metrics.fetch_driver_brief(force_refresh=force_refresh)
                bot_core.send_telegram_html(chat_id, brief, reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
            except Exception as exc:
                print(f"⚠️ {cmd} driver error: {exc}", flush=True)
                bot_core.send_telegram_html(chat_id, "⚠️ <b>Hiện chưa thể lấy chỉ số Thu nhập &amp; Chất lượng tài xế.</b>\n<i>Anh/chị vui lòng thử lại sau ít phút nhé.</i>", reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
            return

        if cmd in ("/mac", "/health", "/mac_clean") and os.environ.get("VERCEL"):
            bot_core.send_telegram_html(
                chat_id,
                "💻 Lệnh <code>/mac</code> chỉ quét được phần cứng khi máy Mac đang bật.\n"
                "☁️ Hiện tại <code>@DMAIChat_Bot</code> đang chạy <b>24/7 trên Vercel Cloud</b> — "
                "dùng <code>/sum</code>, <code>/reply</code>, <code>/groups</code>, <code>/ops</code>, <code>/kpi</code>.",
                reply_to_message_id=msg_id,
                message_thread_id=thread_id,
                log_to_memory=False,
            )
            return

        if cmd == "/deep":
            if arg:
                bot_core.handle_natural_message(chat_id, f"@DMAIChat_Bot [deep_mode] {arg}", msg_id, message)
            else:
                bot_core.send_telegram_html(
                    chat_id,
                    "🧠 Dùng <code>/deep &lt;câu hỏi&gt;</code> để kích hoạt chế độ suy luận sâu <b>Gemini 4</b> (phân tích gốc rễ đa chiều + đề xuất hành động thực địa).",
                    reply_to_message_id=msg_id,
                    message_thread_id=thread_id,
                    log_to_memory=False,
                )
            return

        if cmd == "/ask":
            if arg:
                bot_core.handle_natural_message(chat_id, f"@DMAIChat_Bot {arg}", msg_id, message)
            else:
                bot_core.send_telegram_html(
                    chat_id,
                    "💡 Dùng <code>/ask &lt;câu hỏi&gt;</code> hoặc tag <code>@DMAIChat_Bot &lt;câu hỏi&gt;</code> để phân tích theo ngữ cảnh group + số liệu Ops.",
                    reply_to_message_id=msg_id,
                    message_thread_id=thread_id,
                    log_to_memory=False,
                )
            return

        bot_core.handle_command(chat_id, text, msg_id, message=message)
    else:
        if is_owner and not is_group:
            if business_reply.try_handle_owner_dm_input(chat_id, text, msg_id=msg_id, thread_id=thread_id):
                return
        bot_core.handle_natural_message(chat_id, text, msg_id, message)


class handler(BaseHTTPRequestHandler):
    """Vercel Python Serverless Function handler for @DMAIChat_Bot."""

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _verify_cron_secret(self) -> bool:
        expected = os.environ.get("CRON_SECRET", "").strip()
        if not expected:
            return False
        hdr = (self.headers.get("X-Cron-Secret") or "").strip()
        auth = (self.headers.get("Authorization") or "").strip()
        if auth.lower().startswith("bearer "):
            token = auth[7:].strip()
        else:
            token = hdr
        return bool(token) and hmac.compare_digest(token, expected)

    def _verify_push_secret(self) -> bool:
        expected = (os.environ.get("REALTIME_PUSH_SECRET") or os.environ.get("CRON_SECRET") or "").strip()
        if not expected:
            return False
        hdr = (self.headers.get("X-Push-Secret") or self.headers.get("X-Cron-Secret") or "").strip()
        auth = (self.headers.get("Authorization") or "").strip()
        token = auth[7:].strip() if auth.lower().startswith("bearer ") else hdr
        return bool(token) and hmac.compare_digest(token, expected)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        action = (params.get("action") or [""])[0].strip().lower()

        if action == "rt_poll_job":
            if not self._verify_push_secret():
                self._send_json(401, {"ok": False, "error": "Unauthorized rt_poll_job"})
                return
            try:
                wait_sec = float((params.get("wait") or ["0"])[0] or "0")
                pending = realtime_metrics.get_pending_ondemand_jobs(wait_sec=wait_sec)
                self._send_json(200, {"ok": True, "jobs": pending, "stateful_vps": realtime_metrics._IS_VPS_STATEFUL})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)[:200]})
            return

        if action == "rt_test_ondemand":
            if not self._verify_push_secret():
                self._send_json(401, {"ok": False, "error": "Unauthorized rt_test_ondemand"})
                return
            city = (params.get("city") or ["SGN"])[0].upper()
            tf = (params.get("type") or [realtime_metrics.DEFAULT_TYPE_FILTER])[0]
            bundle = realtime_metrics.fetch_realtime_bundle(
                city=city,
                type_filter=tf,
                card_ids=realtime_metrics.DEMAND_CARD_IDS,
                force_refresh=True,
            )
            self._send_json(
                200,
                {
                    "ok": bool(bundle.get("cards")),
                    "city": city,
                    "type_filter": bundle.get("type_filter"),
                    "mode": bundle.get("mode"),
                    "fetched_at": bundle.get("fetched_at"),
                    "elapsed_ms": bundle.get("elapsed_ms"),
                    "card_count": len(bundle.get("cards") or {}),
                },
            )
            return

        if action == "rt_probe":
            if not (self._verify_cron_secret() or self._verify_push_secret()):
                self._send_json(401, {"ok": False, "error": "Unauthorized probe"})
                return
            city = (params.get("city") or ["SGN"])[0].upper()
            direct_res: dict[str, Any] = {}
            try:
                rows = realtime_metrics.fetch_card_direct(72090, city, realtime_metrics.DEFAULT_TYPE_FILTER)
                direct_res = {"ok": True, "rows": rows[:3]}
            except Exception as exc:
                direct_res = {"ok": False, "error": str(exc)[:300]}
            self._send_json(
                200,
                {
                    "ok": True,
                    "city": city,
                    "direct_72090": direct_res,
                    "gist_snapshot": realtime_metrics.get_gist_snapshot_summary(),
                },
            )
            return

        if action == "mention_digest":
            if not self._verify_cron_secret():
                self._send_json(401, {"ok": False, "error": "Unauthorized cron trigger"})
                return
            try:
                res = bot_core.handle_mention_digest(is_scheduled=True)
                self._send_json(200, res)
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        self._send_json(
            200,
            {
                "ok": True,
                "service": "dmai-chat-bot",
                "bot": "@DMAIChat_Bot",
                "version": "3.8-vps-split-vpn-d1-8am",
                "mode": "vps-docker-webhook" if realtime_metrics._IS_VPS_STATEFUL else "vercel-webhook",
                "bot_configured": bool(bot_core.TOKEN),
                "owner_only": bool(group_memory.OWNER_USER_ID),
                "open_groups": sorted(group_memory.OPEN_GROUP_IDS),
                "realtime_mode": realtime_metrics.get_realtime_mode(),
                "ops_d1_sync": ops_metrics.get_d1_sync_status(),
                "realtime_cards": list(realtime_metrics.ALL_CARD_IDS),
                "realtime_default_type": realtime_metrics.DEFAULT_TYPE_FILTER,
                "realtime_push_ready": bool(os.environ.get("REALTIME_PUSH_SECRET")),
                "memory_gist_configured": group_memory._gist_configured(),
                "mention_cron_ready": bool(os.environ.get("CRON_SECRET")),
                "vision_enabled": bool(bot_core.GEMINI_API_KEY),
                "ai_configured": bool(
                    bot_core.GEMINI_API_KEY or bot_core.OPENAI_API_KEY or bot_core.ANTHROPIC_API_KEY
                ),
            },
        )

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        action = (params.get("action") or [""])[0].strip().lower()

        try:
            content_length = int(self.headers.get("Content-Length", "0") or "0")
            raw_body = self.rfile.read(content_length) if content_length > 0 else b"{}"
            update = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            self._send_json(400, {"ok": False, "error": f"Invalid JSON: {exc}"})
            return

        if action == "rt_push":
            if not self._verify_push_secret():
                self._send_json(401, {"ok": False, "error": "Unauthorized rt_push"})
                return
            try:
                snaps = update.get("snapshots") if isinstance(update, dict) and "snapshots" in update else [update]
                done_ids = update.get("completed_job_ids") if isinstance(update, dict) else None
                ok, info = realtime_metrics.save_gist_realtime_snapshots(snaps, completed_job_ids=done_ids)
                self._send_json(200 if ok else 500, {"ok": ok, **info})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)[:300]})
            return

        if realtime_metrics._IS_VPS_STATEFUL:
            # On persistent VPS, ack Telegram immediately (<10ms) and process in background thread
            # so Telegram never retries long-running 12-card Metabase or AI Vision requests.
            import threading

            def _bg_process() -> None:
                try:
                    process_update(update)
                except Exception as exc:
                    print(f"⚠️ @DMAIChat_Bot VPS async webhook error: {exc}", flush=True)

            threading.Thread(target=_bg_process, daemon=True).start()
            self._send_json(200, {"ok": True})
            return

        try:
            process_update(update)
        except Exception as exc:
            print(f"⚠️ @DMAIChat_Bot webhook error: {exc}")

        self._send_json(200, {"ok": True})
