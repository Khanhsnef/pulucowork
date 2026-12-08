---
name: vn-admin-map-visualizer
description: Trực quan hóa dữ liệu hành chính Việt Nam (Phường/Xã cũ & mới sau sáp nhập 2025, Quận/Huyện, Tỉnh/Thành phố) lên bản đồ tương tác Leaflet Canvas tự chứa (HTML). Hỗ trợ lọc YES/NO, tính toán vùng tiếp giáp mở rộng (STRtree spatial adjacency), chồng lớp ranh giới cũ-mới, tìm kiếm không dấu và xuất CSV. Kích hoạt khi người dùng cần vẽ bản đồ theo phường/xã/quận/huyện/thành phố, phân vùng vận hành, đánh giá độ phủ dịch vụ hoặc so sánh trước/sau sáp nhập hành chính.
---

# Vietnam Administrative Map Visualizer (`vn-admin-map-visualizer`)

Skill chuẩn hóa quy trình dựng bản đồ hành chính Việt Nam chi tiết đến cấp **Phường / Xã / Thị trấn** (cả **sau sáp nhập 2025 — 34 tỉnh/thành, 3.321 xã/phường** lẫn **trước sáp nhập — 63 tỉnh/thành, 10.805 xã/phường/thị trấn**) ra file HTML tự chứa (`file://`, không cần server).

## 1. Nguồn dữ liệu GIS Local Cache (`data/geo/`)

Luôn ưu tiên đọc từ cache cục bộ trong workspace (`data/geo/`, đã được thêm vào `.gitignore`). Nếu thiếu file trên máy mới, helper `scripts/vn_geo_loader.py` sẽ tự động tải về:

| Cấp dữ liệu | File trong `data/geo/` | Quy mô | Nguồn dự phòng (Auto-download) |
| :--- | :--- | :--- | :--- |
| **Hành chính MỚI (Sau 2025)** | `vn_provinces_wards_geojson.zip` | 34 Tỉnh/TP · **3.321** Phường/Xã/Đặc khu (có sẵn `fullName`, `name`, `areaKm2`, `postalCode`) | `https://raw.githubusercontent.com/thanglequoc/vietnamese-provinces-database/master/json/vn_provinces_wards_geojson.zip` |
| **Hành chính CŨ (Trước 2025)** | `VNM_adm4.shp`, `VNM_adm4.shx`, `VNM_adm4.csv` | 63 Tỉnh/TP · **10.805** Phường/Xã/Thị trấn | `https://raw.githubusercontent.com/hungryzi/VNM_adm/master/VNM_adm4.{shp,shx,csv}` |

> **Lưu ý tránh lỗi:**
> - **Không dùng `geodata.ucdavis.edu`** (thường chậm hoặc trả lỗi `502`).
> - **Không dùng `basemaps.cartocdn.com` (CARTO)** vì yêu cầu API key khi mở trực tiếp qua `file://`.
> - Khi khớp tên địa danh tiếng Việt, luôn chuẩn hóa **bỏ dấu NFD + thay `đ/Đ/Ð/ð -> d` + bỏ tiền tố (`Phường`, `Xã`, `Thị trấn`, `Huyện`, `Quận`, `Thành phố`, `Tỉnh`, `TP.`)**.
> - `VNM_adm4.csv` có mã escape dạng `<U+XXXX>` và một số lỗi font TCVN3 (VD: `Tân Tóc -> Tân Túc`, `Thíi Son -> Thới Sơn`, `An Thíi Ðông -> An Thới Đông`, `Tam Thôn HiÖp -> Tam Thôn Hiệp`) — đã được xử lý sẵn trong `scripts/vn_geo_loader.py`.

## 2. Quy chuẩn Bản đồ & Hiệu năng

1. **Nền bản đồ miễn phí, không cần API key (Bắt buộc dùng bộ 3 này):**
   - **Mặc định — Google Maps Đường phố:** `https://mt{s}.google.com/vt/lyrs=m&x={x}&y={y}&z={z}` (`subdomains: ['0','1','2','3']`, `maxZoom: 20`) — hiển thị rõ tên đường & địa danh tiếng Việt.
   - **OSM Chuẩn:** `https://tile.openstreetmap.org/{z}/{x}/{y}.png` (`maxZoom: 19`).
   - **Vệ tinh (Google Hybrid có nhãn đường):** `https://mt{s}.google.com/vt/lyrs=y&x={x}&y={y}&z={z}` (`subdomains: ['0','1','2','3']`).

