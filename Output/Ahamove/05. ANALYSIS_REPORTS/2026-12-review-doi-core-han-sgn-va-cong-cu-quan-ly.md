# REVIEW VẬN HÀNH ĐỘI CORE (HAN & SGN) & KIẾN TRÚC CÔNG CỤ QUẢN LÝ TỰ ĐỘNG

> **Đối tượng trình duyệt:** Chị Duyên Head (`@TrangDao`, `@Lephuongkhanh`)  
> **Phạm vi dữ liệu:** Đội Core 2H Cỡ Lớn — HAN (T7–T11, W45–W49) | Đội chuyên 4H — SGN (T1–T11/2026) | Đội chuyên 2H Cỡ Lớn — SGN (T10–T11/2026)  
> **Định hướng:** Ngăn lặp lại vết xe đổ đốt thưởng không tăng hiệu suất và thay thế quản lý thủ công bằng hệ thống tự động 3 lớp.

---

# 1. Tóm Tắt Thực Thi (Executive Summary)

## 📊 Executive Summary

1. **Dừng lập đội Core thưởng cào bằng — Case SGN là bằng chứng bác bỏ giả định "Core phải thưởng thêm":** Cả **SGN 4H** và **SGN 2HCL** đều vận hành với **0đ thưởng tiền mặt** (và đã cắt hỗ trợ hủy đơn từ sau T10/2026) nhưng vẫn duy trì năng suất **198–215 stp/TX/tháng** (`8,2k–8,5k stp/tháng`). Ngược lại, **HAN 2HCL** vừa chi thưởng tiền mặt (`70k–150k/mốc`, tối đa `4,35 triệu/kỳ`) vừa tốn admin điều hướng tay, nhưng sản lượng Bulky đi ngang 4 tháng (`1.361 → 1.471` đơn/tuần) và vẫn churn **7–10 TX/tháng**. Đòn bẩy thực sự giữ chân tài xế Core là **EPH tăng nhờ đặc quyền ghép đơn (2–3 trip)**, không phải tiền thưởng.
2. **Bắt buộc lấp 3 điểm mù dữ liệu trước khi mở rộng Core cho 2H & TMĐT:** Cả 3 báo cáo hiện tại đều thiếu hoàn toàn đối chứng **Pre–Post (trước vs. sau khi vào đội)** và **bộ chỉ số SLA (`OTD`, `FR đơn treo`, `AR`, `CTR/CR`)**. Nếu tuyển mở khi chưa có đối chứng, đội Core 2H/TMĐT sẽ hút chính nhóm tài xế vốn đã quen chạy 2H/TMĐT — làm tăng `CPO` và `workload` vận hành mà **Incremental Performance ≈ 0** đúng như cảnh báo của sếp.
3. **Chuyển từ "Telegram Bot + Admin điều cơm" sang Kiến trúc Công cụ 3 Lớp:** Thực trạng công cụ hiện tại chỉ dừng ở Telegram Bot rời rạc (HAN gán đơn + admin điều hướng; SGN chỉ bắn tin đơn treo). Giải pháp thay thế con người là chuẩn hóa **Lớp 1: Priority Tag & Auto-Batching trên App** (gán/ghép theo GPS & quỹ thời gian SLA) → **Lớp 2: SLA Guardrail & Auto-Throttle** (khóa ghép tự động khi có nguy cơ trễ SLA/CR cao) → **Lớp 3: SQL/Lark Ops Console** (tự động chấm điểm `Incremental + SLA`, auto-offboard/downgrade và cảnh báo churn sớm).

## 🎯 Mục tiêu Kinh doanh (S-C-R Framework)

