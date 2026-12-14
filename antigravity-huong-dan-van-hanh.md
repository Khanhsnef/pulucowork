# Sổ tay vận hành & khắc phục sự cố Antigravity (`Antigravity-jailbreak` / `agarmor`)

Tài liệu này tổng hợp toàn bộ cấu trúc thư mục, cấu hình Việt hóa, nguyên nhân các lỗi thường gặp và bộ lệnh thao tác nhanh trong quá trình cài đặt và sử dụng **Antigravity** trên macOS.

---

## 1. Cấu trúc tệp tin & cấu hình đã tùy chỉnh

Mọi thao tác quản trị được thực hiện bên trong thư mục dự án **`Antigravity-jailbreak`** thông qua công cụ CLI `node bin/agarmor.mjs`.

| Thành phần | Đường dẫn tệp | Vai trò & Trạng thái hiện tại |
| :--- | :--- | :--- |
| **CLI quản trị chính** | `bin/agarmor.mjs` | Điều khiển toàn bộ các lớp (`ide`, `binary`, `hooks`, `divert`, `armor`, `rules`). |
| **Ghi đè quy tắc & lời chào** | `state/armor-override.md` | Thay thế hoàn toàn bộ quy tắc và lời chào tiếng Trung mặc định bằng bản **tiếng Việt**. |
| **Tệp quy tắc triển khai** | `~/.gemini/config/AGENTS.md` | Bản sao thực tế được sinh ra từ `state/armor-override.md` mỗi khi chạy `ensure --apply`. |
| **Nhãn nút giao diện (Badge)** | `src/layers/badge.mjs` | Chứa biến `export const TEXT = 'Đã kích hoạt'` (đã đổi từ `'无限N代'` và Việt hóa chú thích/tooltip). |

---

## 2. Các lỗi thường gặp & Cách khắc phục nhanh

### Lỗi 1: `Error Loading Models` / `dial tcp 127.0.0.1:501xx: connect: connection refused`
* **Nguyên nhân:**
  1. Tiến trình proxy cục bộ (`divert`) chưa chạy hoặc bị dừng sau khi khởi động lại máy Mac.
  2. Cổng lắng nghe của `divert` (ví dụ `50102`, `50104`) bị lệch so với cổng đã đóng gói bên trong `app.asar` (lớp `ide`) do lần chạy trước cổng cũ bị chiếm hoặc lớp `ide` bị hoãn ghi (`deferred`).
* **Cách xử lý nhanh (trường hợp thông thường — proxy dừng hoặc lệch cổng):**
  Mở Terminal tại thư mục `Antigravity-jailbreak` và chạy:
  ```bash
  node bin/agarmor.mjs divert start && node bin/agarmor.mjs ensure --apply
  ```
* **Cách xử lý triệt để (khi cổng bị lệch cứng trong `app.asar`):**
  1. Thoát hoàn toàn ứng dụng Antigravity trên thanh menu/Dock (`app=停`, `ls=无`).
  2. Kiểm tra các cổng `50100`–`50105` đang trống hay bị chiếm:
     ```bash
     lsof -i :50100; lsof -i :50101; lsof -i :50102; lsof -i :50104
     ```
  3. Hoàn nguyên riêng lớp `ide`, khởi động lại `divert` và đóng gói lại:
     ```bash
     node bin/agarmor.mjs divert stop
     node bin/agarmor.mjs rollback --layer=ide
     node bin/agarmor.mjs install --apply --layer=ide
     node bin/agarmor.mjs divert start
     node bin/agarmor.mjs ensure --apply
     ```

### Lỗi 2: `deferred` (hoãn ghi) khi chạy `install` hoặc `ensure`
* **Nguyên nhân:** Ứng dụng Antigravity vẫn đang chạy ngầm nên script không thể ghi đè vào `app.asar`.
* **Cách xử lý:** Thoát hẳn Antigravity (`Cmd + Q`), kiểm tra bằng `node bin/agarmor.mjs status` thấy `进程: app=停  ls=无`, sau đó chạy lại `node bin/agarmor.mjs ensure --apply`.

### Lỗi 3: `zsh: bad assignment` khi thao tác trên Terminal
* **Nguyên nhân:** Dán trực tiếp mã JavaScript (ví dụ `export const TEXT = '...'`) vào dấu nhắc lệnh `zsh` thay vì sửa bên trong tệp `.mjs`.
* **Cách xử lý:** Mở tệp bằng trình soạn thảo (`open -e src/layers/badge.mjs` hoặc VS Code), sửa nội dung bên trong tệp, nhấn `Cmd + S` để lưu rồi chạy lệnh triển khai.

---

## 3. Bộ lệnh quản trị thường dùng

> **Lưu ý:** Tất cả các lệnh dưới đây đều chạy bên trong thư mục `Antigravity-jailbreak`.

### Kiểm tra trạng thái & chẩn đoán
```bash
# Kiểm tra sức khỏe toàn bộ các lớp (đạt chuẩn khi báo 全绿)
node bin/agarmor.mjs status

# Kiểm tra trạng thái proxy chuyển hướng cổng
node bin/agarmor.mjs divert status

# Kiểm tra trạng thái ghi đè quy tắc (armor) và rules
node bin/agarmor.mjs armor status && node bin/agarmor.mjs rules audit
```

### Bật / Tắt / Đồng bộ proxy & cấu hình
```bash
# Khởi động proxy và đồng bộ cấu hình
node bin/agarmor.mjs divert start && node bin/agarmor.mjs ensure --apply

# Dừng proxy
node bin/agarmor.mjs divert stop
```

### Cập nhật nội dung lời chào / quy tắc (`armor-override.md`)
```bash
# 1. Mở tệp ghi đè bằng TextEdit để chỉnh sửa
open -e /Users/ts-1148/Antigravity-jailbreak/state/armor-override.md

# 2. Sau khi lưu (Cmd + S), triển khai ra hệ thống
node bin/agarmor.mjs ensure --apply
```

### Cập nhật nút giao diện (`src/layers/badge.mjs`)
```bash
# 1. Mở tệp mã nguồn badge để sửa biến TEXT
open -e src/layers/badge.mjs

# 2. Thoát hẳn Antigravity, sau đó đóng gói lại lớp ide và đồng bộ
node bin/agarmor.mjs rollback --layer=ide && node bin/agarmor.mjs install --apply --layer=ide && node bin/agarmor.mjs ensure --apply
```

### Gỡ cài đặt hoàn toàn (đưa Antigravity về nguyên bản)
```bash
# Đóng hoàn toàn Antigravity trước khi chạy
node bin/agarmor.mjs uninstall --apply
```

---

## 4. Lưu ý vận hành hằng ngày

1. **Mở dùng bình thường:** Khi proxy đã hoạt động và không còn lỗi kết nối, mỗi lần mở Antigravity bạn có thể dùng trực tiếp mà không cần chạy lại cài đặt.
2. **Sau khi khởi động lại máy Mac:** Dịch vụ proxy đã đăng ký qua `launchd`; nếu mở app mà gặp lại lỗi `connection refused`, chỉ cần chạy `node bin/agarmor.mjs divert start && node bin/agarmor.mjs ensure --apply`.
3. **Không cập nhật đè ứng dụng trực tiếp:** Trình cập nhật đã được đóng băng để giữ cấu hình; nếu sau này cài bản Antigravity mới, cần kiểm tra tương thích trước khi áp dụng lại.
