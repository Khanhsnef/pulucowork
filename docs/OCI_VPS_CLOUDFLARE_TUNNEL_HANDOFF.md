# OCI VPS & Cloudflare Tunnel — Task Handoff

**Cập nhật lần cuối:** 2026-12-11 18:45 (UTC+7)  
**Trạng thái:** Đang thực hiện (còn bước đổi Nameserver & nối Cloudflare Tunnel — làm tiếp trên PC ở nhà)

---

## 1. Đã hoàn thành

### Hạ tầng Oracle Cloud (OCI)
* **Region:** `Singapore West` (`ap-singapore-2`)
* **Gói tài khoản:** Pay-As-You-Go (PAYG) + đã đặt **Budget Alert `$1/tháng`** (hóa đơn thực tế `$0/tháng` miễn giữ đúng hạn mức Always Free).
* **VPS:** `web-bot-vps`
  * **Shape:** `VM.Standard.A1.Flex` *(Always Free-eligible)* — **2 OCPU (ARM64), 12 GB RAM, 100 GB SSD (10 VPU)**
  * **OS:** Ubuntu 24.04 LTS (`Asia/Ho_Chi_Minh`)
  * **Public IP:** `140.245.54.21` | **SSH User:** `ubuntu`
  * **Lưu ý:** Không tạo thêm máy ARM thứ 2 để giữ mức phí `$0`.

### Dịch vụ đã cài & đang chạy trên VPS
* **Docker + Docker Compose** đã cài xong; tường lửa Ubuntu đã mở port `80` và `443`.
* **Dockge** (quản lý Docker bằng web):
  * Đường dẫn trên VPS: `/opt/dockge/compose.yaml` (quản lý stack tại `/opt/stacks`)
  * Port nội bộ: `5001`
* **FileBrowser** (ổ đĩa cá nhân giống Google Drive — 100 GB):
  * Đường dẫn trên VPS: `/opt/stacks/filebrowser/compose.yaml`
  * Thư mục lưu dữ liệu: `/srv/drive`
  * Port nội bộ: `8080`
  * *(Mật khẩu lần đầu xem bằng: `docker compose -f /opt/stacks/filebrowser/compose.yaml logs | grep -i password`, user mặc định `admin` — nhớ đổi mật khẩu mới trong Settings).*

### Tên miền & Cloudflare
* Đã mua tên miền **`snef.online`** trên `checkdomain.de` (đã thanh toán, đang chờ `checkdomain.de` kích hoạt lên registry `.online`).
* Đã tạo tài khoản Cloudflare và **Onboard tên miền `snef.online`** (gói Free `$0`), đã lấy **2 dòng Nameserver** của Cloudflare.

---

## 2. Việc cần làm tiếp trên PC ở nhà

### Bước 0: Mang file SSH Private Key về PC *(Bắt buộc)*
> ⚠️ **KHÔNG đẩy file private key lên GitHub.** Copy thủ công file `~/.ssh/oci_web_bot.key` (hoặc `~/Downloads/ssh-key-2026-12-11official.key`) từ máy Mac sang PC qua USB / AirDrop / trình quản lý mật khẩu.

Cấu hình nhanh `~/.ssh/config` trên PC:
```sshconfig
Host vps
    HostName 140.245.54.21
    User ubuntu
    IdentityFile ~/.ssh/oci_web_bot.key
    ServerAliveInterval 60
    ServerAliveCountMax 3
```
*(Trên Windows/PowerShell hoặc Linux/Mac, mở đường hầm tạm để vào Dockge khi cần bằng lệnh:)*
```bash
ssh -L 5001:localhost:5001 -L 8080:localhost:8080 vps
```

---

### Bước 1: Hoàn tất đổi Nameserver trên `checkdomain.de`
- [ ] Kiểm tra Gmail (kể cả Spam) xem `checkdomain.de` có yêu cầu bấm link xác nhận tài khoản/đơn hàng không.
- [ ] Vào `checkdomain.de` → `snef.online` → mục **`máy chủ tên miền kiểm tra`** (Nameserver).
- [ ] Chọn **Nameserver riêng (Eigene / Custom Nameserver)** → dán **2 dòng `*.ns.cloudflare.com`** từ Cloudflare → **Lưu**.
- [ ] Đợi 5–15 phút cho Cloudflare báo **`snef.online` Active** màu xanh.

