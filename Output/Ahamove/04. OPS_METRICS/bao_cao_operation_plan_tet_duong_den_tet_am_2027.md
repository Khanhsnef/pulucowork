# BÁO CÁO PHÂN TÍCH LỊCH SỬ & OPERATION PLAN GIAI ĐOẠN TẾT DƯƠNG LỊCH – TẾT ÂM LỊCH 2027

> **Tài liệu Chiến lược Vận hành Doanh nghiệp (Enterprise Operations Plan — Lark Docs Standard)**  
> **Đơn vị:** Ahamove Driver Management & Operations Strategy  
> **Phạm vi dữ liệu:** `driver performance.xlsx` (90 ngày: `01/12/2025 – 28/02/2026`) & `[DM] Plan Game Tết 2027 - Đinh Mùi Húc Lộc.xlsx` (sheets `Historical`, `Historical Trend & Timeline`, `Timeline`, `Concept Game`, `Cost Plan`)  
> **Quy ước chỉ số:** Tuần tính từ **Thứ 2 – Chủ Nhật**. Các chỉ số `AR` và `FR` toàn sàn/vùng sử dụng **Weighted AR (`sum(accept)/sum(requested)`)** và **Weighted FR (`sum(completed)/sum(requested)`)** từ dữ liệu raw `Historical` để phản ánh chính xác trọng số dịch vụ `1H` *(khác với dòng `Total` trên sheet `Historical Trend & Timeline` vốn tính trung bình cộng không trọng số của 4 dịch vụ `1H, 2H, 4H, BULKY`)*.

---

# 1. TÓM TẮT THỰC THI (EXECUTIVE SUMMARY)

## 📊 Executive Summary (Pyramid Principle — Kết luận Trọng tâm)

1. **Áp lực Nén Lịch Kỷ Lục Mùa Tết Đinh Mùi 2027 (Critical Complication):** Năm 2026 (Mùng 1 Tết `17/02/2026`), khoảng đệm từ Tết Dương lịch (`01/01`) đến Tết Âm lịch dài **47 ngày (~6.5 tuần)**. Năm 2027 (Mùng 1 Tết Đinh Mùi `06/02/2027`), Tết Âm lịch đến **sớm hơn 11 ngày**, ép toàn bộ chu kỳ từ Tết Dương lịch (`01/01/2027`) đến ngày bắt đầu nghỉ Tết (`04/02/2027` — 28 Tết) xuống **chỉ còn đúng 34 ngày làm việc (~5 tuần)**. Chỉ 1 tuần sau Tết Dương lịch, thứ Sáu `08/01/2027` đã bước vào **Mùng 1 Tháng Chạp (`01/12 ÂL`)** — triệt tiêu hoàn toàn vùng đệm phục hồi nguồn cung trước cao điểm.
2. **Ngưỡng Gãy Cung – Cầu Cận Tết (`165K–190K` đơn/ngày & `Utilization > 85%`):** Khi sản lượng tuần Rằm Tháng Chạp (`02/02–08/02/2026`) đạt đỉnh **`1,349,641` đơn/tuần** (`192,806` đơn/ngày) và tuần Ông Công Ông Táo (`09/02–15/02/2026`) lập kỷ lục ngày **`230,385` đơn** (`23/12 ÂL`), tài xế rơi vào trạng thái bão hòa năng lực (`Utilization` **85.4%–89.2%**) và kén đơn dữ dội (**`Noti AR` sụt từ `75.5%` xuống `56.7%`**, cá biệt ngày cao điểm chỉ còn **`49.6%`**). Hệ quả là **`FR` toàn quốc lao dốc hơn `-12.0pp`** từ đỉnh **`81.78%`** xuống đáy **`69.71%`** (riêng **`HAN FR` sập xuống `64.5%`**, ngày Chủ Nhật `08/02` chạm **`46.3%`**).
3. **Điểm Mù Đứt Gãy Hậu Tết (`T+1` Supply Lag):** Ngay tuần đi làm lại sau Tết (`23/02–28/02/2026`, Mùng 7–12 ÂL), cầu bật lại gần mức bình thường (**`127,795` đơn/ngày**, đạt `143,659` đơn vào Mùng 9 Tết) nhưng nguồn cung Active Drivers hụt **`-26.0%`** (`10,637` vs `14,400+` tài xế/ngày; **`HAN` hụt `-32%`**, nhóm `PT` hụt `-37.7%` so với đỉnh, `FT` hụt `-26.2%`), cộng với tỷ trọng thưởng bị cắt sâu còn **`1.34%`** thu nhập. Điều này kéo `FR` tuần `T+1` kẹt ở **`73.05%`** (`HAN FR = 64.9%`, ngày Vía Thần Tài Mùng 10 ÂL `26/02` sập toàn quốc xuống **`65.6%`**).
4. **Hành động Bắt buộc Cho Operation Plan 2027:** Cần kích hoạt tuyển mới `NIM` & đội `Baga Bulky` trước `15/01/2027`; tách **25–30% quỹ Thưởng Tuần** sang **Flash Bonus Khung Vàng cuối tuần** có ràng buộc `Noti AR ≥ 65%` / `Auto-Accept`; **kéo dài Game Tết *Đinh Mùi Húc Lộc* thêm 5 ngày** (từ `29/01` sang hết **`03/02/2027` — 27 Tết**); và bổ sung ngay **Gói Thưởng Khai Xuân (`11/02–21/02/2027`)** để vá khoảng trống lịch đón sóng Valentine (`14/02`) và Vía Thần Tài (`15/02`).

---

## 🎯 Mục Tiêu Kinh Doanh (S-C-R Framework) & Bộ KPI Chốt Chặn 2027

*   **Situation (Bối cảnh):** Mùa cao điểm Tết 2027 bị nén 11 ngày, khiến sóng mua sắm B2B/SME sau Tết Dương lịch cộng hưởng trực tiếp với sóng Rằm Tháng Chạp và Ông Công Ông Táo trong vỏn vẹn 4 tuần liên tiếp (`04/01 – 31/01/2027`).
*   **Complication (Thách thức):** Các lỗ hổng thiết kế hiện tại trong lịch trình dự kiến (`Timeline` & `Concept Game`) gồm: (1) Game Tết đang dừng sớm vào `29/01/2027` (22 Tết), bỏ rơi đúng ngày đỉnh Ông Công Ông Táo `30/01` và 3 ngày cận Tết `01–03/02`; (2) Quỹ thưởng tuần dồn vào Thứ Hai gây hụt động lực cuối tuần; (3) Tuần `T+1` sau Tết (`15/02–21/02/2027`, gồm Vía Thần Tài & Rằm Tháng Giêng) đang bỏ trống hoàn toàn trên `Timeline`.
*   **Resolution (Định hướng Hành động):** Chuyển dịch từ mô hình *"Thưởng tuần cào bằng"* sang *"Điều phối Động theo Điểm gãy Cung – Cầu"*, đồng bộ lịch Game Tết – Thưởng Ca – Hạ cánh mềm gói `4H` – Khai xuân `T+1` để bảo vệ bộ KPI mục tiêu từ sheet `Concept Game`:

