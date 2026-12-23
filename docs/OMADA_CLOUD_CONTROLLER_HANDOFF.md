# Hạ Tầng Mạng Gia Đình 6 Tầng — AWS Omada Controller v6.3 & MikroTik L009UiGS (Task Handoff)

**Cập nhật lần cuối:** 2026-12-23 19:00 (UTC+7)  
**Trạng thái:** ✅ **HOÀN TẤT 100%** — Đã di chuyển toàn bộ từ Oracle VPS (offline) sang **AWS EC2 (`c7i-flex.large`, `3.6.59.102`, `ap-south-1`)**, chạy **`mbentley/omada-controller:6.3` (`v6.3.0.112`, MongoDB 8.0)**, cập nhật MikroTik Option 138, Adopt **6/6 thiết bị (`1× SG2210MP` + `5× EAP610`)** không reboot/không reset, và tối ưu toàn bộ 6 tầng (gồm cả 2 router phát phụ FPT `.5` & Mercusys `.253`).

> ⚠️ **Bảo mật Git:** Tài liệu trong repo này **không lưu mật khẩu hay SSH key**. Toàn bộ tài khoản/mật khẩu đầy đủ và lệnh di chuyển VPS chi tiết được lưu nội bộ (ngoài Git) tại:  
> **`C:\Users\lephu\omada-controller-task\HANDOFF.md`** (SSH key: `C:\Users\lephu\.ssh\omada-controller-key.pem`).

---

## 1. Hạ Tầng AWS EC2 & Omada Controller Hiện Tại

* **AWS EC2:** `i-07eaee83b993c7215` (`omada-controller`) — **`c7i-flex.large`** (2 vCPU Xeon 8488C, 4 GiB RAM, Ubuntu 24.04, 20 GB `gp3`, Region `ap-south-1`).
* **Elastic IP (Public IP cố định):** **`3.6.59.102`** · **Web Admin:** `https://3.6.59.102:8043`.
* **Container:** `omada-controller` (`mbentley/omada-controller:6.3` → **`v6.3.0.112`**, MongoDB 8.0, `network_mode: host`, `stop_grace_period: 60s`, `/opt/omada/docker-compose.yml`).
* **Security Group (`sg-0c6dd1c4083536da1`):** Mở TCP `22, 8088, 8043, 8843, 27001-27002, 29811-29817`; UDP `27001, 29810`.
* **Bảo mật & Backup trên EC2:** SSH key-only + `fail2ban`; cron backup hằng ngày `03:00` (`/usr/local/bin/omada-backup.sh` → `/opt/omada/backups/`, giữ 7 ngày).
* **Site & ID:** Controller `Home-Omada` (`omadacId: 96269124f86955a2cbb0135a64d6d5d4`) · Site **`Home`** (`id: 6b2b994470aa632b257f849b`, Viet Nam, UTC+7, L2+L3).
* **Chi phí AWS:** `c7i-flex.large` ~`$67.40/tháng` (~3 tháng trong `$199.99` Free credit). Khi cần kéo dài 6 tháng với 4 GiB RAM: đổi Paid Plan → chuyển `t3a.medium` (`~$23.5/tháng`).

---

## 2. Sơ Đồ Vật Lý & Bản Đồ Tần Số Chuẩn 6 Tầng (0% Trùng Kênh Liền Kề)

```text
[Cáp quang FPT] ─► [MikroTik L009UiGS-RM (192.168.88.1)] (PPPoE, DHCP Option 138 = 3.6.59.102, FastTrack)
                         │
                         ▼
         [Switch Omada SG2210MP v5.0 (192.168.88.254, PoE+ 150W, RSTP, Loopback ON)]
             ├── Port 4 (PoE 4.3W) ─► Tang 1 - Lau Lung  (EAP610, 192.168.88.187)
             ├── Port 5 (PoE 4.2W) ─► Tang 3 - Lau 2     (EAP610, 192.168.88.186)
             ├── Port 6 (PoE 4.2W) ─► Tang 2 - Lau 1     (EAP610, 192.168.88.101)
             ├── Port 7 (LAN 1G)   ─► Tang 4 - Lau 3     (EAP610, 192.168.88.250) + FPT F6201B (192.168.88.5)
             ├── Port 8 (PoE 4.5W) ─► Tang 5 - Lau 4 Tum (EAP610, 192.168.88.185)
             └── LAN Trệt          ─► Mercusys AP        (192.168.88.253 — 2× Camera NOMI .87, .90)
```