| Thành phần | Nội dung cốt lõi |
| :--- | :--- |
| **Situation (Bối cảnh)** | Dịch vụ **2H và TMĐT** đang chịu áp lực **SLA chặt**; yêu cầu vận hành đặc thù buộc phải ghép đơn để tối ưu cung ứng và thu nhập tài xế. Hiện tại HAN (2HCL) và SGN (4H, 2HCL) đã triển khai các đội Core qua nhóm Telegram. |
| **Complication (Điểm nghẽn)** | Đề xuất lập đội Core mới có nguy cơ lặp lại lối mòn cũ: đăng bài tuyển mở hút tài xế vốn đã thích chạy 2H/TMĐT vào nhận thêm thưởng → **tốn ngân sách thưởng + tăng workload admin** nhưng năng suất ròng và SLA không cải thiện. Công cụ quản lý hiện tại vẫn phụ thuộc nhiều vào Telegram Bot rời rạc và can thiệp thủ công của con người. |
| **Resolution (Giải pháp)** | Chuẩn hóa cơ chế sàng lọc `Net New Supply` vs. `Top hiện hữu`, cắt thưởng cào bằng (chỉ thưởng `Incremental` vượt baseline khi qua cổng `SLA`), và triển khai **Kiến trúc Công cụ Quản lý 3 Lớp** tự động hóa hoàn toàn khâu điều đơn, kiểm soát SLA và quản trị vòng đời tài xế. |

## 📈 Chỉ số Cốt lõi (Important KPIs)

| Nhóm chỉ số | Chỉ số bắt buộc (KPI) | Thực trạng đo lường hiện tại | Định nghĩa & Ngưỡng kiểm soát (Validation Gate) |
| :--- | :--- | :--- | :--- |
| **Supply & Productivity** | **Active Drivers** & **Số ngày chạy TB** | Đã đo ở SGN 4H (`20,2` ngày T11); **Thiếu** ở SGN 2HCL & HAN | Duy trì quy mô tối thiểu (`Target đề xuất: ≥40 TX/đội`), tách riêng `OH` (Online Hours). |
| **Supply & Productivity** | **Prod (`stp/TX/ngày` & `stp/TX/tháng`)** | Đã đo (`5,38` Bulky/tuần ở HAN; `198–215` stp/tháng ở SGN) | So sánh theo ngày chạy để loại nhiễu ngày nghỉ; ưu tiên theo dõi **EPH** thực tế. |
| **SLA & Quality** | **OTD (On-Time Delivery)** | **Chưa có dữ liệu (Data Gap)** trên cả 3 báo cáo | Tỷ lệ giao đúng cam kết SLA; **Bắt buộc không thấp hơn nhóm Non-Core** khi ghép 2–3 trip. |
| **SLA & Quality** | **FR đơn treo** & **AR (Acceptance Rate)** | **Chưa có dữ liệu (Data Gap)** | Đo trực tiếp tỷ lệ cứu được đơn treo trong vùng/giờ cao điểm mà Bot/App đẩy cho Core. |
| **SLA & Quality** | **CR / CTR** & **GDR** | **Chưa có dữ liệu (Data Gap)** | Theo dõi chặt tỷ lệ hủy (đặc biệt sau khi bỏ hỗ trợ hủy đơn) và tỷ lệ tài xế tốt (`≥4.9★`). |
| **Unit Economics** | **Incremental Output (Pre–Post)** | **Chưa có dữ liệu (Data Gap)** | Chênh lệch năng suất của chính TX đó `4 tuần sau vs. 4 tuần trước` khi vào đội (cùng nhóm đối chứng). |
| **Unit Economics** | **Incremental CPO** | Mới có khung thưởng HAN (`70k–150k`); SGN = `0đ` | Chi phí thưởng tăng thêm / Số đơn tăng thêm ròng (chỉ duyệt chi khi CPO ròng dương cho P&L). |

---

# 2. KHUNG PHÂN TÍCH (ANALYSIS FRAMEWORK)

## 2.1 Phân tích Mô tả (Descriptive Analysis — Đánh giá Hiện trạng)

### Bảng Đối Chiếu Toàn Diện 3 Đội Core Hiện Hữu (HAN vs. SGN)

