import os
import sys
import time
import urllib.error
import urllib.request
import urllib.parse
import json
import glob
import datetime
import html as _html
import re

import group_memory
import zalo_adapter

# ── LOAD ENV CONFIG ──────────────────────────────────────────────────────────
TOKEN = None
CHAT_ID = None
GEMINI_API_KEY = None
OPENAI_API_KEY = None
ANTHROPIC_API_KEY = None
GROQ_API_KEY = None
OPENROUTER_API_KEY = None

# Try loading from environment or .env file
_env_candidates = [
    os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"),
    os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), ".env"),
]
for env_file in _env_candidates:
    if os.path.exists(env_file):
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip() and not line.startswith("#") and "=" in line:
                    key, val = line.strip().split("=", 1)
                    k = key.strip()
                    v = val.strip().strip('"').strip("'")
                    if k == "TELEGRAM_BOT_TOKEN" and not TOKEN:
                        TOKEN = v
                    elif k == "TELEGRAM_CHAT_ID" and not CHAT_ID:
                        CHAT_ID = v
                    elif k == "GEMINI_API_KEY" and not GEMINI_API_KEY:
                        GEMINI_API_KEY = v
                    elif k == "OPENAI_API_KEY" and not OPENAI_API_KEY:
                        OPENAI_API_KEY = v
                    elif k == "ANTHROPIC_API_KEY" and not ANTHROPIC_API_KEY:
                        ANTHROPIC_API_KEY = v
                    elif k == "GROQ_API_KEY" and not GROQ_API_KEY:
                        GROQ_API_KEY = v
                    elif k == "OPENROUTER_API_KEY" and not OPENROUTER_API_KEY:
                        OPENROUTER_API_KEY = v

# Override with environment variables if present
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", TOKEN)
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", CHAT_ID)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", GEMINI_API_KEY)
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", OPENAI_API_KEY)
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", ANTHROPIC_API_KEY)
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", GROQ_API_KEY)
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", OPENROUTER_API_KEY)

if not TOKEN:
    print("❌ Error: TELEGRAM_BOT_TOKEN is not set.")
    sys.exit(1)

MONITOR_DIR = "Output/Ahamove/06. COMPETITIVE_INTEL/monitoring"

# ── PER-GROUP ETIQUETTE / ADDRESSING RULES ───────────────────────────────────
GROUP_CUSTOM_ETIQUETTE = {
    "-1002639761589": (
        "### QUY TẮC XƯNG HÔ BẮT BUỘC TRONG NHÓM NÀY (Supply Operation Team Lead):\n"
        "- **Các ANH trong nhóm (luôn gọi là \"anh\" / \"anh <Tên>\"):**\n"
        "  + **Anh Khanh** (`@Lephuongkhanh`)\n"
        "  + **Anh Sơn** (`@sonnguy`)\n"
        "  + **Anh Huy** (`@HuyHN1119`)\n"
        "- **Toàn bộ các thành viên còn lại trong nhóm** đều là **các CHỊ** (luôn gọi là **\"chị\"** / **\"chị <Tên>\"** / **\"các chị\"**).\n"
        "- Khi gọi chung cả nhóm thì dùng **\"các anh chị\"** hoặc **\"anh chị\"**.\n"
        "- **Xưng hô của bot:** Luôn xưng **\"em\"**.\n"
        "- **Thái độ & văn phong:** Luôn dùng lời văn **lễ phép, lịch sự, tinh tế, duyên dáng và tự nhiên** (có thể vui vẻ, hóm hỉnh nhẹ nhàng khi các anh chị trêu đùa, nhưng TUYỆT ĐỐI KHÔNG suồng sã, không dùng các từ như 'mấy ông bà', 'ông/bà', 'tui/bạn', 'mấy bạn').\n"
    ),
}


def _get_group_etiquette(chat_id):
    if chat_id is None:
        return ""
    return GROUP_CUSTOM_ETIQUETTE.get(str(chat_id).strip(), "")


# ── KHANH PERSONAL ASSISTANT PERSONA ─────────────────────────────────────────
KHANH_PERSONA_PROMPT = (
    "### HỒ SƠ CHỦ NHÂN & PHONG CÁCH GIAO TIẾP (LÊ PHƯƠNG KHANH):\n"
    "- **Chủ nhân:** Lê Phương Khanh (Khanh) — Driver Management Leader tại Ahamove (phụ trách nguồn cung tài xế xe máy Instant/Bike, Station → Mini-Hub → Shift → Crowdsourcing, SLA, Unit Economics/CPO).\n"
    "- **Phong cách nói chuyện BẮT BUỘC (Giống người thật 100%):**\n"
    "  1. Nói chuyện tự nhiên, thông minh, gọn gàng như một người cộng sự/trợ lý thật đang chat Telegram — TUYỆT ĐỐI KHÔNG rập khuôn theo form cố định, KHÔNG kẻ đường ngang `━━━━`, KHÔNG in hoa tiêu đề kiểu báo cáo máy móc, KHÔNG ghi mấy mục trống kiểu `(Không có thông tin)`.\n"
    "  2. Đi thẳng vào vấn đề, không rào đón kiểu AI ('Dưới đây là...', 'Chắc chắn rồi...', 'Tóm lại là...'). Nói được trong 1-2 câu tự nhiên thì không cần chia mục hay gạch đầu dòng.\n"
    "  3. Chỉ dùng gạch đầu dòng ngắn gọn khi thật sự có nhiều ý/nhiều việc cần tách ra cho dễ nhìn trên điện thoại. Hạn chế tối đa emoji trang trí kiểu robot.\n"
    "  4. Dùng tiếng Việt tự nhiên, giữ thuật ngữ quen thuộc của team (SLA, Active, AR, FR, CR, CTR, GDR, LCD, EPH, PPH, Mini-Hub, CPO, Peak hour).\n"
    "  5. Khi viết thay Khanh trong group: quan sát các tin `[KHANH/OWNER]` trong lịch sử chat để dùng đúng kiểu xưng hô (anh/em, mình/bạn, team...) và ngữ khí tự nhiên như chính Khanh đang gõ trên điện thoại.\n"
)


# ── TELEGRAM API HELPERS ─────────────────────────────────────────────────────
def _split_lines_safely(text, max_len=3800):
    if not text or len(text) <= max_len:
        return [text] if text else []
    chunks = []
    cur = ""
    for line in text.splitlines(keepends=True):
        if len(cur) + len(line) > max_len:
            if cur:
                chunks.append(cur.rstrip("\n"))
            cur = line
        else:
            cur += line
    if cur:
        chunks.append(cur.rstrip("\n"))
    return chunks


def markdown_to_telegram_html(md_text):
    """Convert LLM Markdown (**bold**, `code`, ### headers, bullets) into clean Telegram HTML."""
    if not md_text:
        return ""
    lines = md_text.splitlines()
    out_lines = []
    in_code_block = False
    for raw_line in lines:
        stripped = raw_line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            out_lines.append("<pre>" if in_code_block else "</pre>")
            continue
        if in_code_block:
            out_lines.append(_html.escape(raw_line))
            continue

        line = _html.escape(raw_line)
        m_hd = re.match(r"^\s*#{1,4}\s+(.+)$", line)
        if m_hd:
            hdr = re.sub(r"\*\*(.+?)\*\*", r"\1", m_hd.group(1).strip())
            out_lines.append(f"\n<b>{hdr}</b>")
            continue

        line = re.sub(r"^(\s*)[\*\-]\s+", r"\1• ", line)
        # Markdown links [label](https://...) -> <a href="...">label</a>
        line = re.sub(
            r"\[([^\]]+)\]\((https?://[^\s\)]+)\)",
            r'<a href="\2">\1</a>',
            line,
        )
        line = re.sub(r"`([^`]+)`", r"<code>\1</code>", line)
        line = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", line)
        line = re.sub(r"(?<!\*)\*([^\*\n]+?)\*(?!\*)", r"<i>\1</i>", line)
        out_lines.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out_lines)).strip()


def send_typing(chat_id, message_thread_id=None):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendChatAction"
        payload = {"chat_id": chat_id, "action": "typing"}
        if message_thread_id:
            payload["message_thread_id"] = int(message_thread_id)
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=3)
    except Exception:
        pass


