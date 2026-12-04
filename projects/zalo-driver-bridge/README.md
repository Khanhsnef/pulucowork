# Zalo Driver Bridge (Pilot Microservice)

Microservice Node.js (`zca-js`) nối giữa `@DMAIChat_Bot` (Vercel) và các **group Zalo cộng đồng tài xế thường** hiện có của Ahamove.

> **Lưu ý an toàn:** Luôn dùng **tài khoản Zalo phụ** (dedicated ops account), không dùng tài khoản Zalo cá nhân chính. Chỉ thêm nick phụ này vào các group cộng đồng cần phát thông báo.

## 1. Cài đặt & Đăng nhập lần đầu (trên Mac hoặc VPS)

```bash
cd projects/zalo-driver-bridge
npm install
cp .env.example .env
# Sửa BRIDGE_SECRET trong .env thành chuỗi bí mật dài bất kỳ
npm start
```

Lần chạy đầu tiên sẽ sinh file `qr.png` — mở ảnh và quét bằng **app Zalo trên điện thoại** (tài khoản phụ).

## 2. Mở HTTPS Tunnel cho Vercel gọi vào

```bash
cloudflared tunnel --url http://localhost:3939
```

Lấy URL `https://....trycloudflare.com` (hoặc domain VPS cố định) và cấu hình lên Vercel của `dmai-chat-bot`:

```bash
cd ../dmai-chat-bot
vercel env add ZALO_ADAPTER_MODE production   # nhập: bridge
vercel env add ZALO_BRIDGE_URL production    # nhập: https://....trycloudflare.com
vercel env add ZALO_BRIDGE_SECRET production # nhập đúng BRIDGE_SECRET trong .env
vercel deploy --prod --yes
```

## 3. Đồng bộ & Đăng ký Group Zalo trên Telegram

1. Nhắn riêng cho `@DMAIChat_Bot`: `/zalo_sync` → Bot liệt kê các nhóm Zalo mà nick phụ đang tham gia kèm `group_id`.
2. Đăng ký alias ngắn gọn:
   ```text
   /zalo_add sgn | <group_id> | Cộng đồng Tài xế SGN
   /zalo_add han | <group_id> | Cộng đồng Tài xế HAN
   ```
3. Từ lúc này team `Supply Operation Team Lead` gõ `/zalo sgn | <nội dung>` (kèm ảnh) và bạn bấm **`✅ Duyệt & Gửi sang Zalo`** là tin tự động bắn sang Zalo!

## 4. Chuyển sang Zalo OA GMF v3.0 (Chính thống) về sau

Khi có **Zalo OA GMF API**, chỉ cần đổi biến môi trường trên Vercel (`ZALO_ADAPTER_MODE=oa_gmf`, `ZALO_OA_ACCESS_TOKEN=...`) — toàn bộ quy trình `/zalo` trên Telegram giữ nguyên 100% không cần sửa lại.