| Khu vực / Nhóm Chỉ số | Acceptance Rate (`AR`) | Fulfillment Rate (`FR`) | Tỷ lệ Tham gia Game | Retention Rate | Chỉ số Kiểm soát Phụ trợ (Guardrail KPIs) |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Hà Nội (`HAN`)** | **`≥ 85.0%`** | **`≥ 80.0%`** | `≥ 60.0%` | **`≥ 80.0%`** | `Noti AR ≥ 62%` tuần `T-2`; `Cancel PoC ≤ 12.0%` |
| **TP.HCM (`SGN`)** | **`≥ 93.0%`** | **`≥ 85.0%`** | `≥ 60.0%` | **`≥ 85.0%`** | `Noti AR ≥ 68%` tuần `T-2`; `Cancel PoC ≤ 9.5%` |
| **Tỉnh Mở rộng (`EXP`)** | **`≥ 90.0%`** | **`≥ 85.0%`** | `≥ 40.0%` | **`≥ 85.0%`** | `Turn rate vs estimate ≥ 95%`; Feedback hài lòng `≥ 92%` |
| **Toàn Quốc (`NW`)** | **`≥ 89.0%`** | **`≥ 82.0%`** | **`≥ 58.0%`** | **`≥ 82.5%`** | `Auto-Accept ≥ 60%`; `Cancel Total ≤ 16.0%`; `Return CR ≤ 18%` |

---

# 2. KHUNG PHÂN TÍCH CHIẾN LƯỢC & BÁO CÁO TUẦN (ANALYSIS FRAMEWORK)

## 2.1. Phân Tích Mô Tả (Descriptive Analysis — Bức Tranh Tuần, Ngày Đỉnh & Tài Xế)

### A. Tổng Quan Hiệu Suất Theo Tuần (Thứ 2 – Chủ Nhật): Từ Trước Tết DL Đến Sau Tết ÂL

Bảng dưới đây tổng hợp đầy đủ **10 tuần vận hành liên tiếp (Thứ 2 – Chủ Nhật)** từ tuần Baseline Noel (`22/12/2025`) đến hết tuần hồi phục sau Tết `T+1` (`28/02/2026`):

| Tuần (Thứ 2 – Chủ Nhật) | Giai đoạn Âm lịch | Tổng Req (Đơn/ngày) | Completed | Weighted AR | Weighted FR (HAN / SGN / EXP) | Avg Active Drv / Ngày | Online/Tx (Util %) | Noti AR | CR Total (CR PoC) | EPH (Thưởng %) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **W0:** `22/12–28/12/2025` *(Baseline Noel)* | `03/11–09/11` | `1,013,248` (`144,750`) | `809,381` | `90.10%` | **`79.88%`** (`76.6%` / `82.5%` / `85.9%`) | `14,406` | `5.62h` (`78.97%`) | `72.85%` | `17.06%` (`11.17%`) | `48.2K` (`3.85%`) |
| **W1:** `29/12–04/01/2026` *(Tết Dương Lịch)* | `10/11–16/11` | `892,569` (`127,510`) | `705,343` | `89.06%` | **`79.02%`** (`72.3%` / `85.0%` / `85.6%`) | **`12,289`** | `5.70h` (`76.69%`) | `74.52%` | `15.97%` (`10.82%`) | `49.3K` (`4.48%`) |
| **W2:** `05/01–11/01/2026` *(Sau Tết DL 1)* | `17/11–23/11` | `984,175` (`140,596`) | `803,681` | `91.77%` | **`81.66%`** (`77.5%` / `85.0%` / `87.2%`) | `14,470` | `5.57h` (`77.17%`) | **`75.45%`** | `15.44%` (`10.35%`) | `46.9K` (`2.65%`) |
| **W3:** `12/01–18/01/2026` *(B2B/Bulky sớm)* | `24/11–30/11` | `1,043,722` (`149,103`) | `853,561` | **`92.11%`** | **`81.78%`** (`77.7%` / `85.1%` / `86.6%`) | `14,962` | `5.66h` (`78.57%`) | `74.11%` | `16.53%` (`11.17%`) | `48.9K` (`3.65%`) |
| **W4:** `19/01–25/01/2026` *(Đầu Tháng Chạp)* | `01/12–07/12` | `1,057,756` (`151,108`) | `836,692` | `89.66%` | **`79.10%`** (`73.2%` / `84.2%` / `85.5%`) | `14,674` | `5.67h` (`80.05%`) | `71.98%` | `17.48%` (**`11.91%`**) | `50.3K` (`2.52%`) |
| **W5:** `26/01–01/02/2026` *(Sát Rằm Chạp)* | `08/12–14/12` | `1,132,391` (`161,770`) | `895,029` | `89.78%` | **`79.04%`** (`75.2%` / `82.0%` / `84.5%`) | `15,186` | `5.74h` (`81.91%`) | `69.80%` | `17.36%` (`11.79%`) | `52.0K` (`2.77%`) |
| **W6:** `02/02–08/02/2026` *(Đỉnh Rằm Chạp)* | `15/12–21/12` | **`1,349,641`** (**`192,806`**) | **`999,193`** | `85.41%` | **`74.03%`** (`70.4%` / `76.5%` / `80.6%`) | **`15,428`** | `6.04h` (**`85.59%`**) | **`60.90%`** | **`18.00%`** (`11.70%`) | `59.6K` (`2.21%`) |
| **W7:** `09/02–15/02/2026` *(Ông Táo & Về quê)* | `22/12–28/12` | `1,194,752` (`170,679`) | `832,881` | **`81.17%`** | **`69.71%`** (**`64.5%`** / `74.1%` / `77.6%`) | **`11,652`** | **`6.38h`** (`85.38%`) | **`56.69%`** | `17.09%` (`9.99%`) | **`73.7K`** (`2.37%`) |
| **W8:** `16/02–22/02/2026` *(Tuần Nghỉ Tết)* | `29/12–06/01` | `135,884` (`19,412`) | `95,533` | `81.92%` | **`70.30%`** (**`58.4%`** / `80.9%` / `68.7%`) | `2,071` | `5.24h` (`58.97%`) | `76.18%` | `12.43%` (`8.55%`) | `57.6K` (`2.61%`) |
| **W9:** `23/02–28/02/2026` *(Hậu Tết T+1, 6d)* | `07/01–12/01` | `766,771` (`127,795`) | `560,139` | `82.92%` | **`73.05%`** (**`64.9%`** / `80.8%` / `78.0%`) | **`10,637`** | `5.64h` (`80.82%`) | `62.74%` | `16.03%` (`10.67%`) | `57.7K` (**`1.34%`**) |

*(Ghi chú: Tuần `W9` chỉ có 6 ngày do phạm vi dữ liệu raw kết thúc ngày `28/02/2026`.)*

---

### B. Tóm Tắt Tình Hình Vận Hành Từng Giai Đoạn (6 Pha Chu Kỳ Tết)