def send_telegram_html(
    chat_id,
    html_text,
    reply_to_message_id=None,
    reply_markup=None,
    message_thread_id=None,
    log_to_memory=True,
    as_owner_proxy=False,
):
    """Send rich HTML-formatted Telegram message with safe line chunking, inline keyboard & plain fallback."""
    chunks = _split_lines_safely(html_text, max_len=3800)
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    last_res = None
    for idx, chunk in enumerate(chunks):
        is_first = idx == 0
        is_last = idx == len(chunks) - 1
        payload = {
            "chat_id": chat_id,
            "text": chunk,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_to_message_id and is_first:
            payload["reply_to_message_id"] = reply_to_message_id
        if message_thread_id:
            payload["message_thread_id"] = int(message_thread_id)
        if reply_markup and is_last:
            payload["reply_markup"] = reply_markup

        req = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as response:
                last_res = json.loads(response.read().decode())
        except Exception as e:
            print(f"⚠️ HTML send warning: {e}. Retrying plain...")
            plain = re.sub(r"<[^>]+>", "", chunk)
            payload_fb = {"chat_id": chat_id, "text": plain}
            if reply_to_message_id and is_first:
                payload_fb["reply_to_message_id"] = reply_to_message_id
            if message_thread_id:
                payload_fb["message_thread_id"] = int(message_thread_id)
            if reply_markup and is_last:
                payload_fb["reply_markup"] = reply_markup
            req_fb = urllib.request.Request(
                url,
                data=json.dumps(payload_fb, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            try:
                with urllib.request.urlopen(req_fb, timeout=12) as response:
                    last_res = json.loads(response.read().decode())
            except Exception as fb_err:
                print(f"⚠️ Plain fallback failed: {fb_err}")

    if log_to_memory and last_res and int(chat_id) < 0:
        try:
            group_memory.record_bot_outgoing_message(
                chat_id=chat_id,
                text=html_text,
                sent_result=last_res,
                reply_to_message_id=reply_to_message_id,
                as_owner_proxy=as_owner_proxy,
            )
        except Exception as exc:
            print(f"⚠️ Bot outgoing log warning: {exc}")
    return last_res


def edit_telegram_html(chat_id, message_id, html_text, reply_markup=None):
    url = f"https://api.telegram.org/bot{TOKEN}/editMessageText"
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": html_text[:4000],
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        print(f"⚠️ editMessageText warning: {e}")
        return None


def delete_telegram_message(chat_id, message_id):
    if not chat_id or not message_id:
        return False
    url = f"https://api.telegram.org/bot{TOKEN}/deleteMessage"
    payload = {"chat_id": chat_id, "message_id": int(message_id)}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=8):
            return True
    except Exception:
        return False


def send_realtime_wait_notice(chat_id, reply_to_message_id=None, message_thread_id=None):
    """Send an immediate friendly placeholder so users know realtime data is being fetched and avoid repeating commands."""
    res = send_telegram_html(
        chat_id,
        "⏳ <i>Dữ liệu vận hành realtime trong ngày cần chút thời gian tổng hợp, anh/chị chờ một chút để tôi xử lý dữ liệu nhé...</i>",
        reply_to_message_id=reply_to_message_id,
        message_thread_id=message_thread_id,
        log_to_memory=False,
    )
    if isinstance(res, dict):
        return (res.get("result") or {}).get("message_id")
    return None


def deliver_after_wait(
    chat_id,
    wait_msg_id,
    html_text,
    reply_to_message_id=None,
    message_thread_id=None,
    log_to_memory=False,
):
    """Replace the waiting notice in-place with the final report (or cleanly delete + send if multi-chunk)."""
    if wait_msg_id and len(html_text) <= 3800:
        edited = edit_telegram_html(chat_id, wait_msg_id, html_text)
        if edited and edited.get("ok"):
            if log_to_memory and int(chat_id) < 0:
                try:
                    group_memory.record_bot_outgoing_message(
                        chat_id=chat_id,
                        text=html_text,
                        sent_result=edited,
                        reply_to_message_id=reply_to_message_id,
                    )
                except Exception:
                    pass
            return edited
    if wait_msg_id:
        delete_telegram_message(chat_id, wait_msg_id)
    return send_telegram_html(
        chat_id,
        html_text,
        reply_to_message_id=reply_to_message_id,
        message_thread_id=message_thread_id,
        log_to_memory=log_to_memory,
    )


def edit_telegram_caption(chat_id, message_id, caption_html, reply_markup=None):
    url = f"https://api.telegram.org/bot{TOKEN}/editMessageCaption"
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "caption": caption_html[:1020],
        "parse_mode": "HTML",
    }
    if reply_markup is not None:
        payload["reply_markup"] = reply_markup
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        print(f"⚠️ editMessageCaption warning: {e}")
        return None


def send_telegram_photo_preview(
    chat_id,
    photo_file_id,
    caption_html,
    reply_to_message_id=None,
    reply_markup=None,
    message_thread_id=None,
):
    """Send Telegram photo preview with HTML caption; falls back to photo + text message if caption > 980 chars."""
    if not photo_file_id:
        return send_telegram_html(
            chat_id,
            caption_html,
            reply_to_message_id=reply_to_message_id,
            reply_markup=reply_markup,
            message_thread_id=message_thread_id,
            log_to_memory=False,
        )

    url = f"https://api.telegram.org/bot{TOKEN}/sendPhoto"
    if len(caption_html) <= 980:
        payload = {
            "chat_id": chat_id,
            "photo": photo_file_id,
            "caption": caption_html,
            "parse_mode": "HTML",
        }
        if reply_to_message_id:
            payload["reply_to_message_id"] = reply_to_message_id
        if message_thread_id:
            payload["message_thread_id"] = int(message_thread_id)
        if reply_markup:
            payload["reply_markup"] = reply_markup
        req = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                return json.loads(resp.read().decode())
        except Exception as exc:
            print(f"⚠️ sendPhoto preview warning: {exc}. Falling back to text...")

    # Fallback when caption exceeds Telegram 1024-char limit or sendPhoto with markup fails
    header_payload = {
        "chat_id": chat_id,
        "photo": photo_file_id,
        "caption": "🖼️ <i>Ảnh đính kèm bản nháp Zalo:</i>",
        "parse_mode": "HTML",
    }
    if reply_to_message_id:
        header_payload["reply_to_message_id"] = reply_to_message_id
    if message_thread_id:
        header_payload["message_thread_id"] = int(message_thread_id)
    try:
        req_img = urllib.request.Request(
            url,
            data=json.dumps(header_payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req_img, timeout=12)
    except Exception:
        pass

    return send_telegram_html(
        chat_id,
        caption_html,
        reply_to_message_id=reply_to_message_id,
        reply_markup=reply_markup,
        message_thread_id=message_thread_id,
        log_to_memory=False,
    )


def answer_callback_query(callback_query_id, text=""):
    url = f"https://api.telegram.org/bot{TOKEN}/answerCallbackQuery"
    payload = {"callback_query_id": callback_query_id}
    if text:
        payload["text"] = text[:180]
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(req, timeout=6)
    except Exception:
        pass


def leave_chat(chat_id):
    """Leave a Telegram group/supergroup immediately."""
    url = f"https://api.telegram.org/bot{TOKEN}/leaveChat"
    req = urllib.request.Request(
        url,
        data=json.dumps({"chat_id": chat_id}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            return json.loads(resp.read().decode("utf-8")).get("ok", False)
    except Exception as exc:
        print(f"⚠️ leaveChat warning: {exc}")
        return False


def is_owner_in_chat(chat_id):
    """Check via Telegram getChatMember whether Owner is a current member of chat_id."""
    owner_id = group_memory.get_owner_chat_id()
    if not owner_id:
        return False
    url = f"https://api.telegram.org/bot{TOKEN}/getChatMember?chat_id={chat_id}&user_id={owner_id}"
    try:
        with urllib.request.urlopen(url, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if not data.get("ok"):
            return False
        status = (data.get("result") or {}).get("status", "")
        return status in ("creator", "administrator", "member", "restricted")
    except Exception:
        return False


def send_telegram_msg(chat_id, text, reply_to_message_id=None, log_to_memory=True):
    chunks = _split_lines_safely(text, max_len=3800)
    if len(chunks) > 1:
        last_res = None
        for idx, ch in enumerate(chunks):
            last_res = send_telegram_msg(
                chat_id, ch, reply_to_message_id if idx == 0 else None, log_to_memory=log_to_memory
            )
        return last_res

    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "Markdown",
    }
    if reply_to_message_id:
        payload["reply_to_message_id"] = reply_to_message_id

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    res = None
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            res = json.loads(response.read().decode())
    except Exception as e:
        print(f"⚠️ Error sending message with Markdown: {e}. Retrying as plain text...")
        payload.pop("parse_mode", None)
        req_fallback = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req_fallback, timeout=10) as response:
                res = json.loads(response.read().decode())
        except Exception as fallback_err:
            print(f"⚠️ Fallback sending failed: {fallback_err}")
            return None

    if log_to_memory and res and int(chat_id) < 0:
        try:
            group_memory.record_bot_outgoing_message(
                chat_id=chat_id, text=text, sent_result=res, reply_to_message_id=reply_to_message_id
            )
        except Exception:
            pass
    return res


def send_telegram_doc(chat_id, doc_path, reply_to_message_id=None):
    if not os.path.exists(doc_path):
        return None
    url = f"https://api.telegram.org/bot{TOKEN}/sendDocument"
    boundary = "Boundary-TelegramSendDocument"
    file_name = os.path.basename(doc_path)
    with open(doc_path, "rb") as f:
        file_content = f.read()

    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="chat_id"\r\n\r\n'
        f"{chat_id}\r\n"
    ).encode("utf-8")

    if reply_to_message_id:
        body += (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="reply_to_message_id"\r\n\r\n'
            f"{reply_to_message_id}\r\n"
        ).encode("utf-8")

    body += (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="document"; filename="{file_name}"\r\n'
        f"Content-Type: text/html\r\n\r\n"
    ).encode("utf-8") + file_content + f"\r\n--{boundary}--\r\n".encode("utf-8")

    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Content-Length": len(body),
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            return json.loads(response.read().decode())
    except Exception as e:
        print(f"⚠️ Error sending document: {e}")
        return None


def get_latest_report(pattern):
    files = glob.glob(os.path.join(MONITOR_DIR, pattern))
    if files:
        latest_md = max(files, key=os.path.getmtime)
        latest_html = latest_md.replace(".md", ".html")
        if not os.path.exists(latest_html):
            latest_html = None
        return latest_md, latest_html

    try:
        import fnmatch
        api_url = (
            "https://api.github.com/repos/Khanhsnef/pulucowork/contents/"
            "Output/Ahamove/06.%20COMPETITIVE_INTEL/monitoring"
        )
        req = urllib.request.Request(api_url, headers={"User-Agent": "DMAIChat_Bot/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            items = json.loads(resp.read().decode("utf-8"))
        matches = [it for it in items if fnmatch.fnmatch(it.get("name", ""), pattern)]
        if not matches:
            return None, None
        latest_item = max(matches, key=lambda x: x["name"])
        md_name = latest_item["name"]
        md_tmp = os.path.join("/tmp", md_name)
        urllib.request.urlretrieve(latest_item["download_url"], md_tmp)

        html_name = md_name.replace(".md", ".html")
        html_item = next((it for it in items if it.get("name") == html_name), None)
        html_tmp = None
        if html_item and html_item.get("download_url"):
            html_tmp = os.path.join("/tmp", html_name)
            urllib.request.urlretrieve(html_item["download_url"], html_tmp)
        return md_tmp, html_tmp
    except Exception as exc:
        print(f"⚠️ GitHub report fetch error: {exc}")
        return None, None


def parse_summary(md_path):
    try:
        with open(md_path, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception:
        return "Không thể đọc nội dung báo cáo.", "Báo cáo"

    title = "Báo cáo giám sát cạnh tranh"
    exec_summary = ""
    lines = content.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("# ") and not any(c in line for c in ["━", "=", "-"]):
            title = line.replace("# ", "").strip()
        if "Executive Summary" in line or "Tóm Tắt Thực Thi" in line or "📊 Executive Summary" in line:
            summary_lines = []
            for j in range(i + 1, len(lines)):
                next_line = lines[j].strip()
                if next_line.startswith("#") or next_line == "---":
                    break
                if next_line:
                    summary_lines.append(lines[j])
            exec_summary = "\n".join(summary_lines)

    return exec_summary, title


# ── AI API CALLERS ($0 ADAPTIVE DEEP REASONING ENGINE) ───────────────────────
# Tuple format: (model_name, thinking_budget, max_output_tokens, timeout_sec)
# Benchmarked live on Free Tier:
# - gemini-4-hydrogen (budget=1024, max=6144): strongest $0 Vietnamese Ops reasoning (~9s)
# - gemini-3-flash-preview (budget=2048): strong full-Flash reasoning (~5.8s)
# - gemini-3.5-flash-lite (budget=1024-1536): fast reasoning (~3.7s)
# - gemini-3.1-flash-lite: ultra-fast high-RPM safety net (~2.4s)
GEMINI_DEEP_MODELS = [
    ("gemini-4-hydrogen", 1024, 6144, 35),
    ("gemini-3-flash-preview", 2048, 4096, 28),
    ("gemini-3.5-flash-lite", 1536, 4096, 24),
    ("gemini-3.1-flash-lite", 1024, 4096, 20),
]

GEMINI_FAST_MODELS = [
    ("gemini-3-flash-preview", 768, 3072, 24),
    ("gemini-3.5-flash-lite", 512, 3072, 20),
    ("gemini-4-hydrogen", 512, 4096, 28),
    ("gemini-3.1-flash-lite", 256, 3072, 18),
]

GROQ_FREE_MODELS = [
    "llama-3.3-70b-versatile",
    "qwen/qwen3-32b",
]

OPENROUTER_FREE_MODELS = [
    "deepseek/deepseek-r1:free",
    "qwen/qwen3-235b-a22b:free",
    "meta-llama/llama-3.3-70b-instruct:free",
]

_LAST_AI_MODEL = "unknown"


def _strip_think_tags(text):
    """Remove <think>...</think> reasoning blocks emitted by open-weight reasoning models (DeepSeek R1 / Qwen3)."""
    if not text:
        return ""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)
    return cleaned.strip()


def _is_deep_reasoning_query(text, system_context=""):
    """Auto-route analytical, root-cause, strategic, segment or realtime Ops questions to Deep Thinking mode."""
    low = (text or "").lower()
    if "[deep_mode]" in low:
        return True
    deep_cues = (
        "phân tích", "phan tich", "đánh giá", "danh gia", "tại sao", "tai sao", "vì sao", "vi sao",
        "nguyên nhân", "nguyen nhan", "gốc rễ", "goc re", "so sánh", "so sanh",
        "đề xuất", "de xuat", "giải pháp", "giai phap", "chiến lược", "chien luoc",
        "kịch bản", "kich ban", "dự báo", "du bao", "dự phóng", "du phong",
        "nhận định", "nhan dinh", "rủi ro", "rui ro", "tối ưu", "toi uu",
        "segment", "busy", "assigning", "đơn treo", "don treo", "capacity", "productivity",
        "sell owner", "cpo", "sla", "fulfillment", "acceptance", "churn", "cohort", "okr",
        "kế hoạch", "ke hoach", "action", "cần làm gì", "can lam gi", "nên làm gì", "nen lam gi",
        "xử lý sao", "xu ly sao", "bất thường", "bat thuong", "giảm mạnh", "tăng đột biến",
        "nghẽn", "nghen", "cạn supply", "can supply", "hụt tài xế", "tình hình", "tinh hinh",
        "vận hành", "van hanh", "active", "volume", "realtime", "hiện tại", "hien tai", "hôm nay", "hom nay",
    )
    if any(c in low for c in deep_cues):
        return True
    if len(low) >= 120:
        return True
    if system_context and (
        "DỮ LIỆU VẬN HÀNH REALTIME" in system_context
        or "DỮ LIỆU OPS ĐA CHIỀU" in system_context
    ):
        return True
    return False


def _should_use_web_search(text):
    """Enable Google Search grounding ONLY when query actually needs live external/web info."""
    low = (text or "").lower()
    search_cues = (
        "google", "search", "tìm trên mạng", "tim tren mang", "tra cứu", "tra cuu",
        "tin tức", "tin tuc", "thời tiết", "thoi tiet", "giá xăng", "gia xang",
        "tỷ giá", "ty gia", "giá vàng", "gia vang", "luật", "nghị định", "nghi dinh",
        "đối thủ", "doi thu", "grab", "be ", "xanhsm", "xanh sm", "lalamove", "spx", "ghn",
        "shopeefood", "thị trường", "thi truong", "hôm nay có tin gì", "mới nhất trên mạng",
    )
    return any(cue in low for cue in search_cues)


def _call_single_gemini_model(
    model_name,
    user_parts,
    system_context,
    api_key,
    use_search=False,
    thinking_budget=None,
    max_output_tokens=4096,
    timeout=25,
):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
    gen_cfg = {
        "maxOutputTokens": max_output_tokens,
        "temperature": 0.3,
    }
    if thinking_budget is not None and thinking_budget >= 0:
        gen_cfg["thinkingConfig"] = {"thinkingBudget": int(thinking_budget)}

    payload = {
        "contents": [{"role": "user", "parts": user_parts}],
        "generationConfig": gen_cfg,
    }
    if system_context:
        payload["systemInstruction"] = {"parts": [{"text": system_context}]}
    if use_search:
        payload["tools"] = [{"googleSearch": {}}]

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        res = json.loads(response.read().decode("utf-8"))
        candidates = res.get("candidates", [])
        if candidates and candidates[0].get("content", {}).get("parts"):
            resp_parts = candidates[0]["content"]["parts"]
            text_parts = [p.get("text", "") for p in resp_parts if not p.get("thought") and p.get("text")]
            txt = "".join(text_parts).strip()
            if not txt:
                txt = "".join(p.get("text", "") for p in resp_parts if p.get("text")).strip()
            txt = _strip_think_tags(txt)
            if txt:
                return txt
    return None


def call_gemini_api(user_message, system_context, api_key, use_search=False, inline_images=None, deep_mode=False):
    global _LAST_AI_MODEL
    user_parts = [{"text": user_message or "Hãy phản hồi ngắn gọn dựa trên ngữ cảnh."}]
    if inline_images:
        for b64_data, mime_type in inline_images:
            if b64_data:
                user_parts.append({"inline_data": {"mime_type": mime_type or "image/jpeg", "data": b64_data}})

    model_chain = GEMINI_DEEP_MODELS if deep_mode else GEMINI_FAST_MODELS

    for idx, (model_name, budget, max_tok, timeout_sec) in enumerate(model_chain):
        # Attach googleSearch only on primary/secondary attempt; fallback runs pure inference
        model_use_search = bool(use_search and idx <= 1)
        try:
            out = _call_single_gemini_model(
                model_name,
                user_parts,
                system_context,
                api_key,
                use_search=model_use_search,
                thinking_budget=budget,
                max_output_tokens=max_tok,
                timeout=timeout_sec,
            )
            if out:
                _LAST_AI_MODEL = f"{model_name}{'+think' if budget else ''}"
                print(f"🧠 AI answered via {_LAST_AI_MODEL} (deep={deep_mode})", flush=True)
                return out
        except urllib.error.HTTPError as e:
            print(f"⚠️ Gemini {model_name} HTTP {e.code}", flush=True)
            # If search grounding or thinkingConfig caused HTTP 400/429, retry same model cleanly once
            if e.code == 400 or (model_use_search and e.code == 429):
                try:
                    out = _call_single_gemini_model(
                        model_name,
                        user_parts,
                        system_context,
                        api_key,
                        use_search=False,
                        thinking_budget=None if e.code == 400 else budget,
                        max_output_tokens=max_tok,
                        timeout=min(timeout_sec, 24),
                    )
                    if out:
                        _LAST_AI_MODEL = f"{model_name}(retry)"
                        print(f"🧠 AI answered via {_LAST_AI_MODEL} (deep={deep_mode})", flush=True)
                        return out
                except Exception as e2:
                    print(f"⚠️ Gemini {model_name} clean retry failed: {e2}", flush=True)
            continue
        except Exception as e:
            print(f"⚠️ Gemini {model_name} Error: {e}", flush=True)
            continue

    # Last-resort brief backoff retry on fastest high-RPM lite model
    time.sleep(1.2)
    try:
        out = _call_single_gemini_model(
            "gemini-3.1-flash-lite",
            user_parts,
            system_context,
            api_key,
            use_search=False,
            thinking_budget=256,
            max_output_tokens=3072,
            timeout=18,
        )
        if out:
            _LAST_AI_MODEL = "gemini-3.1-flash-lite(last-resort)"
            print(f"🧠 AI answered via {_LAST_AI_MODEL}", flush=True)
            return out
    except Exception as e:
        print(f"⚠️ Gemini final retry error: {e}", flush=True)
    return None


def call_openai_compatible_api(
    url,
    model,
    user_message,
    system_context,
    api_key,
    inline_images=None,
    extra_headers=None,
    max_tokens=2048,
    timeout=25,
    provider_label="OpenAI-Compat",
):
    global _LAST_AI_MODEL
    if inline_images:
        user_content = [{"type": "text", "text": user_message}]
        for b64_data, mime_type in inline_images:
            if b64_data:
                user_content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime_type or 'image/jpeg'};base64,{b64_data}"},
                })
    else:
        user_content = user_message

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_context},
            {"role": "user", "content": user_content},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.3,
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
        "User-Agent": "DMAIChatBot/3.7",
    }
    if extra_headers:
        headers.update(extra_headers)

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            res = json.loads(response.read().decode("utf-8"))
            choices = res.get("choices", [])
            if choices and choices[0].get("message", {}).get("content"):
                txt = _strip_think_tags(choices[0]["message"]["content"])
                if txt:
                    _LAST_AI_MODEL = f"{provider_label}:{model}"
                    print(f"🧠 AI answered via {_LAST_AI_MODEL}", flush=True)
                    return txt
    except Exception as e:
        print(f"⚠️ {provider_label} ({model}) Error: {e}", flush=True)
    return None


def call_groq_api(user_message, system_context, api_key):
    """$0 Groq Free Tier fallback (Llama 3.3 70B / Qwen3 32B)."""
    for model in GROQ_FREE_MODELS:
        out = call_openai_compatible_api(
            "https://api.groq.com/openai/v1/chat/completions",
            model,
            user_message,
            system_context,
            api_key,
            max_tokens=2500,
            timeout=22,
            provider_label="Groq",
        )
        if out:
            return out
    return None


def call_openrouter_api(user_message, system_context, api_key):
    """$0 OpenRouter Free Tier fallback (DeepSeek R1 / Qwen3 235B / Llama 3.3 70B)."""
    extra = {
        "HTTP-Referer": "https://bot.snef.dpdns.org",
        "X-Title": "DMAIChat_Bot",
    }
    for model in OPENROUTER_FREE_MODELS:
        out = call_openai_compatible_api(
            "https://openrouter.ai/api/v1/chat/completions",
            model,
            user_message,
            system_context,
            api_key,
            extra_headers=extra,
            max_tokens=2500,
            timeout=30,
            provider_label="OpenRouter",
        )
        if out:
            return out
    return None


def call_openai_api(user_message, system_context, api_key, inline_images=None):
    return call_openai_compatible_api(
        "https://api.openai.com/v1/chat/completions",
        "gpt-4o-mini",
        user_message,
        system_context,
        api_key,
        inline_images=inline_images,
        max_tokens=2048,
        timeout=25,
        provider_label="OpenAI",
    )


