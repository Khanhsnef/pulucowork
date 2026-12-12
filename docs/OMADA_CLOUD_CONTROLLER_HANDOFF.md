# Omada Cloud Controller 24/7 trên Oracle VPS — Task Handoff

**Cập nhật lần cuối:** 2026-12-12 18:46 (UTC+7)  
**Trạng thái:** Đã cài xong 100% trên VPS & mở tường lửa Ubuntu — **chờ rảnh làm phần mở port trên Oracle Cloud Console + Adopt thiết bị từ MikroTik**.

---

## 1. Đã hoàn thành trên VPS (`web-bot-vps` — `140.245.54.21`)

* **Container:** `omada-controller` (`mbentley/omada-controller:latest` ARM64) — đang chạy **`healthy`**.
* **Stack Dockge:** `/opt/stacks/omada-controller/compose.yaml` (quản lý trên https://dockge.snef.dpdns.org).
* **Lưu trữ bền vững:**
  * Dữ liệu Controller: `/srv/omada/data`
  * Log: `/srv/omada/logs`
* **Tường lửa Ubuntu (`iptables`):** Đã mở và lưu vĩnh viễn vào `/etc/iptables/rules.v4` (nằm trước rule `REJECT`):
  * TCP: `8043`, `8088`, `8843`, `29811-29817`
  * UDP: `27001`, `29810`

---

## 2. Sơ đồ mạng thực tế tại nhà

```text
[Cáp quang nhà mạng] (Converter FPT)
       │
       ▼
[MikroTik L009UiGS-RM] (Tủ trệt: Quay PPPoE, cấp IP/DHCP, chia VLAN)
       │ (Cổng LAN 2 sang Switch)
       ▼
[Switch TP-Link Omada TL-SG2210MP] (Tủ trệt: Chia mạng & cấp nguồn PoE+ 150W)
       ├─── Dây CAT6 Tầng 1 ──► [TP-Link Omada EAP610] (PoE)
       ├─── Dây CAT6 Tầng 2 ──► [TP-Link Omada EAP610] (PoE)
       ├─── Dây CAT6 Tầng 3 ──► [TP-Link Omada EAP610] (PoE)
       ├─── Dây CAT6 Tầng 4 ──► [TP-Link Omada EAP610] (PoE)
       └─── Dây CAT6 Tầng 5 ──► [Mercury AX3000 - Dumb Switch]
                                      ├──► Đầu thu camera Imou NVR
                                      └──► [TP-Link Omada EAP610] (Nguồn rời DC 12V)
```

---

## 3. Checklist việc cần làm khi rảnh

### Bước 1: Mở port trên Oracle Cloud Console (OCI)
Vào **Oracle Cloud Console → Networking → Virtual Cloud Networks** → chọn VCN của `web-bot-vps` → **Security Lists → Default Security List** → **Add Ingress Rules**:

- [ ] **Rule 1 (TCP):**
  * Source CIDR: `0.0.0.0/0`
  * IP Protocol: `TCP`
  * Destination Port Range: `8043,8088,8843,29811-29817`
  *(Nếu muốn ẩn Web UI `8043` sau Cloudflare Tunnel thì chỉ mở `29811-29817`).*
- [ ] **Rule 2 (UDP):**
  * Source CIDR: `0.0.0.0/0`
  * IP Protocol: `UDP`
  * Destination Port Range: `29810,27001`

### Bước 2: Setup Web UI Omada Controller lần đầu
- [ ] **Cách A (trực tiếp qua IP):** Mở `https://140.245.54.21:8043` (bỏ qua cảnh báo SSL tự ký).
- [ ] **Cách B (bảo mật qua Cloudflare Tunnel — khuyên dùng):**
  * Vào Cloudflare Zero Trust → Tunnel hiện tại → **Public Hostname → Add**:
    * Subdomain: `omada` | Domain: `snef.dpdns.org`
    * Type: **`HTTPS`** | URL: **`127.0.0.1:8043`**
    * **Additional application settings → TLS → bật `No TLS Verify`**
  * (Nếu DNS không tự tạo CNAME, thêm bản ghi `CNAME` `omada` → `19c1f754-6bcb-441f-95ab-4df41a496f67.cfargotunnel.com`, Proxied).
  * Mở `https://omada.snef.dpdns.org`.
- [ ] Chạy Wizard tạo tài khoản Admin + bật **Cloud Access (đăng nhập TP-Link ID)** để quản lý 24/7 trên app Omada điện thoại.

### Bước 3: Khai báo VLAN trước khi Adopt Switch `TL-SG2210MP` *(QUAN TRỌNG)*
- [ ] Trên Omada Controller, vào **Settings → Wired Networks → LAN** → tạo trước đầy đủ các **VLAN ID** khớp với MikroTik L009UiGS-RM với mục đích là **VLAN** *(không tạo Interface vì MikroTik đã làm Gateway/DHCP)*.
- [ ] Tránh Adopt Switch trước khi khai báo VLAN để không bị ghi đè cấu hình trunk port gây rớt mạng giữa chừng.

### Bước 4: Cấu hình DHCP Option 138 trên MikroTik L009UiGS-RM để tự Adopt cả 6 thiết bị
*(IP `140.245.54.21` đổi sang Hex = `0x8CF53615`)*

- [ ] **Cách nhanh trên WinBox (RouterOS v7):**
  Vào **IP → DHCP Server → Networks** → mở mạng Management VLAN → điền ô **CAPs Managers:** `140.245.54.21` → **OK**.
- [ ] **Hoặc dán Terminal MikroTik:**
  ```routeros
  /ip dhcp-server option add code=138 name="omada-cloud" value=0x8CF53615
  /ip dhcp-server network set [find address="<SUBNET_MANAGEMENT>"] dhcp-option="omada-cloud"
  ```
- [ ] Khởi động lại Switch `TL-SG2210MP` (kéo theo 4 EAP610 PoE khởi động lại) + rút cắm lại nguồn EAP610 Tầng 5 → cả **1 Switch + 5 EAP610** sẽ tự hiện **Pending** trên Omada Controller để bấm **Adopt**.

---

## 4. Lưu ý tối ưu sau này cho Tầng 5 (`Mercury AX3000`)
* Tầng 1–4 cắm trực tiếp `TL-SG2210MP` → truyền **802.1Q VLAN Tag** chuẩn 100%.
* `Mercury AX3000` ở chế độ Dumb Switch thường **không truyền chuẩn (hoặc cắt mất) thẻ VLAN 802.1Q** → nếu phát nhiều SSID gắn VLAN phụ trên 5 EAP610, các SSID VLAN phụ ở Tầng 5 có thể không nhận được IP từ MikroTik.
* **Phương án nâng cấp khi cần:** Thay Mercury AX3000 bằng **TP-Link TL-SG105E** (~350k) hoặc **Omada TL-SG2005P** (quản lý chung trong Omada + cấp PoE trực tiếp cho EAP610 Tầng 5, bỏ cục nguồn rời 12V).