1. **Giai đoạn 1 — Tết Dương Lịch (`W1: 29/12/2025 – 04/01/2026`):** Sản lượng giảm `-11.9%` WoW do kỳ nghỉ `01–04/01`, nhưng ngày `31/12` bùng phát đỉnh cục bộ **`190,522` đơn** gây quá tải tạm thời. Nguồn cung toàn quốc hụt `-14.7%` (riêng `HAN` giảm từ `6,471` xuống `5,022` tx/ngày = `-22.4%`), kéo `HAN FR` tụt xuống `72.3%` trong khi `SGN FR` giữ vững `85.0%`.
2. **Giai đoạn 2 — Phục hồi & Sóng B2B Đầu Mùa (`W2–W3: 05/01 – 18/01/2026`):** Đây là *"Vùng Vàng Ổn Định"* của toàn chu kỳ. Nhu cầu tăng đều từ `140.6K` lên `149.1K` đơn/ngày, nguồn cung quay lại `14,470 – 14,962` tx/ngày giúp **`AR` đạt đỉnh `92.11%` và `FR` đạt đỉnh `81.78%`**. Điểm lưu ý duy nhất là tỷ lệ bật Auto-Accept (`aa_pct`) ở `W2` sụt bất thường về **`8.88%`** (so với mức nền `61%–67%`) và sóng đơn `BULKY` xuất hiện sớm vào `15–16/01`.
3. **Giai đoạn 3 — Tiền Cao Điểm Tháng Chạp (`W4–W5: 19/01 – 01/02/2026`):** Bước vào `01/12 – 14/12 ÂL`, cầu tăng từ `151.1K` lên `161.8K` đơn/ngày. `Utilization` vượt ngưỡng cảnh báo **`80.05% → 81.91%`**. Dù nguồn cung `W5` tăng lên `15,186` tx/ngày, `Noti AR` bắt đầu trượt dài dưới 70% (`69.80%`) và `CR PoC` chạm đỉnh `11.91%`, khiến `FR` không vượt nổi ngưỡng `79.1%`.
4. **Giai đoạn 4 — Siêu Cao Điểm Rằm Chạp & Ông Công Ông Táo (`W6–W7: 02/02 – 15/02/2026`):** Toàn hệ thống chịu cú sốc kép:
   * **`W6` (15–21/12 ÂL):** Đỉnh sản lượng tuần lớn nhất năm (**`1,349,641` đơn**, tăng `+19.2%` WoW), nguồn cung đạt đỉnh tuyệt đối **`15,428` tx/ngày**, nhưng `Util` vọt lên **`85.59%`** làm `Noti AR` sập `-8.9pp` xuống `60.90%` và `CR` vọt lên đỉnh `18.00%` → `FR` rơi xuống `74.03%`.
   * **`W7` (22–28/12 ÂL):** Cầu đầu tuần vượt `222K–230K` đơn/ngày nhưng nguồn cung lao dốc **`-24.5%` WoW** (còn `11,652` tx/ngày) do làn sóng tài xế về quê từ sau ngày 23 Tết. Dù nhóm tài xế bám trụ chạy kỷ lục **`6.38h/ngày`** (`10.90 stops/ngày`, `EPH 73.7K/h`, thu nhập **`469.8K VNĐ/ngày`**), `Noti AR` chạm đáy **`56.69%`** và `FR` sập xuống đáy **`69.71%`** (`HAN` chỉ còn `64.5%`).
5. **Giai đoạn 5 — Tuần Nghỉ Tết Nguyên Đán (`W8: 16/02 – 22/02/2026`):** Sản lượng thu hẹp còn ~`13.6%` ngày thường (`19,412` đơn/ngày), tổng Active Drivers còn `2,071` tx/ngày. **Phân hóa vùng miền cực đoan:** `SGN` duy trì `1,177` tx/ngày và giữ `FR = 80.9%`, trong khi `HAN` chỉ còn `617` tx/ngày (ngày Mùng 1 Tết chỉ còn **`123` tài xế**) khiến `HAN FR` sập về `58.4%` (`38.4%` ngày Mùng 1).
6. **Giai đoạn 6 — Hậu Tết Khai Xuân `T+1` (`W9: 23/02 – 28/02/2026`):** Cầu phục hồi thần tốc về **`127,795` đơn/ngày** (~89% mức bình thường, riêng `25–27/02` đạt `141K–143.7K` đơn/ngày), nhưng nguồn cung chỉ mới quay lại `10,637` tx/ngày (**thiếu hụt ~`3,800 – 4,500` tx/ngày**). Tỷ trọng thưởng cắt giảm xuống **`1.34%`** khiến `FR` tuần `T+1` chỉ đạt **`73.05%`** (`HAN 64.9%`).

---

### C. Insights Các Ngày Có Lượng Volume Lớn & Điểm Gãy Đột Biến (Peak-Volume Days)

Bảng dưới đây bóc tách **12 ngày có sản lượng đột biến hoặc điểm gãy SLA điển hình** từ raw data:

