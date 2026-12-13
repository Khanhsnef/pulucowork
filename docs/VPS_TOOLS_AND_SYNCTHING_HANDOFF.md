# Oracle VPS Tools, Backup & Syncthing — Setup & Handoff

**Cập nhật:** 2026-12-13  
**VPS:** Oracle Cloud `VM.Standard.A1.Flex` (PAYG, 2 OCPU ARM64, 12 GB RAM, 100 GB SSD, `140.245.54.21`)

> ⚠️ **Bảo mật:** Tài liệu này được đẩy lên GitHub nên **không chứa mật khẩu, API key, Bot Token hay `.env`**. Toàn bộ secret nằm trên VPS trong `/opt/stacks/*/.env` (`chmod 600`) và đã được sao lưu tự động mỗi đêm.

---

## 1. Danh sách dịch vụ trên VPS

| Dịch vụ | URL | Bảo vệ | Ghi chú |
|---|---|---|---|
| **Homepage** | `https://home.snef.dpdns.org` | Cloudflare Access | Control Center có widget CPU/RAM + trạng thái 10 container |
| **Uptime Kuma** | `https://status.snef.dpdns.org` | Cloudflare Access | Giám sát uptime & cảnh báo Telegram |
| **Syncthing** | `https://sync.snef.dpdns.org` | Cloudflare Access + GUI Pass | Trạm trung chuyển đồng bộ file 24/7 |
| **n8n** | `https://n8n.snef.dpdns.org` | Login n8n (mở `/webhook/*`) | Workflow automation dùng backend Postgres 16 |
| **OpenCloud Drive** | `https://drive.snef.dpdns.org` | Login OpenCloud | Ổ đĩa web cá nhân |
| **Immich Photos** | `https://photos.snef.dpdns.org` | Login Immich | Thư viện ảnh tự host |
| **Omada Controller** | `https://140.245.54.21:8043` | Login Omada | Quản lý WiFi & Switch (6/6 thiết bị) |
| **PostgreSQL 16** | Nội bộ `pg_net` | Không mở port ngoài | 2 database: `n8n` và `ops` |

---

## 2. Backup tự động hằng đêm

- **Script:** `/opt/backups/vps-backup.sh`
- **Lịch chạy:** `03:00` sáng mỗi ngày (giờ VN) qua `/etc/cron.d/vps-backup`
- **Lưu trữ:** `/opt/backups/daily/vps-backup-YYYY-MM-DD_HHMM.tar.gz` (giữ 14 ngày gần nhất)
- **Nội dung:** `pg_dumpall` (Postgres chính + Immich Postgres), `/srv/omada/data`, `n8n`, `uptime-kuma`, `dmai-chat-bot`, toàn bộ `compose.yaml` và `.env` trong `/opt/stacks/*`.
- **Thông báo:** Tự gửi báo cáo thành công / thất bại vào group Telegram *Personal Meeting Notes*.
- **Gắn thêm Cloud Offsite (tùy chọn):** Đã cài sẵn `rclone` trên VPS. Chỉ cần SSH vào VPS chạy `rclone config` tạo remote tên `gdrive` hoặc `oci`, script sẽ tự động đẩy bản backup lên cloud từ đêm hôm sau.

---

## 3. Setup Syncthing trên máy công ty (Pull về & chạy ngay)

### Thông tin dùng chung
- **Mô hình:** `PC ở nhà (C:\Users\lephu\PC-Sharing)` ⇄ `Oracle VPS (/var/syncthing/sync/PC-Sharing)` ⇄ `Máy công ty`
- **Oracle VPS Device ID:** `TJQ3JYA-HU3IUQA-E6FUHHZ-BXXLR4R-NG2VIHG-IREK544-REIEB5B-LSTYBAR`
- **Folder ID:** `iftbq-smcmj` (`PC Sharing`)

---

### Cách A: Nếu máy công ty là macOS (MacBook)

Chạy tuần tự trong Terminal:

```bash
# 1. Cài và bật Syncthing chạy nền tự khởi động cùng macOS
brew install syncthing
brew services start syncthing
sleep 4

# 2. Tạo thư mục đồng bộ trên Mac và nối sẵn với Oracle VPS
mkdir -p ~/PC-Sharing
syncthing cli config devices add \
  --device-id TJQ3JYA-HU3IUQA-E6FUHHZ-BXXLR4R-NG2VIHG-IREK544-REIEB5B-LSTYBAR \
  --name "Oracle-VPS" \
  --addresses "tcp://140.245.54.21:22000" \
  --addresses "quic://140.245.54.21:22000" \
  --addresses "dynamic"

syncthing cli config folders add \
  --id "iftbq-smcmj" \
  --label "PC Sharing" \
  --path "$HOME/PC-Sharing"

syncthing cli config folders iftbq-smcmj devices add \
  --device-id TJQ3JYA-HU3IUQA-E6FUHHZ-BXXLR4R-NG2VIHG-IREK544-REIEB5B-LSTYBAR

# 3. In ra Device ID của máy Mac để xác nhận trên VPS
syncthing device-id
```