def call_anthropic_api(user_message, system_context, api_key):
    url = "https://api.anthropic.com/v1/messages"
    payload = {
        "model": "claude-3-5-haiku-20241022",
        "max_tokens": 1024,
        "system": system_context,
        "messages": [{"role": "user", "content": user_message}],
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            res = json.loads(response.read().decode())
            content = res.get("content", [])
            if content and content[0].get("type") == "text":
                return content[0]["text"]
            return "Tôi chưa xử lý được yêu cầu này."
    except Exception as e:
        print(f"⚠️ Anthropic API Error: {e}")
        return None


def call_ai(user_prompt, system_context, use_search=False, inline_images=None, deep_mode=None):
    """Call configured LLM providers in $0-first priority order (Gemini 4/3 Thinking -> Groq Free -> OpenRouter Free -> OpenAI -> Anthropic)."""
    use_deep = _is_deep_reasoning_query(user_prompt, system_context) if deep_mode is None else bool(deep_mode)
    reply_text = None
    if GEMINI_API_KEY and not reply_text:
        reply_text = call_gemini_api(
            user_prompt,
            system_context,
            GEMINI_API_KEY,
            use_search=use_search,
            inline_images=inline_images,
            deep_mode=use_deep,
        )
    if GROQ_API_KEY and not reply_text and not inline_images:
        reply_text = call_groq_api(user_prompt, system_context, GROQ_API_KEY)
    if OPENROUTER_API_KEY and not reply_text and not inline_images:
        reply_text = call_openrouter_api(user_prompt, system_context, OPENROUTER_API_KEY)
    if OPENAI_API_KEY and not reply_text:
        reply_text = call_openai_api(user_prompt, system_context, OPENAI_API_KEY, inline_images=inline_images)
    if ANTHROPIC_API_KEY and not reply_text:
        if ANTHROPIC_API_KEY.startswith("sk-ant"):
            reply_text = call_anthropic_api(user_prompt, system_context, ANTHROPIC_API_KEY)
        else:
            print("⚠️ System ANTHROPIC_API_KEY does not start with 'sk-ant'. Skipping.")
    return reply_text


def _ai_unavailable_fallback():
    has_any_key = bool(
        GEMINI_API_KEY
        or GROQ_API_KEY
        or OPENROUTER_API_KEY
        or OPENAI_API_KEY
        or (ANTHROPIC_API_KEY and ANTHROPIC_API_KEY.startswith("sk-ant"))
    )
    if has_any_key:
        return "⚠️ *Hệ thống AI tạm thời phản hồi chậm hoặc quá tải.* Vui lòng thử gửi lại sau vài giây."
    return "⚠️ *Trợ lý AI chưa được cấu hình API Key (`GEMINI_API_KEY` / `GROQ_API_KEY` / `OPENROUTER_API_KEY`).*"


def _should_load_ops_metrics(text):
    ops_keywords = (
        "ops", "kpi", "sgn", "han", "exp", "nw", "nationwide", "đơn", "tài xế", "driver", "active",
        "segment", "tag", "ft", "pt", "nim", "nlm", "return", "bike", "eco",
        "pool", "aifood", "aibot", "tmdt", "2h", "4h", "bulky", "inday", "vận hành",
        "chỉ số", "74433", "67888", "75557",
        "72103", "74720", "72095", "75589", "72096", "72220", "77533",
        "72209", "74726", "72094", "72090", "75591",
        "requested", "accept", "accepted", "completed", "ar", "fr", "fulfillment", "acceptance", "service",
        "income", "thu nhập", "thưởng", "reward", "eph", "pph", "utilization", "auto-accept",
        "hard", "lcd", "gdr", "rating", "cancel", "cr", "ranking",
        "realtime", "real-time", "busy rate", "open app", "capacity", "productivity", "quận nào", "hiện tại", "bây giờ",
        "assigning", "đơn treo", "treo đơn", "sell owner", "lên đơn", "volume",
    )
    low = (text or "").lower()
    return any(k in low for k in ops_keywords)


def _should_load_realtime_metrics(text):
    try:
        import realtime_metrics
        return realtime_metrics.is_realtime_query(text)
    except Exception:
        return False


def _wants_historical_ops_alongside_realtime(text):
    low = (text or "").lower()
    hist_hints = (
        "tháng", "month", "mau", "wau", "74433", "67888", "75557",
        "eph", "pph", "thu nhập", "income", "reward", "thưởng", "lcd", "gdr", "rating",
        "requested", "fulfillment", "ar", "fr", "hôm qua chi tiết", "63 ngày", "7 ngày",
    )
    return any(h in low for h in hist_hints) or bool(re.search(r"20\d{2}-\d{2}-\d{2}|\b\d{1,2}[/-]\d{1,2}\b", low))


def get_system_context(user_message="", include_ops_if_relevant=True, include_intel_if_relevant=True):
    msg_low = (user_message or "").lower()
    intel_keywords = ("đối thủ", "grab", "be", "xanhsm", "thị trường", "bản tin", "intel", "competitor", "chiến dịch")
    need_intel = include_intel_if_relevant and any(k in msg_low for k in intel_keywords)

    md_file_daily, _ = get_latest_report("*-report.md") if need_intel else (None, None)
    md_file_weekly, _ = get_latest_report("*-weekly-market-brief.md") if need_intel else (None, None)

    context = (
        "Bạn là trợ lý cá nhân của Lê Phương Khanh (`@DMAIChat_Bot`) trên Telegram.\n"
        f"{KHANH_PERSONA_PROMPT}\n"
        "Trả lời hoàn toàn tự nhiên như một con người đang chat Telegram: gọn, sắc, đi thẳng vào ý chính, "
        "không chia form/mục máy móc trừ khi Khanh yêu cầu xuất báo cáo số liệu chi tiết.\n\n"
    )

    loaded_files = []
    if md_file_daily:
        try:
            with open(md_file_daily, "r", encoding="utf-8") as f:
                context += f"### BÁO CÁO NGÀY MỚI NHẤT ({os.path.basename(md_file_daily)}):\n" + f.read() + "\n\n"
                loaded_files.append(os.path.basename(md_file_daily))
        except Exception:
            pass

    if md_file_weekly:
        try:
            with open(md_file_weekly, "r", encoding="utf-8") as f:
                context += f"### BẢN TIN TUẦN MỚI NHẤT ({os.path.basename(md_file_weekly)}):\n" + f.read() + "\n\n"
                loaded_files.append(os.path.basename(md_file_weekly))
        except Exception:
            pass

    # Dynamic RAG based on keyword matching (local workspace fallback)
    rag_map = {
        ("okr", "kr", "mục tiêu", "target"): [
            "Output/Ahamove/01. STRATEGY_PLANNING/okr/2026-q2-dm-team-okr.md",
            "Output/Ahamove/01. STRATEGY_PLANNING/okr/2026-q2-okr-dm-internal.md",
        ],
        ("journey", "lifecycle", "vòng đời", "trải nghiệm", "hành trình"): [
            "Output/Ahamove/01. STRATEGY_PLANNING/driver-journey/2026-05-driver-journey-summary.md",
            "Output/Ahamove/01. STRATEGY_PLANNING/driver-journey/2026-06-driver-journey-milestones.md",
            "Output/Ahamove/01. STRATEGY_PLANNING/driver-journey/2026-06-driver-journey-proposal.md",
            "Output/Ahamove/06. COMPETITIVE_INTEL/2026-06-global-driver-lifecycle-benchmark.md",
        ],
        ("benchmark", "toàn cầu", "thế giới", "nước ngoài", "uber", "meituan", "doordash", "swiggy", "gojek", "deliveroo", "rappi", "ifood"): [
            "Output/Ahamove/06. COMPETITIVE_INTEL/2026-06-global-driver-lifecycle-benchmark.md",
        ],
        ("ranking", "phân hạng", "params", "level", "benefits", "ahabenefits", "quyền lợi", "thưởng điểm"): [
            "Output/Ahamove/01. STRATEGY_PLANNING/ahabenefits/2026-05-ahabenefits-points-flow.md",
            "Output/Ahamove/01. STRATEGY_PLANNING/driver-ranking/2026-05-driver-ranking-params.md",
            "Output/Ahamove/01. STRATEGY_PLANNING/driver-ranking/2026-05-driver-ranking-priority-registration.md",
        ],
        ("restructure", "tái cơ cấu", "cơ cấu", "org", "raci"): [
            "Output/Ahamove/01. STRATEGY_PLANNING/team-restructure/2026-06-driver-restructure-kickoff.md",
        ],
    }

    root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for keys, paths in rag_map.items():
        if any(k in msg_low for k in keys):
            for rel_path in paths:
                full_path = os.path.join(root_dir, rel_path)
                filename = os.path.basename(rel_path)
                if filename not in loaded_files and os.path.exists(full_path):
                    try:
                        with open(full_path, "r", encoding="utf-8") as f:
                            context += f"### TÀI LIỆU LIÊN QUAN: {filename}\n" + f.read() + "\n\n"
                            loaded_files.append(filename)
                    except Exception:
                        pass

    is_rt_query = include_ops_if_relevant and _should_load_realtime_metrics(user_message)
    if is_rt_query:
        try:
            import realtime_metrics
            rt_ctx = realtime_metrics.build_realtime_ai_context(user_message)
            if rt_ctx:
                context += (
                    "### ƯU TIÊN DỮ LIỆU REALTIME HIỆN TẠI & KHUNG SUY LUẬN ĐIỀU HÀNH (HÔM NAY TÍNH ĐẾN BÂY GIỜ):\n"
                    "- Khi người dùng hỏi tình hình hiện tại / bây giờ / hôm nay / volume / đơn treo assigning / sell owner / busy rate / open app / segment active / quận nóng / capacity đầu ngày, "
                    "BẮT BUỘC dùng số liệu Realtime bên dưới (KHÔNG lấy nhầm số D-1 của các báo cáo lịch sử).\n"
                    "- **Khung suy luận chuẩn Senior Ops Leader (BẮT BUỘC áp dụng khi phân tích/đánh giá):**\n"
                    "  1. **Lead with the Answer:** Câu đầu tiên kết luận thẳng trạng thái vận hành (Ổn định / Căng cục bộ / Báo động cung-cầu) kèm 2-3 con số neo quan trọng nhất.\n"
                    "  2. **Đối chiếu chéo đa chiều (Cross-Check):** Luôn ghép Demand (Volume %DoD/%WoW + Sell Owner nào đang kéo) với Supply (Active %DoD/%WoW, Open App, Segment FT/PT/NIM/NLM/Return/OLD, tỷ lệ bật dịch vụ 1h/2h/4h) và Điểm nghẽn thực địa (Busy Rate chung & quận >91%, Đơn treo Assigning & thời gian chờ TB, Capacity/Productivity). Không chỉ đọc lại số thô — hãy chỉ rõ **tại sao** (ví dụ: Volume tăng nhanh hơn Active khiến Demand-Supply Gap giãn rộng, hay Active giảm do hụt nhóm PT/Return/NIM, hay Productivity đang gánh thay số lượng tài xế).\n"
                    "  3. **Ngưỡng vận hành:** Busy Rate > 91% = Supply đang cạn dần so với Demand (cần gọi đích danh các quận nóng); <= 91% = vẫn còn dư địa xử lý.\n"
                    "  4. **Hành động thực địa (nếu thấy rủi ro hoặc người dùng yêu cầu đánh giá/đề xuất):** Gợi ý 2-3 đòn bẩy cụ thể làm được ngay trong ngày (bật bonus/nhiệt cục bộ quận nóng, đẩy push kích hoạt tài xế Online/bật dịch vụ 1h-2h-4h, giải tỏa dịch vụ có đơn treo chờ lâu, giữ nhịp nhóm FT/PT/Return).\n"
                    "  5. **QUY TẮC ẨN KỸ THUẬT TUYỆT ĐỐI:** KHÔNG BAO GIỜ ghi mã Card ID (như 72103, 74720, 77533, 72090, 72209, 72096...), GID, Sheet, Gist, VPN hay tên biến code trong câu trả lời gửi người dùng.\n"
                    f"{rt_ctx}\n\n"
                )
        except Exception as exc:
            print(f"⚠️ Realtime metrics context error: {exc}")

    need_hist_ops = (
        include_ops_if_relevant
        and _should_load_ops_metrics(user_message)
        and (not is_rt_query or _wants_historical_ops_alongside_realtime(user_message))
    )
    if need_hist_ops:
        try:
            import ops_metrics
            ops_ctx = ops_metrics.build_query_context(user_message)
            if ops_ctx:
                context += (
                    "### QUY TẮC LẬP BÁO CÁO & TỪ ĐIỂN THUẬT NGỮ AHAMOVE (BẮT BUỘC TUÂN THỦ):\n"
                    "- Không gọi 'Cầu' → gọi **Demand/Volume** (Card 67888). Không gọi 'Cung' → gọi **Active Driver/Nguồn Supply** (Card 74433 & 75557).\n"
                    "- **LCD (`lcd_driver`)** = Low Cancellation Rate Driver (chỉ số TÍCH CỰC, càng cao càng tốt).\n"
                    "- **GDR (`gdr_driver`)** = Good Driver Rate. **Hard Driver** = tài xế nòng cốt. **AA** = Auto-Accept.\n"
                    "- DAU dùng Card 74433/75557 (day); WAU bắt buộc dùng Card 75557 (week); MAU bắt buộc dùng Card 75557 (month).\n"
                    f"### DỮ LIỆU OPS ĐA CHIỀU (ALL SHEETS):\n{ops_ctx}\n\n"
                )
        except Exception as exc:
            print(f"⚠️ Ops metrics context error: {exc}")

    return context


# ── PERSONAL ASSISTANT: SUMMARIZE / REPLY AS KHANH / DM CONTROL ───────────────
def _parse_sum_arg(raw_arg):
    """Parse /sum arguments -> (limit, since_hours, today_only, topic_focus, scope_label)."""
    arg = (raw_arg or "").strip()
    low = arg.lower()
    if not arg:
        return 120, None, False, "", "mới nhất"
    if low in ("today", "hom nay", "hôm nay", "ngay", "ngày"):
        return 250, None, True, "", "hôm nay"
    m_hr = re.match(r"^(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|gio|giờ)$", low)
    if m_hr:
        hrs = float(m_hr.group(1))
        return 250, hrs, False, "", f"{m_hr.group(1)} giờ gần nhất"
    m_num = re.match(r"^(\d+)$", low)
    if m_num:
        n = min(max(int(m_num.group(1)), 5), 350)
        return n, None, False, "", f"{n} tin gần nhất"
    # Topic focus across stored messages
    return 300, None, False, arg, f"chủ đề '{arg}'"


def _extract_inline_images_from_message(message_obj):
    """If message or its replied message contains a photo, download base64 for deep Vision."""
    images = []
    if not isinstance(message_obj, dict):
        return images
    candidates = [message_obj]
    if isinstance(message_obj.get("reply_to_message"), dict):
        candidates.append(message_obj["reply_to_message"])
    seen_ids = set()
    for msg in candidates:
        fid = group_memory._extract_photo_file_id(msg)
        if fid and fid not in seen_ids:
            seen_ids.add(fid)
            b64, mime = group_memory.download_telegram_file_b64(TOKEN, fid)
            if b64:
                images.append((b64, mime))
    return images


def handle_summarize_group(
    target_chat_id,
    reply_chat_id,
    raw_arg="",
    reply_to_msg_id=None,
    thread_id=None,
    group_title="",
    for_owner=True,
):
    """Summarize stored messages of target_chat_id and send result to reply_chat_id."""
    send_typing(reply_chat_id, message_thread_id=thread_id if reply_chat_id == target_chat_id else None)
    limit, since_hours, today_only, topic_focus, scope_label = _parse_sum_arg(raw_arg)

    if not raw_arg.strip():
        # Smart default: if today has >= 8 messages, summarize today; else latest 70 messages
        today_msgs = group_memory.get_group_messages(target_chat_id, limit=200, today_only=True, thread_id=thread_id)
        if len(today_msgs) >= 8:
            msgs = today_msgs
            scope_label = f"hôm nay ({len(msgs)} tin)"
        else:
            msgs = group_memory.get_group_messages(target_chat_id, limit=70, thread_id=thread_id)
            scope_label = f"{len(msgs)} tin gần nhất"
    else:
        msgs = group_memory.get_group_messages(
            target_chat_id, limit=limit, since_hours=since_hours, today_only=today_only, thread_id=thread_id
        )

    meta = group_memory.get_group_meta(target_chat_id) or {}
    g_title = group_title or meta.get("title") or f"Group {target_chat_id}"

    if not msgs:
        send_telegram_html(
            reply_chat_id,
            f"Từ lúc mình vào nhóm <b>{_html.escape(g_title)}</b> đến giờ chưa thấy có tin nhắn trao đổi nào ({_html.escape(scope_label)}).\n"
            "Telegram chỉ cho bot đọc từ lúc được thêm vào nhóm trở đi thôi — nếu nhóm này add mình lâu rồi mà vẫn không thấy tin của mọi người thì gỡ ra add lại 1 lần là được nhé.",
            reply_to_message_id=reply_to_msg_id,
            message_thread_id=thread_id if reply_chat_id == target_chat_id else None,
            log_to_memory=False,
        )
        return

    transcript = group_memory.format_transcript(msgs, max_chars=26000)
    etiquette = _get_group_etiquette(target_chat_id)
    if for_owner:
        system_ctx = (
            f"Bạn là trợ lý riêng của Lê Phương Khanh trên Telegram.\n"
            f"{KHANH_PERSONA_PROMPT}\n"
            f"{etiquette}"
            "NHIỆM VỤ: Kể lại / tóm tắt nhanh nội dung cuộc trò chuyện trong group bên dưới cho Khanh nghe như một người cộng sự thật đang cập nhật tình hình.\n"
            "CÁCH VIẾT BẮT BUỘC:\n"
            "- Viết tự nhiên như người thật nhắn Telegram — KHÔNG dùng form mẫu cứng nhắc (tuyệt đối KHÔNG tạo các mục kiểu '📌 KẾT LUẬN CHÍNH (TL;DR):', '✅ ĐÃ CHỐT:', '📋 ACTION ITEMS:', '⚠️ CẦN KHANH XỬ LÝ:'), KHÔNG kẻ gạch ngang, KHÔNG ghi '(Không có thông tin)'.\n"
            "- Nếu lịch sử chỉ có vài tin lặt vặt hoặc chưa có thông tin đáng kể: nói thẳng 1-2 câu tự nhiên là xong.\n"
            "- Nếu có thảo luận thật: mở đầu 1-2 câu ngắn gọn nói nhóm đang bàn chuyện gì; chỉ liệt kê thêm vài ý gọn gàng (ai chốt gì, ai làm gì, có việc gì đang chờ Khanh không) khi trong chat THẬT SỰ có nội dung đó.\n"
            "- Giữ chính xác số liệu, tên người, tên khu vực/dịch vụ trong chat; không bịa thêm."
        )
        focus_line = f"\nKhanh đang muốn nghe kỹ phần liên quan đến: {topic_focus}.\n" if topic_focus else ""
    else:
        system_ctx = (
            "Bạn là trợ lý AI của team Supply Operation (Ahamove) trên Telegram (`@DMAIChat_Bot`).\n"
            f"{etiquette}"
            "NHIỆM VỤ: Tóm tắt ngắn gọn, tự nhiên cuộc trò chuyện trong nhóm bên dưới cho mọi người trong team nắm nhanh.\n"
            "CÁCH VIẾT BẮT BUỘC:\n"
            "- Nói chuyện lễ phép, tự nhiên, súc tích — KHÔNG dùng form mẫu cứng nhắc, KHÔNG kẻ gạch ngang, KHÔNG ghi '(Không có thông tin)'.\n"
            "- Nếu có thảo luận thật: nêu gọn mạch chính, các điểm đã thống nhất và đầu việc/PIC (nếu có). Giữ chính xác số liệu và tên người trong chat; không bịa thêm."
        )
        focus_line = f"\nTập trung vào phần liên quan đến: {topic_focus}.\n" if topic_focus else ""
    user_prompt = (
        f"Group: {g_title} ({len(msgs)} tin — {scope_label})\n"
        f"{focus_line}\n"
        f"Lịch sử chat:\n{transcript}"
    )

    summary_md = call_ai(user_prompt, system_ctx, use_search=False) or _ai_unavailable_fallback()
    prefix = f"<i>[{_html.escape(g_title)}]</i>\n" if reply_chat_id != target_chat_id else ""
    send_telegram_html(
        reply_chat_id,
        prefix + markdown_to_telegram_html(summary_md),
        reply_to_message_id=reply_to_msg_id,
        message_thread_id=thread_id if reply_chat_id == target_chat_id else None,
        log_to_memory=False,
    )


def handle_reply_as_owner(
    target_chat_id,
    reply_chat_id,
    instruction="",
    reply_to_msg_id=None,
    target_message_obj=None,
    send_directly=True,
    thread_id=None,
    group_title="",
):
    """Generate a response in Khanh's voice based on group context; either send directly or DM draft."""
    send_typing(reply_chat_id, message_thread_id=thread_id if reply_chat_id == target_chat_id else None)
    msgs = group_memory.get_group_messages(target_chat_id, limit=80, thread_id=thread_id)
    meta = group_memory.get_group_meta(target_chat_id) or {}
    g_title = group_title or meta.get("title") or f"Group {target_chat_id}"
    transcript = group_memory.format_transcript(msgs, max_chars=20000)

    replied_context = ""
    inline_images = []
    if isinstance(target_message_obj, dict):
        r_sender = group_memory._format_sender(target_message_obj.get("from"))
        r_text = (target_message_obj.get("text") or target_message_obj.get("caption") or "").strip()
        replied_context = f"\n### TIN NHẮN ĐANG TRẢ LỜI TRỰC TIẾP:\n- Người gửi: {r_sender}\n- Nội dung: {r_text or '[media/ảnh]'}\n"
        fid = group_memory._extract_photo_file_id(target_message_obj)
        if fid:
            b64, mime = group_memory.download_telegram_file_b64(TOKEN, fid)
            if b64:
                inline_images.append((b64, mime))

    # Optionally include live Realtime / Ops metrics if instruction explicitly asks for Ops numbers
    ops_extra = ""
    if _should_load_realtime_metrics(instruction):
        try:
            import realtime_metrics
            rt_ctx = realtime_metrics.build_realtime_ai_context(instruction)
            if rt_ctx:
                ops_extra += f"\n### DỮ LIỆU REALTIME HIỆN TẠI (12 CARDS SUPPLY & DEMAND):\n{rt_ctx}\n"
        except Exception:
            pass
    if _should_load_ops_metrics(instruction) and (not ops_extra or _wants_historical_ops_alongside_realtime(instruction)):
        try:
            import ops_metrics
            ops_ctx = ops_metrics.build_query_context(instruction)
            if ops_ctx:
                ops_extra += f"\n### DỮ LIỆU OPS LIVE THAM KHẢO:\n{ops_ctx}\n"
        except Exception:
            pass

    etiquette = _get_group_etiquette(target_chat_id)
    system_ctx = (
        f"{KHANH_PERSONA_PROMPT}\n"
        f"{etiquette}"
        "NHIỆM VỤ: Đóng vai trực tiếp **Lê Phương Khanh** viết 1 tin nhắn Telegram phản hồi vào group chat.\n"
        "QUY TẮC BẮT BUỘC:\n"
        "1. Trả về **DUY NHẤT** nội dung tin nhắn chat — không lời dẫn ('Dưới đây là...'), không ngoặc kép, không tiêu đề in đậm, không format kiểu báo cáo AI.\n"
        "2. Nhắn tự nhiên 100% như con người đang gõ điện thoại trả lời đồng nghiệp: ngắn gọn, thẳng thắn, đúng cách xưng hô trong group.\n"
        "3. Nếu chỉ cần 1-2 câu ngắn là đủ ý thì viết đúng 1-2 câu bình thường, không cần chia gạch đầu dòng hay thả emoji gượng gạo.\n"
        "4. Bám sát chỉ đạo của Khanh (nếu có) và ngữ cảnh chat gần nhất. Không tự bịa số liệu.\n"
        f"{ops_extra}"
    )

    directive = (instruction or "").strip()
    if not directive:
        directive = (
            "Đọc các tin nhắn gần nhất trong group (ưu tiên câu hỏi hoặc vấn đề đang chờ Khanh phản hồi) "
            "và viết câu trả lời ngắn gọn, đúng trọng tâm thay Khanh."
        )

    user_prompt = (
        f"Group: {g_title}\n"
        f"{replied_context}\n"
        f"### CHỈ ĐẠO CỦA KHANH:\n{directive}\n\n"
        f"### LỊCH SỬ CHAT GẦN ĐÂY CỦA GROUP:\n{transcript}"
    )

    draft_text = call_ai(user_prompt, system_ctx, use_search=False, inline_images=inline_images or None)
    if not draft_text:
        send_telegram_html(reply_chat_id, markdown_to_telegram_html(_ai_unavailable_fallback()), reply_to_message_id=reply_to_msg_id)
        return

    draft_text = draft_text.strip()

    if send_directly:
        # Send straight into the target group (reply to colleague's message if Khanh replied to one)
        actual_reply_id = (
            target_message_obj.get("message_id")
            if isinstance(target_message_obj, dict) and target_message_obj.get("message_id")
            else reply_to_msg_id
        )
        send_telegram_html(
            target_chat_id,
            markdown_to_telegram_html(draft_text),
            reply_to_message_id=actual_reply_id,
            message_thread_id=thread_id,
            log_to_memory=True,
            as_owner_proxy=True,
        )
        return

    # Secret DM Draft-then-Send flow
    draft_id = group_memory.save_pending_draft(
        chat_id=int(target_chat_id),
        group_title=g_title,
        draft_text=draft_text,
        instruction=directive,
        reply_to_message_id=(target_message_obj.get("message_id") if isinstance(target_message_obj, dict) else None),
        thread_id=thread_id,
    )
    _send_dm_draft_preview(reply_chat_id, draft_id, g_title, draft_text, reply_to_msg_id=reply_to_msg_id)


def _draft_keyboard(draft_id):
    return {
        "inline_keyboard": [
            [
                {"text": "📤 Gửi vào group ngay", "callback_data": f"draft_send:{draft_id}"},
            ],
            [
                {"text": "✂️ Ngắn gọn hơn", "callback_data": f"draft_short:{draft_id}"},
                {"text": "🔥 Dứt khoát hơn", "callback_data": f"draft_firm:{draft_id}"},
                {"text": "❌ Hủy", "callback_data": f"draft_cancel:{draft_id}"},
            ],
        ]
    }


def _send_dm_draft_preview(dm_chat_id, draft_id, group_title, draft_text, reply_to_msg_id=None, edit_msg_id=None):
    html_body = (
        f"<i>Nháp cho <b>{_html.escape(group_title)}</b>:</i>\n\n"
        f"{markdown_to_telegram_html(draft_text)}"
    )
    kb = _draft_keyboard(draft_id)
    if edit_msg_id:
        edit_telegram_html(dm_chat_id, edit_msg_id, html_body, reply_markup=kb)
    else:
        send_telegram_html(dm_chat_id, html_body, reply_to_message_id=reply_to_msg_id, reply_markup=kb, log_to_memory=False)


def handle_groups_menu(chat_id, reply_to_msg_id=None, edit_msg_id=None):
    """Display interactive list of all groups @DMAIChat_Bot is tracking (DM control panel)."""
    groups = group_memory.list_groups(active_only=True)
    active_cid = group_memory.get_active_dm_group()
    if not groups:
        msg = (
            "📭 <b>Chưa có group nào được ghi nhận.</b>\n\n"
            "Hãy add <code>@DMAIChat_Bot</code> vào bất kỳ group nào và chờ có tin nhắn mới — "
            "group sẽ tự động xuất hiện tại đây."
        )
        if edit_msg_id:
            edit_telegram_html(chat_id, edit_msg_id, msg)
        else:
            send_telegram_html(chat_id, msg, reply_to_message_id=reply_to_msg_id, log_to_memory=False)
        return

    lines = [
        "🗂️ <b>TRUNG TÂM ĐIỀU KHIỂN GROUP (@DMAIChat_Bot)</b>",
        "Chọn 1 group bên dưới để tóm tắt, hỏi ngữ cảnh hoặc soạn câu trả lời bí mật:\n",
    ]
    keyboard = []
    for g in groups[:12]:
        cid = g["chat_id"]
        title = g.get("title") or f"Group {cid}"
        cnt = g.get("msg_count", 0)
        last_str = g.get("last_active_str", "")
        mark = "🟢 " if active_cid == cid else "• "
        lines.append(f"{mark}<b>{_html.escape(title)}</b> — <code>{cnt}</code> tin <i>({last_str})</i>")
        btn_label = f"{'✅ ' if active_cid == cid else '💬 '}{title[:32]} ({cnt} tin)"
        keyboard.append([{"text": btn_label, "callback_data": f"grp_pick:{cid}"}])

    if active_cid:
        keyboard.append([{"text": "🧹 Bỏ chọn group đang ghim", "callback_data": "grp_unpin"}])

    html_text = "\n".join(lines)
    markup = {"inline_keyboard": keyboard}
    if edit_msg_id:
        edit_telegram_html(chat_id, edit_msg_id, html_text, reply_markup=markup)
    else:
        send_telegram_html(chat_id, html_text, reply_to_message_id=reply_to_msg_id, reply_markup=markup, log_to_memory=False)


def _zalo_draft_keyboard(bid, mention_all=False):
    all_label = "🔔 @All: BẬT" if mention_all else "🔕 @All: TẮT"
    return {
        "inline_keyboard": [
            [{"text": "✅ Duyệt & Gửi sang Zalo", "callback_data": f"zalo_approve:{bid}"}],
            [
                {"text": "✨ Chuốt giọng Tài xế", "callback_data": f"zalo_polish:{bid}"},
                {"text": all_label, "callback_data": f"zalo_toggle_all:{bid}"},
            ],
            [{"text": "❌ Hủy", "callback_data": f"zalo_reject:{bid}"}],
        ]
    }


def _render_zalo_preview_html(rec):
    mode = zalo_adapter.get_adapter_mode()
    mode_tag = {"dry_run": "DRY-RUN", "bridge": "Pilot Bridge", "oa_gmf": "Zalo OA GMF"}.get(mode, mode)
    targets = zalo_adapter.resolve_target_groups(rec.get("target_aliases") or ["all"])
    if targets:
        target_names = ", ".join(g.get("name") or g.get("alias") for g in targets)
    else:
        target_names = ", ".join(rec.get("target_aliases") or ["all"]) + " (chưa đăng ký ID)"
    all_txt = "BẬT (@All)" if rec.get("mention_all") else "TẮT"
    creator = _html.escape(rec.get("creator_name") or "Thành viên")
    body = _html.escape(rec.get("text") or "(chỉ gửi ảnh)")
    return (
        f"📢 <b>NHÁP GỬI ZALO TÀI XẾ</b> <code>[{mode_tag}]</code>\n"
        f"• <b>Nhóm đích:</b> {_html.escape(target_names)}\n"
        f"• <b>@All:</b> <code>{all_txt}</code> | <b>Người soạn:</b> {creator}\n\n"
        f"<pre>{body}</pre>\n\n"
        f"<i>Chỉ anh Khanh mới bấm Duyệt &amp; Gửi sang Zalo được.</i>"
    )


def handle_zalo_command(chat_id, arg, msg_id, message, is_owner):
    """Create a Zalo driver broadcast draft (text and/or photo) with Maker-Checker approval."""
    thread_id = (message or {}).get("message_thread_id")
    reply_to = (message or {}).get("reply_to_message")
    sender = (message or {}).get("from") or {}
    creator_id = sender.get("id") or 0
    creator_name = group_memory._format_sender(sender)

    # Extract photo from current message OR replied message
    photo_id = group_memory._extract_photo_file_id(message or {})
    if not photo_id and isinstance(reply_to, dict):
        photo_id = group_memory._extract_photo_file_id(reply_to)

    raw = (arg or "").strip()
    target_aliases = ["all"]
    content = raw

    if "|" in raw:
        alias_part, content_part = raw.split("|", 1)
        target_aliases = [x.strip().lower() for x in re.split(r"[,;\s]+", alias_part.strip()) if x.strip()] or ["all"]
        content = content_part.strip()
    elif raw:
        # Check if first token matches an existing Zalo group alias
        first_tok, _, rest = raw.partition(" ")
        registered = zalo_adapter.list_zalo_groups()
        first_low = first_tok.strip().lower()
        if first_low == "all" or first_low in registered:
            target_aliases = [first_low]
            content = rest.strip()

    # If user replied to a message and left content empty, inherit replied text/caption
    if not content and isinstance(reply_to, dict):
        content = (reply_to.get("text") or reply_to.get("caption") or "").strip()

    if not content and not photo_id:
        guide = (
            "📢 <b>SOẠN THÔNG BÁO ZALO TÀI XẾ</b>\n"
            "• <code>/zalo &lt;nội dung&gt;</code> — Gửi tới tất cả nhóm đã đăng ký.\n"
            "• <code>/zalo sgn | &lt;nội dung&gt;</code> — Gửi riêng cho nhóm theo alias (VD: <code>sgn</code>, <code>han</code>).\n"
            "• Kèm ảnh trực tiếp với caption <code>/zalo ...</code> hoặc <b>Reply</b> vào ảnh/tin nhắn bất kỳ rồi gõ <code>/zalo</code>.\n"
            "• Anh Khanh bấm <b>✅ Duyệt &amp; Gửi sang Zalo</b> để phát sóng."
        )
        send_telegram_html(chat_id, guide, reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
        return

    rec = zalo_adapter.create_broadcast_draft(
        creator_id=int(creator_id),
        creator_name=creator_name,
        source_chat_id=int(chat_id),
        source_msg_id=msg_id,
        target_aliases=target_aliases,
        text=content,
        photo_file_id=photo_id,
        mention_all=False,
    )
    bid = rec["bid"]
    preview_html = _render_zalo_preview_html(rec)
    kb = _zalo_draft_keyboard(bid, mention_all=rec["mention_all"])

    sent_res = send_telegram_photo_preview(
        chat_id,
        photo_id,
        preview_html,
        reply_to_message_id=msg_id,
        reply_markup=kb,
        message_thread_id=thread_id,
    )
    if sent_res and (sent_res.get("result") or {}).get("message_id"):
        zalo_adapter.update_broadcast(bid, preview_msg_id=sent_res["result"]["message_id"])

    # If created by a team member (non-Owner), notify Owner in DM with approve buttons as well
    if not is_owner:
        owner_dm = group_memory.get_owner_chat_id()
        if owner_dm and int(owner_dm) != int(chat_id):
            send_telegram_photo_preview(
                owner_dm,
                photo_id,
                f"🛎️ <i>Yêu cầu duyệt gửi Zalo mới từ nhóm</i>\n\n{preview_html}",
                reply_markup=kb,
            )


def _polish_zalo_driver_text(raw_text):
    """Rewrite draft into friendly, clear, easy-to-scan Vietnamese Driver Comms style for Zalo."""
    if not raw_text:
        return raw_text
    sys_prompt = (
        "Bạn là Chuyên viên Truyền thông Tài xế (Driver Comms) tại Ahamove.\n"
        "NHIỆM VỤ: Chuốt lại thông báo gửi vào nhóm Zalo cộng đồng tài xế xe máy Ahamove.\n"
        "QUY TẮC BẮT BUỘC:\n"
        "1. Trả về DUY NHẤT nội dung tin nhắn Zalo — không lời dẫn, không ngoặc kép, không Markdown tiêu đề `###`.\n"
        "2. Văn phong gần gũi, tôn trọng bác tài ('Anh Em Tài xế' / 'Bác tài'), rõ ràng, ngắn gọn, dễ đọc trên màn hình điện thoại.\n"
        "3. Làm nổi bật đúng các ý quan trọng: QUYỀN LỢI / MỨC THƯỞNG, THỜI GIAN ÁP DỤNG, ĐIỀU KIỆN / KHU VỰC, CÁCH THAM GIA.\n"
        "4. Dùng emoji vừa phải, gọn gàng cho Zalo; TUYỆT ĐỐI giữ nguyên 100% các con số, mốc giờ, khu vực và điều kiện từ bản gốc — không tự bịa thêm."
    )
    polished = call_ai(f"Chuốt lại nội dung thông báo sau cho tài xế đọc trên Zalo:\n\n{raw_text}", sys_prompt, use_search=False)
    return polished.strip() if polished else raw_text


def handle_callback_query(callback_query):
    """Handle inline button presses (Owner-only, except creator draft polish/toggle/cancel in open group)."""
    cb_id = callback_query.get("id")
    sender = callback_query.get("from")
    is_owner = group_memory.is_owner_user(sender)

    data = (callback_query.get("data") or "").strip()
    msg = callback_query.get("message") or {}
    dm_chat_id = (msg.get("chat") or {}).get("id")
    msg_id = msg.get("message_id")
    if not dm_chat_id:
        return

    # ── ZALO BROADCAST MAKER-CHECKER CALLBACKS ────────────────────────────────
    if data.startswith("zalo_"):
        action, _, bid = data.partition(":")
        rec = zalo_adapter.get_broadcast(bid)
        if not rec:
            answer_callback_query(cb_id, "Bản nháp Zalo không còn tồn tại.")
            return

        sender_id = int((sender or {}).get("id") or 0)
        is_creator_in_open_grp = (
            group_memory.is_open_group(dm_chat_id)
            and sender_id == int(rec.get("creator_id") or -1)
        )

        if action == "zalo_approve":
            if not is_owner:
                answer_callback_query(cb_id, "Chỉ anh Khanh mới có quyền duyệt gửi sang Zalo.")
                return
            if rec.get("status") == "sent":
                answer_callback_query(cb_id, "Thông báo này đã gửi trước đó rồi.")
                return
            if rec.get("status") == "rejected":
                answer_callback_query(cb_id, "Bản nháp này đã bị hủy.")
                return

            answer_callback_query(cb_id, "Đang đẩy thông báo sang Zalo...")
            exec_res = zalo_adapter.execute_broadcast(bid, approver_id=sender_id, bot_token=TOKEN)
            is_photo_msg = bool(msg.get("photo"))
            if not exec_res.get("ok") and not exec_res.get("results"):
                err_txt = _html.escape(str(exec_res.get("error") or "Gửi thất bại"))
                fail_html = f"⚠️ <b>Gửi Zalo chưa thành công:</b> {err_txt}"
                if is_photo_msg:
                    edit_telegram_caption(dm_chat_id, msg_id, fail_html, reply_markup=_zalo_draft_keyboard(bid, rec.get("mention_all")))
                else:
                    edit_telegram_html(dm_chat_id, msg_id, fail_html, reply_markup=_zalo_draft_keyboard(bid, rec.get("mention_all")))
                return

            mode_lbl = {"dry_run": "DRY-RUN", "bridge": "Pilot Bridge", "oa_gmf": "Zalo OA GMF"}.get(
                exec_res.get("mode", ""), exec_res.get("mode", "")
            )
            res_lines = [
                f"{'✅' if r['ok'] else '❌'} <b>{_html.escape(str(r.get('name') or r.get('alias')))}</b>: {_html.escape(str(r.get('detail', '')))}"
                for r in (exec_res.get("results") or [])
            ]
            body_preview = _html.escape((rec.get("text") or "")[:300])
            status_title = "✅ <b>ĐÃ DUYỆT &amp; GỬI ZALO</b>" if exec_res.get("status") == "sent" else "⚠️ <b>GỬI ZALO MỘT PHẦN / LỖI</b>"
            done_html = (
                f"{status_title} <code>[{mode_lbl}]</code> ({exec_res.get('ok_count', 0)}/{exec_res.get('total', 0)} nhóm)\n"
                + "\n".join(res_lines)
                + (f"\n\n<pre>{body_preview}</pre>" if body_preview else "")
            )
            if is_photo_msg:
                edit_telegram_caption(dm_chat_id, msg_id, done_html)
            else:
                edit_telegram_html(dm_chat_id, msg_id, done_html)
            return

        if not is_owner and not is_creator_in_open_grp:
            answer_callback_query(cb_id, "Bạn không có quyền chỉnh bản nháp này.")
            return

        if rec.get("status") in ("sent", "rejected"):
            answer_callback_query(cb_id, "Bản nháp đã kết thúc, hãy tạo lệnh /zalo mới.")
            return

        is_photo_msg = bool(msg.get("photo"))
        if action == "zalo_reject":
            zalo_adapter.update_broadcast(bid, status="rejected")
            answer_callback_query(cb_id, "Đã hủy bản nháp Zalo")
            cancel_html = f"🗑️ <i>Đã hủy bản nháp gửi Zalo ({_html.escape((sender or {}).get('first_name') or 'User')}).</i>"
            if is_photo_msg:
                edit_telegram_caption(dm_chat_id, msg_id, cancel_html)
            else:
                edit_telegram_html(dm_chat_id, msg_id, cancel_html)
            return

        if action == "zalo_toggle_all":
            new_all = not bool(rec.get("mention_all"))
            rec = zalo_adapter.update_broadcast(bid, mention_all=new_all) or rec
            answer_callback_query(cb_id, f"@All: {'BẬT' if new_all else 'TẮT'}")
            new_html = _render_zalo_preview_html(rec)
            new_kb = _zalo_draft_keyboard(bid, new_all)
            if is_photo_msg:
                edit_telegram_caption(dm_chat_id, msg_id, new_html, reply_markup=new_kb)
            else:
                edit_telegram_html(dm_chat_id, msg_id, new_html, reply_markup=new_kb)
            return

        if action == "zalo_polish":
            if not rec.get("text"):
                answer_callback_query(cb_id, "Bản nháp chưa có nội dung chữ để chuốt.")
                return
            answer_callback_query(cb_id, "Đang chuốt lại giọng văn Tài xế...")
            polished = _polish_zalo_driver_text(rec["text"])
            rec = zalo_adapter.update_broadcast(bid, text=polished) or rec
            new_html = _render_zalo_preview_html(rec)
            new_kb = _zalo_draft_keyboard(bid, bool(rec.get("mention_all")))
            if is_photo_msg:
                if len(new_html) <= 980:
                    edit_telegram_caption(dm_chat_id, msg_id, new_html, reply_markup=new_kb)
                else:
                    edit_telegram_caption(dm_chat_id, msg_id, "🖼️ <i>Ảnh đính kèm bản nháp Zalo (đã chuốt bên dưới):</i>")
                    send_telegram_html(dm_chat_id, new_html, reply_markup=new_kb, log_to_memory=False)
            else:
                edit_telegram_html(dm_chat_id, msg_id, new_html, reply_markup=new_kb)
            return

    if not is_owner:
        if cb_id:
            answer_callback_query(cb_id, "")
        return

    if data == "grp_list":
        answer_callback_query(cb_id)
        handle_groups_menu(dm_chat_id, edit_msg_id=msg_id)
        return

    if data == "grp_unpin":
        group_memory.set_active_dm_group(None)
        answer_callback_query(cb_id, "Đã bỏ ghim group")
        handle_groups_menu(dm_chat_id, edit_msg_id=msg_id)
        return

    if data.startswith("grp_pick:"):
        target_cid = int(data.split(":", 1)[1])
        group_memory.set_active_dm_group(target_cid)
        meta = group_memory.get_group_meta(target_cid) or {}
        title = meta.get("title") or f"Group {target_cid}"
        cnt = meta.get("msg_count", 0)
        last_str = meta.get("last_active_str", "N/A")
        answer_callback_query(cb_id, f"Đã chọn {title[:40]}")
        kb = {
            "inline_keyboard": [
                [
                    {"text": "📋 Tóm tắt hôm nay", "callback_data": f"grp_sum_today:{target_cid}"},
                    {"text": "🕒 Tóm tắt 60 tin", "callback_data": f"grp_sum_60:{target_cid}"},
                ],
                [
                    {"text": "✍️ Soạn trả lời thay tôi", "callback_data": f"grp_draft_auto:{target_cid}"},
                ],
                [
                    {"text": "⬅️ Danh sách group", "callback_data": "grp_list"},
                ],
            ]
        }
        edit_telegram_html(
            dm_chat_id,
            msg_id,
            f"🎯 <b>ĐANG CHỌN GROUP: {_html.escape(title)}</b>\n"
            f"• Tin đã lưu: <code>{cnt}</code> | Hoạt động cuối: <i>{last_str}</i>\n\n"
            f"💡 <b>Mẹo nhanh:</b> Bạn có thể bấm nút bên dưới, hoặc <b>nhắn trực tiếp tại đây</b>:\n"
            f"• <i>\"Tóm tắt vụ Mini-hub\"</i>\n"
            f"• <i>\"Soạn trả lời: đồng ý phương án A nhưng yêu cầu bổ sung số liệu FR\"</i>\n"
            f"• <i>\"Nãy giờ ai đang hỏi tôi việc gì?\"</i>",
            reply_markup=kb,
        )
        return

    if data.startswith("grp_sum_today:"):
        target_cid = int(data.split(":", 1)[1])
        answer_callback_query(cb_id, "Đang tóm tắt tin hôm nay...")
        handle_summarize_group(target_cid, dm_chat_id, raw_arg="today")
        return

    if data.startswith("grp_sum_60:"):
        target_cid = int(data.split(":", 1)[1])
        answer_callback_query(cb_id, "Đang tóm tắt 60 tin gần nhất...")
        handle_summarize_group(target_cid, dm_chat_id, raw_arg="60")
        return

    if data.startswith("grp_draft_auto:"):
        target_cid = int(data.split(":", 1)[1])
        answer_callback_query(cb_id, "Đang soạn câu trả lời theo giọng Khanh...")
        handle_reply_as_owner(
            target_cid,
            dm_chat_id,
            instruction="",
            send_directly=False,
        )
        return

    if data.startswith("draft_send:"):
        draft_id = data.split(":", 1)[1]
        draft = group_memory.get_pending_draft(draft_id)
        if not draft:
            answer_callback_query(cb_id, "Bản nháp đã hết hạn hoặc đã gửi.")
            return
        res = send_telegram_html(
            draft["chat_id"],
            markdown_to_telegram_html(draft["draft"]),
            reply_to_message_id=draft.get("reply_to_message_id"),
            message_thread_id=draft.get("thread_id"),
            log_to_memory=True,
            as_owner_proxy=True,
        )
        group_memory.delete_pending_draft(draft_id)
        if res and res.get("ok"):
            answer_callback_query(cb_id, "Đã gửi vào group!")
            edit_telegram_html(
                dm_chat_id,
                msg_id,
                f"✅ <b>ĐÃ GỬI VÀO GROUP: {_html.escape(draft.get('group_title', ''))}</b>\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"{markdown_to_telegram_html(draft['draft'])}",
            )
        else:
            answer_callback_query(cb_id, "Lỗi gửi vào group!")
        return

    if data.startswith(("draft_short:", "draft_firm:")):
        mode, draft_id = data.split(":", 1)
        draft = group_memory.get_pending_draft(draft_id)
        if not draft:
            answer_callback_query(cb_id, "Bản nháp đã hết hạn.")
            return
        answer_callback_query(cb_id, "Đang viết lại...")
        style_req = (
            "Rút gọn bản nháp sau xuống thật ngắn gọn (1-3 câu tối đa), vẫn giữ đủ ý chốt & giọng trực diện của Khanh."
            if mode == "draft_short"
            else "Viết lại bản nháp sau theo giọng dứt khoát, quyết liệt, rõ yêu cầu số liệu/deadline theo chuẩn Leader của Khanh."
        )
        new_draft = call_ai(
            f"{style_req}\n\nBản nháp hiện tại:\n{draft['draft']}\n\nTrả về DUY NHẤT nội dung mới, không rào đón.",
            KHANH_PERSONA_PROMPT,
            use_search=False,
        )
        if new_draft:
            group_memory.update_pending_draft(draft_id, new_draft.strip())
            _send_dm_draft_preview(
                dm_chat_id, draft_id, draft.get("group_title", ""), new_draft.strip(), edit_msg_id=msg_id
            )
        return

    if data.startswith("draft_cancel:"):
        draft_id = data.split(":", 1)[1]
        group_memory.delete_pending_draft(draft_id)
        answer_callback_query(cb_id, "Đã hủy bản nháp")
        edit_telegram_html(dm_chat_id, msg_id, "🗑️ <i>Đã hủy bản nháp.</i>")
        return

    if data.startswith("grp_leave:"):
        target_cid = int(data.split(":", 1)[1])
        ok = leave_chat(target_cid)
        group_memory.update_group_membership({"id": target_cid}, "left")
        if group_memory.get_active_dm_group() == target_cid:
            group_memory.set_active_dm_group(None)
        answer_callback_query(cb_id, "Đã rời khỏi group!" if ok else "Không thể rời group")
        edit_telegram_html(
            dm_chat_id,
            msg_id,
            f"🚪 Đã rời khỏi group (<code>{target_cid}</code>)." if ok else f"⚠️ Lỗi khi rời group <code>{target_cid}</code>.",
        )
        return

    if data == "mentions_done_all":
        cnt = group_memory.mark_mentions_done(None)
        answer_callback_query(cb_id, f"Đã đánh dấu xong {cnt} mục")
        edit_telegram_html(
            dm_chat_id,
            msg_id,
            f"✅ Đã đánh dấu xử lý xong toàn bộ ({cnt} mục được tag). Khi nào có ai tag @Lephuongkhanh mới mình sẽ nhắc tiếp.",
        )
        return

    if data == "mentions_refresh":
        answer_callback_query(cb_id, "Đang tổng hợp lại...")
        handle_mention_digest(dm_chat_id, is_scheduled=False)
        return


def handle_mention_digest(
    target_dm_chat_id=None,
    is_scheduled=False,
    include_done_24h=False,
    reply_to_msg_id=None,
):
    """Aggregate @lephuongkhanh mentions across all groups into a natural, actionable reminder."""
    dm_chat_id = target_dm_chat_id or group_memory.get_owner_chat_id()
    if not dm_chat_id:
        return {"ok": False, "sent": False, "reason": "owner_chat_id_missing"}

    if include_done_24h:
        items = group_memory.get_mentions(status=None, since_hours=24.0)
    elif is_scheduled:
        # Remind pending items up to 4 cycles (8 hours) unless marked done or directly replied to
        items = group_memory.get_mentions(status="pending", max_reminded_count=4)
    else:
        items = group_memory.get_mentions(status="pending")

    if not items:
        if not is_scheduled:
            send_telegram_html(
                dm_chat_id,
                "Hiện chưa thấy có tin nhắn nào tag @Lephuongkhanh đang chờ xử lý cả.",
                reply_to_message_id=reply_to_msg_id,
                log_to_memory=False,
            )
        return {"ok": True, "sent": False, "pending_count": 0}

    if not is_scheduled:
        send_typing(dm_chat_id)

    # Enrich each mention with whether Khanh sent any message in that group AFTER the mention
    by_group_owner_ts = {}
    for it in items:
        cid = it.get("chat_id")
        if cid not in by_group_owner_ts:
            try:
                g_msgs = group_memory.get_group_messages(cid, limit=40)
                owner_msgs = [m for m in g_msgs if m.get("is_owner")]
                by_group_owner_ts[cid] = owner_msgs
            except Exception:
                by_group_owner_ts[cid] = []

    now_vn = datetime.datetime.now(group_memory.VN_TZ).strftime("%H:%M %d/%m")
    blocks = []
    new_count = 0
    for idx, it in enumerate(items, 1):
        rem_cnt = int(it.get("reminded_count", 0))
        if rem_cnt == 0:
            new_count += 1
        tag_state = "MỚI" if rem_cnt == 0 else f"ĐÃ NHẮC {rem_cnt} LẦN, CHƯA ĐÁNH DẤU XONG"
        if it.get("status") == "done":
            tag_state = "ĐÃ XỬ LÝ"

        cid = it.get("chat_id")
        later_owner = [
            f"[{m.get('t', '')}] {m.get('txt', '')[:120]}"
            for m in by_group_owner_ts.get(cid, [])
            if m.get("ts", 0) > it.get("ts", 0)
        ][-2:]

        lines = [
            f"#{idx} [{tag_state}] Group: {it.get('group_title')} | Lúc: {it.get('t')} | Người tag: {it.get('sender')}",
            f"Nội dung tag: {it.get('text')}",
        ]
        if it.get("vision"):
            lines.append(f"Ảnh đi kèm: {it['vision']}")
        if it.get("reply_ctx"):
            lines.append(f"Đang reply tin của: {it['reply_ctx']}")
        if it.get("surrounding"):
            lines.append("Ngữ cảnh 2-3 tin ngay trước đó:\n  " + "\n  ".join(it["surrounding"]))
        if later_owner:
            lines.append("Khanh đã nhắn thêm trong group sau đó:\n  " + "\n  ".join(later_owner))
        if it.get("link"):
            lines.append(f"Link tin nhắn: {it['link']}")
        blocks.append("\n".join(lines))

    system_ctx = (
        f"Bạn là trợ lý thân cận của Lê Phương Khanh (`@DMAIChat_Bot`). Hiện tại là {now_vn} (giờ VN).\n"
        f"{KHANH_PERSONA_PROMPT}\n"
        "NHIỆM VỤ: Tổng hợp các tin nhắn có tag `@lephuongkhanh` từ các group và nhắc những việc Khanh cần xử lý.\n"
        "CÁCH VIẾT BẮT BUỘC:\n"
        "- Viết thật tự nhiên như một người trợ lý/cộng sự nhắn tin nhắc việc trực tiếp cho Khanh — KHÔNG dùng form mẫu cứng nhắc, KHÔNG kẻ đường ngang `━━━━`, KHÔNG viết mục trống.\n"
        "- Mở đầu ngắn gọn 1 câu tự nhiên (VD: 'Trong 2 tiếng qua có 2 chỗ tag bạn cần xử lý:' hoặc 'Cập nhật nhanh các đầu việc đang tag bạn:').\n"
        "- Gom gọn theo từng đầu việc/nhóm: nêu rõ **Tên nhóm**, ai tag, họ đang cần bạn làm/chốt chính xác việc gì, deadline (nếu có). Nếu có `Link tin nhắn`, gắn gọn dạng `[xem tin](url)` ở cuối ý đó.\n"
        "- Ưu tiên việc gấp/mới lên trước. Nếu thấy dòng `Khanh đã nhắn thêm trong group sau đó` cho thấy Khanh đã trả lời xong việc đó rồi thì chỉ nhắc nhẹ 1 dòng hoặc ghi chú '(thấy bạn đã nhắn lại trong nhóm rồi)'.\n"
        "- Kết thật gọn, không rào đón."
    )

    user_prompt = (
        f"Tổng số mục tag @lephuongkhanh: {len(items)} (trong đó {new_count} mục mới).\n\n"
        + "\n\n---\n\n".join(blocks)
    )

    digest_md = call_ai(user_prompt, system_ctx, use_search=False) or _ai_unavailable_fallback()
    kb = {
        "inline_keyboard": [
            [
                {"text": "✅ Đã xử lý hết", "callback_data": "mentions_done_all"},
                {"text": "📂 Chọn group để rep", "callback_data": "grp_list"},
            ]
        ]
    }
    send_telegram_html(
        dm_chat_id,
        markdown_to_telegram_html(digest_md),
        reply_to_message_id=reply_to_msg_id,
        reply_markup=kb,
        log_to_memory=False,
    )

    if is_scheduled:
        pending_mids = [it["mid"] for it in items if it.get("status", "pending") == "pending"]
        group_memory.mark_mentions_reminded(pending_mids)

    return {"ok": True, "sent": True, "pending_count": len(items), "new_count": new_count}


# ── COMMAND & MESSAGE HANDLERS ────────────────────────────────────────────────
def handle_command(chat_id, text, msg_id, message=None):
    raw_cmd = text.split()[0].lower()
    cmd = raw_cmd.split("@")[0] if "@" in raw_cmd else raw_cmd
    arg = text.partition(" ")[2].strip()
    is_private = int(chat_id) > 0
    thread_id = (message or {}).get("message_thread_id")
    is_owner = group_memory.is_owner_user((message or {}).get("from"))

    if not is_owner and (is_private or not group_memory.is_open_group(chat_id)):
        return

    owner_only_cmds = {
        "/reply", "/rep", "/todo", "/mentions", "/tasks",
        "/groups", "/sendto", "/clear_group",
        "/zalo_groups", "/zalo_add", "/zalo_del", "/zalo_sync",
        "/mac", "/health", "/mac_clean", "/status", "/whoami",
    }
    if not is_owner and cmd in owner_only_cmds:
        return

    if cmd in ["/start", "/help"]:
        if not is_owner:
            help_text = (
                "🤖 <b>TRỢ LÝ AI VẬN HÀNH AHAMOVE</b> (<code>@DMAIChat_Bot</code>)\n"
                "• Tag <code>@DMAIChat_Bot &lt;câu hỏi&gt;</code>, gõ <code>/ask &lt;câu hỏi&gt;</code> hoặc <b>Reply</b> tin nhắn của bot (kèm ảnh bảng số liệu nếu có) để hỏi đáp &amp; phân tích theo ngữ cảnh nhóm.\n"
                "• <code>/deep &lt;câu hỏi&gt;</code> — Phân tích chuyên sâu nguyên nhân gốc rễ &amp; đề xuất hành động (Gemini 4 Thinking).\n"
                "• <code>/sum</code> (hoặc <code>/sum today</code>, <code>/sum 50</code>, <code>/sum &lt;chủ đề&gt;</code>) — Tóm tắt nhanh nội dung trao đổi trong nhóm.\n"
                "• <code>/rt [sgn|han|all] [exclude|wh|ghn]</code> | <code>/demand</code> | <code>/busy</code> | <code>/trend</code> — Tình hình vận hành Realtime (Supply &amp; Demand).\n"
                "• <code>/ops</code> | <code>/report</code> | <code>/kpi</code> | <code>/supply</code> | <code>/driver</code> — Xem báo cáo chỉ số vận hành live.\n"
                "• <code>/latest</code> | <code>/weekly</code> — Bản tin thị trường &amp; đối thủ."
            )
        else:
            help_text = (
                "🤖 <b>TRỢ LÝ CÁ NHÂN CỦA KHANH</b> (<code>@DMAIChat_Bot</code>)\n"
                "🔒 <i>Chế độ Owner-Only (ngoại trừ nhóm được mở quyền riêng): Bot lắng nghe ngầm mọi group nhưng CHỈ phản hồi khi chính bạn gọi.</i>\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "🧠 <b>1. Trợ lý Group Chat &amp; Suy luận chuyên sâu:</b>\n"
                "• <code>/deep &lt;câu hỏi&gt;</code> — Kích hoạt suy luận sâu <b>Gemini 4 Thinking</b> (phân tích chéo Supply–Demand, Segment, nguyên nhân gốc rễ &amp; hành động thực địa).\n"
                "• <code>/sum</code> | <code>/sum today</code> | <code>/sum 50</code> | <code>/sum 3h</code> | <code>/sum &lt;chủ đề&gt;</code> — Tóm tắt nội dung chat tự nhiên.\n"
                "• <code>/reply &lt;ý chính&gt;</code> (hoặc reply tin đồng nghiệp rồi gõ <code>@DMAIChat_Bot rep giúp ...</code>) — Phản hồi trực tiếp theo giọng văn của Khanh.\n"
                "• Tag <code>@DMAIChat_Bot &lt;câu hỏi&gt;</code> (hoặc reply ảnh chụp bảng số liệu) — Bot đọc ngữ cảnh chat + ảnh (Vision) + số liệu Ops để trả lời.\n\n"
                "🕵️ <b>2. Điều khiển bí mật qua Tin nhắn riêng (DM):</b>\n"
                "• <code>/todo</code> — Tổng hợp các việc đang tag <code>@Lephuongkhanh</code> (tự nhắc mỗi 2 tiếng).\n"
                "• <code>/groups</code> — Xem tất cả group bot đang theo dõi &amp; chọn group để tóm tắt / soạn nháp trả lời.\n"
                "• <code>/sendto &lt;tên group&gt; | &lt;nội dung&gt;</code> — Gửi nhanh tin nhắn vào group qua bot.\n\n"
                "📊 <b>3. Báo cáo Vận hành &amp; Thị trường Ahamove:</b>\n"
                "• <code>/rt [sgn|han|all] [exclude|wh|ghn]</code> — Tình hình Realtime hôm nay (Volume, Assigning, Sell Owner, Active, Open App, Busy Rate, Block giờ/10p, Capacity).\n"
                "• <code>/demand [sgn|han]</code> — Volume hôm nay, Đơn treo Assigning &amp; Sell Owner.\n"
                "• <code>/busy [sgn|han]</code> — Busy Rate tổng &amp; theo quận cũ (cảnh báo 🔴 &gt;91%).\n"
                "• <code>/trend [sgn|han]</code> — Xu hướng Volume &amp; Active theo Block giờ, Block 10p &amp; Capacity.\n"
                "• <code>/report</code> | <code>/ops</code> | <code>/ops refresh</code> — Báo cáo tổng hợp vận hành.\n"
                "• <code>/kpi</code> | <code>/supply</code> | <code>/driver</code> — Chi tiết từng nhóm chỉ số.\n"
                "• <code>/latest</code> | <code>/weekly</code> — Bản tin đối thủ (Grab, Be, XanhSM)."
            )
        send_telegram_html(chat_id, help_text, reply_to_message_id=msg_id, message_thread_id=thread_id, log_to_memory=False)
        return

    if cmd in ["/sum", "/summary", "/recap"]:
        if not is_private:
            g_title = ((message or {}).get("chat") or {}).get("title") or ""
            handle_summarize_group(
                target_chat_id=chat_id,
                reply_chat_id=chat_id,
                raw_arg=arg,
                reply_to_msg_id=msg_id,
                thread_id=thread_id,
                group_title=g_title,
                for_owner=is_owner,
            )
            return
        # In DM: try matching group in arg or use active_dm_group
        matched = group_memory.find_group_by_query(arg) if arg else None
        target_cid = matched["chat_id"] if matched else group_memory.get_active_dm_group()
        if not target_cid:
            handle_groups_menu(chat_id, reply_to_msg_id=msg_id)
            return
        # Strip matched group title from arg so remaining words act as time/topic filter
        rem_arg = arg
        if matched and matched.get("title"):
            rem_arg = re.sub(re.escape(matched["title"]), "", arg, flags=re.IGNORECASE).strip(" :-|")
        handle_summarize_group(target_cid, chat_id, raw_arg=rem_arg, reply_to_msg_id=msg_id)
        return

    if cmd in ["/reply", "/rep"]:
        if not is_private:
            g_title = ((message or {}).get("chat") or {}).get("title") or ""
            target_msg = (message or {}).get("reply_to_message")
            handle_reply_as_owner(
                target_chat_id=chat_id,
                reply_chat_id=chat_id,
                instruction=arg,
                reply_to_msg_id=msg_id,
                target_message_obj=target_msg,
                send_directly=True,
                thread_id=thread_id,
                group_title=g_title,
            )
            return
        # In DM: draft reply for matched or pinned group
        matched = group_memory.find_group_by_query(arg) if arg else None
        target_cid = matched["chat_id"] if matched else group_memory.get_active_dm_group()
        if not target_cid:
            send_telegram_html(
                chat_id,
                "💡 Hãy gõ <code>/groups</code> chọn group trước, hoặc gõ <code>/reply &lt;tên group&gt; | &lt;ý chính&gt;</code>.",
                reply_to_message_id=msg_id,
                log_to_memory=False,
            )
            return
        instruction = arg.split("|", 1)[1].strip() if "|" in arg else arg
        handle_reply_as_owner(
            target_chat_id=target_cid,
            reply_chat_id=chat_id,
            instruction=instruction,
            reply_to_msg_id=msg_id,
            send_directly=False,
        )
        return

    if cmd == "/zalo":
        handle_zalo_command(chat_id, arg, msg_id, message=message, is_owner=is_owner)
        return

    if cmd == "/zalo_groups" and is_owner:
        groups = zalo_adapter.list_zalo_groups()
        mode = zalo_adapter.get_adapter_mode()
        if not groups:
            send_telegram_html(
                chat_id,
                f"📡 <b>Cổng Zalo hiện tại:</b> <code>{mode}</code>\n"
                "Chưa có nhóm Zalo nào được đăng ký.\n"
                "• Thêm nhanh: <code>/zalo_add sgn | &lt;group_id&gt; | Cộng đồng Tài xế SGN</code>\n"
                "• Hoặc đồng bộ từ Bridge: <code>/zalo_sync</code>",
                reply_to_message_id=msg_id,
                log_to_memory=False,
            )
            return
        lines = [f"📡 <b>DANH SÁCH NHÓM ZALO ĐÍCH</b> (<code>mode: {mode}</code>)"]
        for g in groups.values():
            lines.append(
                f"• <code>{_html.escape(g['alias'])}</code> — <b>{_html.escape(g['name'])}</b> "
                f"(ID: <code>{_html.escape(g['group_id'])}</code>)"
            )
        send_telegram_html(chat_id, "\n".join(lines), reply_to_message_id=msg_id, log_to_memory=False)
        return

    if cmd == "/zalo_add" and is_owner:
        parts = [p.strip() for p in arg.split("|")]
        if len(parts) < 2 or not parts[0] or not parts[1]:
            send_telegram_html(
                chat_id,
                "💡 Cú pháp: <code>/zalo_add &lt;alias&gt; | &lt;group_id hoặc link zalo.me/g/...&gt; | &lt;tên hiển thị&gt;</code>\n"
                "Ví dụ: <code>/zalo_add sgn | https://zalo.me/g/abcxyz | Tài xế SGN</code>",
                reply_to_message_id=msg_id,
                log_to_memory=False,
            )
            return
        alias = parts[0]
        gid = parts[1]
        gname = parts[2] if len(parts) >= 3 and parts[2] else ""

        if "zalo.me/" in gid.lower():
            send_typing(chat_id, message_thread_id=thread_id)
            ok, info = zalo_adapter.resolve_zalo_link_from_bridge(gid)
            if not ok or not isinstance(info, dict):
                send_telegram_html(
                    chat_id,
                    f"⚠️ Không lấy được Group ID từ link: <code>{_html.escape(str(info))}</code>",
                    reply_to_message_id=msg_id,
                    log_to_memory=False,
                )
                return
            gid = str(info["groupId"])
            if not gname:
                gname = str(info.get("name") or alias.upper())

        if not gname:
            gname = alias.upper()
        item = zalo_adapter.upsert_zalo_group(alias, gid, gname)
        send_telegram_html(
            chat_id,
            f"✅ Đã lưu nhóm Zalo <code>{_html.escape(item['alias'])}</code> → <b>{_html.escape(item['name'])}</b> (<code>{_html.escape(item['group_id'])}</code>).",
            reply_to_message_id=msg_id,
            log_to_memory=False,
        )
        return

    if cmd == "/zalo_del" and is_owner:
        if not arg:
            send_telegram_html(chat_id, "💡 Cú pháp: <code>/zalo_del &lt;alias&gt;</code>", reply_to_message_id=msg_id, log_to_memory=False)
            return
        ok = zalo_adapter.delete_zalo_group(arg)
        send_telegram_html(
            chat_id,
            f"🗑️ Đã xóa nhóm Zalo <code>{_html.escape(arg)}</code>." if ok else f"⚠️ Không tìm thấy alias <code>{_html.escape(arg)}</code>.",
            reply_to_message_id=msg_id,
            log_to_memory=False,
        )
        return

    if cmd == "/zalo_sync" and is_owner:
        send_typing(chat_id, message_thread_id=thread_id)
        ok, payload = zalo_adapter.sync_groups_from_bridge()
        if not ok:
            send_telegram_html(
                chat_id,
                f"⚠️ {_html.escape(str(payload))}",
                reply_to_message_id=msg_id,
                log_to_memory=False,
            )
            return
        if not payload:
            send_telegram_html(chat_id, "📭 Bridge chưa thấy nhóm Zalo nào.", reply_to_message_id=msg_id, log_to_memory=False)
            return
        lines = ["🔄 <b>CÁC NHÓM ZALO TRÊN BRIDGE:</b>\nDùng <code>/zalo_add alias | group_id | tên</code> để đăng ký gửi:"]
        for g in payload[:25]:
            pending_tag = " <i>(Chờ bấm Tham gia)</i>" if g.get("pendingInvite") else ""
            lines.append(
                f"• <b>{_html.escape(str(g.get('name', 'Group')))}</b>{pending_tag} — ID: <code>{_html.escape(str(g.get('id', '')))}</code>"
            )
        lines.append("\n💡 <i>Mẹo: Nếu là Cộng đồng/nhóm mới chưa hiện, chỉ cần dán thẳng link mời vào:</i> <code>/zalo_add DE | https://zalo.me/g/... | Nhóm DE</code>")
        send_telegram_html(chat_id, "\n".join(lines), reply_to_message_id=msg_id, log_to_memory=False)
        return

    if cmd in ["/todo", "/mentions", "/tasks"]:
        arg_low = arg.lower()
        target_dm = chat_id if is_private else (group_memory.get_owner_chat_id() or chat_id)
        if arg_low in ("clear", "done", "xong", "clear all"):
            cnt = group_memory.mark_mentions_done(None)
            send_telegram_html(
                target_dm,
                f"✅ Đã đánh dấu xong toàn bộ {cnt} mục tag @Lephuongkhanh.",
                reply_to_message_id=msg_id if is_private else None,
                log_to_memory=False,
            )
            return
        include_all = arg_low in ("all", "24h", "history", "tat ca", "tất cả")
        handle_mention_digest(
            target_dm_chat_id=target_dm,
            is_scheduled=False,
            include_done_24h=include_all,
            reply_to_msg_id=msg_id if is_private else None,
        )
        return

    if cmd == "/groups":
        if not is_private:
            # Keep group list private: send it to Owner's DM!
            owner_dm = group_memory.get_owner_chat_id()
            if owner_dm:
                handle_groups_menu(owner_dm)
            return
        handle_groups_menu(chat_id, reply_to_msg_id=msg_id)
        return

    if cmd == "/clear_group" and is_private:
        group_memory.set_active_dm_group(None)
        send_telegram_html(chat_id, "🧹 Đã bỏ ghim group trong DM.", reply_to_message_id=msg_id, log_to_memory=False)
        return

    if cmd == "/sendto" and is_private:
        if "|" not in arg:
            send_telegram_html(
                chat_id,
                "💡 Cú pháp: <code>/sendto &lt;tên group&gt; | &lt;nội dung gửi&gt;</code>",
                reply_to_message_id=msg_id,
                log_to_memory=False,
            )
            return
        g_query, content = [p.strip() for p in arg.split("|", 1)]
        matched = group_memory.find_group_by_query(g_query)
        if not matched:
            send_telegram_html(
                chat_id,
                f"⚠️ Không tìm thấy group khớp với <code>{_html.escape(g_query)}</code>. Gõ <code>/groups</code> để xem danh sách.",
                reply_to_message_id=msg_id,
                log_to_memory=False,
            )
            return
        res = send_telegram_html(
            matched["chat_id"],
            markdown_to_telegram_html(content),
            log_to_memory=True,
            as_owner_proxy=True,
        )
        if res and res.get("ok"):
            send_telegram_html(
                chat_id,
                f"✅ Đã gửi vào group <b>{_html.escape(matched['title'])}</b>.",
                reply_to_message_id=msg_id,
                log_to_memory=False,
            )
        else:
            send_telegram_html(chat_id, "⚠️ Gửi thất bại — kiểm tra lại quyền gửi tin của bot trong group.", reply_to_message_id=msg_id)
        return

    if cmd == "/whoami":
        u = (message or {}).get("from") or {}
        send_telegram_html(
            chat_id,
            f"👤 <b>User ID:</b> <code>{u.get('id')}</code>\n"
            f"• <b>Username:</b> <code>@{u.get('username', '')}</code>\n"
            f"• <b>Owner verified:</b> <code>{group_memory.is_owner_user(u)}</code>\n"
            f"• <b>Chat ID:</b> <code>{chat_id}</code>",
            reply_to_message_id=msg_id,
            log_to_memory=False,
        )
        return

    if cmd == "/chatid":
        send_telegram_msg(chat_id, f"🆔 *Chat ID của hội thoại này:* `{chat_id}`", reply_to_message_id=msg_id, log_to_memory=False)
        return

    if cmd in ["/mac", "/health"]:
        send_telegram_msg(chat_id, "⏳ _Đang quét thông số sức khỏe máy Mac (Chế độ Chỉ Đọc an toàn)..._", reply_to_message_id=msg_id, log_to_memory=False)
        try:
            import subprocess
            uptime_out = subprocess.getoutput("uptime").strip()
            swap_out = subprocess.getoutput("sysctl vm.swapusage").strip()
            df_out = subprocess.getoutput("df -h / | tail -n 1").split()
            disk_avail = df_out[3] if len(df_out) > 3 else "N/A"
            disk_cap = df_out[4] if len(df_out) > 4 else "N/A"
            top_mem = subprocess.getoutput("top -l 1 -o mem -n 6 -stats pid,command,cpu,mem,cmprs | tail -n 7").strip()
            msg = (
                "🩺 *CHẨN ĐOÁN SỨC KHỎE MACOS TỨC THÌ*\n"
                f"• *Uptime & Load:* `{uptime_out}`\n"
                f"• *Swap Memory:* `{swap_out}`\n"
                f"• *Ổ cứng SSD trống:* `{disk_avail}` (Đã dùng `{disk_cap}`)\n\n"
                f"📊 *Top tiến trình tiêu thụ RAM/Swap:*\n```\n{top_mem}\n```\n"
                "💡 _Gõ `/mac_clean` nếu bạn muốn dọn Cache rác an toàn mà không đóng ứng dụng đang làm việc._"
            )
            send_telegram_msg(chat_id, msg, reply_to_message_id=msg_id, log_to_memory=False)
        except Exception as e:
            send_telegram_msg(chat_id, f"⚠️ Không thể quét thông số: `{e}`", reply_to_message_id=msg_id, log_to_memory=False)
        return

    if cmd == "/mac_clean":
        try:
            import subprocess
            subprocess.run(
                "rm -rf ~/.npm/_npx/* ~/.npm/_cacache/* ~/Library/Caches/com.vng.zalo.ShipIt/* "
                "~/Library/Caches/pip/* ~/Library/Caches/Homebrew/* 2>/dev/null || true",
                shell=True,
                timeout=20,
            )
            df_out = subprocess.getoutput("df -h / | tail -n 1").split()
            disk_avail = df_out[3] if len(df_out) > 3 else "N/A"
            swap_out = subprocess.getoutput("sysctl vm.swapusage").strip()
            send_telegram_msg(
                chat_id,
                "✅ *Đã dọn dẹp Cache rác an toàn!*\n"
                f"• *Ổ cứng SSD trống hiện tại:* `{disk_avail}`\n"
                f"• *Swap hiện tại:* `{swap_out}`\n"
                "🛡️ _Toàn bộ cửa sổ làm việc và tài liệu của bạn được giữ nguyên._",
                reply_to_message_id=msg_id,
                log_to_memory=False,
            )
        except Exception as e:
            send_telegram_msg(chat_id, f"⚠️ Lỗi khi dọn cache: `{e}`", reply_to_message_id=msg_id, log_to_memory=False)
        return

    if cmd == "/latest":
        md_file, html_file = get_latest_report("*-report.md")
        if not md_file:
            send_telegram_msg(chat_id, "⚠️ Hiện chưa có báo cáo giám sát ngày nào trong hệ thống.", reply_to_message_id=msg_id, log_to_memory=False)
            return
        summary, title = parse_summary(md_file)
        out = f"🔔 *BÁO CÁO MỚI NHẤT: {title}*\n\n"
        if summary:
            out += f"📊 *Tóm tắt thực thi:*\n{summary}\n\n"
        out += "📎 _Báo cáo chi tiết dạng HTML được đính kèm bên dưới._"
        send_telegram_msg(chat_id, out, reply_to_message_id=msg_id, log_to_memory=False)
        if html_file:
            send_telegram_doc(chat_id, html_file, reply_to_message_id=msg_id)
        return

    if cmd == "/weekly":
        md_file, html_file = get_latest_report("*-weekly-market-brief.md")
        if not md_file:
            send_telegram_msg(chat_id, "⚠️ Hiện chưa có bản tin đầu tuần nào trong hệ thống.", reply_to_message_id=msg_id, log_to_memory=False)
            return
        summary, title = parse_summary(md_file)
        out = f"📰 *BẢN TIN ĐẦU TUẦN: {title}*\n\n"
        if summary:
            out += f"📊 *Tóm tắt thực thi:*\n{summary}\n\n"
        out += "📎 _Bản tin chi tiết dạng HTML được đính kèm bên dưới._"
        send_telegram_msg(chat_id, out, reply_to_message_id=msg_id, log_to_memory=False)
        if html_file:
            send_telegram_doc(chat_id, html_file, reply_to_message_id=msg_id)
        return

    if cmd == "/status":
        groups = group_memory.list_groups(active_only=True)
        now_str = datetime.datetime.now(group_memory.VN_TZ).strftime("%Y-%m-%d %H:%M:%S")
        gist_ok = "✅ Kết nối Secret Gist" if group_memory._gist_configured() else "⚠️ Local fallback"
        runtime_lbl = "Oracle VPS 24/7 (Stateful)" if os.path.isdir("/data") else "Cloud 24/7"
        providers = []
        if GEMINI_API_KEY:
            providers.append("Gemini 4/3 Thinking")
        if GROQ_API_KEY:
            providers.append("Groq Free")
        if OPENROUTER_API_KEY:
            providers.append("OpenRouter Free")
        if OPENAI_API_KEY:
            providers.append("OpenAI")
        ai_lbl = " → ".join(providers) if providers else "Chưa cấu hình"
        status_text = (
            "💻 <b>Trạng thái Trợ lý @DMAIChat_Bot:</b>\n\n"
            f"• <b>Hạ tầng:</b> <code>{runtime_lbl}</code>\n"
            f"• <b>AI Engine ($0):</b> <code>{ai_lbl}</code> (Last: <code>{_html.escape(_LAST_AI_MODEL)}</code>)\n"
            f"• <b>Bộ nhớ Group:</b> {gist_ok} (đang theo dõi <code>{len(groups)}</code> group)\n"
            f"• <b>Thời gian (VN):</b> <code>{now_str}</code>"
        )
        send_telegram_html(chat_id, status_text, reply_to_message_id=msg_id, log_to_memory=False)
        return


def _strip_bot_mention(text):
    cleaned = re.sub(r"@dmaichat_bot\b", "", text or "", flags=re.IGNORECASE)
    cleaned = re.sub(r"^\s*(?:bot\s+[oơ]i|trợ\s+lý\s+[oơ]i|tro\s+ly\s+oi)[:,!\s]*", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip(" ,:-")


def _detect_intent(text):
    low = (text or "").lower()
    reply_triggers = (
        "trả lời thay", "tra loi thay", "phản hồi thay", "phan hoi thay",
        "rep thay", "rep giúp", "rep giup", "trả lời giúp", "tra loi giup",
        "phản hồi giúp", "phan hoi giup", "reply thay", "reply giúp", "reply giup",
        "nhắn thay", "nhan thay", "nói thay", "noi thay",
        "soạn trả lời", "soan tra loi", "soạn câu trả lời", "soan cau tra loi",
        "soạn tin nhắn", "soan tin nhan", "viết trả lời", "viet tra loi",
        "soạn nháp", "soan nhap",
    )
    if any(k in low for k in reply_triggers):
        return "reply_as_owner"

    sum_triggers = (
        "tóm tắt", "tom tat", "recap", "summary", "tổng hợp chat", "tong hop chat",
        "tổng hợp lại", "tong hop lai", "nãy giờ nói gì", "nay gio noi gi",
        "hôm nay bàn gì", "hom nay ban gi", "nhóm đang bàn gì", "nhom dang ban gi",
        "group đang bàn gì", "group dang ban gi", "mọi người nói gì", "moi nguoi noi gi",
        "có gì mới trong nhóm", "co gi moi trong nhom", "có gì mới trong group",
    )
    if any(k in low for k in sum_triggers):
        return "summarize"

    return "qa"


def _extract_sum_arg_from_natural(text):
    low = (text or "").lower()
    if any(k in low for k in ("hôm nay", "hom nay", "today")):
        return "today"
    m_hr = re.search(r"(\d+)\s*(?:h|giờ|gio|tiếng|tieng)", low)
    if m_hr:
        return f"{m_hr.group(1)}h"
    m_cnt = re.search(r"(\d+)\s*(?:tin|message|msg)", low)
    if m_cnt:
        return m_cnt.group(1)
    # Check if there is a specific topic after "về" / "vụ" / "chủ đề"
    m_topic = re.search(r"(?:về|vụ|chủ đề|topic)\s+(.+)$", text, flags=re.IGNORECASE)
    if m_topic:
        return m_topic.group(1).strip(" ?.")
    return ""


def handle_natural_message(chat_id, text, msg_id, message):
    is_private = int(chat_id) > 0
    sender = (message or {}).get("from")
    is_owner = group_memory.is_owner_user(sender)
    is_open_grp = (not is_private) and group_memory.is_open_group(chat_id)

    # STRICT ACCESS GATE: Owner everywhere; non-owner ONLY inside explicitly whitelisted OPEN_GROUP_IDS
    if not is_owner and not is_open_grp:
        return

    thread_id = (message or {}).get("message_thread_id")
    force_deep = "[deep_mode]" in (text or "").lower()
    if force_deep:
        text = re.sub(r"\[deep_mode\]", "", text or "", flags=re.IGNORECASE).strip()

    if not is_private:
        # In Group: only respond when explicitly called (@DMAIChat_Bot / bot ơi) or directly replied to
        is_reply_to_bot = False
        reply_to = (message or {}).get("reply_to_message")
        if reply_to:
            reply_from = reply_to.get("from", {})
            if reply_from.get("is_bot") and (reply_from.get("username") or "").lower() == "dmaichat_bot":
                is_reply_to_bot = True

        text_lower = (text or "").lower()
        mentioned = (
            "@dmaichat_bot" in text_lower
            or bool(re.search(r"\bbot\s+[oơ]i\b", text_lower))
            or bool(re.search(r"\b(?:trợ\s+lý|tro\s+ly)\s+[oơ]i\b", text_lower))
        )
        if not is_reply_to_bot and not mentioned:
            return

        clean_query = _strip_bot_mention(text)
        intent = _detect_intent(clean_query)
        g_title = ((message or {}).get("chat") or {}).get("title") or ""

        if intent == "summarize":
            sum_arg = _extract_sum_arg_from_natural(clean_query)
            handle_summarize_group(
                target_chat_id=chat_id,
                reply_chat_id=chat_id,
                raw_arg=sum_arg,
                reply_to_msg_id=msg_id,
                thread_id=thread_id,
                group_title=g_title,
                for_owner=is_owner,
            )
            return

        # Proxy "reply as Khanh" is STRICTLY Owner-only even in open groups
        if intent == "reply_as_owner" and is_owner:
            colleague_msg = reply_to if (reply_to and not is_reply_to_bot) else None
            handle_reply_as_owner(
                target_chat_id=chat_id,
                reply_chat_id=chat_id,
                instruction=clean_query,
                reply_to_msg_id=msg_id,
                target_message_obj=colleague_msg,
                send_directly=True,
                thread_id=thread_id,
                group_title=g_title,
            )
            return

        # Contextual Q&A inside the group (with group memory + optional deep Vision + Ops data)
        send_typing(chat_id, message_thread_id=thread_id)
        msgs = group_memory.get_group_messages(chat_id, limit=80, thread_id=thread_id)
        transcript = group_memory.format_transcript(msgs, max_chars=18000)
        inline_images = _extract_inline_images_from_message(message)

        replied_block = ""
        if reply_to:
            r_u = group_memory._format_sender(reply_to.get("from"))
            r_txt = (reply_to.get("text") or reply_to.get("caption") or "").strip()
            replied_block = f"\n### TIN NHẮN ĐANG ĐƯỢC REPLY:\n[{r_u}]: {r_txt or '[ảnh/media]'}\n"

        combined_signal = f"{clean_query} {replied_block}"
        wait_msg_id = None
        if _should_load_realtime_metrics(combined_signal):
            try:
                import realtime_metrics as _rm
                if _rm.needs_wait_notice(combined_signal):
                    wait_msg_id = send_realtime_wait_notice(chat_id, reply_to_message_id=msg_id, message_thread_id=thread_id)
            except Exception:
                pass
        context = get_system_context(combined_signal, include_ops_if_relevant=True, include_intel_if_relevant=True)
        etiquette = _get_group_etiquette(chat_id)

        if is_owner:
            asker_instruction = (
                "Hãy trả lời tự nhiên, trực diện câu hỏi/yêu cầu của anh Khanh dựa trên ngữ cảnh group ở trên "
                "(kèm ảnh đính kèm và dữ liệu Ops nếu có)."
            )
        else:
            asker_label = group_memory._format_sender(sender)
            asker_instruction = (
                f"Người đang hỏi bạn là thành viên trong nhóm: **{asker_label}** (KHÔNG phải Khanh). "
                "Hãy đóng vai trợ lý AI phân tích vận hành & Supply của team Ahamove (`@DMAIChat_Bot`), "
                "trả lời tự nhiên, lễ phép, súc tích và hữu ích dựa trên ngữ cảnh group ở trên (kèm ảnh & dữ liệu Ops nếu có). "
                "Tuyệt đối không giả danh Khanh và không tiết lộ thông tin riêng tư từ các nhóm khác."
            )

        context += (
            f"{etiquette}"
            f"### NGỮ CẢNH CHAT HIỆN TẠI CỦA GROUP '{g_title}' ({len(msgs)} tin gần nhất):\n"
            f"{transcript}\n"
            f"{replied_block}\n"
            f"{asker_instruction}"
        )

        use_search = (
            ("DỮ LIỆU OPS ĐA CHIỀU" not in context)
            and ("DỮ LIỆU VẬN HÀNH REALTIME" not in context)
            and (not inline_images)
            and _should_use_web_search(clean_query or text)
        )
        reply_text = call_ai(
            clean_query or text,
            context,
            use_search=use_search,
            inline_images=inline_images or None,
            deep_mode=True if force_deep else None,
        )
        reply_text = reply_text or _ai_unavailable_fallback()
        deliver_after_wait(
            chat_id,
            wait_msg_id,
            markdown_to_telegram_html(reply_text),
            reply_to_message_id=msg_id,
            message_thread_id=thread_id,
            log_to_memory=True,
        )
        return

    # ── PRIVATE DM (OWNER SECRET CONTROL CENTER) ──────────────────────────────
    clean_text = _strip_bot_mention(text) if "@dmaichat_bot" in (text or "").lower() else (text or "").strip()
    clean_low = clean_text.lower()

    # Check if Owner is asking about @lephuongkhanh mentions / pending to-dos across groups
    mention_queries = (
        "ai tag tôi", "ai tag mình", "ai nhắc tôi", "ai nhac toi",
        "việc cần làm", "viec can lam", "đầu việc", "dau viec",
        "todo", "to-do", "mentions", "tag @lephuongkhanh", "có ai tìm tôi", "co ai tim toi",
    )
    if any(k in clean_low for k in mention_queries) and not group_memory.find_group_by_query(clean_text):
        include_all = any(k in clean_low for k in ("hôm nay", "hom nay", "24h", "tất cả", "tat ca", "all"))
        handle_mention_digest(chat_id, is_scheduled=False, include_done_24h=include_all, reply_to_msg_id=msg_id)
        return

    intent = _detect_intent(clean_text)
    matched_group = group_memory.find_group_by_query(clean_text)
    active_gid = group_memory.get_active_dm_group()
    target_gid = matched_group["chat_id"] if matched_group else active_gid

    # Check if DM message is clearly about a group
    group_ref_words = ("group", "nhóm", "nhom", "mọi người", "moi nguoi", "team", "nãy giờ", "nay gio")
    mentions_group = bool(matched_group) or any(w in clean_text.lower() for w in group_ref_words)

    if intent == "summarize" and target_gid:
        sum_arg = _extract_sum_arg_from_natural(clean_text)
        handle_summarize_group(target_gid, chat_id, raw_arg=sum_arg, reply_to_msg_id=msg_id)
        return

    if intent == "reply_as_owner":
        if not target_gid:
            send_telegram_html(
                chat_id,
                "🎯 Bạn muốn soạn trả lời cho group nào? Bấm chọn bên dưới nhé:",
                reply_to_message_id=msg_id,
                log_to_memory=False,
            )
            handle_groups_menu(chat_id)
            return
        handle_reply_as_owner(
            target_chat_id=target_gid,
            reply_chat_id=chat_id,
            instruction=clean_text,
            reply_to_msg_id=msg_id,
            send_directly=False,
        )
        return

    if intent == "summarize" and not target_gid:
        send_telegram_html(
            chat_id,
            "📋 Chọn group bạn muốn tóm tắt bên dưới:",
            reply_to_message_id=msg_id,
            log_to_memory=False,
        )
        handle_groups_menu(chat_id)
        return

    # DM Q&A (inject group transcript if referencing a group or pinned group + group context cue)
    send_typing(chat_id)
    wait_msg_id = None
    if _should_load_realtime_metrics(clean_text):
        try:
            import realtime_metrics as _rm
            if _rm.needs_wait_notice(clean_text):
                wait_msg_id = send_realtime_wait_notice(chat_id, reply_to_message_id=msg_id)
        except Exception:
            pass
    inline_images = _extract_inline_images_from_message(message)
    context = get_system_context(clean_text, include_ops_if_relevant=True, include_intel_if_relevant=True)

    if target_gid and (mentions_group or matched_group):
        meta = group_memory.get_group_meta(target_gid) or {}
        g_title = meta.get("title") or f"Group {target_gid}"
        msgs = group_memory.get_group_messages(target_gid, limit=100)
        transcript = group_memory.format_transcript(msgs, max_chars=20000)
        context += (
            f"\n### NGỮ CẢNH CHAT CỦA GROUP '{g_title}' ({len(msgs)} tin gần nhất):\n"
            f"{transcript}\n"
        )

    use_search = (
        ("DỮ LIỆU OPS ĐA CHIỀU" not in context)
        and ("DỮ LIỆU VẬN HÀNH REALTIME" not in context)
        and (not inline_images)
        and (not mentions_group)
        and _should_use_web_search(clean_text)
    )
    reply_text = call_ai(
        clean_text,
        context,
        use_search=use_search,
        inline_images=inline_images or None,
        deep_mode=True if force_deep else None,
    )
    reply_text = reply_text or _ai_unavailable_fallback()
    deliver_after_wait(chat_id, wait_msg_id, markdown_to_telegram_html(reply_text), reply_to_message_id=msg_id, log_to_memory=False)


# ── COMMAND REGISTRATION & LOCAL POLLING FALLBACK ─────────────────────────────
OWNER_GROUP_COMMANDS = [
    {"command": "deep", "description": "Phân tích sâu nguyên nhân gốc rễ & đề xuất (Gemini 4 Thinking)"},
    {"command": "sum", "description": "Tóm tắt nội dung chat group (/sum today | 50 | 3h | chủ đề)"},
    {"command": "reply", "description": "Phản hồi thay Khanh theo ngữ cảnh group (/reply <ý chính>)"},
    {"command": "zalo", "description": "Soạn & duyệt gửi thông báo/ảnh sang Zalo Tài xế"},
    {"command": "todo", "description": "Tổng hợp các việc đang tag @Lephuongkhanh (gửi về DM)"},
    {"command": "rt", "description": "Tình hình vận hành Realtime (/rt sgn | han | all | exclude)"},
    {"command": "demand", "description": "Volume hôm nay, Đơn treo Assigning & Sell Owner (/demand sgn | han)"},
    {"command": "busy", "description": "Busy Rate chung & theo quận cũ (/busy sgn | han)"},
    {"command": "trend", "description": "Xu hướng Volume & Active Block giờ, 10p & Capacity (/trend sgn | han)"},
    {"command": "ops", "description": "Báo cáo tổng hợp điều hành (/ops refresh)"},
    {"command": "report", "description": "Báo cáo vận hành tổng hợp"},
    {"command": "kpi", "description": "Chi tiết Đơn hàng, AR & FR"},
    {"command": "supply", "description": "Chi tiết Nguồn cung Tài xế"},
    {"command": "driver", "description": "Chi tiết Thu nhập, EPH, PPH, AA, LCD"},
    {"command": "ask", "description": "Hỏi AI Analyst kèm ngữ cảnh group"},
    {"command": "latest", "description": "Báo cáo đối thủ mới nhất trong ngày"},
    {"command": "weekly", "description": "Bản tin thị trường đầu tuần"},
    {"command": "status", "description": "Trạng thái bot & bộ nhớ"},
    {"command": "help", "description": "Hướng dẫn sử dụng"},
]


OPEN_GROUP_COMMANDS = [
    {"command": "deep", "description": "Phân tích chuyên sâu Supply–Demand & gốc rễ (Gemini 4 Thinking)"},
    {"command": "ask", "description": "Hỏi AI Analyst kèm ngữ cảnh nhóm & số liệu Ops"},
    {"command": "zalo", "description": "Soạn nháp thông báo/ảnh gửi sang Zalo (chờ anh Khanh duyệt)"},
    {"command": "sum", "description": "Tóm tắt nội dung trao đổi trong nhóm (/sum today | 50)"},
    {"command": "rt", "description": "Tình hình vận hành Realtime (/rt sgn | han | all | exclude)"},
    {"command": "demand", "description": "Volume hôm nay, Đơn treo Assigning & Sell Owner (/demand sgn | han)"},
    {"command": "busy", "description": "Busy Rate chung & theo quận cũ (/busy sgn | han)"},
    {"command": "trend", "description": "Xu hướng Volume & Active Block giờ, 10p & Capacity (/trend sgn | han)"},
    {"command": "ops", "description": "Báo cáo tổng hợp điều hành (/ops refresh)"},
    {"command": "report", "description": "Báo cáo vận hành tổng hợp"},
    {"command": "kpi", "description": "Chi tiết Đơn hàng, AR & FR"},
    {"command": "supply", "description": "Chi tiết Nguồn cung Tài xế"},
    {"command": "driver", "description": "Chi tiết Thu nhập, EPH, PPH, AA, LCD"},
    {"command": "latest", "description": "Báo cáo đối thủ mới nhất trong ngày"},
    {"command": "weekly", "description": "Bản tin thị trường đầu tuần"},
    {"command": "help", "description": "Hướng dẫn sử dụng bot trong nhóm"},
]


def register_open_group_commands(group_chat_id):
    """Register safe team commands for all members inside an explicitly whitelisted open group."""
    if not group_chat_id or int(group_chat_id) >= 0:
        return
    scope = {"type": "chat", "chat_id": int(group_chat_id)}
    for lang in ("", "vi", "en"):
        payload = {"commands": OPEN_GROUP_COMMANDS, "scope": scope}
        if lang:
            payload["language_code"] = lang
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{TOKEN}/setMyCommands",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req, timeout=8)
        except Exception as e:
            print(f"⚠️ Warning setting open group commands for {group_chat_id}: {e}")


def register_owner_group_commands(group_chat_id):
    """Register slash command menu inside a specific group STRICTLY visible only to Owner."""
    owner_id = group_memory.get_owner_chat_id()
    if not owner_id or not group_chat_id or int(group_chat_id) >= 0:
        return
    scope = {"type": "chat_member", "chat_id": int(group_chat_id), "user_id": int(owner_id)}
    for lang in ("", "vi", "en"):
        payload = {"commands": OWNER_GROUP_COMMANDS, "scope": scope}
        if lang:
            payload["language_code"] = lang
        req = urllib.request.Request(
            f"https://api.telegram.org/bot{TOKEN}/setMyCommands",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req, timeout=8)
        except Exception as e:
            print(f"⚠️ Warning setting owner group commands for {group_chat_id}: {e}")


def register_bot_commands():
    """Clear ALL public/group command menus so strangers see nothing; register menu ONLY in Owner's private DM."""
    commands = [
        {"command": "deep", "description": "Phân tích sâu nguyên nhân gốc rễ & đề xuất (Gemini 4 Thinking)"},
        {"command": "todo", "description": "Tổng hợp việc cần làm từ các tin tag @Lephuongkhanh (/todo clear)"},
        {"command": "zalo", "description": "Soạn & duyệt gửi thông báo/ảnh sang Zalo Tài xế"},
        {"command": "zalo_groups", "description": "Xem danh sách nhóm Zalo đích & chế độ cổng gửi"},
        {"command": "zalo_add", "description": "Đăng ký nhóm Zalo (/zalo_add alias | id | tên)"},
        {"command": "groups", "description": "Danh sách group đang theo dõi & điều khiển bí mật"},
        {"command": "sum", "description": "Tóm tắt nội dung chat group (/sum today | 50 | 3h | chủ đề)"},
        {"command": "reply", "description": "Soạn / phản hồi thay Khanh theo ngữ cảnh group"},
        {"command": "sendto", "description": "Gửi tin vào group (/sendto <tên group> | <nội dung>)"},
        {"command": "report", "description": "Báo cáo vận hành tổng hợp + Insights chéo"},
        {"command": "rt", "description": "Tình hình vận hành Realtime (/rt sgn | han | all | exclude)"},
        {"command": "demand", "description": "Volume hôm nay, Đơn treo Assigning & Sell Owner"},
        {"command": "busy", "description": "Busy Rate chung & theo quận cũ (/busy sgn | han, cảnh báo >91%)"},
        {"command": "trend", "description": "Xu hướng Volume & Active Block giờ, 10p & Capacity (/trend sgn | han)"},
        {"command": "ops", "description": "Báo cáo tổng hợp điều hành (/ops refresh để đồng bộ mới)"},
        {"command": "kpi", "description": "Chi tiết Đơn hàng, AR & FR theo dịch vụ"},
        {"command": "supply", "description": "Chi tiết Nguồn cung Tài xế theo Segment"},
        {"command": "driver", "description": "Chi tiết Thu nhập, EPH, PPH, AA, LCD, CR"},
        {"command": "ask", "description": "Hỏi chuyên sâu AI Analyst kèm ngữ cảnh group"},
        {"command": "latest", "description": "Xem báo cáo giám sát đối thủ mới nhất trong ngày"},
        {"command": "weekly", "description": "Xem bản tin thị trường & đối thủ đầu tuần"},
        {"command": "status", "description": "Kiểm tra trạng thái bot & bộ nhớ group"},
        {"command": "help", "description": "Hướng dẫn sử dụng trợ lý @DMAIChat_Bot"},
    ]

    # 1. Delete commands from ALL public/group/default scopes so other users NEVER see any command menu
    public_scopes = [
        {"type": "default"},
        {"type": "all_private_chats"},
        {"type": "all_group_chats"},
        {"type": "all_chat_administrators"},
    ]
    for scope in public_scopes:
        for lang in ("", "vi", "en"):
            payload = {"scope": scope}
            if lang:
                payload["language_code"] = lang
            req = urllib.request.Request(
                f"https://api.telegram.org/bot{TOKEN}/deleteMyCommands",
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            try:
                urllib.request.urlopen(req, timeout=10)
            except Exception as e:
                print(f"⚠️ Warning deleting commands for {scope}: {e}")

    # 2. Register command menu STRICTLY for Owner's private DM chat only
    owner_dm = group_memory.get_owner_chat_id()
    if owner_dm:
        owner_scope = {"type": "chat", "chat_id": owner_dm}
        for lang in ("", "vi", "en"):
            payload = {"commands": commands, "scope": owner_scope}
            if lang:
                payload["language_code"] = lang
            req = urllib.request.Request(
                f"https://api.telegram.org/bot{TOKEN}/setMyCommands",
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            try:
                urllib.request.urlopen(req, timeout=10)
            except Exception as e:
                print(f"⚠️ Warning setting owner DM commands: {e}")


def main():
    print("🤖 Starting Ahamove SmartOps Telegram Bot Listener (Owner-Only Assistant Polling)...")
    register_bot_commands()
    offset = None

    while True:
        try:
            url = f"https://api.telegram.org/bot{TOKEN}/getUpdates"
            params = {
                "timeout": 20,
                "allowed_updates": json.dumps(["message", "edited_message", "callback_query", "my_chat_member"]),
            }
            if offset:
                params["offset"] = offset

            data = urllib.parse.urlencode(params).encode("utf-8")
            req = urllib.request.Request(url, data=data)

            with urllib.request.urlopen(req, timeout=25) as response:
                res = json.loads(response.read().decode())

                if res.get("ok") and res.get("result"):
                    for update in res["result"]:
                        offset = update["update_id"] + 1
                        from api.webhook import process_update
                        process_update(update)

        except KeyboardInterrupt:
            print("\n🤖 Bot listener stopped by user.")
            break
        except Exception as e:
            print(f"⚠️ Connection error or API limit: {e}")
            time.sleep(5)

        time.sleep(1)


if __name__ == "__main__":
    main()
