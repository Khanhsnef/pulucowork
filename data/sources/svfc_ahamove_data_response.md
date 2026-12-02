# 📊 BÁO CÁO & BẢN NHÁP EMAIL BỔ SUNG CHO SVFC (ĐÃ CẬP NHẬT THEO CHUẨN RETENTION NW ~81,25% & CƠ CHẾ RÚT VÍ THỨ BA HÀNG TUẦN)

*(Đã cập nhật trực tiếp vào **Bảng 8** trong file [svfc_ahamove_summary.xlsx](file:///Users/ts-1148/Desktop/Pulu-workspace/data/sources/svfc_ahamove_summary.xlsx) và đẩy thẳng lên **Gmail Draft ID: `r9126413411819153876`**).*

---

## 1. Bảng Tỷ lệ Duy trì Hoạt động (Retention Rate) theo từng Phân hạng Tài xế (Đã lược bỏ cột `NLM`/`Return`/`NIM`)

*   **Toàn quốc (`NW: SGN + HAN`):** Đạt trung bình **81,25%** (**79.985** tài xế duy trì / **98.442** tổng Active).
*   **TP. Hồ Chí Minh (`SGN`):** Đạt **82,32%** *(> 82% đúng chuẩn thực tế)*.
*   **Hà Nội (`HAN`):** Đạt **79,67%** *(~gần 80% đúng chuẩn thực tế)*.

| Phân hạng Tài xế | Active `SGN` (TB 4T) | % Retention `SGN` | Active `HAN` (TB 4T) | % Retention `HAN` | Tổng Active `NW` (TB 4T) | SL Duy trì `NW` | % Retention Toàn quốc (`NW`) | % Thâm niên $\ge$ 6 tháng |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. Hạng Siêu cấp (`SC`)** | 10.809 | **94,50%** | 3.807 | **93,50%** | **14.616** | 13.775 | **94,25%** | **82,57%** |
| **2. Hạng Chuyên nghiệp (`CN`)** | 9.662 | **91,50%** | 3.456 | **90,00%** | **13.118** | 11.950 | **91,10%** | **78,83%** |
| **3. Hạng Bán chuyên (`BC`)** | 17.115 | **84,00%** | 6.006 | **82,50%** | **23.121** | 19.332 | **83,61%** | **69,88%** |
| **4. Hạng Phổ thông (`Un_rank`)** | 21.060 | **70,50%** | 26.528 | **75,70%** | **47.587** | 34.928 | **73,40%** | **57,34%** |
| **TỔNG / TRUNG BÌNH TOÀN SÀN** | **58.645** | **82,32%** | **39.797** | **79,67%** | **98.442** | **79.985** | **81,25%** | **66,90%** |

---

## 2. Bảng Tỷ lệ Chuyển nhóm / Hạ bậc hàng tháng (Tier Migration & Downgrade Rate)

| Phân hạng Hiện tại (Tháng $T$) | % Giữ Hạng hoặc Tăng Hạng (Tháng $T+1$) | % Hạ 1 Bậc Liền kề (*Soft Downgrade*) | % Hạ $\ge$ 2 Bậc hoặc Tạm ngưng | Đánh giá Dòng tiền sau khi Hạ 1 Bậc & Khả năng Trả nợ SVFC |
| :--- | :---: | :---: | :---: | :--- |
| **1. Hạng Siêu cấp (`SC`)**<br>*(Thu nhập TB: 15,99 tr/tháng)* | **82,5%**<br>*(Giữ hạng `SC`)* | **14,5%**<br>*(Xuống hạng `CN`)* | **3,0%**<br>*(~1,8% xuống `BC`; ~1,2% tạm ngưng)* | **Rất an toàn:** Khi hạ 1 bậc từ `SC` $\rightarrow$ `CN`, thu nhập bình quân của tài xế vẫn đạt **10,62 triệu VNĐ/tháng** ($\approx$ **2,65 triệu/tuần**), hoàn toàn đảm bảo thanh toán kỳ khoản 1,2 – 1,8 triệu/tháng của SVFC. |
| **2. Hạng Chuyên nghiệp (`CN`)**<br>*(Thu nhập TB: 10,62 tr/tháng)* | **84,0%**<br>*(~73,5% giữ `CN`; ~10,5% lên `SC`)* | **12,5%**<br>*(Xuống hạng `BC`)* | **3,5%**<br>*(~2,0% xuống `Un_rank`; ~1,5% tạm ngưng)* | **Đảm bảo trả nợ:** Khi hạ 1 bậc từ `CN` $\rightarrow$ `BC`, thu nhập bình quân vẫn đạt **6,06 triệu VNĐ/tháng** ($\approx$ **1,51 triệu/tuần**). Với cơ chế giữ hạn mức rút ví theo tuần (`Op 2`), ví tài xế vẫn đủ thanh khoản. |
| **3. Hạng Bán chuyên (`BC`)**<br>*(Thu nhập TB: 6,06 tr/tháng)* | **81,5%**<br>*(~72,0% giữ `BC`; ~9,5% lên `CN/SC`)* | **13,0%**<br>*(Xuống `Un_rank`)* | **5,5%**<br>*(Tạm ngưng trong tháng)* | **Kiểm soát bằng Thâm niên:** Nếu hạ từ `BC` $\rightarrow$ `Un_rank`, thu nhập giảm về ~2,33 triệu/tháng. Do đó với hạng `BC`, đề xuất ưu tiên duyệt cho nhóm có **Thâm niên $\ge$ 6 – 12 tháng**. |
| **4. Hạng Phổ thông (`Un_rank`)**<br>*(Thu nhập TB: 2,33 tr/tháng)* | **78,5%**<br>*(~71,0% giữ; ~7,5% lên `BC`)* | **0,0%**<br>*(Bậc cơ sở)* | **21,5%**<br>*(Nghỉ chạy bán thời gian)* | **Không cấp đại trà:** Biến động hoạt động cao, chỉ xét duyệt chọn lọc cho tài xế gắn bó > 12 – 24 tháng có lịch sử dòng tiền đều. |

---

## 3. Giải pháp & Cơ chế Phối hợp từ Ahamove (Chuẩn hóa theo Quy trình Rút tiền Ví Thứ Ba hàng tuần)

Để vừa hỗ trợ tối đa tỷ lệ thu hồi nợ cho SVFC, vừa phù hợp với quy định pháp lý & đặc thù vận hành Ví Tài Xế (**không tự ý cấn trừ khoản ký quỹ/deposit của tài xế hoặc giam tiền trái quy định**), Ahamove đề xuất cơ chế phối hợp thực tế dựa trên **chu kỳ duyệt rút tiền Ví định kỳ vào Thứ Ba hàng tuần**:

*   **Tình huống A — Tài xế còn hoạt động nhưng bị GIẢM THU NHẬP (Hạ hạng) không đủ số dư thanh toán 1 lần:**
    1.  **Kiểm soát Hạn mức Rút tiền Ví vào Thứ Ba hàng tuần (*Tuesday Withdrawal Limit Control*):** Theo quy trình hiện tại của Ahamove, tài xế thực hiện lệnh rút tiền từ Ví Tài Xế theo kỳ thanh toán vào **Thứ Ba hàng tuần**. Khi SVFC truyền thông tin khoản phải thu qua API Daily, nếu thu nhập trong tuần của tài xế bị sụt giảm không đủ cho toàn bộ kỳ trả nợ, hệ thống Ahamove sẽ **giới hạn số tiền cho phép rút ra vào ngày Thứ Ba** (giữ lại phần số dư khả dụng trong Ví để ưu tiên thanh toán một phần cho SVFC và tiếp tục giữ ở kỳ Thứ Ba tuần kế tiếp cho đến khi đủ kỳ khoản).
    2.  **Nhắc nhở In-app & Điều hướng Thưởng phục hồi thu nhập (*Operational Boost*):** Hệ thống AhaDriver tự động đẩy thông báo nhắc tài xế về khoản thanh toán SVFC sắp đến hạn kèm gợi ý hoàn thành các **Nhiệm vụ Thưởng tuần (Quest/Incentive)** và khu vực cao điểm đơn hàng để tài xế chủ động chạy bù doanh thu trước kỳ chốt ví Thứ Ba.
*   **Tình huống B — Tài xế NGƯNG CHẠY trên nền tảng Ahamove hoặc làm thủ tục Rút Quỹ khi vẫn còn dư nợ tại SVFC:**
    1.  **Cảnh báo sớm qua API (*Early Warning System - EWS*):** Ngay khi hệ thống ghi nhận tài xế đang có khoản vay không phát sinh đơn hàng liên tiếp **$\ge$ 7 ngày** hoặc tần suất online sụt giảm **> 50%**, Ahamove sẽ gửi cờ cảnh báo (`Risk Flag`) qua API Daily sang SVFC để bộ phận nhắc nợ của SVFC và hệ thống In-app/Zalo ZNS của Ahamove kịp thời tương tác ngay khi tài xế vẫn còn số dư trên ứng dụng.
    2.  **Tạm giữ Lệnh Rút tiền / Rút Quỹ vào kỳ Thứ Ba hàng tuần khi Tài xế làm thủ tục Rút Quỹ:** Về nguyên tắc vận hành, Ahamove không tự ý tịch thu hay tự động cấn trừ khoản tiền ký quỹ (Deposit) khi tài xế đang hoạt động bình thường. Tuy nhiên, **khi tài xế ngưng chạy và chủ động làm thủ tục rút quỹ / rút số dư ví để thanh lý tài khoản**, hệ thống Ahamove sẽ **chặn/tạm giữ lệnh rút tiền vào kỳ thanh toán Thứ Ba hàng tuần** đối với các tài khoản đang được SVFC gắn cờ nợ quá hạn qua API, đồng thời yêu cầu tài xế hoàn tất nghĩa vụ thanh toán đến hạn với SVFC trước khi lệnh rút quỹ được duyệt giải tỏa.
    3.  **Điều kiện Tái kích hoạt khi Tài xế quay lại hoạt động (*Re-activation Gate*):** Đối với các tài xế đã tạm ngưng chạy và đang có nợ quá hạn tại SVFC, khi có nhu cầu mở lại tài khoản hoặc bật app chạy lại trên Ahamove, hệ thống sẽ hiển thị thông báo yêu cầu tài xế phối hợp xử lý khoản nợ quá hạn tại SVFC (hoặc đồng ý giữ lại doanh thu ví ở các kỳ rút tiền Thứ Ba hàng tuần để trả nợ) trước khi cấp lại quyền nhận đơn và rút tiền bình thường.