| Tiêu chí | Đội Core 2H Cỡ Lớn — HAN | Đội chuyên 2H Cỡ Lớn — SGN | Đội chuyên 4H — SGN |
| :--- | :--- | :--- | :--- |
| **Thời gian dữ liệu** | T7–T11 & W45–W49 | Lập T10/2026, chạy chính thức T11/2026 | T1–T11/2026 |
| **Quy mô Active** | Active TB tuần T11 giảm **`-6,7%`** vs T10; churn **`7–10 TX/tháng`** | **40 TX** (T10) → **43 TX** (T11) | **44 TX** (T1) → **38 TX** (T11, **`-14%`**) |
| **Công cụ vận hành** | Telegram nhóm chuyên + **Bot gán đơn** (`2H`, `TMĐT`, `2HCL`) + **Admin điều hướng tay** | Telegram nhóm chuyên + **Bot chỉ bắn thông báo** đơn treo theo quận/huyện | Telegram nhóm chuyên + **Bot chỉ bắn thông báo** đơn treo theo quận/huyện |
| **Đặc quyền ghép đơn** | Không quá **`3 chùm đơn (≤9 stp)`**; campaign linh hoạt gán thêm | Ghép tối đa **`3 trip 2HCL`** | Ghép tối đa **`2 trip 4H`** |
| **Hỗ trợ vận hành** | Admin hỗ trợ & điều hướng trực tiếp trên nhóm | Ưu tiên sự cố TK; **T10 hỗ trợ hủy, sau T10 TX tự hủy** | Ưu tiên sự cố TK; **T1–T10 hỗ trợ hủy lý do khách quan, sau T10 TX tự hủy** |
| **Thưởng tiền mặt** | **CÓ:** `40đ → 70k` (30) \| `50đ → 100k` (15) \| `60đ → 150k` (5) *(trần `4,35M/kỳ`, chưa rõ chu kỳ)* | **0đ (KHÔNG CÓ)** | **0đ (KHÔNG CÓ)** |
| **Sản lượng & Tỷ trọng** | Bulky TB/tuần: T7 `427` → T8 `1.361` → T9 `897` → T10 `1.367` → T11 **`1.471`** (`30,9%` coverage). Chuỗi tuần: W45 `1.559` → W49 **`1.396`** (**`-10,5%`**) | T10: `1.649` stp (`1,6%` cap bulky). T11: **`8.526` stp** (**`7,1%`** capacity bulky) | Giữ đều **`~8,2k stp/tháng`** (T1 `8.236`, T4 `8.971`, T11 **`8.181`**), chiếm **`4,3%–5,2%`** capacity chung (T11 **`4,85%`**) |
| **Năng suất (Prod)** | T11: Prod All **`7,52`** (`+6,3%` vs T10); Prod Bulky **`5,38`** (`+17,0%` vs T10 `4,60`, nhưng chỉ **`+3,9%`** vs T8 `5,18`) | T11: **`198 stp/TX/tháng`** *(thấp hơn ~8% so với đội 4H cùng T11; chưa có ngày chạy TB)* | T1 `187` → T11 **`215 stp/TX/tháng`** (`+15%`); theo ngày **`8,6 → 10,7 stp/ngày`** (`+23,5%`, `20,2` ngày chạy T11) |
| **Chỉ số SLA / OTD / CR** | **Chưa có dữ liệu (Data Gap)** | **Chưa có dữ liệu (Data Gap)** | **Chưa có dữ liệu (Data Gap)** |

### Hạ tầng Công cụ Quản lý Hiện tại & Hệ sinh thái Liên quan

* **Mô hình công cụ đang dùng tại 2 miền mới dừng ở "Bán tự động" (HAN) và "Thụ động" (SGN):**
  * **HAN (`Push Bot + Admin tay`):** Đã tự động hóa bước gán đơn cho 3 dịch vụ (`2H`, `TMĐT`, `2HCL`), nhưng logic gán cuối tuần (`T7, CN`) chưa tối ưu và khâu mở giới hạn campaign, điều phối xử lý sự cố vẫn phụ thuộc vào **Admin vận hành trực tiếp**.
  * **SGN (`Pull Alert Bot`):** Giảm tải admin khi không gán đơn tay và đã cắt hỗ trợ hủy đơn từ sau T10/2026, nhưng Bot chỉ đóng vai trò **bảng tin đơn treo theo quận/huyện** — không có cơ chế ép nhận, không kiểm soát được TX chọn đơn ngon/né đơn xấu (*cherry-picking*), và không có cảnh báo SLA theo thời gian thực.
