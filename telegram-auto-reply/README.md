# Telegram Group Auto-Reply Userbot

## 1. Cấu hình
Mở tệp `.env` và điền:
- `TG_API_ID`: số `App api_id` từ `my.telegram.org`.
- `TG_API_HASH`: chuỗi `App api_hash` từ `my.telegram.org`.
- (Tùy chọn) `GEMINI_API_KEY` hoặc `OPENAI_API_KEY` để AI tự soạn câu trả lời theo ngữ cảnh nhóm.

## 2. Cài đặt và chạy
```bash
cd /Users/ts-1148/Desktop/Pulu-workspace/telegram-auto-reply
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 userbot_group.py
```
Lần đầu chạy, nhập số điện thoại (`+84...`) và mã OTP Telegram gửi về app.

## 3. Lệnh kiểm soát
Gõ trong **Saved Messages** trên Telegram của bạn:
- `/help` : Xem danh sách lệnh
- `/status` : Xem trạng thái, chế độ, whitelist
- `/auto on` / `/auto off` : Bật hoặc tắt theo dõi nhóm
- `/mode draft` : Đẩy bản nháp về Saved Messages chờ duyệt trước khi gửi (mặc định)
- `/mode auto` : Tự động trả lời thẳng vào nhóm
- `/send <id>` : Duyệt gửi bản nháp theo ID
- `/send <id> <nội dung mới>` : Sửa nội dung rồi gửi
- `/skip <id>` : Hủy bản nháp
- `/clear_allow` : Xóa whitelist (theo dõi tất cả nhóm)

Gõ trực tiếp trong **nhóm** (tin nhắn lệnh sẽ tự xóa ngay lập tức):
- `/allow` : Thêm nhóm hiện tại vào whitelist
- `/remove` : Gỡ nhóm hiện tại khỏi whitelist