| Ngày (Thứ \| Âm lịch) | Tổng Req | Cơ cấu (`1H` / `2H` / `4H` / `BULKY`) | Active Drv (`HAN` / `SGN`) | Util % | Noti AR | CR Total | EPH (`K/h`) | Weighted FR (`HAN` / `SGN`) | Hiện tượng & Insight Vận hành |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`31/12/2025`** *(T4 \| 12/11)* | **`190,522`** | `148.9K` / `21.7K` / `14.1K` / `3.3K` | `14,295` (`6.2K` / `7.0K`) | `84.4%` | `69.6%` | `15.4%` | `57.6K` | **`70.3%`** (`63.2%` / `77.5%`) | **Đỉnh Tất niên DL:** `1H` tăng vọt +32% trong khi cung rục rịch nghỉ lễ → HAN thiếu tải nặng. |
| **`15/01/2026`** *(T5 \| 27/11)* | `175,408` | `120.1K` / `27.2K` / `12.5K` / **`13.0K`** | `16,580` (`7.3K` / `8.0K`) | `80.8%` | `73.7%` | `16.7%` | `49.1K` | **`83.7%`** (`81.7%` / `85.0%`) | **Sóng B2B/Quà Tết sớm:** **`BULKY` tăng 2.1x** (`13.0K`), `2H` tăng 52%, nhưng cung đủ nên FR rất khỏe. |
| **`16/01/2026`** *(T6 \| 28/11)* | `171,862` | `121.2K` / `22.0K` / `12.6K` / **`13.2K`** | `16,366` (`7.2K` / `7.9K`) | `81.5%` | `73.1%` | `17.4%` | `51.5K` | **`81.7%`** (`78.9%` / `83.5%`) | Nối tiếp sóng `BULKY` đỉnh cao (`13,153` đơn); sang T7 `17/01` cung nghỉ cuối tuần làm HAN FR tụt `68.2%`. |
| **`02/02/2026`** *(T2 \| 15/12)* | **`202,831`** | `146.3K` / **`31.7K`** / `12.4K` / `10.2K` | `16,733` (`7.8K` / `7.8K`) | `85.5%` | `69.2%` | `16.7%` | `61.6K` | **`79.4%`** (`77.8%` / `80.6%`) | **Rằm Tháng Chạp:** Vượt ngưỡng `200K` đơn lần đầu; nhờ Thứ Hai trả thưởng `537.3M` giữ chân cung nên FR vẫn trụ gần `80%`. |
| **`06/02/2026`** *(T6 \| 19/12)* | **`225,126`** | `173.1K` / `27.5K` / **`16.3K`** / `5.9K` | `16,258` (`7.8K` / `7.4K`) | **`87.6%`** | **`58.5%`** | `18.2%` | `62.8K` | **`70.0%`** (`67.1%` / `71.5%`) | **Vỡ trận Cuối tuần:** `4H` lập đỉnh `16,310`; không có thưởng ngày (chỉ chi `6.0M`), `Noti AR` sập `58.5%`, FR rơi `-5.7pp` trong 1 ngày. |
| **`08/02/2026`** *(CN \| 21/12)* | `145,060` | `119.6K` / `14.8K` / `6.1K` / `2.8K` | `9,637` (**`3.6K`** / `5.2K`) | `85.1%` | **`49.6%`** | `18.2%` | `68.7K` | **`60.3%`** (**`46.3%`** / `72.8%`) | **Sập Cung Chủ Nhật HAN:** Tài xế HAN nghỉ đồng loạt (`7.1K → 3.6K`), `Noti AR` tụt đáy `49.6%` → HAN FR sập dưới 50%. |
| **`09/02/2026`** *(T2 \| 22/12)* | **`230,262`** | `179.8K` / **`41.3K`** / **`0.1K`** / `7.0K` | `14,899` (`6.6K` / `7.2K`) | `87.3%` | **`50.6%`** | `16.1%` | **`78.8K`** | **`66.1%`** (**`58.0%`** / `73.3%`) | **Ngắt `4H` + Đỉnh 22 Tết:** Gói `4H` ngắt từ `6K–16K` về `120` đơn đẩy `2H` vọt gấp đôi lên `41.3K`; `EPH` đỉnh năm `78.8K/h`. |
| **`10/02/2026`** *(T3 \| 23/12)* | **`230,385`** | `181.0K` / **`40.4K`** / **`0.1K`** / `6.9K` | `15,665` (`7.4K` / `7.2K`) | `87.9%` | `55.5%` | `18.3%` | `67.3K` | **`71.1%`** (`67.8%` / `73.5%`) | **Kỷ Lục Lịch Sử Toàn Năm (Ông Công Ông Táo):** Đỉnh tuyệt đối `230,385` đơn; cung tăng nhẹ cứu FR nhích lên `71.1%`. |
| **`11/02/2026`** *(T4 \| 24/12)* | **`222,526`** | **`182.1K`** / `33.9K` / `0` / `4.6K` | `14,368` (`7.0K` / `6.5K`) | **`89.2%`** | `56.7%` | `18.4%` | `72.0K` | **`67.2%`** (`64.5%` / `69.2%`) | **Làn sóng Về Quê bắt đầu:** `1H` lập đỉnh `182.1K`; cung bắt đầu rụng `-1,300` tx/ngày, `Util` chạm trần **`89.2%`**. |
| **`12/02/2026`** *(T5 \| 25/12)* | **`207,194`** | `169.5K` / `32.9K` / `0` / `3.5K` | `12,987` (`6.0K` / `6.1K`) | `87.8%` | `54.7%` | `17.5%` | `75.3K` | **`68.0%`** (`63.4%` / `72.2%`) | Cung mất thêm `-1,381` tx (chỉ còn `13.0K`), sau đó rơi tự do sang `11.3K` (`13/02`) → `7.7K` (`14/02`) → `4.6K` (`15/02`). |
| **`25/02/2026`** *(T4 \| 09/01)* | `143,659` | `100.4K` / **`28.3K`** / `5.9K` / `7.6K` | `11,339` (`4.7K` / `5.7K`) | `82.0%` | `61.5%` | `14.5%` | `59.6K` | **`73.0%`** (`63.1%` / `82.7%`) | **Bật Cầu Hậu Tết:** Đơn hàng B2B/2H mở lại mạnh mẽ (`28.3K` đơn `2H`), HAN tiếp tục kẹt dưới ngưỡng `65%`. |
| **`26/02/2026`** *(T5 \| 10/01)* | `140,762` | `101.8K` / `24.1K` / `7.9K` / `5.5K` | `10,588` (`4.6K` / `5.2K`) | `86.1%` | **`53.8%`** | **`18.6%`** | `67.5K` | **`65.6%`** (`63.1%` / **`66.8%`**) | **Cú sốc Vía Thần Tài (Mùng 10 Giêng):** Cung sụt `-751` tx, `Noti AR` rơi xuống `53.8%`, `CR` vọt `18.6%` làm **`SGN` sập `-15.9pp`**. |

**3 Quy luật Cốt tử Từ Dữ liệu Ngày Cao Điểm:**
*   **Quy luật Chuyển dịch Dịch vụ (`4H → 1H/2H`):** Từ `22/12 ÂL`, việc khóa/ngắt dịch vụ `4H` (`16.3K → 0` đơn) dồn toàn bộ hàng giao ghép sang `2H` (tăng gấp đôi từ `~20K` lên **`40.4K–41.3K` đơn/ngày**) và `1H` (`~180K–182K` đơn/ngày).
*   **Quy luật Bốc hơi Nguồn cung Từ 24 Tết:** Đỉnh nguồn cung là ngày `03/02` (**`16,991` tx**). Sau ngày Ông Công Ông Táo (`23/12 ÂL`: `15,665` tx), hệ thống mất bình quân **`1,300 – 3,500` tài xế mỗi ngày** liên tục từ 24 đến 28 Tết, trong khi cầu tới 25 Tết vẫn trên `207,000` đơn/ngày.
*   **Quy luật Sập Cuối Tuần Tại HAN & Đỉnh Hậu Tết:** Bất kỳ cuối tuần nào từ giữa tháng 1 trở đi (`17/01`, `31/01`, `08/02`), nguồn cung tại `HAN` đều rụng `15%–49%` vào Thứ Bảy – Chủ Nhật khiến `HAN FR` sập sớm hơn `SGN`. Sang hậu Tết, ngày **Mùng 10 Vía Thần Tài** là bẫy đứt gãy cung-cầu lớn nhất quý I.

---

### D. Tình Hình Hoạt Động Của Tài Xế Theo 5 Phân Khúc (`FT`, `PT`, `NLM`, `NIM`, `Return`)