* **Hệ sinh thái các bên ảnh hưởng:**
  * **Driver Management (Ops):** Tuyển dụng, giữ chân (`Retention`), vận hành nhóm Telegram, rà soát năng suất.
  * **BI / Data:** Truy xuất SQL đối chứng `Pre–Post`, phân tích độ co giãn năng suất khi ghép đơn (`Batching vs. OTD`).
  * **Product / Dispatch:** Sở hữu hệ thống Tag tài xế, thuật toán gán đơn (`Auto-Batching`) và rule giới hạn chùm đơn theo SLA trên App.
  * **Risk / Quality Management (QM):** Giám sát `CR`, `CTR`, gian lận nhận thưởng/ghép đơn ảo và xử lý sự cố tài khoản ưu tiên.

---

## 2.2 Phân tích Chẩn đoán (Diagnostic Analysis — Nguyên nhân Gốc rễ & Bias Audit)

### 1. Khoảng trống Chất lượng & Thiên kiến Dữ liệu (Quality Gaps & Decision Biases)

| Lỗ hổng / Thiên kiến | Bằng chứng trực tiếp từ dữ liệu | Hệ quả nếu áp dụng cho Core 2H / TMĐT |
| :--- | :--- | :--- |
| **1. Deadweight Loss & Cannibalization** *(Bẫy đốt tiền thưởng)* | Không có dữ liệu đối chứng `Pre–Post` (trước khi vào Core vs. sau khi vào Core) và không có Control Group. Tại HAN, mức thưởng `70k–150k` tính trên tổng điểm giao thành công mà không trừ đi baseline cá nhân. | Tài xế vốn đã chạy tốt 2H/TMĐT gia nhập đội chỉ để nhận thêm thưởng và quyền ghép đơn. **CPO tăng nhưng tổng capacity hệ thống không đổi** (đúng như nhận định của Chị Duyên Head). |
| **2. Denominator Illusion** *(Ảo giác tăng Coverage tại HAN)* | Tại HAN, Bulky TB/tuần từ T8→T11 chỉ tăng từ `1.361 → 1.471` (**`+8,1%`**), nhưng Coverage tăng gấp đôi (`14,4% → 30,9%`). Riêng W48→W49, Bulky chỉ tăng `+52` đơn (`1.344 → 1.396`) nhưng Coverage nhảy vọt từ `28,4%` lên **`46,7%`**, trong khi chuỗi W45→W49 sản lượng Bulky thực tế **giảm `-10,5%`** (`1.559 → 1.396`). | Dùng `% Coverage` làm KPI thành công khi mẫu số (tổng cầu bulky toàn sàn) sụt giảm sẽ tạo **ngộ nhận đội Core đang mở rộng quy mô**, dẫn đến quyết định rót thêm ngân sách sai lầm. |
| **3. Survivorship Bias** *(Thiên kiến người sống sót ở Prod)* | HAN: Active TB tuần T11 giảm **`-6,7%`** và churn **`7–10 TX/tháng`**, đẩy Prod Bulky T11 tăng `+17,0%` vs T10 (`4,60 → 5,38`), nhưng thực chất chỉ hơn đỉnh T8 (`5,18`) đúng **`+3,9%`**. SGN 4H: Active giảm từ `44 → 38` (**`-14%`**), nhóm ở lại đẩy Prod lên `215 stp/tháng` (`10,7 stp/ngày`). | Nhầm lẫn giữa "tài xế chạy tốt hơn nhờ đội Core" với việc **tài xế yếu tự rụng khỏi mẫu**, che lấp vấn đề thực sự là độ bền nguồn cung đang co lại. |
| **4. SLA & Quality Blind Spot** *(Điểm mù chất lượng khi ghép đơn)* | Toàn bộ 3 báo cáo đều **trắng thông tin `OTD`, `FR đơn treo`, `AR`, `CR`, `CTR`, `GDR`**. Đặc biệt, SGN cho ghép tới `3 trip 2HCL` và `2 trip 4H` trong bối cảnh đã cắt hỗ trợ hủy đơn sau T10/2026; HAN cho ghép `≤3 chùm (≤9 stp)` kèm 2H & TMĐT. | Với dịch vụ SLA chặt như 2H & TMĐT, ghép 2–3 trip mà không đo `OTD` dễ dẫn đến tình trạng **TX gom nhiều đơn tăng EPH cá nhân nhưng làm rớt SLA khách hàng hoặc tăng hủy đơn**. |

