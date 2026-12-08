#!/usr/bin/env python3
"""Fetch OSM Nominatim & GADM 4.1 polygons for 70 FLM ward-mapping rows and build self-contained HTML map."""

import csv
import json
import math
import os
import re
import struct
import subprocess
import time
import unicodedata
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

SCRATCH_DIR = Path("/Users/ts-1148/.gemini/antigravity/brain/5927a877-f781-4318-9b3f-79a7cc40c963/scratch")
SCRATCH_DIR.mkdir(parents=True, exist_ok=True)

NEW_WARDS_CACHE = SCRATCH_DIR / "new_wards_osm.json"
OLD_WARDS_CACHE = SCRATCH_DIR / "old_wards_gadm.json"
HUNG_LONG_GEOJSON = SCRATCH_DIR / "hung_long.geojson"
ADM4_CSV_PATH = SCRATCH_DIR / "VNM_adm4.csv"
ADM4_SHP_PATH = SCRATCH_DIR / "VNM_adm4.shp"
ADM4_SHX_PATH = SCRATCH_DIR / "VNM_adm4.shx"
OUTPUT_HTML = Path("/Users/ts-1148/Desktop/Pulu-workspace/Output/Ahamove/05. ANALYSIS_REPORTS/2026-12-flm-ward-mapping-visualizer.html")

RAW_TSV = """Xã Thới Sơn\tHuyện Châu Thành\tTiền Giang\tPhường Thới Sơn\tĐồng Tháp
Thị trấn Cần Thạnh\tHuyện Cần Giờ\tTP. Hồ Chí Minh\tXã Cần Giờ\tTP. Hồ Chí Minh
Thị trấn Củ Chi\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Tân An Hội\tTP. Hồ Chí Minh
Thị trấn Hóc Môn\tHuyện Hóc Môn\tTP. Hồ Chí Minh\tXã Hóc Môn\tTP. Hồ Chí Minh
Xã An Nhơn Tây\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã An Nhơn Tây\tTP. Hồ Chí Minh
Xã An Phú\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã An Nhơn Tây\tTP. Hồ Chí Minh
Xã An Thới Đông\tHuyện Cần Giờ\tTP. Hồ Chí Minh\tXã Bình Khánh\tTP. Hồ Chí Minh
Xã An Thới Đông\tHuyện Cần Giờ\tTP. Hồ Chí Minh\tXã An Thới Đông\tTP. Hồ Chí Minh
Xã Bà Điểm\tHuyện Hóc Môn\tTP. Hồ Chí Minh\tXã Bà Điểm\tTP. Hồ Chí Minh
Xã Bình Khánh\tHuyện Cần Giờ\tTP. Hồ Chí Minh\tXã Bình Khánh\tTP. Hồ Chí Minh
Xã Bình Mỹ\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Bình Mỹ\tTP. Hồ Chí Minh
Xã Đông Thạnh\tHuyện Hóc Môn\tTP. Hồ Chí Minh\tXã Đông Thạnh\tTP. Hồ Chí Minh
Xã Hòa Phú\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Bình Mỹ\tTP. Hồ Chí Minh
Xã Long Hòa\tHuyện Cần Giờ\tTP. Hồ Chí Minh\tXã Cần Giờ\tTP. Hồ Chí Minh
Xã Lý Nhơn\tHuyện Cần Giờ\tTP. Hồ Chí Minh\tXã An Thới Đông\tTP. Hồ Chí Minh
Xã Nhị Bình\tHuyện Hóc Môn\tTP. Hồ Chí Minh\tXã Đông Thạnh\tTP. Hồ Chí Minh
Xã Nhuận Đức\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Nhuận Đức\tTP. Hồ Chí Minh
Xã Phạm Văn Cội\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Nhuận Đức\tTP. Hồ Chí Minh
Xã Phú Hòa Đông\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Phú Hòa Đông\tTP. Hồ Chí Minh
Xã Phú Mỹ Hưng\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã An Nhơn Tây\tTP. Hồ Chí Minh
Xã Phước Hiệp\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Tân An Hội\tTP. Hồ Chí Minh
Xã Phước Thạnh\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Thái Mỹ\tTP. Hồ Chí Minh
Xã Phước Vĩnh An\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Củ Chi\tTP. Hồ Chí Minh
Xã Tam Thôn Hiệp\tHuyện Cần Giờ\tTP. Hồ Chí Minh\tXã Bình Khánh\tTP. Hồ Chí Minh
Xã Tân An Hội\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Tân An Hội\tTP. Hồ Chí Minh
Xã Tân Hiệp\tHuyện Hóc Môn\tTP. Hồ Chí Minh\tXã Hóc Môn\tTP. Hồ Chí Minh
Xã Tân Phú Trung\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Củ Chi\tTP. Hồ Chí Minh
Xã Tân Thạnh Đông\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Phú Hòa Đông\tTP. Hồ Chí Minh
Xã Tân Thạnh Tây\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Phú Hòa Đông\tTP. Hồ Chí Minh
Xã Tân Thới Nhì\tHuyện Hóc Môn\tTP. Hồ Chí Minh\tXã Xuân Thới Sơn\tTP. Hồ Chí Minh
Xã Tân Thông Hội\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Củ Chi\tTP. Hồ Chí Minh
Xã Tân Xuân\tHuyện Hóc Môn\tTP. Hồ Chí Minh\tXã Hóc Môn\tTP. Hồ Chí Minh
Xã Thái Mỹ\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Thái Mỹ\tTP. Hồ Chí Minh
Xã Thạnh An\tHuyện Cần Giờ\tTP. Hồ Chí Minh\tXã Thạnh An\tTP. Hồ Chí Minh
Xã Thới Tam Thôn\tHuyện Hóc Môn\tTP. Hồ Chí Minh\tXã Đông Thạnh\tTP. Hồ Chí Minh
Xã Trung An\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Bình Mỹ\tTP. Hồ Chí Minh
Xã Trung Chánh\tHuyện Hóc Môn\tTP. Hồ Chí Minh\tXã Bà Điểm\tTP. Hồ Chí Minh
Xã Trung Lập Hạ\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Nhuận Đức\tTP. Hồ Chí Minh
Xã Trung Lập Thượng\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Thái Mỹ\tTP. Hồ Chí Minh
Xã Xuân Thới Đông\tHuyện Hóc Môn\tTP. Hồ Chí Minh\tXã Xuân Thới Sơn\tTP. Hồ Chí Minh
Xã Xuân Thới Sơn\tHuyện Hóc Môn\tTP. Hồ Chí Minh\tXã Xuân Thới Sơn\tTP. Hồ Chí Minh
Xã Xuân Thới Thượng\tHuyện Hóc Môn\tTP. Hồ Chí Minh\tXã Bà Điểm\tTP. Hồ Chí Minh
Xã An Phú Tây\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Bình Chánh\tTP. Hồ Chí Minh
Xã Bình Chánh\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Bình Chánh\tTP. Hồ Chí Minh
Xã Tân Quý Tây\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Bình Chánh\tTP. Hồ Chí Minh
Xã Bình Hưng\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Bình Hưng\tTP. Hồ Chí Minh
Xã Phong Phú\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Bình Hưng\tTP. Hồ Chí Minh
Xã Bình Lợi\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Bình Lợi\tTP. Hồ Chí Minh
Xã Lê Minh Xuân\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Bình Lợi\tTP. Hồ Chí Minh
Xã Hiệp Phước\tHuyện Nhà Bè\tTP. Hồ Chí Minh\tXã Hiệp Phước\tTP. Hồ Chí Minh
Xã Long Thới\tHuyện Nhà Bè\tTP. Hồ Chí Minh\tXã Hiệp Phước\tTP. Hồ Chí Minh
Xã Nhơn Đức\tHuyện Nhà Bè\tTP. Hồ Chí Minh\tXã Hiệp Phước\tTP. Hồ Chí Minh
Xã Đa Phước\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Hưng Long\tTP. Hồ Chí Minh
Xã Hưng Long\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Hưng Long\tTP. Hồ Chí Minh
Xã Quy Đức\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Hưng Long\tTP. Hồ Chí Minh
Xã Hoà Phú\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Thái Mỹ\tTP. Hồ Chí Minh
Xã Phú Hoà Đông\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Thái Mỹ\tTP. Hồ Chí Minh
Xã Trung Lập\tHuyện Củ Chi\tTP. Hồ Chí Minh\tXã Thái Mỹ\tTP. Hồ Chí Minh
Thị trấn Nhà Bè\tHuyện Nhà Bè\tTP. Hồ Chí Minh\tXã Nhà Bè\tTP. Hồ Chí Minh
Xã Phú Xuân\tHuyện Nhà Bè\tTP. Hồ Chí Minh\tXã Nhà Bè\tTP. Hồ Chí Minh
Xã Phước Kiển\tHuyện Nhà Bè\tTP. Hồ Chí Minh\tXã Nhà Bè\tTP. Hồ Chí Minh
Xã Phước Lộc\tHuyện Nhà Bè\tTP. Hồ Chí Minh\tXã Nhà Bè\tTP. Hồ Chí Minh
Xã Phước Kiểng\tHuyện Nhà Bè\tTP. Hồ Chí Minh\tXã Nhà Bè\tTP. Hồ Chí Minh
Thị trấn Tân Túc\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Tân Nhựt\tTP. Hồ Chí Minh
Xã Tân Kiên\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Tân Nhựt\tTP. Hồ Chí Minh
Xã Tân Nhựt\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Tân Nhựt\tTP. Hồ Chí Minh
Xã Phạm Văn Hai\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Tân Vĩnh Lộc\tTP. Hồ Chí Minh
Xã Vĩnh Lộc B\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Tân Vĩnh Lộc\tTP. Hồ Chí Minh
Xã Phạm Văn Hai\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Vĩnh Lộc\tTP. Hồ Chí Minh
Xã Vĩnh Lộc A\tHuyện Bình Chánh\tTP. Hồ Chí Minh\tXã Vĩnh Lộc\tTP. Hồ Chí Minh"""