| Pha Vận Hành | Phân khúc | Avg Active Drv/Ngày | Online/Tx (`h`) | Stops/Tx | EPH (`K/h`) | Noti AR | Cancel Rate (Total) | Đánh giá Hành vi Cốt lõi |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Sau Tết DL**<br>`05/01–18/01` | `FT` / `PT`<br>`NLM` / `NIM` / `Return` | `3,988` / `7,929`<br>`1,574` / `757` / `448` | `7.7h` / `4.7h`<br>`5.2h` / `5.1h` / `4.7h` | `12.8` / `7.4`<br>`7.9` / `7.4` / `7.2` | `52.3` / `46.4`<br>`43.1` / `40.3` / `43.4` | `75.3%` / `70.0%`<br>`93.8%` / `93.1%` / `71.6%` | `14.6%` / `17.0%`<br>`16.4%` / `14.3%` / `19.7%` | Nền ổn định; `NLM` & `NIM` nhận noti cực tốt (`>93%`). |
| **Đỉnh Rằm Chạp**<br>`02/02–08/02` | `FT` / `PT`<br>`NLM` / `NIM` / `Return` | **`4,128`** / **`9,193`**<br>`1,443` / **`322`** / `321` | `8.3h` / `5.2h`<br>`5.7h` / `5.0h` / `4.9h` | `14.9` / `8.6`<br>`9.2` / `7.3` / `7.3` | `64.3` / `58.1`<br>`53.0` / `47.0` / `53.7` | `59.5%` / `58.2%`<br>`86.2%` / `79.4%` / `62.5%` | `15.8%` / `19.1%`<br>`19.1%` / `18.2%` / **`25.9%`** | `PT` đổ ra chạy đông (`+1,264` tx); **`NIM` đứt nguồn tuyển** (`322` tx); `Return` hủy vọt `25.9%`. |
| **Tuần Ông Táo**<br>`09/02–13/02` | `FT` / `PT`<br>`NLM` / `NIM` / `Return` | `3,824` / `8,015`<br>`1,049` / `411` / `536` | **`8.4h`** / **`5.7h`**<br>**`6.1h`** / `5.8h` / `5.6h` | **`15.4`** / **`9.8`**<br>**`10.1`** / `8.7` / `8.6` | **`78.4`** / **`72.5`**<br>`65.7` / `56.9` / `65.8` | `57.5%` / **`49.8%`**<br>**`78.1%`** / `75.0%` / `58.5%` | `15.0%` / `18.4%`<br>`19.3%` / `18.9%` / **`26.2%`** | `PT` kén đơn cực đoan (`Noti AR 49.8%`); `NLM` giữ vai trò lá chắn (`78.1%`); `Return` hủy `26.2%`. |
| **Hậu Tết `T+1`**<br>`23/02–28/02` | `FT` / `PT`<br>`NLM` / `NIM` / `Return` | **`3,047`** / **`5,724`**<br>**`726`** / `633` / `497` | `7.6h` / `4.7h`<br>`5.6h` / `5.1h` / `4.9h` | `13.6` / `7.9`<br>`9.1` / `7.5` / `7.5` | `61.5` / `57.1`<br>`53.0` / `45.7` / `51.7` | `63.9%` / `57.4%`<br>`87.1%` / `82.1%` / `70.5%` | `13.7%` / `17.1%`<br>`18.9%` / `16.3%` / `20.6%` | **`PT` hụt `-37.7%`**, **`NLM` hụt `-49.7%`**, **`FT` hụt `-26.2%`** so với đỉnh → nguyên nhân gốc sập FR `T+1`. |

*   **`FT` (Full-Time — Xương sống gánh tải):** Chiếm ~27% quân số nhưng chạy **`8.3–8.4h/ngày`**, hoàn thành **`14.9–15.4 stops/tx`**, kỷ luật hủy tốt nhất (`13.7%–15.8%`). Mất 1,081 `FT` trong tuần `T+1` tương đương mất gần `15,000 stops/ngày`.
*   **`PT` (Part-Time — Cung co giãn nhưng kén đơn nặng nhất):** Mở rộng lên `9,193` tx/ngày ở tuần Rằm Chạp, nhưng sang tuần Ông Táo `Noti AR` tụt xuống **`49.8%`** (từ chối hơn 1 nửa đơn bắn vào app) và hậu Tết bốc hơi gần `3,500` tx/ngày.
*   **`NLM` & `NIM` (Tân binh — Lá chắn `Noti AR`):** Luôn giữ `Noti AR` cao hơn `PT/FT` từ **`+18pp đến +28pp`** (`75.0%–93.8%`), đóng vai trò hấp thụ các đơn xa/khó trong cao điểm. Tuy nhiên `NIM` bị ngắt nguồn tuyển ngay trước Rằm Chạp (`322` tx/ngày) và `NLM` bị churn gần một nửa sau Tết.
*   **`Return` (Kích hoạt lại — Rủi ro Fraud/Cancel):** Nhóm `Return` tăng lên `536` tx/ngày tuần cận Tết nhưng tỷ lệ hủy (`Cancel Rate`) vọt lên **`25.9% – 26.2%`** (cao gấp 1.7 lần `FT`), chứng tỏ kéo tài xế ngủ đông bằng thưởng không kèm điều kiện chất lượng sẽ làm tăng nhiễu điều phối.

---

## 2.2. Phân Tích Chẩn Đoán (Diagnostic Analysis — Điều Tra Nguyên Nhân Gốc Rễ)

```mermaid
flowchart LR
    A["Áp lực Cầu >190K đơn/ngày & Ngắt gói 4H"] --> B["Utilization vọt 85.4%–89.2%"]
    B --> C["EPH tự nhiên tăng 60K–78.8K/h (Income Target đạt sớm)"]
    C --> D["Cherry-picking: Noti AR tụt 75% → 49.6%, LCD giảm 44.7%"]
    E["Thưởng dồn cục Thứ Hai (~550M/ngày); T6–CN ~5M/ngày"] --> F["Cuối tuần HAN sập cung (-49% CN 08/02)"]
    G["Lệch cấu trúc lao động ngoại tỉnh HAN & Cắt thưởng T+1 còn 1.34%"] --> H["T+1 hụt 3,800+ tx/ngày & Sập Vía Thần Tài"]
    D --> I["FR toàn quốc sập 81.8% → 69.7% (HAN 46.3%–64.5%)"]
    F --> I
    H --> I
```

1. **Hiệu ứng Ngưỡng Thu nhập & Kén đơn (`Income Target Effect & Cherry-Picking`):** Khi `Utilization` vượt ngưỡng `85%`, thu nhập giờ tự nhiên (`EPH`) tăng từ `48K/h` lên `60K–78.8K/h` (`360K–470K VNĐ/ngày`). Tài xế nhanh chóng đạt mục tiêu thu nhập trong ngày nên chuyển sang chiến lược *"kén đơn gần/đơn ghép tiện đường"*, kéo `Noti AR` từ `75%` xuống `50–58%` và tỷ lệ tài xế kỷ luật hủy thấp (`lcd_driver`) từ `54%` xuống `44.7%`.
2. **Lệch pha Cấu trúc Chi trả Thưởng (`Reward Timing Misalignment`):** Dữ liệu chi thưởng theo ngày trong tuần cho thấy trung bình Thứ Hai chi **`34.3M VNĐ`** (các Thứ Hai trả thưởng tuần đạt **`493M – 578.8M VNĐ`**), trong khi Thứ Sáu (`5.7M`), Thứ Bảy (`3.4M`) và Chủ Nhật (`2.1M`) gần như trắng tay. Cụ thể tuần `02/02–08/02`, các ngày Thứ Năm–Chủ Nhật chỉ chi `4.7M–6.0M VNĐ/ngày` toàn quốc — hoàn toàn mất lực giữ tài xế online cuối tuần! Sang tuần `T+1`, tỷ trọng thưởng trên thu nhập rơi xuống đáy **`1.34%`**, không đủ bù chi phí cơ hội để kéo tài xế ngoại tỉnh quay lại Hà Nội sớm.
3. **Điểm nghẽn Đóng gói `4H` & Lỗi Bật Auto-Accept (`aa_pct`):**
   * Việc ngắt thẳng dịch vụ `4H` từ `22/12 ÂL` dồn tức thời ~`14,000–16,000` đơn/ngày sang `1H/2H` đúng thời điểm cung bắt đầu rút quân.
   * Tuần `05/01–11/01/2026` ghi nhận tỷ lệ tài xế bật Auto-Accept (`aa_pct`) tụt bất thường từ `20.9%–66.0%` xuống **`8.88%`** trước khi phục hồi lên `61.39%` ở tuần `12/01` — cần rà soát kỹ thuật/chính sách app đầu năm để không tái diễn sự cố này vào tuần `04/01/2027`.