### 2. Điểm nghẽn Vận hành (Operational Bottlenecks)

* **Nút thắt tại HAN:** Bot gán thêm `2H & TMĐT` bị lỗi tối ưu vào **Thứ 7, Chủ nhật**; sản lượng Bulky đi ngang khiến nhóm TX trong đội không đủ mật độ đơn để bù chi phí cơ hội → dẫn đến **churn 7–10 TX/tháng** và admin phải liên tục điều hướng/tuyển bù.
* **Nút thắt tại SGN:** Đội 4H đã chạm trần năng suất (`10,7 stp/ngày` — cao nhất năm, khó tăng thêm) trong khi Active tụt xuống `38 TX` (dưới ngưỡng an toàn `≥40 TX`). Đội 2HCL mới chạy chính thức 1 tháng (`T11`) nhưng **thiếu dữ liệu ngày chạy TB**, chưa tách được nguyên nhân chênh `-8%` năng suất so với 4H (`198` vs `215`).

### 3. Lệch pha Chiến lược (Strategic Misalignments)

* **Xung đột giữa 3 mục tiêu:** `Sản lượng ghép/TX (EPH)` vs. `SLA khắt khe của 2H/TMĐT (OTD)` vs. `Ngân sách thưởng (CPO)`.
* Nếu đặt KPI đội Core chỉ dựa trên `Sản lượng ghép` + `Thưởng tiền mặt`, vận hành sẽ tối ưu cục bộ cho thu nhập của 40 tài xế trong đội nhưng **tạo rủi ro trễ SLA cho khách hàng B2B/TMĐT** và **làm tăng CPO trên toàn sàn**.

---

## 2.3 Phân tích Dự báo (Predictive Analysis — Kịch bản & Giao thức Kiểm chứng)

### So sánh 3 Kịch bản Mở rộng Đội Core cho 2H & TMĐT

| Trục đánh giá | Kịch bản 1: Mô hình HAN *(Tuyển mở + Thưởng điểm + Admin điều phối)* | Kịch bản 2: Mô hình SGN *(0đ thưởng + Telegram Bot bắn đơn treo)* | Kịch bản 3 (Đề xuất): *Driver Layer + Hệ thống Công cụ 3 Lớp* |
| :--- | :--- | :--- | :--- |
| **Chi phí thưởng (CPO)** | **Cao** — Dễ phát sinh *Deadweight Loss* cho nhóm vốn đã chạy 2H/TMĐT | **Thấp (`0đ`)** — Tối ưu ngân sách trực tiếp | **Tối ưu P&L** — Mặc định `0đ`, chỉ chi thưởng `Incremental` vào khung giờ/khu vực gãy cung |
| **Tác động SLA (`OTD`, `CR`)** | **Rủi ro cao** — Không có gating SLA; cuối tuần T7/CN dễ nghẽn | **Không kiểm soát được** — Bot thụ động, TX tự chọn đơn dễ gây trễ đơn xấu | **Được bảo vệ** — `Auto-Throttle` khóa ghép khi quỹ SLA còn lại thấp |
| **Workload con người (Ops)** | **Rất nặng** — Admin điều hướng, mở cap campaign, chấm thưởng tay | **Trung bình** — Nhẹ điều hướng nhưng vẫn phải xuất Excel soi & tuyển bù | **Giảm 70–80% thao tác tay** *(Target đề xuất)* — Tự động gán, chấm điểm & cảnh báo |
| **Rủi ro Churn & Bền vững** | **Cao** (đang mất `7–10 TX/tháng` khi đơn đi ngang) | **Trung bình** (SGN 4H mất `14%` Active sau 11 tháng) | **Thấp** — Có cảnh báo `Early Churn` sớm trước khi TX nghỉ hẳn |