Sau khi chạy xong:
1. Mở **`https://sync.snef.dpdns.org`** (Oracle VPS) → bấm **Add Device** trên thanh thông báo vàng hỏi chấp nhận máy Mac.
2. Vào thư mục **PC Sharing → Edit → tab Sharing** → tích chọn thêm **Mac công ty** → **Save**.
3. Sau ~15 giây, mở `~/PC-Sharing` trên Finder sẽ thấy file đồng bộ từ PC ở nhà tự động xuất hiện!
4. *(Khuyến nghị)* Mở `http://127.0.0.1:8384` trên Mac → vào **PC Sharing → Edit → File Versioning** → chọn **Staggered File Versioning** để chống xóa nhầm.

---

### Cách B: Nếu máy công ty là Windows PC

Chạy đoạn script PowerShell sau:

```powershell
# 1. Tải và cài Syncthing chính chủ vào %LOCALAPPDATA%\Programs\Syncthing
$rel = Invoke-RestMethod "https://api.github.com/repos/syncthing/syncthing/releases/latest"
$asset = $rel.assets | Where-Object { $_.name -match 'syncthing-windows-amd64-v.*\.zip$' } | Select-Object -First 1
$dest = "$env:LOCALAPPDATA\Programs\Syncthing"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
$zip = "$env:TEMP\$($asset.name)"
Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $zip
Expand-Archive -Path $zip -DestinationPath $env:TEMP -Force
$folder = $asset.name -replace '\.zip$',''
Copy-Item "$env:TEMP\$folder\syncthing.exe" "$dest\syncthing.exe" -Force
Remove-Item $zip, "$env:TEMP\$folder" -Recurse -Force

# 2. Tạo Scheduled Task chạy nền tự khởi động cùng Windows (auto-restart)
$exe = "$dest\syncthing.exe"
$log = "$env:LOCALAPPDATA\Syncthing\syncthing.log"
$syncDir = "$env:USERPROFILE\PC-Sharing"
New-Item -ItemType Directory -Force -Path $syncDir | Out-Null

$action = New-ScheduledTaskAction -Execute $exe -Argument "--no-browser --no-console --logfile=`"$log`""
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "SyncthingLocal" -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName "SyncthingLocal"
Start-Sleep 5

# 3. Nối sẵn với Oracle VPS & thư mục PC Sharing
& $exe cli config devices add --device-id TJQ3JYA-HU3IUQA-E6FUHHZ-BXXLR4R-NG2VIHG-IREK544-REIEB5B-LSTYBAR --name "Oracle-VPS" --addresses "tcp://140.245.54.21:22000" --addresses "quic://140.245.54.21:22000" --addresses "dynamic"
& $exe cli config folders add --id "iftbq-smcmj" --label "PC Sharing" --path "$syncDir"
& $exe cli config folders iftbq-smcmj devices add --device-id TJQ3JYA-HU3IUQA-E6FUHHZ-BXXLR4R-NG2VIHG-IREK544-REIEB5B-LSTYBAR

# 4. In Device ID máy công ty
& $exe device-id
```

Sau khi chạy xong:
1. Mở **`https://sync.snef.dpdns.org`** → bấm **Add Device** chấp nhận máy Windows công ty.
2. Vào **PC Sharing → Edit → tab Sharing** → tích chọn thêm máy mới → **Save**.
3. File sẽ tự đồng bộ 2 chiều vào `C:\Users\<tên-user>\PC-Sharing`.

---

## 4. Ghi chú tối ưu tốc độ (Tùy chọn)
- Trên firewall Ubuntu của VPS đã mở sẵn port `22000` TCP/UDP.
- Nếu muốn tốc độ đồng bộ file nặng tối đa (trực tiếp P2P thay vì qua Relay), mở thêm 2 Ingress Rule trên **OCI Console → VCN → Security List**:
  - `0.0.0.0/0` · TCP · port `22000`
  - `0.0.0.0/0` · UDP · port `22000`