---

## 2.3. Phân Tích Dự Báo (Predictive Analysis — Bản Đồ Ánh Xạ & Dự Phóng Lịch Tết Đinh Mùi 2027)

Dựa trên sheet `Timeline` (khung ngày `2026–2027`) và hệ số mùa vụ Âm lịch từ dữ liệu 2026 *(với giả định sản lượng nền giữ tương đương 2026 ± 5%)*, bảng dưới đây ánh xạ từng tuần **Thứ 2 – Chủ Nhật** của giai đoạn Tết DL → Sau Tết ÂL 2027:

| Tuần Kế hoạch 2027 (T2 – CN) | Khung Âm lịch & Sự kiện (`Timeline`) | Chương trình Đã Lên Lịch Trên File Excel | Dự báo Cầu/Ngày & Vùng Rủi Ro (90% CI) | Cảnh báo Đứt Gãy & Lỗ Hổng Kế Hoạch 2027 |
| :--- | :--- | :--- | :--- | :--- |
| **W1-27:** `28/12/26 – 03/01/27`<br>*(Tuần Tết DL)* | `20/11 – 26/11 ÂL`<br>`31/12` Tết DL | Thưởng Tết DL (`31/12–02/01`), Lookback | **`125K–135K`** (Đỉnh T5 `31/12`: **`185K–195K`**) | Kỳ nghỉ kéo dài T6–CN (`01–03/01`) có thể làm hụt cung HAN cuối tuần sâu hơn 2026 (`FR HAN` dễ tụt `<70%`). |
| **W2-27 (`T-5`):** `04/01 – 10/01/27`<br>*(Sau Tết DL 1)* | `27/11 – 03/12 ÂL`<br>**`08/01` = Mùng 1 Chạp** | Chương trình Inactive sau Tết DL (tích lượt đợt 1) | **`148K–160K`** (Bắt đầu có sóng `BULKY` T6–T7) | **Rủi ro Nén lịch:** Chưa kịp hồi cung sau Tết DL đã chạm Mùng 1 Chạp; dễ tái diễn sự cố tụt `Auto-Accept` đầu năm & `Return CR > 20%`. |
| **W3-27 (`T-4`):** `11/01 – 17/01/27`<br>*(Tiền Rằm Chạp)* | `04/12 – 10/12 ÂL` | Thưởng tuần đặc biệt (tích lượt đợt 2), Lookback | **`160K–175K`** (`BULKY` `11K–13K`/ngày) | **Chốt chặn `NIM`:** Phải đạt đỉnh tuyển mới & trang bị `Baga Bulky` trước `15/01`, nếu trễ sẽ lặp lại cảnh hụt `NIM` (`322` tx) như 2026. |
| **W4-27 (`T-3`):** `18/01 – 24/01/27`<br>*(Tuần Rằm Chạp)* | `11/12 – 17/12 ÂL`<br>**`22/01` Rằm Chạp** | **Game Tết (`18/01` khởi chạy)** + Thưởng tuần Tết 1 | **`180K–205K`** (`Util` vượt **`84%–86%`**) | Tương ứng pha `W6` năm 2026; T6 `22/01`–CN `24/01` cực kỳ dễ sập `FR` cuối tuần ở HAN nếu thiếu Flash Bonus cuối tuần. |
| **W5-27 (`T-2`):** `25/01 – 31/01/27`<br>*(Siêu Cao Điểm)* | `18/12 – 24/12 ÂL`<br>**`30/01` Ông Táo (T7)** | Thưởng tuần Tết 2 + Livestream lì xì (`30/01`)<br>⚠️ **Game Tết dừng `29/01`** | **`210K–235K+`** (Đỉnh T4 `27/01`–T7 `30/01`) | **LỖ HỔNG NGHIÊM TRỌNG NHẤT:** Dừng Game Tết vào T6 `29/01 (21 Tết)` bỏ rơi đúng ngày đỉnh Ông Táo `30/01` & Chủ Nhật `31/01 (24 Tết)` khi tx bắt đầu về quê! |
| **W6-27 (`T-1` & Tết):** `01/02 – 07/02/27`<br>*(Cận Tết & Mùng 1–2)* | `25/12 – 02/01 ÂL`<br>**`04/02` Nghỉ Tết (`06/02` Mùng 1)** | `01–03/02`: Thưởng đặc biệt + Trả thưởng & Recap | `01–03/02`: **`165K–205K`**; `04–07/02`: **`15K–45K`** | **3 ngày sinh tử `01–03/02` (25–27 Tết):** Cung rụng `-25% đến -50%` trong khi cầu còn >`165K` đơn; nếu cắt `4H` sốc sẽ làm sập `FR < 65%`. |
| **W7-27 (`T`):** `08/02 – 14/02/27`<br>*(Tuần Tết & Valentine)* | `03/01 – 09/01 ÂL`<br>**`14/02` Valentine (Mùng 9)** | ⚠️ **Không có chương trình trên `Timeline`** | `08–10/02`: `10K–30K`; **`11–14/02`: `60K–110K`** | **Điểm gãy Valentine:** Mùng 6–9 Tết (`11–14/02`) doanh nghiệp & shop hoa mở lại đúng Chủ Nhật Valentine khi tài xế chưa lên đủ. |
| **W8-27 (`T+1`):** `15/02 – 21/02/27`<br>*(Hậu Tết T+1)* | `10/01 – 16/01 ÂL`<br>**`15/02` Vía Thần Tài; `20/02` Rằm Giêng** | ⚠️ **Bỏ trống hoàn toàn trên `Timeline`** | **`130K–150K`** (Sốc ngay T2 `15/02` Vía Thần Tài) | Lặp lại cú sốc `26/02/2026` (`FR` sập `65.6%`) ngay thứ Hai đầu tuần nếu không có Thưởng Khai Xuân kéo `FT/PT/NLM` lên sớm từ Mùng 6–9 Tết. |

**Định lượng Tác động Retention & LTV Hậu Tết:** Mỗi **`1,000` tài xế `FT/PT`** được kéo quay lại chạy sớm trong tuần `T+1` (`15/02–21/02`) đóng góp trung bình **`~9,500 – 11,000 stops/ngày`** (`~60,000 – 70,000` đơn/tuần), giúp nâng `FR` toàn quốc thêm **`+4.5pp đến +6.0pp`** và giữ chân `NLM` (tránh chi phí tuyển thay thế đắt đỏ đầu quý I).

---