def parse_rows():
    rows = []
    for idx, line in enumerate(RAW_TSV.strip().splitlines(), start=1):
        parts = line.split("\t")
        assert len(parts) == 5, f"Row {idx} invalid: {line}"
        old_ward, old_dist, old_city, new_ward, new_city = parts
        flags = []
        note = ""
        if (old_ward, old_dist) in {("Xã An Thới Đông", "Huyện Cần Giờ"), ("Xã Phạm Văn Hai", "Huyện Bình Chánh")}:
            flags.append("split")
            if old_ward == "Xã An Thới Đông":
                note = "Tách 1 xã cũ sang 2 xã mới (Bình Khánh & An Thới Đông)"
            else:
                note = "Tách 1 xã cũ sang 2 xã mới (Tân Vĩnh Lộc & Vĩnh Lộc)"
        if old_ward in {"Xã Hoà Phú", "Xã Phú Hoà Đông", "Xã Trung Lập", "Xã Phước Kiển", "Xã Phước Kiểng"}:
            flags.append("anomaly")
            if old_ward == "Xã Hoà Phú":
                note = "Lỗi dấu thanh (Hoà vs Hòa): Xã Hòa Phú ở Củ Chi map sang Bình Mỹ, nhưng Xã Hoà Phú lại map sang Thái Mỹ"
            elif old_ward == "Xã Phú Hoà Đông":
                note = "Lỗi dấu thanh (Hoà vs Hòa): Xã Phú Hòa Đông map sang Phú Hòa Đông, nhưng Xã Phú Hoà Đông lại map sang Thái Mỹ"
            elif old_ward == "Xã Trung Lập":
                note = "Thiếu hậu tố Hạ/Thượng (Củ Chi chỉ có Trung Lập Hạ → Nhuận Đức và Trung Lập Thượng → Thái Mỹ)"
            elif old_ward in {"Xã Phước Kiển", "Xã Phước Kiểng"}:
                note = "Trùng biến thể chính tả (Phước Kiển / Phước Kiểng) cùng map về Xã Nhà Bè"
        if new_city == "Đồng Tháp":
            flags.append("outlier")
            note = "Ngoại lệ địa lý (~65 km Tây Nam TP.HCM): Tiền Giang sáp nhập vào Đồng Tháp"

        rows.append({
            "row_id": idx,
            "old_ward": old_ward,
            "old_district": old_dist,
            "old_city": old_city,
            "new_ward": new_ward,
            "new_city": new_city,
            "flags": flags,
            "note": note,
        })
    return rows


def strip_accents(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "D").replace("Ð", "D").replace("ð", "d")
    nfkd = unicodedata.normalize("NFD", s)
    return "".join(c for c in nfkd if unicodedata.category(c) != "Mn")


def norm_admin_name(s: str) -> str:
    s = strip_accents(s).lower().strip()
    for prefix in ("thi tran ", "phuong ", "xa ", "huyen ", "quan ", "thanh pho ", "tinh ", "tp. ", "tp "):
        if s.startswith(prefix):
            s = s[len(prefix):]
    for suffix in (" city", " town", " district", " township"):
        if s.endswith(suffix):
            s = s[: -len(suffix)]
    return "".join(ch for ch in s if ch.isalnum())


def round_coords(coords, decimals=4):
    if isinstance(coords[0], (int, float)):
        return [round(coords[0], decimals), round(coords[1], decimals)]
    return [round_coords(c, decimals) for c in coords]


def dp_simplify(points, tolerance):
    if len(points) <= 4:
        return points
    # Iterative Douglas-Peucker for safety against recursion limits
    keep = [False] * len(points)
    keep[0] = True
    keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        start, end = stack.pop()
        if end <= start + 1:
            continue
        x1, y1 = points[start]
        x2, y2 = points[end]
        dx = x2 - x1
        dy = y2 - y1
        denom = math.hypot(dx, dy)
        max_dist = -1.0
        max_idx = -1
        for i in range(start + 1, end):
            px, py = points[i]
            if denom == 0:
                d = math.hypot(px - x1, py - y1)
            else:
                d = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / denom
            if d > max_dist:
                max_dist = d
                max_idx = i
        if max_dist > tolerance and max_idx != -1:
            keep[max_idx] = True
            stack.append((start, max_idx))
            stack.append((max_idx, end))
    res = [p for p, k in zip(points, keep) if k]
    if len(res) < 4:
        return points
    if res[0] != res[-1]:
        res.append(res[0])
    return res


def simplify_geom(geom, tolerance=0.0004, decimals=4):
    gtype = geom["type"]
    if gtype == "Polygon":
        rings = []
        for r in geom["coordinates"]:
            sr = dp_simplify(r, tolerance) if tolerance > 0 else r
            rings.append(round_coords(sr, decimals))
        return {"type": "Polygon", "coordinates": rings}
    elif gtype == "MultiPolygon":
        polys = []
        for poly in geom["coordinates"]:
            rings = []
            for r in poly:
                sr = dp_simplify(r, tolerance) if tolerance > 0 else r
                rings.append(round_coords(sr, decimals))
            polys.append(rings)
        return {"type": "MultiPolygon", "coordinates": polys}
    return geom


def ring_area_and_centroid(ring):
    if len(ring) < 3:
        return 0.0, (ring[0][1], ring[0][0]) if ring else (0.0, 0.0)
    a = 0.0
    cx = 0.0
    cy = 0.0
    for i in range(len(ring) - 1):
        x0, y0 = ring[i]
        x1, y1 = ring[i + 1]
        cross = x0 * y1 - x1 * y0
        a += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    a *= 0.5
    if abs(a) < 1e-12:
        xs = [p[0] for p in ring]
        ys = [p[1] for p in ring]
        return 0.0, (sum(ys) / len(ys), sum(xs) / len(xs))
    cx /= (6.0 * a)
    cy /= (6.0 * a)
    lat_rad = math.radians(cy)
    km_per_deg_lat = 110.574
    km_per_deg_lon = 111.320 * math.cos(lat_rad)
    area_km2 = abs(a) * km_per_deg_lat * km_per_deg_lon
    return area_km2, (round(cy, 5), round(cx, 5))


def geom_stats(geom):
    gtype = geom["type"]
    if gtype == "Polygon":
        outer = geom["coordinates"][0]
        area, cent = ring_area_and_centroid(outer)
        for hole in geom["coordinates"][1:]:
            ha, _ = ring_area_and_centroid(hole)
            area = max(0.0, area - ha)
        return round(area, 2), list(cent)
    elif gtype == "MultiPolygon":
        total_area = 0.0
        best_area = -1.0
        best_cent = [0.0, 0.0]
        for poly in geom["coordinates"]:
            pa, pcent = ring_area_and_centroid(poly[0])
            for hole in poly[1:]:
                ha, _ = ring_area_and_centroid(hole)
                pa = max(0.0, pa - ha)
            total_area += pa
            if pa > best_area:
                best_area = pa
                best_cent = list(pcent)
        return round(total_area, 2), best_cent
    return 0.0, [0.0, 0.0]


def in_expected_bbox(lat, lon, city):
    if city == "Đồng Tháp":
        return 10.25 <= lat <= 10.45 and 106.25 <= lon <= 106.45
    return 10.30 <= lat <= 11.20 and 106.30 <= lon <= 107.05


def nominatim_fetch_polygon(new_ward, new_city):
    queries = []
    if new_city == "TP. Hồ Chí Minh":
        queries.append((f"{new_ward}, Thành phố Hồ Chí Minh, Vietnam", True))
        queries.append((f"{new_ward}, Thành phố Hồ Chí Minh, Vietnam", False))
        queries.append((f"{new_ward}, Hồ Chí Minh, Vietnam", False))
    else:
        queries.append((f"{new_ward}, Đồng Tháp, Vietnam", True))
        queries.append((f"{new_ward}, Đồng Tháp, Vietnam", False))
        queries.append((f"{new_ward}, Tiền Giang, Vietnam", False))

    for q, use_ft in queries:
        params = {
            "q": q,
            "format": "json",
            "polygon_geojson": "1",
            "polygon_threshold": "0.0003",
            "limit": "6",
        }
        if use_ft:
            params["featureType"] = "settlement"
        url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"User-Agent": "AhamoveFLMMapVisualizer/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            print(f"  Nominatim error for {q}: {e}")
            time.sleep(1.2)
            continue

        for item in data:
            g = item.get("geojson", {})
            if (
                item.get("class") == "boundary"
                and item.get("type") == "administrative"
                and g.get("type") in ("Polygon", "MultiPolygon")
            ):
                lat = float(item["lat"])
                lon = float(item["lon"])
                if in_expected_bbox(lat, lon, new_city):
                    simp = simplify_geom(g, tolerance=0.0003, decimals=4)
                    area_km2, centroid = geom_stats(simp)
                    return {
                        "new_ward": new_ward,
                        "new_city": new_city,
                        "osm_id": item.get("osm_id"),
                        "display_name": item.get("display_name"),
                        "area_km2": area_km2,
                        "centroid": centroid,
                        "geometry": simp,
                    }
        time.sleep(1.1)
    return None


def fetch_all_new_wards(rows):
    results = {}
    if NEW_WARDS_CACHE.exists():
        results = json.loads(NEW_WARDS_CACHE.read_text(encoding="utf-8"))
        print(f"Loaded {len(results)} cached new wards.")

    unique_new = []
    seen = set()
    for r in rows:
        key = (r["new_ward"], r["new_city"])
        if key not in seen:
            seen.add(key)
            unique_new.append(key)

    assert len(unique_new) == 25, f"Expected 25 new wards, got {len(unique_new)}"
    missing_osm = []
    for i, (nw, nc) in enumerate(unique_new, 1):
        key_str = f"{nw}|{nc}"
        if key_str in results:
            continue
        print(f"[{i}/25] Fetching OSM boundary: {nw} ({nc})...")
        res = nominatim_fetch_polygon(nw, nc)
        if res:
            res["source"] = "OSM Nominatim"
            results[key_str] = res
            NEW_WARDS_CACHE.write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
        else:
            print(f"  -> Not found in Nominatim, will synthesize via GADM constituent union: {key_str}")
            missing_osm.append(key_str)
        time.sleep(1.1)

    assert len(missing_osm) <= 3, f"Too many Nominatim failures ({len(missing_osm)}): {missing_osm}"
    return results, missing_osm