| Tầng | Thiết bị | IP | 2.4 GHz (20 MHz) | 5 GHz (80 MHz) | Ghi chú kỹ thuật |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Tầng 5 (Lầu 4 Tum)** | `Tang 5 - Lau 4 Tum` (`EAP610`) | `.185` | `Ch 6` · `14 dBm` | `Ch 149` · **`24 dBm`** | OFDMA ON · RSSI OFF · Lock: `LG_Smart_Laundry2_open` |
| **Tầng 4 (Lầu 3)** | `Tang 4 - Lau 3` (`EAP610`) | `.250` | `Ch 1` · `14 dBm` | `Ch 36` · `22 dBm` | OFDMA ON · RSSI OFF · *(Lock `LGwebOSTV` khi mở TV)* |
| **Tầng 4 (Lầu 3)** | `FPT F6201B` *(AP phụ)* | `.5` | `Ch 11` · `HE20` · **`12 dBm`** | **`Ch 100` (DFS)** · `HE80` · **`18 dBm`** | Tách hẳn khỏi `36/149` của Omada |
| **Tầng 3 (Lầu 2)** | `Tang 3 - Lau 2` (`EAP610`) | `.186` | `Ch 11` · `14 dBm` | `Ch 149` · `22 dBm` | OFDMA ON · RSSI OFF |
| **Tầng 2 (Lầu 1)** | `Tang 2 - Lau 1` (`EAP610`) | `.101` | `Ch 6` · `14 dBm` | `Ch 36` · **`24 dBm`** | OFDMA ON · RSSI OFF · Phục vụ PC `sNef` (`.89`) |
| **Tầng 1 (Lầu Lửng)** | `Tang 1 - Lau Lung` (`EAP610`) | `.187` | `Ch 1` · **`24 dBm`** | `Ch 149` · **`24 dBm`** | OFDMA ON · RSSI OFF · 2.4G `24 dBm` phủ camera cổng `.121` |
| **Tầng Trệt** | `Mercusys` *(AP phụ)* | `.253` | `Ch 11` · `20 MHz` · **`Middle`** | `Ch 44` · `80 MHz` · **`Middle`** | AP Mode (DHCP OFF) · Airtime Fairness ON (2.4G) · DTIM `3` |
| **Tủ Trệt (Core)** | `Switch-SG2210MP` (`v5.0`) | `.254` | — | — | RSTP · Loopback ON · EEE OFF · Flow Control OFF · 6/6 cổng 1G |

---

## 3. Tối Ưu Đã Áp Dụng (MikroTik & Omada)

- [x] **Omada Wi-Fi & Roaming (Make-Before-Break, không đá văng máy xa):**
  - `Khanh 5G` (5G, WPA2/WPA3, `PMF Capable`, `802.11r OFF`): **`5G Min Rate 24 Mbps + Send Beacons 24 Mbps`**, tắt Multicast-to-Unicast & ARP Conversion.
  - `Khanh_Omada_Wi-Fi` (2.4+5G, WPA2, `PMF Disabled`, `802.11r OFF`): **`2.4G & 5G Min Rate 12 Mbps`** (`Send Beacons OFF` bảo vệ camera xa).
  - **Roaming:** `Fast Roaming (802.11k/v) ON`, `AI Roaming ON`, `Dual Band 11k ON`, `Non-Stick Roaming ON`; **tắt `Force Disassociation` & `RSSI Threshold` & `Ping-Pong Suppression`**.
  - **Site:** `Mesh OFF`, **`DTIM 3`**, `Band Steering (connectionThreshold=2, differenceThreshold=1)`, **`Airtime Fairness` ON riêng 2.4G** (OFF trên 5G cho OFDMA), `IGMP Snooping OFF`, `Remember Device ON`.
- [x] **MikroTik `L009UiGS` (`192.168.88.1`, RouterOS `7.23.1`):**
  - **FastTrack ACTIVE** (rule `forward` đầu tiên `*8`, CPU ~0%, không dùng Queue/QoS để giữ full 1 Gbps), Bridge HW Offload ON, **`igmp-snooping=no`** khớp Omada.
  - **DHCP:** Static Leases hạ tầng, Lease `24h`, `CAPs Managers = 3.6.59.102`, DNS `192.168.88.1, 1.1.1.1`.
  - **DNS & NTP:** `pppoe-out1 use-peer-dns=no` (chỉ dùng `1.1.1.1, 8.8.8.8`, cache `10 MB`); **NTP Client ON** (`time.cloudflare.com`, `vn.pool.ntp.org` — `synchronized`).
  - **Bảo mật:** Tắt `ftp/telnet/api/api-ssl/www-ssl/reverse-proxy`; khóa `ssh/www/winbox` chỉ trong `192.168.88.0/24`.

---

## 4. Việc Nhỏ Tùy Chọn Khi Rảnh

- [ ] **Bind TP-Link ID** (`lephuongkhanh1995@gmail.com`) tại `Global View → Settings → Cloud Access` trên `https://3.6.59.102:8043` để dùng App Omada điện thoại.
- [ ] **Nâng RouterBOOT MikroTik `7.19.6` → `7.23.1`** khi tiện rớt mạng ~1 phút (`/system/routerboard/upgrade` → reboot).
- [ ] **Lock to AP `LGwebOSTV` → `Tang 4 - Lau 3`** khi bật TV Tầng 4.
- [ ] *(Tùy chọn)* Đổi sang `t3a.medium` khi gần hết 3 tháng credit Free để chạy đủ 6 tháng.