## 2.4. Phân Tích Đề Xuất (Prescriptive Analysis — Kế Hoạch Hành Động Giữ Performance & Giữ Chân Tài Xế)

### 5 Điều Chỉnh Trọng Tâm Cho Operation Plan Tết Đinh Mùi 2027

1. **Kéo dài Game Tết *Đinh Mùi Húc Lộc* thêm 5 ngày (`18/01 → 03/02/2027`, hết 27 Tết) & Chia 2 đợt Quay Vé Vàng:**
   * Tuyệt đối không dừng game ở `29/01 (21 Tết)`. Từ `30/01 – 03/02 (22–27 Tết)`, kích hoạt chế độ **"Tuần Nước Rút — Nhân Đôi/Nhân Ba Lượt Húc"**: hoàn thành mỗi ca sáng/chiều hoặc giữ `Noti AR ≥ 70%` nhận **x2–x3 Lượt Húc & Vé Vàng**.
   * **Cơ cấu Livestream:** Giữ 1 đợt Livestream lì xì ngày `30/01 (23 Tết)` để kích hưng phấn giữa mùa, nhưng **giữ giải đặc biệt (Xe máy điện / Điện thoại / Vé Vàng lớn) sang kỳ Livestream Khai Xuân Mùng 9–10 Tết (`14–15/02`)** với điều kiện tài xế phải mở app hoàn thành tối thiểu `X` đơn trong tuần Khai Xuân để kích hoạt Vé Vàng trúng thưởng.
2. **Tái cấu trúc Ngân sách Thưởng Tuần → Mô hình Hybrid (65% Thưởng Tuần + 35% Flash Bonus Khung Vàng Cuối Tuần):**
   * Bắt đầu từ `W4-27 (18/01)` và đặc biệt `W5-27 (25/01 – 31/01)`, trích **30%–35% quỹ thưởng tuần** chuyển thẳng thành **Thưởng Nóng Theo Ca/Khung Giờ (`11h–13h`, `15h–19h`) vào Thứ Sáu, Thứ Bảy và Chủ Nhật**.
   * **Ràng buộc chống Cherry-picking:** Tài xế chỉ được mở khóa mức thưởng cao nhất (hoặc **Khung Vàng rơi quà Game Tết**) khi duy trì **`Noti AR ≥ 65%` (`HAN`) / `≥ 72%` (`SGN`)** hoặc bật **`Auto-Accept`** trong khung giờ cao điểm — khắc phục triệt để tình trạng `Noti AR` sập về `49.6%` dù thu nhập cao.
3. **Chốt Sớm Nguồn Cung Mới (`NIM`) & Siết Bộ Lọc Chất Lượng Nhóm `Return`:**
   * Đẩy toàn bộ chiến dịch tuyển `NIM` và cấp phát `Baga Bulky` về **trước `15/01/2027` (`T-4`)** để nhóm tân binh kịp qua giai đoạn học việc trước khi bước vào tuần Rằm Chạp (`18/01`).
   * Chương trình *Inactive sau Tết DL (`04/01–10/01`)* phải kèm **Điều kiện Kỷ luật (`Guardrail`):** chỉ ghi nhận lượt Húc/tiền thưởng khi tài xế `Return` đạt `Cancel PoC ≤ 12%` (chặn tình trạng `Return` hủy đơn lên tới `26.2%` như mùa 2026). Kiểm tra kỹ cấu hình Auto-Accept ngay sau `01/01/2027` để giữ `aa_pct ≥ 60%`.
4. **Quy trình "Hạ cánh Mềm" Gói `4H` & Điều phối `MiniHub/AhaHub` (`25/01 – 03/02/2027`):**
   * Không tắt đột ngột gói `4H` vào ngày 22 Tết gây sốc cầu cho `1H/2H`. Áp dụng **cơ chế giới hạn cut-off theo giờ** (ví dụ: đóng nhận đơn `4H` sau 13h00 hoặc 14h00 từ `27/01`, chuyển đổi dần khách hàng sang `2H` có phụ phí cao điểm).
   * Tận dụng nhiệm vụ Game (`Hoàn thành 1 ca MiniHub: +2 lượt`) để kéo lực lượng `PT` nhận ca sáng `08:00–12:00`, giải phóng đội `FT` xử lý đơn `1H/2H/BULKY` khung trưa và chiều.
5. **Bổ sung Chiến dịch "Khai Xuân Lộc Phát" Vá Lỗ Hổng `11/02 – 21/02/2027` (Trọng tâm `HAN` & Nhóm `FT/NLM`):**
   * **`11/02 – 14/02` (Mùng 6–9 Tết, đón Valentine `14/02`):** Tung **Lì Xì Mở Hàng Đầu Năm** (thưởng ngay khi hoàn thành đơn đầu tiên/mốc 5-10 đơn ngày) và **Bonus Giao Hoa/Quà Valentine Chủ Nhật `14/02`**.
   * **`15/02 – 21/02` (Tuần `T+1`: Vía Thần Tài `15/02` & Rằm Tháng Giêng `20/02`):** Gọi điện (Call CHL) & Push Noti cá nhân hóa (tái sử dụng dữ liệu **Lookback 2026 — Danh hiệu Chiến Binh**) tới nhóm `FT` và `NLM` tại Hà Nội từ Mùng 4–5 Tết; kết hợp **Flash Bonus Sáng Vía Thần Tài (`15/02`)** để nâng `Active Drivers` tuần `T+1` từ `74%` (mức 2026) lên **`≥ 88%` baseline**.

### Bảng Kế Hoạch Hành Động Chi Tiết Theo Giai Đoạn (Operation Action Plan 2027)