def fill_missing_new_wards_from_gadm(rows, new_wards_osm, missing_keys, old_wards_gadm):
    if not missing_keys:
        return new_wards_osm
    from shapely.geometry import shape, mapping
    from shapely.ops import unary_union

    by_new = defaultdict(list)
    for r in rows:
        by_new[f"{r['new_ward']}|{r['new_city']}"].append(r)

    for key_str in missing_keys:
        nw, nc = key_str.split("|", 1)
        if nw == "Xã Hưng Long" and HUNG_LONG_GEOJSON.exists():
            hl = json.loads(HUNG_LONG_GEOJSON.read_text(encoding="utf-8"))
            geom = hl["features"][0]["geometry"]
            simp = simplify_geom(geom, tolerance=0.0003, decimals=4)
            area_km2, centroid = geom_stats(simp)
            new_wards_osm[key_str] = {
                "new_ward": nw,
                "new_city": nc,
                "osm_id": None,
                "display_name": f"{nw}, {nc} (thanglequoc/vietnamese-provinces-database)",
                "source": "VN Provinces GIS",
                "area_km2": area_km2,
                "centroid": centroid,
                "geometry": simp,
            }
            print(f"  Loaded {key_str} from VN Provinces GIS (~{area_km2} km²).")
            continue

        member_shapes = []
        member_names = []
        for r in by_new[key_str]:
            old_key = f"{r['old_ward']}|{r['old_district']}"
            ow = old_wards_gadm["wards"].get(old_key)
            if ow:
                member_shapes.append(shape(ow["geometry"]))
                member_names.append(r["old_ward"])
        if not member_shapes:
            raise RuntimeError(f"Cannot build geometry for {key_str}: neither OSM nor GADM constituents found")
        merged = unary_union(member_shapes).buffer(0)
        simp = simplify_geom(mapping(merged), tolerance=0.0003, decimals=4)
        area_km2, centroid = geom_stats(simp)
        new_wards_osm[key_str] = {
            "new_ward": nw,
            "new_city": nc,
            "osm_id": None,
            "display_name": f"{nw}, {nc} (Hợp nhất GADM: {', '.join(member_names)})",
            "source": "GADM union",
            "area_km2": area_km2,
            "centroid": centroid,
            "geometry": simp,
        }
        print(f"  Synthesized {key_str} from {len(member_shapes)} GADM polygons (~{area_km2} km²).")

    NEW_WARDS_CACHE.write_text(json.dumps(new_wards_osm, ensure_ascii=False), encoding="utf-8")
    return new_wards_osm


def decode_u_escapes(s: str) -> str:
    return re.sub(r"<U\+([0-9A-Fa-f]{4})>", lambda m: chr(int(m.group(1), 16)), s)


def read_shp_record_geom(shp_f, offset_words: int):
    from shapely.geometry import Polygon, MultiPolygon, mapping
    from shapely.ops import unary_union

    shp_f.seek(offset_words * 2)
    rec_header = shp_f.read(8)
    rec_num, content_len_words = struct.unpack(">ii", rec_header)
    content = shp_f.read(content_len_words * 2)
    shape_type = struct.unpack("<i", content[:4])[0]
    if shape_type == 0:
        return None
    assert shape_type in (5, 15, 25), f"Unexpected shape_type={shape_type}"
    num_parts, num_points = struct.unpack("<ii", content[36:44])
    parts_end = 44 + 4 * num_parts
    parts = list(struct.unpack(f"<{num_parts}i", content[44:parts_end]))
    pts_offset = parts_end
    pts = []
    for i in range(num_points):
        x, y = struct.unpack("<dd", content[pts_offset + i * 16 : pts_offset + (i + 1) * 16])
        pts.append([x, y])

    rings = []
    for i, start in enumerate(parts):
        end = parts[i + 1] if i + 1 < num_parts else num_points
        ring = pts[start:end]
        if len(ring) >= 3:
            if ring[0] != ring[-1]:
                ring.append(ring[0])
            rings.append(ring)

    # Separate outer shells (clockwise in shapefile -> negative signed area) and holes (CCW -> positive)
    outers = []
    holes = []
    for ring in rings:
        signed_a = 0.0
        for j in range(len(ring) - 1):
            signed_a += ring[j][0] * ring[j + 1][1] - ring[j + 1][0] * ring[j][1]
        if signed_a <= 0:
            outers.append(Polygon(ring))
        else:
            holes.append(Polygon(ring))

    if not outers and rings:
        outers = [Polygon(r) for r in rings]
        holes = []

    polys = []
    for outer in outers:
        my_holes = [list(h.exterior.coords) for h in holes if outer.contains(h.representative_point())]
        p = Polygon(list(outer.exterior.coords), my_holes)
        if not p.is_valid:
            p = p.buffer(0)
        polys.append(p)

    merged = unary_union(polys)
    return mapping(merged)


def fetch_gadm_old_wards(rows):
    if OLD_WARDS_CACHE.exists():
        cached = json.loads(OLD_WARDS_CACHE.read_text(encoding="utf-8"))
        if cached.get("mode") == "gadm_polygons" and len(cached.get("wards", {})) >= 60:
            print(f"Loaded {len(cached['wards'])} old wards from GADM cache.")
            return cached

    base_url = "https://raw.githubusercontent.com/hungryzi/VNM_adm/master"
    for fname, fpath in [("VNM_adm4.csv", ADM4_CSV_PATH), ("VNM_adm4.shp", ADM4_SHP_PATH), ("VNM_adm4.shx", ADM4_SHX_PATH)]:
        if not fpath.exists() or fpath.stat().st_size < 1000:
            print(f"Downloading {fname} from hungryzi/VNM_adm...")
            subprocess.run(["curl", "-fSL", "--max-time", "90", "-o", str(fpath), f"{base_url}/{fname}"], check=True)

    csv_rows = list(csv.DictReader(ADM4_CSV_PATH.open(encoding="utf-8", errors="replace")))
    shx_bytes = ADM4_SHX_PATH.read_bytes()
    num_records = (len(shx_bytes) - 100) // 8
    assert len(csv_rows) == num_records, f"CSV ({len(csv_rows)}) != SHX ({num_records})"

    target_districts = {
        "hochiminh": {"binhchanh", "cangio", "cuchi", "hocmon", "nhabe"},
        "tiengiang": {"chauthanh"},
    }

    gadm_index = {}
    for idx, r in enumerate(csv_rows):
        n2_raw = decode_u_escapes(r["NAME_2"])
        n3_raw = decode_u_escapes(r["NAME_3"])
        n4_raw = decode_u_escapes(r["NAME_4"])
        n2 = norm_admin_name(n2_raw)
        n3 = norm_admin_name(n3_raw)
        n4 = norm_admin_name(n4_raw)
        if n2 in target_districts and n3 in target_districts[n2]:
            gadm_index[(n2, n3, n4)] = (idx, n4_raw)

    print(f"Indexed {len(gadm_index)} GADM VNM_adm4 wards across target districts.")

    unique_old = {}
    for r in rows:
        key = f"{r['old_ward']}|{r['old_district']}"
        if key not in unique_old:
            unique_old[key] = (r["old_ward"], r["old_district"], r["old_city"])

    matched = {}
    unmatched = []
    gadm_aliases = {
        "phuockieng": "phuockien",
        "anthoidong": "anthiidong",
        "tamthonhiep": "tamthonhiep",  # fallback checked below
        "tantuc": "tantoc",
        "thoison": "thiison",
    }
    with ADM4_SHP_PATH.open("rb") as shp_f:
        for key, (ow, od, oc) in unique_old.items():
            n1 = norm_admin_name(oc)
            n2 = norm_admin_name(od)
            n3 = norm_admin_name(ow)
            candidates = [n3]
            if n3 in gadm_aliases:
                candidates.append(gadm_aliases[n3])
            if n3 == "tamthonhiep":
                candidates.append("tamthonhiop")

            hit = None
            for cand in candidates:
                hit = gadm_index.get((n1, n2, cand))
                if hit:
                    break
            if hit:
                rec_idx, raw_name = hit
                offset_words = struct.unpack(">i", shx_bytes[100 + rec_idx * 8 : 100 + rec_idx * 8 + 4])[0]
                geom = read_shp_record_geom(shp_f, offset_words)
                simp = simplify_geom(geom, tolerance=0.0004, decimals=4)
                area_km2, centroid = geom_stats(simp)
                matched[key] = {
                    "old_ward": ow,
                    "old_district": od,
                    "old_city": oc,
                    "gadm_name_4": raw_name,
                    "area_km2": area_km2,
                    "centroid": centroid,
                    "geometry": simp,
                }
            else:
                unmatched.append(key)

    print(f"Matched {len(matched)}/{len(unique_old)} unique old wards in VNM_adm4. Unmatched: {unmatched}")
    result = {"mode": "gadm_polygons", "wards": matched, "unmatched": unmatched}
    OLD_WARDS_CACHE.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return result