### Giao thức Kiểm chứng Bắt buộc (4-Week Pilot Validation Protocol)

Trước khi mở rộng quy mô toàn thành phố cho Core 2H/TMĐT, bắt buộc chạy **Pilot 4 tuần có Nhóm đối chứng (Control Group)** với 4 cổng kiểm duyệt **Go / No-Go**:

1. **Incremental Output (Chứng minh không ảo):** Nhóm TX Pilot phải đạt mức tăng `stp/TX/ngày` ở `2H/TMĐT` cao hơn ít nhất **`+15%` *(Target đề xuất)*** so với chính `baseline 4 tuần trước đó` của họ **và** cao hơn nhóm đối chứng tương đương không vào đội.
2. **SLA Guardrail (Không đánh đổi chất lượng):** `OTD` của nhóm ghép đơn (2–3 trip) **không được thấp hơn** nhóm đơn lẻ (`Non-Core`) và `CR` không vượt ngưỡng trần vận hành.
3. **FR đơn treo khu vực mục tiêu:** Cải thiện thực tế `Fulfillment Rate` tại các Zone/khung giờ cao điểm đang thiếu cung, không chỉ gom đơn đẹp ở vùng lõi.
4. **Unit Economics dương:** Nếu có thưởng theo mốc/giờ cao điểm, `Incremental CPO` phải thấp hơn chi phí cơ hội của đơn rớt SLA / đơn hủy toàn sàn.

---

## 2.4 Phân tích Đề xuất (Prescriptive Analysis — Giải pháp & Kiến trúc Công cụ 3 Lớp)

### A. Tái thiết kế Cơ chế Tuyển chọn & Thưởng (Chặn lặp lại lỗi cũ)

1. **Phân luồng bằng SQL trước khi mời vào đội (Không đăng bài tuyển đại trà):**
   * **Nhóm A — Top đang chạy giỏi 2H/TMĐT sẵn có:** Tuyệt đối **không cấp tiền thưởng cào bằng**. Chuyển sang cơ chế **Driver Layer / Mini-Hub Priority (Non-cash)**: giữ chân bằng **đặc quyền ghép tuyến cùng chiều** và **ưu tiên hiển thị đơn treo** (như thực tế SGN 4H/2HCL đã chứng minh vẫn giữ được `198–215 stp/tháng` với `0đ` thưởng).
   * **Nhóm B — Net New Supply (Tài xế đang chạy dịch vụ khác/giờ thấp điểm, đạt chuẩn `GDR` & `CR`):** Được chuyển đổi sang phủ lỗ hổng cung của `2H/TMĐT` tại đúng Zone & khung giờ thiếu xe.
2. **Cơ chế Thưởng có điều kiện (Conditional Incremental Incentive — Chỉ bật khi Peak/Campaign):**
   * Không thưởng từ điểm/đơn số 1. Chỉ tính thưởng trên **phần sản lượng vượt `Baseline 4 tuần gần nhất` của chính tài xế**.
   * Bắt buộc qua **3 cổng Gating tự động** mới được chi trả: `OTD ≥ ngưỡng SLA` + `AR đạt chuẩn` + `CR không vượt trần`.

### B. Kiến trúc Công cụ Quản lý 3 Lớp (Thay thế Quản lý bằng Con người)

Thay vì duy trì admin canh group Telegram, đề xuất chuyển đổi theo **Kiến trúc 3 Lớp tự động hóa** tích hợp trực tiếp từ dữ liệu SQL sang App và Lark:

```mermaid
flowchart LR
    A["Tài xế đạt chuẩn (SQL Filter)"] --> B["Lớp 1: Priority Tag & Auto-Batching (App / Rule Bot)"]
    B --> C["Lớp 2: SLA Guardrail & Auto-Throttle (Real-time Rule)"]
    C --> D["Lớp 3: Ops Console & Auto-Lifecycle (SQL -> Lark Base & Alert)"]
    D -->|"Cảnh báo tụt OH / Vi phạm SLA"| B
    D -->|"Auto-Downgrade / Offboard Tag"| A
```

