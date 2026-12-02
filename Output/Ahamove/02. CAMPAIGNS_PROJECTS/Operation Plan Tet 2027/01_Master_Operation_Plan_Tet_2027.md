# OPERATION PLAN TẾT 2027 — CHIẾN LƯỢC GIỮ CHÂN TÀI XẾ & TRIỂN KHAI CHUỖI "ĐINH MÙI HÚC LỘC"

**Project:** Operation Plan Tết 2027 (`Đinh Mùi — Mùng 1 Tết: Thứ Bảy 06/02/2027`)  
**Phạm vi:** Nationwide (Trọng tâm **TP.HCM (`SGN`)**, **Hà Nội (`HAN`)**, & **Expansion (`EXP`)**)  
**Thời gian triển khai:** `01/12/2026` (`W-9`) $\rightarrow$ `21/02/2027` (`W+2`, Rằm Tháng Giêng)  
**Nguồn tích hợp:** [SGN & HAN driver get NIM perf.xlsx](file:///Users/ts-1148/Desktop/Pulu-workspace/data/sources/SGN%20driver%20get%20NIM%20perf.xlsx), [by week.xlsx](file:///Users/ts-1148/Desktop/Pulu-workspace/data/sources/by%20week.xlsx), [by week HAN.xlsx](file:///Users/ts-1148/Desktop/Pulu-workspace/data/sources/by%20week%20HAN.xlsx), và [[DM] Plan Game Tết 2027 - Đinh Mùi Húc Lộc.xlsx](file:///Users/ts-1148/Desktop/Pulu-workspace/data/sources/%5BDM%5D%20Plan%20Game%20T%E1%BA%BFt%202027%20-%20%C4%90inh%20M%C3%B9i%20H%C3%BAc%20L%E1%BB%99c.xlsx).

---

## 1. TÓM TẮT THỰC THI (EXECUTIVE SUMMARY)

*   📊 **Executive Summary (Pyramid Principle):**
    *   **Bức tranh Cung – Cầu 6 tuần trước Tết (`W-6` $\rightarrow$ `W0`) cực kỳ phân cực:** Dữ liệu lịch sử Tết 2026 cho thấy cầu đơn hàng tăng vọt **+30% – +42%** từ `W-3` đến `W-1` (đạt đỉnh **104K đơn/ngày ở SGN** và **113.8K đơn/ngày ở HAN** trong 5 ngày **22–26 Tháng Chạp**). Đúng lúc đó, nguồn cung tài xế lại **gãy đồng loạt tại `W-1`**: SGN mất **-13.4%** (FR rớt đáy **69.2% – 74.1%**), còn **HAN bốc hơi -2,183 tài xế (-15.9% WoW)** khiến **FR HAN sập xuống 58.0% – 64.5%** (AR rớt còn 69.6% – 77.6%), trước khi HAN tiếp tục mất **73.4% quân số ở tuần Tết `W0`** (vì **46.4% tài xế HAN là nhóm tuổi `≤22`** nghỉ về quê sớm) và **FR HAN vẫn sập 55% – 65% kéo dài sang tuần Khai xuân `W+1`**.
    *   **Đòn bẩy Bù đắp khi `NIM` hụt Plan:** Tuyển mới `NIM` chỉ đóng góp **3.9% – 8.6% tổng đơn** và luôn gãy sóng từ `W-3` (rớt còn 33%–64% ở `W-1`). Để bù 100% rủi ro thiếu `1,000 NIM` (SGN) / `600 NIM` (HAN), DM chỉ cần chuyển đổi **~192 `OLD_PT` $\rightarrow$ `OLD_FT` ở SGN (2.4% bể PT)** và **~81 `OLD_PT` $\rightarrow$ `OLD_FT` ở HAN (0.9% bể PT)** trước hạn chót **`W-4` (`04/01/2027`)**, kết hợp giữ lõi **tuổi `≥31` & `OLD_FT`** (nhóm giữ **97% – 100% quân số ở `W-1`**).
    *   **Đánh giá & Nâng cấp bản sơ thảo Game "Đinh Mùi Húc Lộc" (`~290.9M VND`):** Bản sơ thảo đã có cấu trúc rất tốt (Lookback 2026 từ `23/12` + 2 đợt Tích lượt ở `W-4`/`W-3` + Main Game In-App + Livestream), nhưng đang tồn tại **4 điểm lệch pha vận hành lớn**:
        1. **Main Game kết thúc quá sớm (`29/01` = 22 Tết):** Dừng ngay trước cửa sổ sập SLA nặng nhất năm (**`30/01` – `02/02/2027` = 23–26 Tết**). $\Rightarrow$ **Phải kéo dài Game tới hết `02/02/2027` (26 Tết)** với cơ chế *"Siêu Húc Đỉnh Tết x2 Lượt"*.
        2. **Lịch Livestream mâu thuẫn & rơi đúng ngày cao điểm (`30/01` = 23 Ông Táo):** Ngày 23 Tết tài xế phải chạy cao điểm >100K đơn/ngày; đặt Livestream vào `30/01` vừa làm giảm online hour vừa mất lực giữ chân sau Tết. $\Rightarrow$ **Tách 2 điểm nhấn: Mini-Chốt Chặng 23 Tết (In-app) và Đại Tiệc Livestream Quay Vé Vàng vào `11/02/2027` (Mùng 5/Mùng 6 Khai xuân)** kèm điều kiện kích hoạt Vé Vàng bằng 1 đơn khai xuân để cứu FR HAN tuần `W+1`!
        3. **Thiếu cơ chế "Khóa chuỗi chéo tuần" (`Cross-Week Lock`) & chia đều quỹ quà 50/50 HAN–SGN:** Quỹ quà ~290.9M chia đều theo ngày sẽ lãng phí ở `18/01–24/01` (lúc FR còn ổn) và thiếu hỏa lực ở `27/01–02/02` (lúc FR sập 58%–69%). $\Rightarrow$ **Dồn 50% quỹ quà giá trị cao (52k–1M & Mảnh 4 Dê Vàng) vào 7 ngày Đỉnh Tết (`27/01–02/02`)**, nâng tỷ trọng ưu tiên cho **HAN (55% vs SGN 45%)** ở chặng 23–26 Tết & Khai xuân.
        4. **Lỗi đồng bộ tài liệu & Tech Lead Time sát nút:** Còn sót nhãn cũ (`2024`, `Mật mã Rồng vàng`, `cash_2023`, `207đ`) và chỉ còn **22 ngày** tới Go-live Lookback (`23/12`) & **48 ngày** tới Main Game (`18/01`) $\rightarrow$ phải đóng băng BRD/PRD & Design trong tuần **`01/12 – 07/12/2026`**.
*   🎯 **Mục tiêu Kinh doanh (Business Objectives — S-C-R Framework):**
    *   **Situation:** Đang bước vào `W-9` (`01/12/2026`), chuẩn bị chuỗi cao điểm Noel $\rightarrow$ Tết Dương lịch $\rightarrow$ Tết Nguyên Đán Đinh Mùi (`06/02/2027`).
    *   **Complication:** Rủi ro `NIM` hụt Plan tháng 12; `OLD_FT` đang ở đáy 2 năm; nhóm sinh viên `≤22` tuổi chiếm tới 46.4% tại HAN gây rủi ro sập cung cực nặng ở `W-1` (`-15.9%`), `W0` (`-73.4%`) và `W+1` (FR từng rớt 58%–65%).
    *   **Resolution:** Biến chuỗi **Lookback 2026 + Tích lượt Đợt 1–2 + Game "Đinh Mùi Húc Lộc" + Thưởng Chuỗi Tết** thành một **Hệ thống Khóa Giữ Chân Liên Hoàn 9 Tuần**, dùng Gamification làm đòn bẩy tâm lý kết hợp Incentive phân tầng đúng tệp (`OLD_PT` tuổi `≥30`, `Return` cựu FT, và lõi `OLD_FT`).
*   📈 **Chỉ số Cốt lõi (KPI Targets — Hiệu chỉnh theo Dữ liệu Lịch sử):**

| Chỉ số Vận hành (KPI) | HAN *(Lịch sử W-2/W-1 Tết 26)* | HAN *(Target Plan Gốc)* | **HAN *(Target Hiệu chỉnh Khả thi)*** | SGN *(Lịch sử W-2/W-1 Tết 26)* | SGN *(Target Plan Gốc)* | **SGN *(Target Hiệu chỉnh)*** | EXP *(Target)* |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Acceptance Rate (AR)** | 83.7% / 77.6% | ≥ 85% | **≥ 85% (`W-2`) \| ≥ 82% (`W-1`)** | 86.6% / 84.3% | ≥ 93% | **≥ 91% (`W-2`) \| ≥ 88% (`W-1`)** | **≥ 90%** |
| **Fulfillment Rate (FR)** | 70.4% / 64.5% | ≥ 80% | **≥ 76% (`W-2`) \| ≥ 72% (`W-1`)** | 76.5% / 74.1% | ≥ 85% | **≥ 83% (`W-2`) \| ≥ 80% (`W-1`)** | **≥ 83%** |
| **Tỷ lệ TX tham gia Game** | — | ≥ 60% | **≥ 65%** | — | ≥ 60% | **≥ 65%** | **≥ 45%** |
| **Pre-Tết Retention (`W-1` vs Base)** | 89.8% *(rớt -15.9% vs W-2)* | ≥ 80% | **≥ 93%** *(thu hẹp mất cung <1,000 TX)* | 86.6% | ≥ 85% | **≥ 91%** *(giữ thêm +500 TX)* | **≥ 88%** |
| **Up-tier `OLD_PT` $\rightarrow$ `OLD_FT`** | Base T11: 1,115 FT | Chưa có | **+435 FT** *(đạt ≥ 1,550 FT trước W-4)* | Base T11: 2,663 FT | Chưa có | **+435 FT** *(đạt ≥ 3,100 FT trước W-4)* | — |
| **Turn Rate vs Estimate & CSAT** | — | ≥ 95% / ≥ 92% | **≥ 95% / ≥ 92% (1,500+ đánh giá)** | — | ≥ 95% / ≥ 92% | **≥ 95% / ≥ 92%** | **≥ 95%** |

---

## 2. KHUNG PHÂN TÍCH & ĐÁNH GIÁ GIAI ĐOẠN (ANALYSIS FRAMEWORK)

### 2.1. Tổng hợp Xu hướng Cung – Cầu 6 Tuần Trước Tết (Descriptive & Diagnostic Analysis)

Dữ liệu kết hợp từ 3 nguồn (Supply SGN/HAN 2 năm + Demand/AR/FR Tết 2026) chỉ ra **4 quy luật vận hành sống còn**:

| Tuần vs Tết *(Mốc Tết 2027)* | Supply SGN *(Index Tết 26)* | Demand & FR SGN *(Tết 26)* | Supply HAN *(Index Tết 26)* | Demand & FR HAN *(Tết 26)* | Chẩn đoán Rủi ro Trọng tâm (Diagnostic) |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`W-6` (`21/12–27/12`)** | 99.7% | 446K đơn \| FR **85.0%** | 98.2% | 464K đơn \| FR **77.5%** | Cung–cầu cân bằng; thời điểm vàng mở **Lookback 2026** & chốt **Noel Challenge**. |
| **`W-5` (`28/12–03/01`)** | 100.4% | 480K đơn \| FR **85.1%** | 101.5% | 485K đơn \| FR **77.7%** | Dịp Tết Dương lịch (31/12–02/01): HAN thường chớm tụt nhẹ AR/FR (-4–5 điểm %) nếu không giữ nhịp. |
| **`W-4` (`04/01–10/01`)** | 99.9% | 479K đơn \| FR **84.2%** | 100.3% | 500K đơn \| FR **73.2%** | **HẠN CHÓT CUTOFF `NIM` & UP-TIER!** Tuần cuối cùng để gọi `Return` (Inactive) & đẩy `PT` $\rightarrow$ `FT` hiệu quả. |
| **`W-3` (`11/01–17/01`)** | 99.3% | 521K đơn \| FR **82.0%** | 104.9% | 529K đơn \| FR **75.2%** | Cầu bắt đầu tăng +10%; **`NIM` bắt đầu gãy (-13% đến -19%)**; `NLM_PT` rớt -21% (SGN). |
| **`W-2` (`18/01–24/01`)** | 97.3% | **637K đơn** \| FR **76.5%** | **106.9%** *(Đỉnh giả SV)* | **620K đơn** \| FR **70.4%** | **CẦU LẬP ĐỈNH TUẦN (+35% vs thường)!** `NIM` sập còn 50%–66%; FR bắt đầu thủng mốc 75% (SGN) & 70% (HAN). |
| **`W-1` (`25/01–31/01`)** *(23 Táo = 30/01)* | **86.6%** *(-1,295 TX)* | **538K đơn** \| FR **74.1%** *(Đáy ngày: 69.2%)* | **89.8%** *(-2,183 TX)* | **579K đơn** \| FR **64.5%** *(Đáy ngày: 58.0%)* | **CỬA SỔ ĐỎ NGUY HIỂM NHẤT NĂM!** Sinh viên `≤22` bỏ về quê (HAN mất 1,785 TX `≤22`, SGN mất 36%); `Return_PT` rớt -20%. Chỉ **`OLD_FT` (98%) & tuổi `≥31` (91%–97%)** cứu SLA! |
| **`W0` (`01/02–07/02`)** *(25 Tết $\rightarrow$ Mùng 2)* | **39.6%** *(4,834 TX)* | 25–26 Tết còn **78K–90K/ngày**; M1–M2 còn 2K–4K | **26.6%** *(3,407 TX)* | 25–26 Tết còn **83K–105K/ngày** (FR **63–65%**!) | **CẨN TRỌNG 25–26 TẾT (`01/02–02/02/2027`)!** Đầu tuần `W0` (Thứ Hai–Thứ Ba 25–26 Tết) cầu vẫn siêu cao (~90K–105K/ngày) trong khi quân số đã sập >50%! |
| **`W+1` (`08/02–14/02`)** *(Mùng 3 $\rightarrow$ Mùng 9)* | **81.0%** | 346K đơn \| FR **80.8%** | **76.0%** | 363K đơn \| FR **64.9%** *(Đáy 55%–58%)* | **RỦI RO HẬU TẾT TẠI HAN:** Cầu bật lại mạnh từ Mùng 6 (`11/02`) nhưng sinh viên HAN chưa lên lại $\rightarrow$ **FR HAN sập nặng dưới 65% suốt cả tuần!** |

---

### 2.2. Thẩm định Chiến lược Bản Sơ thảo "Đinh Mùi Húc Lộc" & Đề xuất Tinh chỉnh (Prescriptive Audit)

| Hạng mục | Bản Sơ thảo Gốc (`[DM] Plan Game Tết 2027`) | Vấn đề Phát hiện từ Dữ liệu | Đề xuất Nâng cấp (Operation Plan Tết 2027) |
| :--- | :--- | :--- | :--- |
| **1. Timeline Main Game In-App** | `18/01` – `29/01/2027` (12 ngày, kết thúc tối 22 Tết). | **Dừng đúng lúc nguy hiểm nhất!** 4 ngày **`30/01` – `02/02` (23–26 Tết)** mới là lúc cầu 90K–114K/ngày và FR sập 58%–69%. | **Kéo dài thành 16 ngày (`18/01` – `02/02/2027`, hết 26 Tết)** chia 2 chặng: **Chặng 1 (`18/01–26/01`)** giữ nhịp; **Chặng 2 *"Siêu Húc Đỉnh Tết"* (`27/01–02/02`)** nhân đôi lượt Húc (`x2`) & mở khóa 50% quỹ quà lớn! |
| **2. Lịch Livestream Quay Vé Vàng** | `Timeline` ghi `30/01` (23 Tết); `Concept` R24 lại ghi `Sau Tết`. | `30/01` là Thứ Bảy 23 Ông Táo — ngày bùng nổ đơn lớn nhất năm (>113K đơn HAN, >103K đơn SGN), không nên kéo TX dừng chạy xem Livestream; đồng thời bỏ trống hậu Tết khiến `W+1` HAN sập FR 58%. | **Chốt Livestream Đại Tiệc Săn Lộc vào `11/02/2027` (Tối Mùng 6 Khai xuân)** kèm rule: *"Hoàn thành tối thiểu 1 đơn trong ngày Mùng 4–Mùng 6 (`09/02–11/02`) để KÍCH HOẠT toàn bộ Vé Vàng quay thưởng Xe máy điện & Điện thoại!"* $\rightarrow$ Một mũi tên trúng 2 đích: không mất cung 23 Tết & cứu FR Khai xuân HAN! |
| **3. Cơ chế Tích lượt & Khóa chuỗi** | Tích lượt Đợt 1 (`04/01–10/01`) & Đợt 2 (`11/01–17/01`); Main Game điểm danh + 5 điểm giao = 1 lượt. | Tài xế `OLD_PT` & `Return_PT` rất dễ chạy ăn thưởng ở `W-3`/`W-2` rồi nghỉ sớm ở `W-1` (`-15.9%` HAN, `-13.4%` SGN). | Bổ sung **Cơ chế Khóa Chuỗi (`Streak Multiplier`)**: Lượt tích từ `W-4`/`W-3` được nạp sẵn vào ví Game, nhưng **tài xế chạy liên tiếp ≥ 4 ngày/tuần trong `25/01–02/02` mới nhận thưởng Mảnh Ghép Đặc Biệt (Mảnh 4 Dê Vàng) & Nhân đôi Vé Vàng**. Bổ sung nhiệm vụ riêng cho **nhóm `OLD_PT` tuổi `≥30`** để kéo lên `FT`. |
| **4. Phân bổ Ngân sách (`290.9M VND`)** | Tổng `290,897,544 đ` (`5607`: 94.76M + `4802`: 196.14M), chia đều **50% HAN – 50% SGN** và rải đều từng ngày. | HAN sập FR sâu hơn SGN từ 8–15 điểm % ở `W-1`, `W0` và `W+1`. Chia đều theo ngày làm loãng tác động ở 23–26 Tết. | **Giữ nguyên tổng trần `~291M` (không xin tăng budget)** nhưng **tái cấu trúc phân bổ**: **(a)** Tỷ trọng vùng **HAN 55% – SGN 45%** cho giai đoạn đỉnh; **(b)** Lịch thả quà theo đường cong cầu: **35% quỹ quà ở `18/01–26/01`**, **55% quỹ quà (gồm toàn bộ giải 500k, 1M & 70% Mảnh Dê Vàng) dồn vào `27/01–02/02`**, và **10% trích làm Lì xì Khai xuân Mùng 4–6 (`09/02–11/02`)**. |
| **5. Lookback 2026 (`23/12–05/02`)** | 10 metrics (7 chung + 3 AhaHub) + 7 Danh hiệu (Top 10% $\rightarrow$ >80%) + 2 Story templates + Chia sẻ nhận +5 lượt Húc. | Rất mạnh về mặt cảm xúc; tuy nhiên để đạt hiệu quả Retention cao nhất cần nối trực tiếp CTA từ Lookback sang mục tiêu chạy cuối năm. | Gắn nút CTA trực tiếp cuối màn hình Lookback: **"Nhận +5 Lượt Húc & Kích hoạt Nhiệm vụ Lên hạng FT trước 04/01"**. Đảm bảo làm sạch toàn bộ text cũ (`2024`, `Mật mã Rồng vàng`, `cash_2023`, `207đ` $\rightarrow$ `227đ`). |

---

### 2.3. Đánh giá Chi tiết & Hành động theo Từng Tuần (`W-9` $\rightarrow$ `W+2`)

```mermaid
flowchart LR
    P0["PHA 0: CHUẨN BỊ<br/>W-9 đến W-7<br/>(01/12 - 20/12)<br/>Chốt BRD/UI/Budget<br/>& Camp 12.12"] --> P1["PHA 1: KHỞI ĐỘNG & NẠP CUNG<br/>W-6 đến W-4<br/>(21/12 - 10/01)<br/>Lookback 2026 (23/12)<br/>Noel + Tết DL + Cutoff NIM<br/>Up-tier PT->FT + Inactive Đ1"]
    P1 --> P2["PHA 2: TĂNG TỐC & TÍCH LƯỢT<br/>W-3 đến W-2<br/>(11/01 - 24/01)<br/>Tích lượt Đ2 (11/01)<br/>GO-LIVE GAME TẾT (18/01)<br/>Thưởng Tuần Tết 1"]
    P2 --> P3["PHA 3: CỬA SỔ ĐỎ BẢO VỆ SLA<br/>W-1 đến đầu W0<br/>(25/01 - 02/02 | 18-26 Tết)<br/>Siêu Húc Đỉnh Tết x2 Lượt<br/>Combo Khóa Chuỗi W-2+W-1<br/>Bung 55% Quà Lớn"]
    P3 --> P4["PHA 4: XUYÊN TẾT & KHAI XUÂN<br/>Cuối W0 đến W+2<br/>(03/02 - 21/02)<br/>Cam kết Xuyên Tết (OLD_FT, ≥31t)<br/>Lì xì Mùng 4-6 & LIVESTREAM (11/02)<br/>Trả thưởng & Post-Mortem"]
```

#### Bảng Chiến thuật Từng Tuần (Weekly Phase Assessment & DM Actions)

| Tuần vs Tết 2027 | Thời gian (Dương / Âm lịch) | Chương trình Triển khai (Integrated) | Rủi ro Cung – Cầu cần Chặn | Hành động Cốt lõi của DM (Segment Focus) |
| :--- | :---: | :--- | :--- | :--- |
| **`W-9` (Hiện tại)** | `01/12 – 06/12` *(22–27/10 AL)* | **Kickoff Project**; Chốt Concept, Budget `291M` & BRD Tech | Chỉ còn 22 ngày tới Lookback `23/12` & 48 ngày tới Game `18/01` | Chốt lịch 2 chặng Game (`18/01–02/02`), sửa text cũ, chốt danh sách `OLD_PT` tuổi `≥30` & tệp `Return` để lọc target. |
| **`W-8`** | `07/12 – 13/12` *(28/10–05/11 AL)* | **Campaign 12.12 – 16.12** (Challenge thưởng) + Design/Dev Sprint 1 | `NIM` tháng 12 có nguy cơ hụt Plan | Khởi chạy chiến dịch **Step-Up `OLD_PT` $\rightarrow$ `OLD_FT`** (nhắm tuổi `≥30`) song song 12.12; đặt mua quà vật lý/GotIt/Xe máy điện. |
| **`W-7`** | `14/12 – 20/12` *(06–12/11 AL)* | UAT **Lookback 2026** + Dev Core Game + Mở Teasing Noel | Rủi ro trễ data pipeline Lookback (nhất là card AhaHub) | Hoàn tất QA data Lookback 10 metrics; duyệt kịch bản truyền thông Noel & Lookback. |
| **`W-6`** | `21/12 – 27/12` *(13–19/11 AL)* | **GO-LIVE LOOKBACK 2026 (`23/12`)** + **Thưởng Noel (`24–26/12`)** | Giai đoạn bản lề giữ tương tác cuối năm | Đẩy tỷ lệ mở & share Lookback (`+5 lượt Húc`), gắn CTA giữ nhịp chạy liên tục sang Tết DL; đẩy nhóm `OLD_PT` đạt mốc FT tháng 12. |
| **`W-5`** | `28/12 – 03/01` *(20–26/11 AL)* | **Thưởng Tết Dương lịch (`31/12–02/01`)** + Dev hoàn thiện Game | HAN thường rớt nhẹ AR/FR (-4–5%) dịp nghỉ Tết DL | Tung thưởng khung giờ vàng Tết DL tại HAN; chốt chuyển hóa cohort `NIM` T11–T12 lên `NLM_FT`. |
| **`W-4` (CUTOFF)** | `04/01 – 10/01` *(27/11–03/12 AL)* | **Tích lượt Đợt 1 (`04–10/01`): Win-Back Inactive** + UAT Game In-App | **HẠN CHÓT NẠP NGUỒN!** Sau tuần này `NIM` bắt đầu gãy sóng | Gọi dậy `Return` tuổi `≥30` (đặc biệt tại HAN); tặng sẵn Lượt Húc vào ví Game nhưng yêu cầu online sang `W-2`/`W-1`; **UAT & Load-test Game xong 100%**. |
| **`W-3`** | `11/01 – 17/01` *(04–10/12 AL)* | **Tích lượt Đợt 2 (`11–17/01`): Thưởng tuần đặc biệt** + Truyền thông Pre-launch Game | Cầu tăng +10%; `NIM` bắt đầu giảm (-15%) | Khóa **đăng ký Cam kết Xuyên Tết (`W0`)** sớm cho lõi `OLD_FT` & tuổi `≥31`; đẩy mạnh Teasing giải thưởng lớn Game Tết trên App/Group DE. |
| **`W-2` (ĐỈNH CẦU 1)** | `18/01 – 24/01` *(11–17/12 AL — Rằm 22/01)* | **GO-LIVE GAME "ĐINH MÙI HÚC LỘC" CHẶNG 1 (`18/01`)** + **Thưởng Tuần Tết 1** | Cầu tăng vọt **620K–637K đơn**; FR rớt về 70% (HAN) & 76% (SGN) | Kích hoạt điểm danh + nhiệm vụ MiniHub/Lookback/Service; tung **Thông báo Combo Khóa Chuỗi `W-2 + W-1`** để ngăn tài xế ăn thưởng sớm rồi nghỉ! |
| **`W-1` (CỬA SỔ ĐỎ)** | `25/01 – 31/01` *(18–24/12 AL — 23 Táo = 30/01)* | **GAME CHẶNG 2 "SIÊU HÚC ĐỈNH TẾT x2 LƯỢT" (`27/01–02/02`)** + **Thưởng Tuần Tết 2** | **SẬP CUNG NẶNG NHẤT NĂM!** HAN mất -2,183 TX (FR đáy 58%); SGN mất -1,295 TX (FR đáy 69%) | **Bung 55% quỹ quà lớn (52k, 102k, 500k, 1M, Mảnh 4 Dê Vàng)** vào Giờ Vàng mỗi ngày; thưởng vượt mốc theo ngày 22–24 Tết; giám sát War-Room AR/FR từng khung giờ! |
| **`W0` (25 Tết $\rightarrow$ Mùng 2)** | `01/02 – 07/02` *(25 Tết – Mùng 2)* | **25–26 Tết (`01–02/02`): Đóng Game Chặng 2** + **Thưởng Đặc biệt 25–27 Tết (`01–03/02`)** + **Cam kết Xuyên Tết (`04–07/02`)** | 25–26 Tết cầu vẫn 83K–105K/ngày; 28 Tết–M2 mất 60% (SGN) & 73% (HAN) | Giữ game chạy hết `02/02` (26 Tết) để cứu FR 2 ngày làm việc cuối cùng; mở đăng ký nhận quà vật lý đợt 1 (`03/02`); kích hoạt Minimum Guarantee cho nhóm bám trụ Xuyên Tết (`OLD_FT` & tuổi `>40`). |
| **`W+1` (KHAI XUÂN)** | `08/02 – 14/02` *(Mùng 3 – Mùng 9)* | **Lì xì Khai xuân Mùng 4–6 (`09–11/02`)** + **ĐẠI TIỆC LIVESTREAM QUAY VÉ VÀNG (`11/02` — Mùng 6)** | **HAN sập FR 55%–65%** do sinh viên `≤22` chưa quay lại | Yêu cầu **1 đơn khai xuân Mùng 4–6** để kích hoạt Vé Vàng hợp lệ tham gia Livestream quay Xe máy điện/Điện thoại tối `11/02` $\rightarrow$ kéo mạnh nhóm tuổi `≥31` & `OLD_PT` HAN lên app sớm! |
| **`W+2` (ĐÓNG DỰ ÁN)** | `15/02 – 21/02` *(Mùng 10 – Rằm 20/02)* | **Trả thưởng Vật lý & TKKM Đợt cuối** + **Khảo sát CSAT** + **Recap & Post-Mortem** | Đảm bảo CSAT ≥ 92% (1,500+ đánh giá), không nợ thưởng | Hoàn tất trao giải Livestream & Giỏ quà Tết tại văn phòng SGN/HAN; xuất báo cáo ROI & bài học kinh nghiệm. |

---

## 3. BẢNG CÔNG VIỆC CHI TIẾT & TIMELINE TRIỂN KHAI (MASTER WORKPLAN)

*(Toàn bộ 42 hạng mục công việc chi tiết kèm cột Tracking & Gantt Timeline được lưu đầy đủ trong tệp Excel [02_Master_Workplan_Timeline_Tet_2027.xlsx](file:///Users/ts-1148/Desktop/Pulu-workspace/Output/Ahamove/02.%20CAMPAIGNS_PROJECTS/Operation%20Plan%20Tet%202027/02_Master_Workplan_Timeline_Tet_2027.xlsx) và giao diện lọc tương tác [03_Operation_Plan_Tet_2027_Hub.html](file:///Users/ts-1148/Desktop/Pulu-workspace/Output/Ahamove/02.%20CAMPAIGNS_PROJECTS/Operation%20Plan%20Tet%202027/03_Operation_Plan_Tet_2027_Hub.html)).*

| Mã | Workstream | Hạng mục Công việc Chính | Thời gian (Start $\rightarrow$ End) | Mốc Tuần | PIC Chính | Priority |
| :--- | :--- | :--- | :---: | :---: | :--- | :---: |
| **ST-01** | Strategy & Budget | Chốt Master Operation Plan, sửa lỗi tài liệu cũ (2024/Rồng vàng/207đ) & phê duyệt Timeline kéo dài Game tới `02/02` + Livestream `11/02` | `01/12` $\rightarrow$ `04/12/2026` | `W-9` | DM Lead | **P0** |
| **ST-02** | Strategy & Budget | Trình duyệt Ngân sách `290.9M` (`AOP 5607`: 94.76M + `AOP 4802`: 196.14M) theo phân bổ mới (HAN 55% / SGN 45% chặng đỉnh) | `02/12` $\rightarrow$ `08/12/2026` | `W-9..W-8` | DM Lead / Finance | **P0** |
| **PR-01** | Product & Tech | Chốt BRD/PRD & Data Spec cho **Lookback 2026** (10 metrics + AhaHub card + 7 danh hiệu + nút Share cộng +5 lượt) | `01/12` $\rightarrow$ `05/12/2026` | `W-9` | Product / BI | **P0** |
| **PR-02** | Product & Tech | Chốt BRD/PRD **Main Game "Đinh Mùi Húc Lộc"** (Logic tích lượt Đ1–Đ2, Rule `X` rơi quà theo Giờ Vàng, Mảnh 4 Dê Vàng, Vé Vàng, Streak x2 `27/01–02/02`) | `02/12` $\rightarrow$ `09/12/2026` | `W-9..W-8` | Product / DM | **P0** |
| **DS-01** | Design & Creative | Thiết kế **Lookback 2026 UI & Share Cards** (7 danh hiệu + khối AhaHub) | `05/12` $\rightarrow$ `12/12/2026` | `W-9..W-8` | Design Team | **P0** |
| **DS-02** | Design & Creative | Thiết kế **3D Cartoon Game UI**, Mascot Dê Animation (`Lấy đà -> 3-2-1 -> HÚC!`), 6 vật phẩm Tết & Key Visual chiến dịch | `08/12` $\rightarrow$ `22/12/2026` | `W-8..W-6` | Design Team | **P0** |
| **PR-03** | Product & Tech | Dev & QA Data Pipeline **Lookback 2026** (chạy thử tập mẫu + kiểm tra hiển thị AhaHub) | `10/12` $\rightarrow$ `20/12/2026` | `W-8..W-7` | Tech / BI | **P0** |
| **OP-01** | Ops & Retention | Triển khai **Campaign 12.12 – 16.12** & Khởi động lọc tệp **Step-Up `OLD_PT` $\rightarrow$ `OLD_FT`** (nhắm tuổi `≥30`) | `07/12` $\rightarrow$ `20/12/2026` | `W-8..W-7` | DM Ops & Pricing | **P0** |
| **LG-01** | Procurement | Kiểm kho quà sẵn (`5607`: Áo thun, Áo mưa, Áo khoác, Baga) & Đặt mua quà Tết/Livestream (Giỏ quà, Điện thoại, Nồi chiên, GotIt, chốt tài trợ Xe máy điện) | `08/12` $\rightarrow$ `25/12/2026` | `W-8..W-6` | Admin / Procurement | **P0** |
| **PR-04** | Product & Tech | Dev Backend/Frontend **Main Game "Đinh Mùi Húc Lộc"** & Tool config thả quà Giờ Vàng theo vùng (HAN/SGN/EXP) | `15/12` $\rightarrow$ `05/01/2027` | `W-7..W-4` | Tech Team | **P0** |
| **OP-02** | Ops & Retention | **GO-LIVE LOOKBACK 2026 (`23/12`)** + Chạy **Thưởng Noel (`24–26/12`)** & **Thưởng Tết DL (`31/12–02/01`)** (ưu tiên khung giờ vàng HAN) | `23/12` $\rightarrow$ `02/01/2027` | `W-6..W-5` | DM Ops & DE | **P0** |
| **OP-03** | Ops & Retention | **Tích lượt Đợt 1 (`04–10/01`): Win-Back Inactive (`Return` tuổi `≥30`)** & **Chốt Cutoff Up-tier `OLD_PT` $\rightarrow$ `OLD_FT` / `NLM_FT`** | `04/01` $\rightarrow$ `10/01/2027` | `W-4` | DM CRM & Ops | **P0** |
| **PR-05** | Product & Tech | UAT toàn trình Game Tết, Load-test chịu tải Giờ Vàng & kiểm thử cộng thưởng TKKM tự động (`4802`) | `06/01` $\rightarrow$ `14/01/2027` | `W-4..W-3` | QA / Tech / DM | **P0** |
| **OP-04** | Ops & Retention | **Tích lượt Đợt 2 (`11–17/01`): Thưởng tuần đặc biệt** + Mở đăng ký **Cam kết Xuyên Tết `W0`** cho lõi `OLD_FT` & tuổi `≥31` | `11/01` $\rightarrow$ `17/01/2027` | `W-3` | DM Ops & Pricing | **P0** |
| **CM-01** | Comms & DE | Tung chiến dịch truyền thông Pre-launch Game Tết, Teasing giải thưởng lớn & Minigame Check-in Group DE (kèm hashtag) | `11/01` $\rightarrow$ `17/01/2027` | `W-3` | DE & Marcom | **P1** |
| **OP-05** | Ops & Retention | **GO-LIVE GAME TẾT CHẶNG 1 (`18–26/01`)** + **Thưởng Tuần Tết 1** + Truyền thông khóa chuỗi **Combo `W-2 + W-1`** | `18/01` $\rightarrow$ `26/01/2027` | `W-2..W-1` | All Teams | **P0** |
| **OP-06** | Ops & Retention | **WAR-ROOM CỬA SỔ ĐỎ (`27/01–02/02` \| 20–26 Tết):** Bật **Chặng 2 "Siêu Húc Đỉnh Tết x2 Lượt"**, bung **55% quỹ quà lớn & Mảnh 4 Dê Vàng**, chạy **Thưởng Tuần Tết 2 & Thưởng Đặc biệt 25–27 Tết** | `27/01` $\rightarrow$ `03/02/2027` | `W-1..W0` | DM Ops / Tech / BI | **P0** |
| **OP-07** | Ops & Retention | Vận hành **Cam kết Xuyên Tết (`04–07/02`)** & Kích hoạt **Lì xì Khai xuân Mùng 4–6 (`09–11/02`)** (điều kiện kích hoạt Vé Vàng, trọng tâm kéo cung HAN) | `04/02` $\rightarrow$ `11/02/2027` | `W0..W+1` | DM Ops & Regional | **P0** |
| **CM-02** | Comms & DE | Tổ chức **ĐẠI TIỆC LIVESTREAM QUAY VÉ VÀNG (`11/02/2027` — Tối Mùng 6)** (Xe máy điện, Điện thoại, Nồi chiên, GotIt, Giỏ quà) | `08/02` $\rightarrow$ `11/02/2027` | `W+1` | DE / DM / Studio | **P0** |
| **LG-02** | Procurement & DM | Đối soát & Trả thưởng Đợt cuối (TKKM + Quà vật lý tại VP SGN/HAN), Chạy khảo sát CSAT (mục tiêu ≥ 92% / 1,500+ đánh giá) & Báo cáo Post-Mortem | `12/02` $\rightarrow$ `21/02/2027` | `W+1..W+2` | DM / Admin / BI | **P1** |

---

## 4. 📈 HIỆN THỰC HÓA GIÁ TRỊ (VALUE REALIZATION — BEFORE $\rightarrow$ AFTER)

| Điểm nghẽn Bản Plan Sơ thảo / Mùa Tết 2026 | Chuyển đổi (Operation Plan Tết 2027) | Trạng thái Mục tiêu (Target State) | Tác động Kinh doanh (Measurable Impact) |
| :--- | :--- | :--- | :--- |
| Game Tết dự kiến đóng sớm vào `29/01` (22 Tết), bỏ trống đúng 4 ngày sập FR nặng nhất (`30/01–02/02`: FR HAN 58–65%, SGN 69–73%). | ↓ **KÉO DÀI CHẶNG 2 "SIÊU HÚC x2 LƯỢT" ĐẾN `02/02` + DỒN 55% QUÀ LỚN** ↓ | Giữ sức nóng Gamification & Incentive xuyên suốt 23–26 Tết mà không tăng trần ngân sách `290.9M`. | ***Nâng FR tuần `W-1` thêm +6–8 điểm % tại HAN (lên ≥72%) & +5–6 điểm % tại SGN (lên ≥80%)*** |
| Nguy cơ hụt tuyển mới `NIM` tháng 12 & `NIM` gãy 50%–67% từ `W-3` đến `W-1`. | ↓ **CHỐT CUTOFF `W-4` (`04/01`) + UP-TIER `OLD_PT` TUỔI `≥30` & INACTIVE ĐỢT 1** ↓ | Đẩy thành công `+435 OLD_FT/miền` và gọi dậy `+400 Return` đúng tệp bền bỉ trước khi thị trường gãy cung. | ***Bù đắp 100% rủi ro hụt 1,000 NIM (SGN) & 600 NIM (HAN), giảm 30–40% chi phí CAC lãng phí cận Tết*** |
| Trống hoàn toàn kế hoạch hậu Tết khiến tuần Khai xuân `W+1` tại HAN sập FR còn 55%–65% do sinh viên `≤22` chưa quay lại. | ↓ **CHUYỂN LIVESTREAM QUAY VÉ VÀNG SANG MÙNG 6 (`11/02`) KÈM ĐIỀU KIỆN 1 ĐƠN KHAI XUÂN** ↓ | Tạo động lực tài chính & cảm xúc cực lớn kéo tài xế HAN quay lại sớm từ Mùng 4–6 để kích hoạt Vé Vàng. | ***Đẩy tốc độ hồi phục Active `W+1` tại HAN từ 76% lên ≥84%, kéo FR Khai xuân vượt mốc 75%*** |