| Giai đoạn & Tuần (T2–CN) | Trọng tâm & Rủi ro Chính | Action Giữ Performance (`AR / FR / CR`) | Action Giữ Chân & Kéo Cung Tài Xế | KPI Mục tiêu & PIC |
| :--- | :--- | :--- | :--- | :--- |
| **GĐ 1: Tết Dương Lịch**<br>`28/12/26 – 03/01/27` | Đỉnh `31/12` (`~190K`); Nghỉ dài `01–03/01` làm hụt cung HAN cuối tuần. | • Bật Surge/Peak Bonus khung chiều `31/12`.<br>• Mở khóa giới hạn COD balance cho đội Baga xử lý đơn cuối năm. | • Chạy Thưởng Tết DL `31/12–02/01` kèm Lookback 2026.<br>• Đẩy chiến dịch Call/Push giữ `FT` chạy xuyên T6–CN (`01–03/01`). | `NW FR ≥ 79%`<br>`HAN FR ≥ 74%`<br>*(Ops + DM Supply)* |
| **GĐ 2: Khởi động & Chốt Cung Sớm**<br>`04/01 – 17/01/27` (`T-5`, `T-4`) | `08/01` đã là `01/12 ÂL`; rủi ro tụt `Auto-Accept` đầu năm & `Return CR` cao. | • Kiểm tra hệ thống giữ `aa_pct ≥ 60%`.<br>• Gắn điều kiện `CR PoC ≤ 12%` mới tính thưởng Inactive/Đợt 2. | • **Chốt tuyển `NIM` & cấp `Baga Bulky` trước `15/01`**. (Tích lượt đợt 1 & 2)<br>• Kéo `Return` chạy lại bằng chuỗi nhiệm vụ 3–5 ngày liên tục. | `Active Drv ≥ 15,200/d`<br>`NW FR ≥ 82.0%`<br>*(DE + Acquisition)* |
| **GĐ 3: Rằm Chạp & Khởi chạy Game**<br>`18/01 – 24/01/27` (`T-3`) | Cầu vọt `180K–205K`; `Util > 84%`, dễ sập `HAN FR` vào cuối tuần `22–24/01`. | • Trích 30% thưởng tuần sang **Flash Bonus T6–CN (`15h–19h`)**.<br>• Điều kiện thưởng: `Noti AR ≥ 65%` hoặc bật `AA`. | • Ra mắt **Game Tết *Đinh Mùi Húc Lộc*** (`18/01`).<br>• Mở **Khung Vàng Game** vào cuối tuần & ca trưa để giữ `PT/NLM` online. | `HAN FR ≥ 78%`<br>`SGN FR ≥ 85%`<br>`Noti AR ≥ 70%` *(Ops + Product)* |
| **GĐ 4: Siêu Cao Điểm Ông Táo**<br>`25/01 – 31/01/27` (`T-2`) | **Tuần quyết định:** Cầu `210K–235K+`, đỉnh `30/01`; Game cũ đang dừng `29/01`. | • Cut-off `4H` từ 13h (`27/01`), điều hướng sang `2H`.<br>• Tăng cường ca sáng `MiniHub` (+2 lượt Húc/ca).<br>• Bật **Thưởng Nóng Cuối Tuần `29–31/01`**. | • **Kéo dài Game Tết qua `30–31/01`**, mở **x2 Lượt Húc ngày Ông Táo**.<br>• Livestream Lì xì `30/01` nhưng giữ Vé Vàng giải lớn cho đợt chốt sau. | `NW FR ≥ 77%–80%`<br>`HAN FR ≥ 73%`<br>`CR Total ≤ 16.5%` *(All DM & Ops)* |
| **GĐ 5: Nước Rút Cận Tết & Nghỉ Tết**<br>`01/02 – 07/02/27` (`T-1`) | `01–03/02` (25–27 Tết) cung bốc hơi 30–50%; `04–07/02` nghỉ Tết (Mùng 1 `06/02`). | • Áp dụng hệ số Dynamic Pricing theo quận/giờ cao điểm.<br>• Tập trung đội `FT/PT` nội thành trực chiến `04–07/02` (đặc biệt `HAN`). | • **Gia hạn Game Tết hết `03/02` (x3 Lượt Húc 25–27 Tết)**.<br>• Trả Thưởng Đặc Biệt nhanh + Gói **Trực Chiến Xuyên Tết** (`04–07/02`). | `01–03/02 FR ≥ 72%`<br>`Nghỉ Tết HAN FR ≥ 68%` *(Ops + City Ops)* |
| **GĐ 6: Khai Xuân, Valentine & Thần Tài**<br>`08/02 – 21/02/27` (`T` & `T+1`) | Cầu Valentine `14/02` & Vía Thần Tài `15/02` bật mạnh khi cung hụt `-26%`. | • Bổ sung **Flash Bonus Sáng Vía Thần Tài (`15/02`)** & Valentine (`14/02`).<br>• Phục hồi `4H` từng phần theo tỷ lệ tài xế mở app. | • **Bổ sung Chiến dịch Khai Xuân `11–21/02`** (Lì xì đơn đầu + **Livestream Quay Vé Vàng Khai Xuân Mùng 9–10 Tết**).<br>• Call CHL kéo `FT/NLM` HAN từ Mùng 5. | `T+1 Drv ≥ 12,800/d` (`88%` nền)<br>`T+1 NW FR ≥ 79%` *(DM + DE + Ops)* |

---

# 3. HIỆN THỰC HÓA GIÁ TRỊ (VALUE REALIZATION — BEFORE → AFTER)

| Trụ cột Vận hành | Hiện trạng Tết 2026 (`Current State`) | Giải pháp Chuyển đổi (`Transformation`) | Trạng thái Mục tiêu Tết 2027 (`Target State`) | Tác động Đo lường Được (`Measurable Impact`) |
| :--- | :--- | :--- | :--- | :--- |
| **Lịch trình Kích hoạt Nguồn cung** | Khoảng đệm 47 ngày nhưng tuyển `NIM` đứt đoạn sát Rằm Chạp (`322` tx/ngày); lỗi tụt `Auto-Accept` đầu tháng 1 (`8.88%`). | **CHỐT CUNG SỚM TRƯỚC `15/01` & KHÓA GUARDRAIL `AA`** | Hoàn thành chỉ tiêu `NIM` & `Baga Bulky` trước `T-4`; kiểm soát lỗi `AA` tuần `04/01`; lọc `Return` bằng ngưỡng `CR PoC ≤ 12%`. | ***Ổn định `15,200+` tx/ngày trước cao điểm & giảm 30% tỷ lệ hủy đơn nhóm `Return`*** |
| **Cơ chế Thưởng & Chống Kén Đơn** | Dồn ~`550M VNĐ` vào Thứ Hai, cuối tuần gần như `0` thưởng; `Noti AR` sập xuống `49.6%`, `HAN FR` sập `46.3%` (`08/02`). | **HYBRID THƯỞNG TUẦN + FLASH BONUS CUỐI TUẦN** | Chuyển 30%–35% thưởng tuần sang khung giờ cao điểm T6–CN; gắn điều kiện `Noti AR ≥ 65%` / `AA` để nhận thưởng & Khung Vàng. | ***Nâng `Noti AR` tuần `T-2` lên `≥ 65%` & cải thiện `+6pp đến +9pp` `FR` cuối tuần*** |
| **Giữ Chân Cận Tết Qua Game Tết** | Thiết kế cũ dừng Game vào `29/01` (21 Tết), để rơi tự do nguồn cung từ 23–27 Tết (mất `1.3K–3.5K` tx/ngày). | **GIA HẠN GAME TẾT ĐẾN `03/02` + X2/X3 LƯỢT HÚC** | Giữ động lực cày điểm xuyên ngày Ông Táo (`30/01`) đến hết `27 Tết` (`03/02`), kết hợp hạ cánh mềm `4H` theo khung giờ. | ***Giữ lại thêm `1,200–1,800` tx/ngày trong 4 ngày cận Tết & bảo toàn `FR ≥ 72%`*** |
| **Phục Hồi Cung Hậu Tết (`T+1`)** | `Timeline` bỏ trống sau Tết; thưởng cắt về `1.34%`, hụt `-26%` cung; ngày Vía Thần Tài `FR` sập `65.6%` (`HAN 64.9%`). | **CHIẾN DỊCH KHAI XUÂN & LIVESTREAM MÙNG 9–10** | Lì xì mở hàng `11–14/02` (Valentine), Flash Bonus Vía Thần Tài `15/02`, dời giải đặc biệt Vé Vàng sang Livestream Khai Xuân. | ***Đưa Active Drivers `T+1` từ `74%` lên `≥ 88%` nền & kéo `T+1 FR` lên `≥ 79%`*** |