2. **Tối ưu hiệu năng & dung lượng HTML:**
   - **Bản đồ toàn quốc (> 300 vùng):** Dùng `shapely` `.simplify(0.0012, preserve_topology=True)` + làm tròn 4 chữ số thập phân (`~11m`), kết hợp **Leaflet Canvas** (`preferCanvas: true`, `L.canvas({ padding: 0.5 })`) để giữ tốc độ mượt 60 FPS với > 3.300 polygon.
   - **Bản đồ 1 tỉnh/thành hoặc vài quận/huyện (< 300 vùng):** Dùng `.simplify(0.0003, preserve_topology=True)` cho ranh giới cực sắc nét.
   - **Nhãn tên động theo mức zoom:** Chỉ render nhãn cố định khi `map.getZoom() >= 11` và giới hạn trong `map.getBounds()` (tối đa ~140 nhãn) để tránh chồng chữ khi nhìn toàn cảnh.

3. **Phân tích Mở rộng Không gian (`STRtree` Spatial Adjacency):**
   - Khi dữ liệu có trạng thái nhị phân (`YES`/`NO`, `Active`/`Inactive`, `Covered`/`Uncovered`), dùng `compute_yes_adjacency()` trong `scripts/vn_geo_loader.py` (buffer vùng `YES` thêm `0.002°` ~220m rồi truy vấn `STRtree`) để tự động tách nhóm `NO` thành:
     - **`YES` (`#10B981`)** — Đang phục vụ.
     - **`NO_ADJ` (`#FF6B00`)** — `NO` tiếp giáp trực tiếp vùng `YES` (ứng viên mở rộng ưu tiên, xếp hạng theo số vùng `YES` liền kề + đô thị hóa `Urban > Rural + Urban > Rural`).
     - **`NO_FAR` (`#CBD5E1`)** — `NO` vùng xa.

4. **Bố cục UI chuẩn Ahamove Light Theme:**
   - CSS Grid toàn màn hình `grid-template-columns: 400px minmax(0, 1fr); block-size: 100dvh;` (không dùng `100vw`).
   - Vùng cuộn sidebar dùng `overflow-y: auto; scrollbar-gutter: stable; overscroll-behavior: contain;`.
   - Luôn có: **KPI Strip cập nhật theo bộ lọc**, **Quick Camera Jump Bar** (bay nhanh theo thành phố/quận), **Tìm kiếm không dấu**, **Hover HUD**, **Popup chi tiết**, và nút **Xuất CSV theo dữ liệu đang lọc**.

## 3. Quy trình thực thi cho Task mới

1. **Đọc dữ liệu đầu vào** (Excel/CSV/SQL/bảng dán trực tiếp) và xác định:
   - Dùng lớp **Sau 2025 (34 tỉnh/thành)**, **Trước 2025 (63 tỉnh/thành)**, hay **Chồng lớp Cũ + Mới**.
   - Các cột chỉ số cần tô màu / lọc (VD: `Support Pickup YES/NO`, `FR`, `Active Drivers`, `Order Volume`, `Urban/Rural`, `Hub/Zone`).
2. **Import helper từ skill:**
   ```python
   import sys
   sys.path.insert(0, "/Users/ts-1148/Desktop/Pulu-workspace/.agents/skills/vn-admin-map-visualizer/scripts")
   from vn_geo_loader import load_post2025_wards, load_pre2025_wards, match_post2025_ward, compute_yes_adjacency
   ```
3. **Tham khảo 2 script mẫu có sẵn trong `scripts/`:**
   - `scripts/template_coverage_map.py` — Mẫu bản đồ toàn quốc (12.439 dòng, 3.338 xã mới, lọc YES/NO + `NO Giáp YES` + xuất CSV).
   - `scripts/template_merger_map.py` — Mẫu bản đồ chồng lớp Xã Cũ (GADM) + Xã Mới (OSM/VN GIS) kèm tab kiểm tra bất thường dữ liệu.
4. **Xuất HTML** vào `Output/Ahamove/05. ANALYSIS_REPORTS/YYYY-MM-<slug>-map.html`.
5. **Kiểm tra trước khi bàn giao:**
   - Xác thực cú pháp JS bằng `node --check` trên khối `<script>`.
   - Báo rõ tỷ lệ khớp (`matched / total`) và danh sách dòng lỗi nếu có (VD `#N/A`, sai chính tả).
   - Mở trực tiếp bằng `open "<path>"` trên macOS và trả về link `file://`.