| Lớp công cụ | Thay thế việc thủ công nào? | Cơ chế hoạt động cụ thể | Đầu mối & Mức độ khả thi |
| :--- | :--- | :--- | :--- |
| **Lớp 1: Điều phối & Ghép đơn Tự động** *(Priority Tag + Auto-Batching)* | Thay **admin điều hướng tay trên Telegram** và **Bot bắn tin thụ động** (SGN) | **Ngắn hạn:** Chuẩn hóa Telegram Bot theo Zone/Mini-Hub, fix rule gán `2H/TMĐT` cuối tuần ở HAN.<br>**Trung hạn:** Gắn **Priority Tag** trực tiếp trên hệ thống điều phối (App) để tự động ghép `2–3 trip` cùng tuyến/cùng cụm dựa trên GPS và thời gian giao còn lại — **bỏ hẳn nhóm Telegram điều đơn**. | **Product / Dispatch + Ops** *(Ngắn hạn: 2 tuần; App-native: 4–8 tuần)* |
| **Lớp 2: SLA Guardrail & Auto-Throttle** *(Cảnh báo & Khóa ghép động)* | Thay việc **đợi cuối tháng mới soi lỗi** hoặc **mở cap thủ công bằng tay** | Thay giới hạn cứng (`≤3 chùm / ≤9 stp` hoặc `2–3 trip`) bằng **giới hạn động theo quỹ thời gian SLA**: nếu đơn đang giữ còn dưới ngưỡng thời gian an toàn hoặc `CR tuần` vượt ngưỡng, hệ thống **tự động tạm khóa quyền nhận thêm trip ghép** cho đến khi hoàn tất đơn hiện tại. | **Product / Dispatch + Risk** *(Khả thi trung bình, bắt buộc cho 2H/TMĐT)* |
| **Lớp 3: Ops Console & Quản trị Vòng đời Tự động** *(SQL → Lark Base + Bot Alert)* | Thay **tổng hợp Excel cuối kỳ**, **nhắc cơm từng TX**, **rà soát rớt người thủ công** | **1. Auto-Scoring hàng tuần:** Tự động kéo `Pre–Post Prod`, `OTD`, `CR`, `Ngày chạy` lên Dashboard/Lark Base.<br>**2. Auto-Tiering (In/Out):** Tự động gắn/gỡ Tag quyền lợi vào đầu tuần nếu TX không đạt chuẩn SLA/ngày chạy (không cần admin duyệt tay).<br>**3. Early Churn Alert:** Bot tự động cảnh báo hoặc đẩy call-list khi TX Core giảm `>25%` số ngày chạy/`OH` tuần (chặn churn `7–10 TX/tháng` ở HAN và tụt `<40 TX` ở SGN). | **Ops + BI/Data** *(Triển khai ngay trong 1–2 tuần trên hạ tầng SQL + Lark có sẵn)* |

### C. Lộ trình Thực thi 30 / 60 / 90 Ngày (Execution Roadmap)

| Giai đoạn | Hạng mục trọng tâm | PIC | Đầu ra cụ thể | Cột mốc kiểm chứng (Gate) |
| :--- | :--- | :--- | :--- | :--- |
| **Giai đoạn 1 (Ngày 1–14): Bịt lỗ hổng dữ liệu & Fix Bot** | 1. Truy xuất SQL bổ sung `OTD`, `FR đơn treo`, `AR`, `CR`, `Pre–Post` cho 3 đội hiện hữu + `ngày chạy TB` cho SGN 2HCL.<br>2. Rà soát lại đề xuất Core 2H/TMĐT sáng nay bằng SQL lọc `Net New` vs `Top hiện hữu`.<br>3. Fix rule Bot gán `2H/TMĐT` cuối tuần tại HAN. | Ops Lead + BI/Data | Báo cáo đối chứng `Pre–Post & SLA` 2 miền; danh sách TX phân luồng Nhóm A / B | **Gate 1:** Chị Duyên phê duyệt bộ chỉ số baseline & thiết kế Pilot trước khi tuyển mới |
| **Giai đoạn 2 (Ngày 15–45): Triển khai Lớp 3 & Pilot 4 tuần** | 1. Dựng **Ops Console trên Lark Base + SQL Auto-Scoring** & **Early Churn Alert**.<br>2. Chạy **Pilot 4 tuần** cơ chế `Non-cash Priority` (kèm `Incremental` có cổng SLA nếu peak thiếu cung) trên 1 cụm Zone/Mini-Hub trọng điểm. | Ops + BI/Data + QM | Dashboard tự động hóa theo tuần; báo cáo kết quả Pilot A/B tuần 4 | **Gate 2:** Đạt 4 tiêu chí Pilot (`Incremental ≥ +15%` *(Target đề xuất)*, `OTD` không giảm, `CPO` dương P&L) |
| **Giai đoạn 3 (Ngày 46–90): Tự động hóa Lớp 1 & 2 trên App** | 1. Chuyển quyền ghép đơn & ưu tiên từ **Telegram Bot sang App-native Priority Tag**.<br>2. Bật **SLA Auto-Throttle** khóa ghép động khi có nguy cơ trễ SLA.<br>3. Đóng/thu gọn vai trò điều hướng tay trên Telegram. | Product/Dispatch + Ops | Hệ thống vận hành Core không cần admin điều hướng tay; giảm tối đa workload thủ công | **Gate 3:** Go-live chính thức cho toàn bộ mạng lưới 2H & TMĐT tại HAN và SGN |