def build_html(rows, new_wards_osm, old_wards_gadm):
    assert len(rows) == 70, f"Expected 70 rows, got {len(rows)}"
    assert len(new_wards_osm) == 25, f"Expected 25 new wards, got {len(new_wards_osm)}"

    # Sanity check coordinates
    for k, v in new_wards_osm.items():
        lat, lon = v["centroid"]
        assert 9.5 <= lat <= 11.5 and 105.5 <= lon <= 107.5, f"Invalid centroid for {k}: {v['centroid']}"

    # Group rows by new ward
    by_new = defaultdict(list)
    for r in rows:
        by_new[f"{r['new_ward']}|{r['new_city']}"].append(r)

    # Distinct 25 colors (high-contrast legible palette on light Positron map)
    palette_25 = [
        "#EA580C", "#2563EB", "#059669", "#D97706", "#0891B2",
        "#DC2626", "#4F46E5", "#16A34A", "#CA8A04", "#0284C7",
        "#E11D48", "#7C3AED", "#0D9488", "#B45309", "#1D4ED8",
        "#15803D", "#C2410C", "#0369A1", "#BE123C", "#6D28D9",
        "#047857", "#A16207", "#0E7490", "#9F1239", "#3730A3",
    ]
    district_colors = {
        "Huyện Củ Chi": "#EA580C",
        "Huyện Hóc Môn": "#2563EB",
        "Huyện Bình Chánh": "#059669",
        "Huyện Nhà Bè": "#D97706",
        "Huyện Cần Giờ": "#0891B2",
        "Huyện Châu Thành": "#DC2626",
    }

    # Build new_wards GeoJSON FeatureCollection
    new_features = []
    for idx, (key, nw_data) in enumerate(sorted(new_wards_osm.items(), key=lambda x: (x[1]["new_city"], x[0]))):
        member_rows = by_new[key]
        districts = sorted({r["old_district"] for r in member_rows})
        primary_district = districts[0]
        flags = sorted({f for r in member_rows for f in r["flags"]})
        new_features.append({
            "type": "Feature",
            "properties": {
                "key": key,
                "new_ward": nw_data["new_ward"],
                "new_city": nw_data["new_city"],
                "old_districts": districts,
                "primary_district": primary_district,
                "district_color": district_colors.get(primary_district, "#64748B"),
                "ward_color": palette_25[idx % len(palette_25)],
                "area_km2": nw_data["area_km2"],
                "centroid": nw_data["centroid"],
                "row_count": len(member_rows),
                "flags": flags,
                "members": [
                    {
                        "row_id": r["row_id"],
                        "old_ward": r["old_ward"],
                        "old_district": r["old_district"],
                        "old_city": r["old_city"],
                        "flags": r["flags"],
                        "note": r["note"],
                    }
                    for r in member_rows
                ],
            },
            "geometry": nw_data["geometry"],
        })

    # Build old_wards GeoJSON FeatureCollection (one feature per unique matched old ward)
    rows_by_old = defaultdict(list)
    for r in rows:
        rows_by_old[f"{r['old_ward']}|{r['old_district']}"].append(r)

    new_ward_color_map = {f["properties"]["key"]: f["properties"]["ward_color"] for f in new_features}

    old_features = []
    for old_key, ow_data in sorted(old_wards_gadm.get("wards", {}).items()):
        linked_rows = rows_by_old[old_key]
        target_keys = [f"{r['new_ward']}|{r['new_city']}" for r in linked_rows]
        primary_target = target_keys[0]
        flags = sorted({f for r in linked_rows for f in r["flags"]})
        old_features.append({
            "type": "Feature",
            "properties": {
                "key": old_key,
                "old_ward": ow_data["old_ward"],
                "old_district": ow_data["old_district"],
                "old_city": ow_data["old_city"],
                "area_km2": ow_data["area_km2"],
                "centroid": ow_data["centroid"],
                "district_color": district_colors.get(ow_data["old_district"], "#64748B"),
                "ward_color": new_ward_color_map.get(primary_target, "#64748B"),
                "targets": [
                    {
                        "row_id": r["row_id"],
                        "new_ward": r["new_ward"],
                        "new_city": r["new_city"],
                        "key": f"{r['new_ward']}|{r['new_city']}",
                        "flags": r["flags"],
                        "note": r["note"],
                    }
                    for r in linked_rows
                ],
                "flags": flags,
            },
            "geometry": ow_data["geometry"],
        })

    data_payload = {
        "rows": rows,
        "newWards": {"type": "FeatureCollection", "features": new_features},
        "oldWards": {"type": "FeatureCollection", "features": old_features},
        "oldMode": old_wards_gadm.get("mode", "gadm_polygons"),
        "unmatchedOld": old_wards_gadm.get("unmatched", []),
        "districtColors": district_colors,
    }
    payload_json = json.dumps(data_payload, ensure_ascii=False, separators=(",", ":"))

    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>FLM Ward Mapping Visualizer — 65 Xã Cũ → 25 Xã/Phường Mới</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" crossorigin="" />
  <style>
    :root {{
      --bg: #F8FAFC;
      --surface: #FFFFFF;
      --surface-muted: #F1F5F9;
      --border: #E2E8F0;
      --text: #0F172A;
      --text-secondary: #475569;
      --text-dim: #64748B;
      --brand: #FF6B00;
      --brand-soft: #FFF3EB;
      --brand-border: #FDBA74;
      --warn-bg: #FEF3C7;
      --warn-text: #92400E;
      --warn-border: #F59E0B;
      --danger-bg: #FEE2E2;
      --danger-text: #991B1B;
      --danger-border: #EF4444;
      --ok-bg: #ECFDF5;
      --ok-text: #065F46;
      --font-sans: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      --font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace;
      --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.06);
      --shadow-md: 0 4px 16px rgba(15, 23, 42, 0.10);
    }}

    *, *::before, *::after {{
      box-sizing: border-box;
    }}

    html, body {{
      margin: 0;
      padding: 0;
      block-size: 100%;
      font-family: var(--font-sans);
      color: var(--text);
      background: var(--bg);
      -webkit-font-smoothing: antialiased;
    }}

    .app-shell {{
      display: grid;
      grid-template-columns: 400px minmax(0, 1fr);
      block-size: 100dvh;
      inline-size: 100%;
      overflow: hidden;
    }}

    /* Sidebar */
    .sidebar {{
      display: flex;
      flex-direction: column;
      min-inline-size: 0;
      min-block-size: 0;
      background: var(--surface);
      border-inline-end: 1px solid var(--border);
      z-index: 500;
    }}

    .sidebar-header {{
      padding: 16px 18px 14px;
      border-block-end: 1px solid var(--border);
      background: linear-gradient(180deg, #FFFFFF 0%, #FFFBF8 100%);
    }}

    .brand-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-block-end: 6px;
    }}

    .brand-pill {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 11px;
      font-weight: 800;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      color: var(--brand);
      background: var(--brand-soft);
      border: 1px solid var(--brand-border);
      padding: 3px 9px;
      border-radius: 999px;
    }}

    .brand-dot {{
      inline-size: 7px;
      block-size: 7px;
      border-radius: 50%;
      background: var(--brand);
    }}

    .header-title {{
      margin: 0;
      font-size: 17px;
      font-weight: 800;
      color: var(--text);
      line-height: 1.3;
    }}

    .header-sub {{
      margin: 4px 0 0;
      font-size: 12.5px;
      color: var(--text-dim);
      line-height: 1.4;
    }}

    /* KPI Strip */
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 8px;
      padding: 12px 18px;
      border-block-end: 1px solid var(--border);
      background: var(--bg);
    }}

    .kpi-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 8px 10px;
      min-inline-size: 0;
    }}

    .kpi-card.is-warn {{
      background: var(--brand-soft);
      border-color: var(--brand-border);
    }}

    .kpi-val {{
      font-family: var(--font-mono);
      font-size: 17px;
      font-weight: 700;
      color: var(--text);
      line-height: 1.15;
    }}

    .kpi-card.is-warn .kpi-val {{
      color: #C2410C;
    }}

    .kpi-lbl {{
      font-size: 11px;
      color: var(--text-dim);
      margin-block-start: 2px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}

    /* Controls */
    .controls-box {{
      padding: 12px 18px;
      border-block-end: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 10px;
      background: var(--surface);
    }}

    .control-group-label {{
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--text-dim);
      margin-block-end: 5px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }}

    .segmented {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 4px;
      background: var(--surface-muted);
      padding: 3px;
      border-radius: 9px;
      border: 1px solid var(--border);
    }}

    .seg-btn {{
      appearance: none;
      border: none;
      background: transparent;
      font-family: inherit;
      font-size: 11.5px;
      font-weight: 600;
      color: var(--text-secondary);
      padding: 6px 6px;
      border-radius: 7px;
      cursor: pointer;
      transition: background 0.15s ease, color 0.15s ease, box-shadow 0.15s ease;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}

    .seg-btn:hover {{
      color: var(--text);
    }}

    .seg-btn.active {{
      background: var(--surface);
      color: var(--brand);
      box-shadow: var(--shadow-sm);
      font-weight: 700;
    }}

    .search-row {{
      display: flex;
      gap: 8px;
      align-items: center;
    }}

    .search-input-wrap {{
      position: relative;
      flex: 1;
      min-inline-size: 0;
    }}

    .search-input {{
      inline-size: 100%;
      padding: 8px 30px 8px 11px;
      font-family: inherit;
      font-size: 13px;
      color: var(--text);
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      outline: none;
      transition: border-color 0.15s ease, box-shadow 0.15s ease;
    }}

    .search-input:focus {{
      border-color: var(--brand);
      box-shadow: 0 0 0 3px rgba(255, 107, 0, 0.15);
      background: var(--surface);
    }}

    .clear-btn {{
      position: absolute;
      inset-inline-end: 6px;
      inset-block-start: 50%;
      transform: translateY(-50%);
      border: none;
      background: transparent;
      color: var(--text-dim);
      cursor: pointer;
      font-size: 14px;
      padding: 2px 5px;
      display: none;
    }}

    .clear-btn.visible {{
      display: block;
    }}

    .toggle-pill {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-size: 11.5px;
      font-weight: 600;
      color: var(--text-secondary);
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 7px 10px;
      cursor: pointer;
      white-space: nowrap;
      user-select: none;
    }}

    .toggle-pill.active {{
      background: var(--brand-soft);
      border-color: var(--brand-border);
      color: #C2410C;
    }}

    /* Tabs */
    .tabs-bar {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      border-block-end: 1px solid var(--border);
      background: var(--surface);
    }}

    .tab-btn {{
      appearance: none;
      border: none;
      border-block-end: 2px solid transparent;
      background: transparent;
      font-family: inherit;
      font-size: 12.5px;
      font-weight: 700;
      color: var(--text-dim);
      padding: 10px 8px;
      cursor: pointer;
      transition: color 0.15s ease, border-color 0.15s ease;
    }}

    .tab-btn.active {{
      color: var(--brand);
      border-block-end-color: var(--brand);
    }}

    /* Scrollable Panel Body */
    .tab-panel {{
      display: none;
      flex: 1;
      min-block-size: 0;
      overflow-y: auto;
      scrollbar-gutter: stable;
      overscroll-behavior: contain;
      padding: 12px 14px 18px;
      background: var(--bg);
    }}

    .tab-panel.active {{
      display: block;
    }}

    /* Ward Cards */
    .ward-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 11px;
      padding: 11px 12px;
      margin-block-end: 9px;
      cursor: pointer;
      transition: border-color 0.15s ease, box-shadow 0.15s ease, transform 0.1s ease;
    }}

    .ward-card:hover {{
      border-color: #CBD5E1;
      box-shadow: var(--shadow-sm);
    }}

    .ward-card.selected {{
      border-color: var(--brand);
      box-shadow: 0 0 0 2px rgba(255, 107, 0, 0.18);
      background: #FFFDFB;
    }}

    .ward-card-top {{
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 8px;
    }}

    .ward-name-wrap {{
      display: flex;
      align-items: center;
      gap: 8px;
      min-inline-size: 0;
    }}

    .color-swatch {{
      inline-size: 11px;
      block-size: 11px;
      border-radius: 3px;
      flex-shrink: 0;
      border: 1px solid rgba(15, 23, 42, 0.18);
    }}

    .ward-title {{
      font-size: 13.5px;
      font-weight: 700;
      color: var(--text);
      overflow-wrap: break-word;
    }}

    .ward-meta {{
      font-size: 11.5px;
      color: var(--text-dim);
      margin-block-start: 3px;
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }}

    .count-badge {{
      font-family: var(--font-mono);
      font-size: 11px;
      font-weight: 600;
      padding: 2px 7px;
      border-radius: 999px;
      background: var(--surface-muted);
      color: var(--text-secondary);
      white-space: nowrap;
      flex-shrink: 0;
    }}

    .chip-list {{
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      margin-block-start: 8px;
    }}

    .old-chip {{
      font-size: 11px;
      padding: 2px 7px;
      border-radius: 6px;
      background: var(--bg);
      border: 1px solid var(--border);
      color: var(--text-secondary);
    }}

    .old-chip.is-split {{
      background: var(--warn-bg);
      border-color: var(--warn-border);
      color: var(--warn-text);
      font-weight: 600;
    }}

    .old-chip.is-anomaly {{
      background: var(--danger-bg);
      border-color: var(--danger-border);
      color: var(--danger-text);
      font-weight: 600;
    }}

    .old-chip.is-outlier {{
      background: #FEF2F2;
      border-color: #DC2626;
      color: #991B1B;
      font-weight: 700;
    }}

    /* Table Tab */
    .table-toolbar {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      margin-block-end: 10px;
    }}

    .mini-select {{
      font-family: inherit;
      font-size: 12px;
      padding: 5px 8px;
      border: 1px solid var(--border);
      border-radius: 7px;
      background: var(--surface);
      color: var(--text);
    }}

    .btn-export {{
      appearance: none;
      border: 1px solid var(--brand-border);
      background: var(--brand-soft);
      color: #C2410C;
      font-family: inherit;
      font-size: 11.5px;
      font-weight: 700;
      padding: 5px 10px;
      border-radius: 7px;
      cursor: pointer;
    }}

    .btn-export:hover {{
      background: #FFE4D1;
    }}

    .data-table-wrap {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow-x: auto;
    }}

    table.flm-table {{
      inline-size: 100%;
      border-collapse: collapse;
      font-size: 11.5px;
    }}

    table.flm-table th {{
      position: sticky;
      inset-block-start: 0;
      background: var(--surface-muted);
      color: var(--text-secondary);
      font-weight: 700;
      text-align: start;
      padding: 8px 8px;
      border-block-end: 1px solid var(--border);
      white-space: nowrap;
    }}

    table.flm-table td {{
      padding: 7px 8px;
      border-block-end: 1px solid #F1F5F9;
      vertical-align: top;
      color: var(--text);
    }}

    table.flm-table tr {{
      cursor: pointer;
    }}

    table.flm-table tbody tr:hover {{
      background: #FFF8F3;
    }}

    .tag-pill {{
      display: inline-block;
      font-size: 10px;
      font-weight: 700;
      padding: 1px 6px;
      border-radius: 999px;
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }}

    .tag-split {{ background: var(--warn-bg); color: var(--warn-text); }}
    .tag-anomaly {{ background: var(--danger-bg); color: var(--danger-text); }}
    .tag-outlier {{ background: #DC2626; color: #FFFFFF; }}

    /* Alerts Tab */
    .alert-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-inline-start: 4px solid var(--warn-border);
      border-radius: 10px;
      padding: 11px 12px;
      margin-block-end: 10px;
    }}

    .alert-card.is-danger {{
      border-inline-start-color: var(--danger-border);
    }}

    .alert-title {{
      font-size: 13px;
      font-weight: 700;
      color: var(--text);
      margin-block-end: 4px;
    }}

    .alert-desc {{
      font-size: 12px;
      color: var(--text-secondary);
      line-height: 1.45;
      margin-block-end: 8px;
    }}

    .alert-actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }}

    .jump-link {{
      appearance: none;
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--text);
      font-family: inherit;
      font-size: 11px;
      font-weight: 600;
      padding: 4px 9px;
      border-radius: 6px;
      cursor: pointer;
    }}

    .jump-link:hover {{
      border-color: var(--brand);
      color: var(--brand);
      background: var(--brand-soft);
    }}

    /* Map Pane */
    .map-pane {{
      position: relative;
      min-inline-size: 0;
      min-block-size: 0;
      block-size: 100%;
      background: #E2E8F0;
    }}

    #map {{
      inline-size: 100%;
      block-size: 100%;
      display: block;
    }}

    /* Floating Camera Bar */
    .camera-bar {{
      position: absolute;
      inset-block-start: 12px;
      inset-inline-start: 54px;
      inset-inline-end: 14px;
      z-index: 450;
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
      pointer-events: none;
    }}

    .cam-btn {{
      pointer-events: auto;
      appearance: none;
      border: 1px solid rgba(15, 23, 42, 0.12);
      background: rgba(255, 255, 255, 0.94);
      backdrop-filter: blur(8px);
      color: var(--text);
      font-family: inherit;
      font-size: 12px;
      font-weight: 600;
      padding: 6px 11px;
      border-radius: 999px;
      box-shadow: var(--shadow-sm);
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: transform 0.1s ease, border-color 0.15s ease, background 0.15s ease;
    }}

    .cam-btn:hover {{
      border-color: var(--brand);
      color: var(--brand);
    }}

    .cam-btn.active {{
      background: var(--text);
      color: #FFFFFF;
      border-color: var(--text);
    }}

    .cam-btn.is-outlier-callout {{
      background: #FEF2F2;
      border-color: #FCA5A5;
      color: #991B1B;
    }}

    .cam-btn.is-outlier-callout:hover {{
      background: #FEE2E2;
      border-color: #DC2626;
    }}

    .cam-dot {{
      inline-size: 8px;
      block-size: 8px;
      border-radius: 50%;
    }}

    /* Floating Hover HUD + Legend */
    .map-hud {{
      position: absolute;
      inset-block-end: 18px;
      inset-inline-start: 14px;
      z-index: 450;
      max-inline-size: 340px;
      background: rgba(255, 255, 255, 0.95);
      backdrop-filter: blur(8px);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 11px 14px;
      box-shadow: var(--shadow-md);
      pointer-events: none;
    }}

    .hud-title {{
      font-size: 13.5px;
      font-weight: 800;
      color: var(--text);
    }}

    .hud-sub {{
      font-size: 11.5px;
      color: var(--text-dim);
      margin-block-start: 2px;
    }}

    .hud-stats {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-block-start: 7px;
      font-size: 11.5px;
      font-weight: 600;
      color: var(--text-secondary);
    }}

    .map-legend {{
      position: absolute;
      inset-block-end: 18px;
      inset-inline-end: 14px;
      z-index: 450;
      background: rgba(255, 255, 255, 0.94);
      backdrop-filter: blur(8px);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 10px 12px;
      box-shadow: var(--shadow-md);
      font-size: 11.5px;
      max-inline-size: 240px;
    }}

    .legend-title {{
      font-weight: 700;
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--text-dim);
      margin-block-end: 6px;
    }}

    .legend-item {{
      display: flex;
      align-items: center;
      gap: 7px;
      margin-block-end: 4px;
      color: var(--text-secondary);
    }}

    .legend-item:last-child {{
      margin-block-end: 0;
    }}

    /* Basemap Switcher */
    .basemap-switch {{
      position: absolute;
      inset-block-start: 56px;
      inset-inline-end: 14px;
      z-index: 450;
      display: flex;
      gap: 4px;
      background: rgba(255, 255, 255, 0.94);
      padding: 4px;
      border-radius: 10px;
      border: 1px solid var(--border);
      box-shadow: var(--shadow-sm);
    }}

    .bm-btn {{
      appearance: none;
      border: none;
      background: transparent;
      font-family: inherit;
      font-size: 11px;
      font-weight: 600;
      color: var(--text-secondary);
      padding: 5px 8px;
      border-radius: 7px;
      cursor: pointer;
    }}

    .bm-btn.active {{
      background: var(--brand);
      color: #FFFFFF;
    }}

    /* Permanent Map Labels */
    .ward-label {{
      background: rgba(255, 255, 255, 0.90);
      border: 1px solid rgba(15, 23, 42, 0.18);
      border-radius: 5px;
      padding: 1px 5px;
      font-family: var(--font-sans);
      font-size: 9.5px;
      font-weight: 700;
      color: #0F172A;
      box-shadow: 0 1px 2px rgba(0,0,0,0.08);
      white-space: nowrap;
      pointer-events: none;
    }}

    .ward-label.is-old {{
      background: rgba(255, 255, 255, 0.82);
      font-size: 9.5px;
      font-weight: 600;
      color: #334155;
      border-style: dashed;
    }}

    .leaflet-popup-content-wrapper {{
      border-radius: 12px;
      box-shadow: var(--shadow-md);
      font-family: var(--font-sans);
    }}

    .popup-box {{
      min-inline-size: 240px;
      max-inline-size: 310px;
    }}

    .popup-title {{
      font-size: 14px;
      font-weight: 800;
      color: var(--text);
      margin-block-end: 2px;
    }}

    .popup-sub {{
      font-size: 11.5px;
      color: var(--text-dim);
      margin-block-end: 8px;
    }}

    .popup-list {{
      margin: 0;
      padding: 0;
      list-style: none;
      max-block-size: 200px;
      overflow-y: auto;
      border-block-start: 1px solid var(--border);
    }}

    .popup-list li {{
      padding: 6px 0;
      border-block-end: 1px solid #F1F5F9;
      font-size: 12px;
    }}

    .popup-list li:last-child {{
      border-block-end: none;
    }}

    .popup-note {{
      margin-block-start: 3px;
      font-size: 11px;
      color: #B45309;
      background: #FEF3C7;
      padding: 3px 6px;
      border-radius: 5px;
    }}

    /* Mobile / Tablet */
    @media (max-width: 960px) {{
      .app-shell {{
        grid-template-columns: 1fr;
        grid-template-rows: 52dvh 48dvh;
      }}
      .sidebar {{
        order: 2;
        border-inline-end: none;
        border-block-start: 1px solid var(--border);
      }}
      .map-pane {{
        order: 1;
      }}
      .camera-bar {{
        inset-inline-start: 50px;
      }}
      .map-legend, .basemap-switch {{
        display: none;
      }}
    }}
  </style>