---

### Bước 2: Tạo Cloudflare Tunnel & lấy Token
- [ ] Vào **`https://one.dash.cloudflare.com/`** (Cloudflare Zero Trust, gói Free `$0`).
- [ ] Menu trái → **Networks → Tunnels** → **Create a tunnel** → chọn **Cloudflared** → đặt tên `oci-vps` → **Save tunnel**.
- [ ] Chọn môi trường **Docker** → copy duy nhất chuỗi Token đứng sau `--token ` (bắt đầu bằng `eyJ...`).

---

### Bước 3: Chạy `cloudflared` trên Dockge
- [ ] Mở Dockge (`http://localhost:5001` qua SSH Tunnel) → bấm **+ Compose**.
- [ ] **Stack Name:** `cloudflared`
- [ ] Dán cấu hình sau *(thay `<DAN_TOKEN_VAO_DAY>`)*:
```yaml
services:
  cloudflared:
    image: cloudflare/cloudflared:latest
    restart: unless-stopped
    network_mode: host
    command: tunnel --no-autoupdate run --token <DAN_TOKEN_VAO_DAY>
```
- [ ] Bấm **Deploy** → quay lại trang Cloudflare xác nhận mục **Connectors** hiện màu xanh **`Connected`**.

---

### Bước 4: Gắn đường dẫn Public Hostname
Trên Cloudflare Tunnel → tab **Public Hostname** → thêm 2 dòng:
- [ ] **Drive (FileBrowser):** Subdomain `drive` | Domain `snef.online` | Type `HTTP` | URL `localhost:8080`
- [ ] **Dockge:** Subdomain `dockge` | Domain `snef.online` | Type `HTTP` | URL `localhost:5001`

**Kết quả sau khi hoàn tất:**
* Drive cá nhân 100 GB: `https://drive.snef.online`
* Quản lý Docker (Dockge): `https://dockge.snef.online`

### Bước 5 *(Khuyến nghị bảo mật)*
- [ ] Vào Cloudflare Zero Trust → **Access → Applications** → bật xác thực OTP gửi về Gmail cho riêng `dockge.snef.dpdns.org`.

---

## 3. Cập nhật triển khai ngày 2026-12-12 (Tên miền `snef.dpdns.org`)

* **Cloudflare Tunnel ID:** `19c1f754-6bcb-441f-95ab-4df41a496f67`
* **Các dịch vụ đang chạy trên VPS (`/opt/stacks/` — quản lý trên Dockge):**
  * **Dockge:** `https://dockge.snef.dpdns.org` → `127.0.0.1:5001` (user: `lephuongkhanh8595`)
  * **OpenCloud (thay FileBrowser):** `https://drive.snef.dpdns.org` → `127.0.0.1:8080` (`/opt/stacks/opencloud`, dữ liệu `/srv/opencloud/data`)
  * **Immich v3 (tắt AI, chuyên Ảnh/Video):** `https://photos.snef.dpdns.org` → `127.0.0.1:2283` (`/opt/stacks/immich`, dữ liệu `/srv/immich/library`)
  * **Bot:** `https://bot.snef.dpdns.org` → `127.0.0.1:8090`
  * **Omada Controller (đã cài sẵn 24/7):** `140.245.54.21:8043` (`/opt/stacks/omada-controller`, dữ liệu `/srv/omada/data`)
* **Việc còn lại để làm sau:**
  - [ ] Kiểm tra & thêm bản ghi DNS `CNAME` cho `photos` (`19c1f754-6bcb-441f-95ab-4df41a496f67.cfargotunnel.com`, Proxied) nếu chưa có để truy cập `https://photos.snef.dpdns.org`.
  - [ ] Xóa link share public cũ trên OpenCloud (`sNef`) nếu chưa xóa.
  - [ ] Hoàn tất mở port OCI & Adopt Omada theo hướng dẫn chi tiết tại [OMADA_CLOUD_CONTROLLER_HANDOFF.md](./OMADA_CLOUD_CONTROLLER_HANDOFF.md).