---

# 3. HIỆN THỰC HÓA GIÁ TRỊ (VALUE REALIZATION)

| Hiện trạng (Current State) | Chuyển đổi (Transformation) | Trạng thái Mục tiêu (Target State) | Tác động (Impact) |
| :--- | :--- | :--- | :--- |
| Tuyển Core mở, có đội chi thưởng theo tổng điểm (`70k–150k` tại HAN) dù không tách *Net New* vs. TX vốn chạy sẵn; SGN `0đ` thưởng nhưng chưa đo `Pre–Post`. | ↓ PHÂN TẦNG SQL & THƯỞNG INCREMENTAL ↓ | Tệp sẵn có dùng **Non-cash Priority (`EPH` qua ghép tuyến)**; chỉ thưởng trên **phần vượt baseline cá nhân** kèm cổng `SLA`. | ***Ngăn chặn triệt để rủi ro Deadweight Loss & kiểm soát CPO trên toàn sàn*** |
| Đánh giá đội Core dựa vào `Coverage %` (dễ nhiễu khi cầu giảm) và `Prod` trung bình (dễ nhiễu do *Survivorship Bias*), thiếu hoàn toàn `OTD` / `CR`. | ↓ CHUẨN HÓA BỘ KPI & VALIDATION PILOT ↓ | Mọi đội Core bắt buộc báo cáo song song `Pre–Post Incremental`, `OTD`, `FR đơn treo`, `AR`, `CR` và `Số ngày chạy TB`. | ***Loại bỏ ảo giác hiệu suất, bảo vệ SLA khắt khe của 2H & TMĐT*** |
| Quản lý bằng Telegram Bot rời rạc: HAN cần admin điều hướng tay & fix lỗi T7/CN; SGN Bot thụ động bắn tin đơn treo, thiếu kiểm soát chọn/hủy đơn. | ↓ KIẾN TRÚC CÔNG CỤ 3 LỚP TỰ ĐỘNG ↓ | **App Priority Tag + Auto-Batching** gắn **SLA Auto-Throttle** thời gian thực; **SQL → Lark Console** tự động chấm điểm & nâng/hạ hạng Tag. | ***Chuyển từ quản lý bằng con người sang quản lý bằng hệ thống; giảm mạnh workload admin*** |
| Phát hiện mất người chậm: HAN churn `7–10 TX/tháng`, SGN 4H hụt `14%` Active (`44 → 38`) mới rà soát tuyển bù thủ công. | ↓ EARLY CHURN ALERT & AUTO-LIFECYCLE ↓ | Cảnh báo tự động ngay trong tuần khi TX Core giảm `>25%` `OH`/ngày chạy; tự động điều phối nguồn `Net New` bù lấp trước khi gãy cung. | ***Giữ ổn định đội ngũ ≥40 TX/cụm và bảo vệ capacity giờ cao điểm*** |