</head>
<body>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="sidebar-header">
        <div class="brand-row">
          <span class="brand-pill"><span class="brand-dot"></span> FLM Geo Mapping</span>
          <span style="font-size:11px;color:var(--text-dim);font-family:var(--font-mono);" id="geomStatusBadge">OSM + GADM</span>
        </div>
        <h1 class="header-title">Bản đồ Sáp nhập Hành chính FLM</h1>
        <p class="header-sub">Trực quan hóa 70 dòng quy hoạch: 65 xã/thị trấn cũ → 25 xã/phường mới (TP.HCM &amp; Đồng Tháp).</p>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-val">70</div>
          <div class="kpi-lbl">Dòng dữ liệu</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-val">25</div>
          <div class="kpi-lbl">Xã/Phường mới</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-val">6</div>
          <div class="kpi-lbl">Huyện cũ</div>
        </div>
        <div class="kpi-card is-warn">
          <div class="kpi-val">6</div>
          <div class="kpi-lbl">Lưu ý dữ liệu</div>
        </div>
      </div>

      <div class="controls-box">
        <div>
          <div class="control-group-label">
            <span>Lớp bản đồ hiển thị</span>
            <span id="layerCountHint" style="font-family:var(--font-mono);font-weight:600;color:var(--text-secondary);">25 vùng mới</span>
          </div>
          <div class="segmented" id="layerModeGroup">
            <button type="button" class="seg-btn active" data-layer="new">Xã Mới (25)</button>
            <button type="button" class="seg-btn" data-layer="old">Xã Cũ (GADM)</button>
            <button type="button" class="seg-btn" data-layer="both">Chồng lớp Cũ+Mới</button>
          </div>
        </div>

        <div>
          <div class="control-group-label"><span>Chế độ tô màu</span></div>
          <div class="segmented" id="colorModeGroup">
            <button type="button" class="seg-btn active" data-color="district">Theo Huyện cũ</button>
            <button type="button" class="seg-btn" data-color="ward">25 Xã mới</button>
            <button type="button" class="seg-btn" data-color="anomaly">Bất thường</button>
          </div>
        </div>

        <div class="search-row">
          <div class="search-input-wrap">
            <input type="text" id="searchInput" class="search-input" placeholder="Tìm xã cũ, xã mới, huyện..." autocomplete="off" />
            <button type="button" id="clearSearchBtn" class="clear-btn" aria-label="Xóa tìm kiếm">✕</button>
          </div>
          <button type="button" id="toggleLabelsBtn" class="toggle-pill active" aria-pressed="true">Nhãn tên</button>
        </div>
      </div>

      <div class="tabs-bar">
        <button type="button" class="tab-btn active" data-tab="wards">Xã mới (25)</button>
        <button type="button" class="tab-btn" data-tab="table">Bảng gốc (70)</button>
        <button type="button" class="tab-btn" data-tab="alerts">Cảnh báo (6)</button>
      </div>

      <div id="tab-wards" class="tab-panel active"></div>

      <div id="tab-table" class="tab-panel">
        <div class="table-toolbar">
          <select id="districtFilter" class="mini-select">
            <option value="ALL">Tất cả huyện cũ (70)</option>
            <option value="Huyện Củ Chi">Huyện Củ Chi (24)</option>
            <option value="Huyện Bình Chánh">Huyện Bình Chánh (17)</option>
            <option value="Huyện Hóc Môn">Huyện Hóc Môn (12)</option>
            <option value="Huyện Cần Giờ">Huyện Cần Giờ (8)</option>
            <option value="Huyện Nhà Bè">Huyện Nhà Bè (8)</option>
            <option value="Huyện Châu Thành">Huyện Châu Thành (1)</option>
          </select>
          <button type="button" id="exportCsvBtn" class="btn-export">Xuất CSV</button>
        </div>
        <div class="data-table-wrap">
          <table class="flm-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Xã/TT cũ</th>
                <th>Huyện cũ</th>
                <th>Xã/Phường mới</th>
                <th>Lưu ý</th>
              </tr>
            </thead>
            <tbody id="rawTableBody"></tbody>
          </table>
        </div>
      </div>

      <div id="tab-alerts" class="tab-panel">
        <div class="alert-card">
          <div class="alert-title">1. Tách xã cũ sang 2 xã mới — Xã An Thới Đông (Cần Giờ)</div>
          <div class="alert-desc">Dòng #7 map sang <strong>Xã Bình Khánh</strong>, trong khi dòng #8 map sang <strong>Xã An Thới Đông</strong>. Ranh giới cũ được giữ tách riêng khi chuyển sang lớp Xã Cũ.</div>
          <div class="alert-actions">
            <button type="button" class="jump-link" data-jump-new="Xã Bình Khánh|TP. Hồ Chí Minh">Xem Xã Bình Khánh</button>
            <button type="button" class="jump-link" data-jump-new="Xã An Thới Đông|TP. Hồ Chí Minh">Xem Xã An Thới Đông</button>
          </div>
        </div>

        <div class="alert-card">
          <div class="alert-title">2. Tách xã cũ sang 2 xã mới — Xã Phạm Văn Hai (Bình Chánh)</div>
          <div class="alert-desc">Dòng #67 map sang <strong>Xã Tân Vĩnh Lộc</strong>, trong khi dòng #69 map sang <strong>Xã Vĩnh Lộc</strong>. Cần xác nhận lại ranh phân chia khu vực giao hàng FLM.</div>
          <div class="alert-actions">
            <button type="button" class="jump-link" data-jump-new="Xã Tân Vĩnh Lộc|TP. Hồ Chí Minh">Xem Xã Tân Vĩnh Lộc</button>
            <button type="button" class="jump-link" data-jump-new="Xã Vĩnh Lộc|TP. Hồ Chí Minh">Xem Xã Vĩnh Lộc</button>
          </div>
        </div>

        <div class="alert-card is-danger">
          <div class="alert-title">3. Xung đột dấu thanh — Xã Hoà Phú vs Xã Hòa Phú (Củ Chi)</div>
          <div class="alert-desc">Dòng #13 (<code>Xã Hòa Phú</code>) map về <strong>Xã Bình Mỹ</strong>, nhưng dòng #56 (<code>Xã Hoà Phú</code>) lại map về <strong>Xã Thái Mỹ</strong>. Nhiều khả năng lỗi chuẩn hóa Unicode/bộ gõ gây sai mapping.</div>
          <div class="alert-actions">
            <button type="button" class="jump-link" data-jump-new="Xã Bình Mỹ|TP. Hồ Chí Minh">Xem Xã Bình Mỹ</button>
            <button type="button" class="jump-link" data-jump-new="Xã Thái Mỹ|TP. Hồ Chí Minh">Xem Xã Thái Mỹ</button>
          </div>
        </div>

        <div class="alert-card is-danger">
          <div class="alert-title">4. Xung đột dấu thanh — Xã Phú Hoà Đông vs Xã Phú Hòa Đông (Củ Chi)</div>
          <div class="alert-desc">Dòng #19 (<code>Xã Phú Hòa Đông</code>) giữ nguyên <strong>Xã Phú Hòa Đông</strong>, nhưng dòng #57 (<code>Xã Phú Hoà Đông</code>) map về <strong>Xã Thái Mỹ</strong>.</div>
          <div class="alert-actions">
            <button type="button" class="jump-link" data-jump-new="Xã Phú Hòa Đông|TP. Hồ Chí Minh">Xem Xã Phú Hòa Đông</button>
            <button type="button" class="jump-link" data-jump-new="Xã Thái Mỹ|TP. Hồ Chí Minh">Xem Xã Thái Mỹ</button>
          </div>
        </div>

        <div class="alert-card is-danger">
          <div class="alert-title">5. Thiếu hậu tố &amp; Trùng biến thể chính tả (Củ Chi &amp; Nhà Bè)</div>
          <div class="alert-desc">• Dòng #58 <code>Xã Trung Lập</code> (Củ Chi) thiếu hậu tố Hạ/Thượng (map về <strong>Xã Thái Mỹ</strong>).<br/>• Dòng #61 <code>Xã Phước Kiển</code> &amp; #63 <code>Xã Phước Kiểng</code> (Nhà Bè) trùng biến thể cùng map về <strong>Xã Nhà Bè</strong>.</div>
          <div class="alert-actions">
            <button type="button" class="jump-link" data-jump-new="Xã Thái Mỹ|TP. Hồ Chí Minh">Xem Xã Thái Mỹ</button>
            <button type="button" class="jump-link" data-jump-new="Xã Nhà Bè|TP. Hồ Chí Minh">Xem Xã Nhà Bè</button>
          </div>
        </div>

        <div class="alert-card is-danger">
          <div class="alert-title">6. Ngoại lệ địa lý — Xã Thới Sơn → Phường Thới Sơn (Đồng Tháp)</div>
          <div class="alert-desc">Dòng #1 nằm tại <strong>Huyện Châu Thành, Tiền Giang</strong> cũ (nay là <strong>Đồng Tháp</strong>), cách cụm 24 xã TP.HCM khoảng 65 km về phía Tây Nam.</div>
          <div class="alert-actions">
            <button type="button" class="jump-link" data-jump-new="Phường Thới Sơn|Đồng Tháp">Bay tới Phường Thới Sơn</button>
          </div>
        </div>
      </div>
    </aside>

    <main class="map-pane">
      <div class="camera-bar">
        <button type="button" class="cam-btn active" data-cam="HCMC">TP.HCM (24)</button>
        <button type="button" class="cam-btn" data-cam="ALL">Toàn bộ (25)</button>
        <button type="button" class="cam-btn" data-cam="Huyện Củ Chi"><span class="cam-dot" style="background:#EA580C"></span>Củ Chi</button>
        <button type="button" class="cam-btn" data-cam="Huyện Hóc Môn"><span class="cam-dot" style="background:#2563EB"></span>Hóc Môn</button>
        <button type="button" class="cam-btn" data-cam="Huyện Bình Chánh"><span class="cam-dot" style="background:#059669"></span>Bình Chánh</button>
        <button type="button" class="cam-btn" data-cam="Huyện Nhà Bè"><span class="cam-dot" style="background:#D97706"></span>Nhà Bè</button>
        <button type="button" class="cam-btn" data-cam="Huyện Cần Giờ"><span class="cam-dot" style="background:#0891B2"></span>Cần Giờ</button>
        <button type="button" class="cam-btn is-outlier-callout" data-cam="OUTLIER">⚠ +1 Đồng Tháp (Thới Sơn) → Xem</button>
      </div>

      <div class="basemap-switch" id="basemapSwitch">
        <button type="button" class="bm-btn active" data-bm="gmap">Google Maps</button>
        <button type="button" class="bm-btn" data-bm="osm">OSM</button>
        <button type="button" class="bm-btn" data-bm="sat">Vệ tinh</button>
      </div>

      <div id="map"></div>

      <div class="map-hud" id="mapHud">
        <div class="hud-title">Rê chuột vào vùng trên bản đồ</div>
        <div class="hud-sub">Nhấp vào từng xã/phường để xem danh sách xã cũ &amp; cảnh báo dữ liệu.</div>
      </div>

      <div class="map-legend" id="mapLegend"></div>
    </main>
  </div>

  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" crossorigin=""></script>
  <script>
    const FLM_DATA = {payload_json};

    function stripAccents(str) {{
      return (str || '')
        .replace(/đ/g, 'd')
        .replace(/Đ/g, 'D')
        .normalize('NFD')
        .replace(/[\\u0300-\\u036f]/g, '')
        .toLowerCase();
    }}

    function escapeHtml(str) {{
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
    }}

    const state = {{
      layerMode: 'new',
      colorMode: 'district',
      showLabels: true,
      searchQuery: '',
      districtFilter: 'ALL',
      selectedNewKey: null,
      activeCam: 'HCMC'
    }};

    const map = L.map('map', {{
      zoomControl: true,
      preferCanvas: false
    }});

    const basemaps = {{
      gmap: L.tileLayer('https://mt{{s}}.google.com/vt/lyrs=m&x={{x}}&y={{y}}&z={{z}}', {{
        subdomains: ['0', '1', '2', '3'],
        attribution: '&copy; Google Maps',
        maxZoom: 20
      }}),
      osm: L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
        attribution: '&copy; OpenStreetMap contributors',
        maxZoom: 19
      }}),
      sat: L.tileLayer('https://mt{{s}}.google.com/vt/lyrs=y&x={{x}}&y={{y}}&z={{z}}', {{
        subdomains: ['0', '1', '2', '3'],
        attribution: '&copy; Google Satellite',
        maxZoom: 20
      }})
    }};

    let currentBasemap = basemaps.gmap.addTo(map);

    const newLayerGroup = L.layerGroup().addTo(map);
    const oldLayerGroup = L.layerGroup().addTo(map);
    const newLayersByKey = new Map();

    function getNewStyle(props) {{
      const isSelected = state.selectedNewKey === props.key;
      let fillColor = props.district_color;
      let fillOpacity = state.layerMode === 'both' ? 0.08 : 0.42;
      let color = '#1E293B';
      let weight = state.layerMode === 'both' ? 2.6 : 1.6;

      if (state.colorMode === 'ward') {{
        fillColor = props.ward_color;
      }} else if (state.colorMode === 'anomaly') {{
        if (props.flags.includes('outlier')) {{
          fillColor = '#DC2626';
          fillOpacity = state.layerMode === 'both' ? 0.14 : 0.62;
        }} else if (props.flags.includes('anomaly')) {{
          fillColor = '#EF4444';
          fillOpacity = state.layerMode === 'both' ? 0.14 : 0.56;
        }} else if (props.flags.includes('split')) {{
          fillColor = '#F59E0B';
          fillOpacity = state.layerMode === 'both' ? 0.14 : 0.56;
        }} else {{
          fillColor = '#CBD5E1';
          fillOpacity = state.layerMode === 'both' ? 0.04 : 0.28;
          color = '#94A3B8';
        }}
      }}

      if (isSelected) {{
        weight = 3.5;
        color = '#FF6B00';
        fillOpacity = state.layerMode === 'both' ? 0.2 : 0.65;
      }}

      return {{ color, weight, opacity: 0.95, fillColor, fillOpacity }};
    }}

    function getOldStyle(props) {{
      let fillColor = props.district_color;
      let fillOpacity = 0.46;
      let color = '#334155';
      let weight = 1.2;

      if (state.colorMode === 'ward') {{
        fillColor = props.ward_color;
      }} else if (state.colorMode === 'anomaly') {{
        if (props.flags.includes('outlier')) fillColor = '#DC2626';
        else if (props.flags.includes('anomaly')) fillColor = '#EF4444';
        else if (props.flags.includes('split')) fillColor = '#F59E0B';
        else {{
          fillColor = '#E2E8F0';
          fillOpacity = 0.35;
        }}
      }}

      return {{
        color,
        weight,
        dashArray: '4 3',
        opacity: 0.9,
        fillColor,
        fillOpacity
      }};
    }}

    function buildNewPopupHtml(props) {{
      const items = props.members.map(m => {{
        const badges = m.flags.map(f => {{
          const cls = f === 'split' ? 'tag-split' : (f === 'outlier' ? 'tag-outlier' : 'tag-anomaly');
          const lbl = f === 'split' ? 'Tách' : (f === 'outlier' ? 'Ngoại lệ' : 'Lưu ý');
          return `<span class="tag-pill ${{cls}}">${{lbl}}</span>`;
        }}).join(' ');
        const noteHtml = m.note ? `<div class="popup-note">${{escapeHtml(m.note)}}</div>` : '';
        return `<li><div><strong>#${{m.row_id}} ${{escapeHtml(m.old_ward)}}</strong> ${{badges}}</div><div style="font-size:11px;color:#64748B;">${{escapeHtml(m.old_district)}} · ${{escapeHtml(m.old_city)}}</div>${{noteHtml}}</li>`;
      }}).join('');

      return `
        <div class="popup-box">
          <div class="popup-title">${{escapeHtml(props.new_ward)}}</div>
          <div class="popup-sub">${{escapeHtml(props.new_city)}} · ${{props.row_count}} xã cũ · ~${{props.area_km2}} km²</div>
          <ul class="popup-list">${{items}}</ul>
        </div>
      `;
    }}

    function buildOldPopupHtml(props) {{
      const targets = props.targets.map(t => {{
        const noteHtml = t.note ? `<div class="popup-note">${{escapeHtml(t.note)}}</div>` : '';
        return `<li><div><strong>→ ${{escapeHtml(t.new_ward)}}</strong> <span style="font-size:11px;color:#64748B;">(#${{t.row_id}})</span></div><div style="font-size:11px;color:#64748B;">${{escapeHtml(t.new_city)}}</div>${{noteHtml}}</li>`;
      }}).join('');

      return `
        <div class="popup-box">
          <div class="popup-title">${{escapeHtml(props.old_ward)}} (Cũ)</div>
          <div class="popup-sub">${{escapeHtml(props.old_district)}} · ${{escapeHtml(props.old_city)}} · ~${{props.area_km2}} km²</div>
          <ul class="popup-list">${{targets}}</ul>
        </div>
      `;
    }}

    function updateHud(title, sub, stats) {{
      const hud = document.getElementById('mapHud');
      hud.innerHTML = `
        <div class="hud-title">${{escapeHtml(title)}}</div>
        <div class="hud-sub">${{escapeHtml(sub)}}</div>
        ${{stats ? `<div class="hud-stats">${{stats}}</div>` : ''}}
      `;
    }}

    function renderMapLayers() {{
      newLayerGroup.clearLayers();
      oldLayerGroup.clearLayers();
      newLayersByKey.clear();

      const showOld = state.layerMode === 'old' || state.layerMode === 'both';
      const showNew = state.layerMode === 'new' || state.layerMode === 'both';

      if (showOld) {{
        const oldGeo = L.geoJSON(FLM_DATA.oldWards, {{
          style: f => getOldStyle(f.properties),
          onEachFeature: (feature, layer) => {{
            const p = feature.properties;
            layer.bindPopup(() => buildOldPopupHtml(p), {{ maxWidth: 330 }});
            if (state.showLabels && state.layerMode === 'old') {{
              layer.bindTooltip(p.old_ward.replace(/^(Xã |Thị trấn |Phường )/, ''), {{
                permanent: true,
                direction: 'center',
                className: 'ward-label is-old'
              }});
            }}
            layer.on({{
              mouseover: e => {{
                e.target.setStyle({{ weight: 2.5, fillOpacity: 0.72 }});
                const tgts = p.targets.map(t => t.new_ward).join(' & ');
                updateHud(
                  `${{p.old_ward}} (Cũ)`,
                  `${{p.old_district}}, ${{p.old_city}}`,
                  `<span>→ ${{escapeHtml(tgts)}}</span><span>~${{p.area_km2}} km²</span>`
                );
              }},
              mouseout: e => {{
                oldGeo.resetStyle(e.target);
              }}
            }});
          }}
        }});
        oldLayerGroup.addLayer(oldGeo);
      }}

      if (showNew) {{
        const newGeo = L.geoJSON(FLM_DATA.newWards, {{
          style: f => getNewStyle(f.properties),
          onEachFeature: (feature, layer) => {{
            const p = feature.properties;
            newLayersByKey.set(p.key, layer);
            layer.bindPopup(() => buildNewPopupHtml(p), {{ maxWidth: 330 }});
            if (state.showLabels) {{
              layer.bindTooltip(p.new_ward.replace(/^(Xã |Phường )/, ''), {{
                permanent: true,
                direction: 'center',
                className: 'ward-label'
              }});
            }}
            layer.on({{
              mouseover: e => {{
                if (state.layerMode !== 'both') {{
                  e.target.setStyle({{ weight: 3, color: '#FF6B00', fillOpacity: 0.65 }});
                }}
                const flagText = p.flags.length ? `<span style="color:#C2410C;">⚠ ${{p.flags.join(', ')}}</span>` : '<span style="color:#059669;">✓ Hợp lệ</span>';
                updateHud(
                  p.new_ward,
                  `${{p.new_city}} · ${{p.old_districts.join(', ')}}`,
                  `<span>${{p.row_count}} xã cũ</span><span>~${{p.area_km2}} km²</span>${{flagText}}`
                );
              }},
              mouseout: e => {{
                newGeo.resetStyle(e.target);
              }},
              click: () => {{
                selectNewWard(p.key, false);
              }}
            }});
          }}
        }});
        newLayerGroup.addLayer(newGeo);
      }}

      const hint = document.getElementById('layerCountHint');
      if (state.layerMode === 'new') hint.textContent = '25 vùng mới';
      else if (state.layerMode === 'old') hint.textContent = `${{FLM_DATA.oldWards.features.length}} vùng cũ`;
      else hint.textContent = `Chồng lớp (${{FLM_DATA.oldWards.features.length}} cũ / 25 mới)`;

      renderLegend();
    }}

    function renderLegend() {{
      const el = document.getElementById('mapLegend');
      if (state.colorMode === 'district') {{
        const entries = [
          ['Huyện Củ Chi (24)', '#EA580C'],
          ['Huyện Bình Chánh (17)', '#059669'],
          ['Huyện Hóc Môn (12)', '#2563EB'],
          ['Huyện Cần Giờ (8)', '#0891B2'],
          ['Huyện Nhà Bè (8)', '#D97706'],
          ['Châu Thành → Đồng Tháp (1)', '#DC2626']
        ];
        el.innerHTML = `<div class="legend-title">Màu theo Huyện cũ</div>` + entries.map(([lbl, c]) =>
          `<div class="legend-item"><span class="color-swatch" style="background:${{c}}"></span><span>${{lbl}}</span></div>`
        ).join('');
      }} else if (state.colorMode === 'anomaly') {{
        el.innerHTML = `
          <div class="legend-title">Bất thường dữ liệu</div>
          <div class="legend-item"><span class="color-swatch" style="background:#F59E0B"></span><span>Tách 1 xã cũ → 2 xã mới</span></div>
          <div class="legend-item"><span class="color-swatch" style="background:#EF4444"></span><span>Xung đột dấu / thiếu tên</span></div>
          <div class="legend-item"><span class="color-swatch" style="background:#DC2626"></span><span>Ngoại lệ Đồng Tháp</span></div>
          <div class="legend-item"><span class="color-swatch" style="background:#CBD5E1"></span><span>Mapping chuẩn</span></div>
        `;
      }} else {{
        el.innerHTML = `
          <div class="legend-title">25 Xã/Phường mới</div>
          <div class="legend-item"><span class="color-swatch" style="background:#FF6B00"></span><span>Mỗi xã/phường mới 1 màu</span></div>
          <div class="legend-item"><span style="color:#64748B;">Chuyển sang "Chồng lớp" để xem xã cũ bên trong.</span></div>
        `;
      }}
    }}

    function selectNewWard(key, fly = true) {{
      state.selectedNewKey = key;
      document.querySelectorAll('.ward-card').forEach(c => {{
        c.classList.toggle('selected', c.dataset.key === key);
      }});
      if (state.layerMode === 'old') {{
        state.layerMode = 'both';
        document.querySelectorAll('#layerModeGroup .seg-btn').forEach(b => b.classList.toggle('active', b.dataset.layer === 'both'));
      }}
      renderMapLayers();
      const layer = newLayersByKey.get(key);
      if (layer) {{
        if (fly) {{
          map.fitBounds(layer.getBounds(), {{ padding: [60, 60], maxZoom: 13 }});
        }}
        layer.openPopup();
      }}
    }}

    function focusCamera(cam) {{
      state.activeCam = cam;
      document.querySelectorAll('.cam-btn').forEach(b => b.classList.toggle('active', b.dataset.cam === cam));

      if (cam === 'OUTLIER') {{
        selectNewWard('Phường Thới Sơn|Đồng Tháp', true);
        return;
      }}

      const bounds = L.latLngBounds([]);
      FLM_DATA.newWards.features.forEach(f => {{
        const p = f.properties;
        const match =
          cam === 'ALL' ||
          (cam === 'HCMC' && p.new_city === 'TP. Hồ Chí Minh') ||
          p.old_districts.includes(cam);
        if (match) {{
          const lyr = L.geoJSON(f);
          bounds.extend(lyr.getBounds());
        }}
      }});
      if (bounds.isValid()) {{
        map.fitBounds(bounds, {{ padding: [45, 45] }});
      }}
    }}

    function renderWardsSidebar() {{
      const container = document.getElementById('tab-wards');
      const q = stripAccents(state.searchQuery.trim());

      const features = FLM_DATA.newWards.features.filter(f => {{
        if (!q) return true;
        const p = f.properties;
        const haystack = stripAccents(
          [p.new_ward, p.new_city, ...p.old_districts, ...p.members.map(m => m.old_ward)].join(' ')
        );
        return haystack.includes(q);
      }});

      if (!features.length) {{
        container.innerHTML = `<div style="padding:20px;text-align:center;color:var(--text-dim);font-size:13px;">Không tìm thấy khu vực phù hợp với "${{escapeHtml(state.searchQuery)}}".</div>`;
        return;
      }}

      container.innerHTML = features.map(f => {{
        const p = f.properties;
        const chips = p.members.map(m => {{
          let cls = 'old-chip';
          if (m.flags.includes('outlier')) cls += ' is-outlier';
          else if (m.flags.includes('anomaly')) cls += ' is-anomaly';
          else if (m.flags.includes('split')) cls += ' is-split';
          return `<span class="${{cls}}" title="${{escapeHtml(m.note || m.old_district)}}">${{escapeHtml(m.old_ward)}}</span>`;
        }}).join('');

        return `
          <div class="ward-card ${{state.selectedNewKey === p.key ? 'selected' : ''}}" data-key="${{escapeHtml(p.key)}}">
            <div class="ward-card-top">
              <div class="ward-name-wrap">
                <span class="color-swatch" style="background:${{p.district_color}}"></span>
                <div>
                  <div class="ward-title">${{escapeHtml(p.new_ward)}}</div>
                  <div class="ward-meta">
                    <span>${{escapeHtml(p.old_districts.join(', '))}}</span>
                    <span>·</span>
                    <span>${{escapeHtml(p.new_city)}}</span>
                    <span>·</span>
                    <span>~${{p.area_km2}} km²</span>
                  </div>
                </div>
              </div>
              <span class="count-badge">${{p.row_count}} xã cũ</span>
            </div>
            <div class="chip-list">${{chips}}</div>
          </div>
        `;
      }}).join('');

      container.querySelectorAll('.ward-card').forEach(card => {{
        card.addEventListener('click', () => selectNewWard(card.dataset.key, true));
      }});
    }}

    function renderRawTable() {{
      const tbody = document.getElementById('rawTableBody');
      const q = stripAccents(state.searchQuery.trim());

      const filtered = FLM_DATA.rows.filter(r => {{
        if (state.districtFilter !== 'ALL' && r.old_district !== state.districtFilter) return false;
        if (!q) return true;
        const hay = stripAccents(`${{r.old_ward}} ${{r.old_district}} ${{r.old_city}} ${{r.new_ward}} ${{r.new_city}}`);
        return hay.includes(q);
      }});

      tbody.innerHTML = filtered.map(r => {{
        const tags = r.flags.map(f => {{
          const cls = f === 'split' ? 'tag-split' : (f === 'outlier' ? 'tag-outlier' : 'tag-anomaly');
          const lbl = f === 'split' ? 'Tách' : (f === 'outlier' ? 'Đồng Tháp' : 'Lỗi tên');
          return `<span class="tag-pill ${{cls}}">${{lbl}}</span>`;
        }}).join(' ');
        return `
          <tr data-new-key="${{escapeHtml(r.new_ward + '|' + r.new_city)}}">
            <td style="font-family:var(--font-mono);color:var(--text-dim);">${{r.row_id}}</td>
            <td><strong>${{escapeHtml(r.old_ward)}}</strong></td>
            <td>${{escapeHtml(r.old_district.replace('Huyện ', ''))}}</td>
            <td>${{escapeHtml(r.new_ward)}}</td>
            <td>${{tags || '<span style="color:#94A3B8;">—</span>'}}</td>
          </tr>
        `;
      }}).join('');

      tbody.querySelectorAll('tr').forEach(tr => {{
        tr.addEventListener('click', () => selectNewWard(tr.dataset.newKey, true));
      }});
    }}

    function exportCsv() {{
      const header = ['flm_old_ward_name', 'flm_old_district_name', 'flm_old_final_product_format', 'flm_new_ward_name', 'flm_new_final_city', 'flags', 'note'];
      const lines = [header.join(',')];
      FLM_DATA.rows.forEach(r => {{
        const vals = [r.old_ward, r.old_district, r.old_city, r.new_ward, r.new_city, r.flags.join('|'), r.note]
          .map(v => '"' + String(v || '').replace(/"/g, '""') + '"');
        lines.push(vals.join(','));
      }});
      const blob = new Blob(['\\uFEFF' + lines.join('\\n')], {{ type: 'text/csv;charset=utf-8;' }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'flm_ward_mapping_70_rows.csv';
      a.click();
      URL.revokeObjectURL(url);
    }}

    // Bind UI events
    document.querySelectorAll('#layerModeGroup .seg-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        state.layerMode = btn.dataset.layer;
        document.querySelectorAll('#layerModeGroup .seg-btn').forEach(b => b.classList.toggle('active', b === btn));
        renderMapLayers();
      }});
    }});

    document.querySelectorAll('#colorModeGroup .seg-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        state.colorMode = btn.dataset.color;
        document.querySelectorAll('#colorModeGroup .seg-btn').forEach(b => b.classList.toggle('active', b === btn));
        renderMapLayers();
      }});
    }});

    document.getElementById('toggleLabelsBtn').addEventListener('click', e => {{
      state.showLabels = !state.showLabels;
      e.currentTarget.classList.toggle('active', state.showLabels);
      e.currentTarget.setAttribute('aria-pressed', String(state.showLabels));
      renderMapLayers();
    }});

    const searchInput = document.getElementById('searchInput');
    const clearBtn = document.getElementById('clearSearchBtn');
    searchInput.addEventListener('input', () => {{
      state.searchQuery = searchInput.value;
      clearBtn.classList.toggle('visible', state.searchQuery.length > 0);
      renderWardsSidebar();
      renderRawTable();
    }});
    clearBtn.addEventListener('click', () => {{
      searchInput.value = '';
      state.searchQuery = '';
      clearBtn.classList.remove('visible');
      renderWardsSidebar();
      renderRawTable();
    }});

    document.getElementById('districtFilter').addEventListener('change', e => {{
      state.districtFilter = e.target.value;
      renderRawTable();
    }});

    document.getElementById('exportCsvBtn').addEventListener('click', exportCsv);

    document.querySelectorAll('.tab-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        const tab = btn.dataset.tab;
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b === btn));
        document.querySelectorAll('.tab-panel').forEach(p => p.classList.toggle('active', p.id === 'tab-' + tab));
      }});
    }});

    document.querySelectorAll('.camera-bar .cam-btn').forEach(btn => {{
      btn.addEventListener('click', () => focusCamera(btn.dataset.cam));
    }});

    document.querySelectorAll('#basemapSwitch .bm-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        const bm = btn.dataset.bm;
        document.querySelectorAll('#basemapSwitch .bm-btn').forEach(b => b.classList.toggle('active', b === btn));
        map.removeLayer(currentBasemap);
        currentBasemap = basemaps[bm].addTo(map);
      }});
    }});

    document.querySelectorAll('.jump-link').forEach(btn => {{
      btn.addEventListener('click', () => selectNewWard(btn.dataset.jumpNew, true));
    }});

    // Initial render
    document.getElementById('geomStatusBadge').textContent =
      `25 mới · ${{FLM_DATA.oldWards.features.length}} cũ`;
    renderWardsSidebar();
    renderRawTable();
    renderMapLayers();
    focusCamera('HCMC');
  </script>
</body>
</html>
"""

    OUTPUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_HTML.write_text(html, encoding="utf-8")
    print(f"Generated HTML map: {OUTPUT_HTML} ({OUTPUT_HTML.stat().st_size / 1024:.1f} KB)")


def main():
    rows = parse_rows()
    assert len(rows) == 70, f"Expected 70 rows, got {len(rows)}"

    from collections import Counter
    dist_counts = Counter(r["old_district"] for r in rows)
    print("District breakdown:", dict(dist_counts))
    assert dist_counts["Huyện Củ Chi"] == 24
    assert dist_counts["Huyện Bình Chánh"] == 17
    assert dist_counts["Huyện Hóc Môn"] == 12
    assert dist_counts["Huyện Nhà Bè"] == 8
    assert dist_counts["Huyện Cần Giờ"] == 8
    assert dist_counts["Huyện Châu Thành"] == 1

    new_wards_osm, missing_osm = fetch_all_new_wards(rows)
    old_wards_gadm = fetch_gadm_old_wards(rows)
    new_wards_osm = fill_missing_new_wards_from_gadm(rows, new_wards_osm, missing_osm, old_wards_gadm)
    build_html(rows, new_wards_osm, old_wards_gadm)


if __name__ == "__main__":
    main()
