#!/usr/bin/env python3
"""Reusable Vietnam administrative boundary loader (Post-2025 34 provinces & Pre-2025 63 provinces) + STRtree adjacency helper."""

import csv
import json
import re
import struct
import subprocess
import unicodedata
import zipfile
from collections import defaultdict
from pathlib import Path

from shapely.geometry import Polygon, mapping, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree

WORKSPACE_ROOT = Path("/Users/ts-1148/Desktop/Pulu-workspace")
GEO_DIR = WORKSPACE_ROOT / "data" / "geo"
POST2025_ZIP = GEO_DIR / "vn_provinces_wards_geojson.zip"
PRE2025_CSV = GEO_DIR / "VNM_adm4.csv"
PRE2025_SHP = GEO_DIR / "VNM_adm4.shp"
PRE2025_SHX = GEO_DIR / "VNM_adm4.shx"

POST2025_URL = "https://raw.githubusercontent.com/thanglequoc/vietnamese-provinces-database/master/json/vn_provinces_wards_geojson.zip"
PRE2025_BASE_URL = "https://raw.githubusercontent.com/hungryzi/VNM_adm/master"

# Known GADM v2 TCVN3/Windows-1258 mojibake aliases
GADM_V2_ALIASES = {
    "phuockieng": ["phuockien"],
    "anthoidong": ["anthiidong"],
    "tamthonhiep": ["tamthonhiop"],
    "tantuc": ["tantoc"],
    "thoison": ["thiison"],
}


def strip_accents(s: str) -> str:
    if not s:
        return ""
    s = str(s).replace("đ", "d").replace("Đ", "D").replace("Ð", "D").replace("ð", "d")
    nfkd = unicodedata.normalize("NFD", s)
    return "".join(c for c in nfkd if unicodedata.category(c) != "Mn")


def norm_province(s: str) -> str:
    s = strip_accents(s).lower().strip()
    for p in ("thanh pho ", "tinh ", "tp. ", "tp "):
        if s.startswith(p):
            s = s[len(p):]
    for suf in (" city", " province"):
        if s.endswith(suf):
            s = s[: -len(suf)]
    s = re.sub(r"^\d+_", "", s)
    return "".join(ch for ch in s if ch.isalnum())


def norm_admin(s: str, strip_prefix: bool = False) -> str:
    s = strip_accents(s).lower().strip()
    if strip_prefix:
        for p in ("phuong ", "xa ", "thi tran ", "dac khu ", "huyen ", "quan ", "thanh pho ", "thi xa "):
            if s.startswith(p):
                s = s[len(p):]
    for suf in (" city", " town", " district", " township"):
        if s.endswith(suf):
            s = s[: -len(suf)]
    return "".join(ch for ch in s if ch.isalnum())


def round_coords(coords, decimals: int = 4):
    if isinstance(coords[0], (int, float)):
        return [round(coords[0], decimals), round(coords[1], decimals)]
    return [round_coords(c, decimals) for c in coords]


def simplify_geojson_geom(geom: dict, tolerance: float = 0.0012, decimals: int = 4):
    shp = shape(geom)
    if not shp.is_valid:
        shp = shp.buffer(0)
    simp = shp.simplify(tolerance, preserve_topology=True) if tolerance > 0 else shp
    if simp.is_empty:
        simp = shp
    out = mapping(simp)
    return shp, {"type": out["type"], "coordinates": round_coords(out["coordinates"], decimals)}


def ensure_post2025_cache() -> Path:
    GEO_DIR.mkdir(parents=True, exist_ok=True)
    if not POST2025_ZIP.exists() or POST2025_ZIP.stat().st_size < 10_000_000:
        subprocess.run(["curl", "-fSL", "--max-time", "120", "-o", str(POST2025_ZIP), POST2025_URL], check=True)
    return POST2025_ZIP


def ensure_pre2025_cache():
    GEO_DIR.mkdir(parents=True, exist_ok=True)
    for fname, path in [("VNM_adm4.csv", PRE2025_CSV), ("VNM_adm4.shp", PRE2025_SHP), ("VNM_adm4.shx", PRE2025_SHX)]:
        if not path.exists() or path.stat().st_size < 1000:
            subprocess.run(["curl", "-fSL", "--max-time", "120", "-o", str(path), f"{PRE2025_BASE_URL}/{fname}"], check=True)
    return PRE2025_CSV, PRE2025_SHP, PRE2025_SHX


def load_post2025_wards():
    """Load all 3,321 post-2025 Vietnam wards from local cache. Returns (by_full, by_short, items)."""
    ensure_post2025_cache()
    zf = zipfile.ZipFile(POST2025_ZIP, "r")
    ward_files = [n for n in zf.namelist() if "/wards/" in n and n.endswith(".geojson")]
    by_full = {}
    by_short = defaultdict(list)
    items = []
    for fname in ward_files:
        prov_norm = norm_province(fname.split("/")[1])
        feat = json.loads(zf.read(fname))["features"][0]
        props = feat["properties"]
        item = {
            "prov_norm": prov_norm,
            "code": props.get("code", ""),
            "full_name": props.get("fullName", ""),
            "short_name": props.get("name", ""),
            "area_km2": round(float(props.get("areaKm2") or 0), 2),
            "postal_code": props.get("postalCode", ""),
            "geometry": feat["geometry"],
        }
        items.append(item)
        by_full[(prov_norm, norm_admin(item["full_name"], False))] = item
        by_short[(prov_norm, norm_admin(item["short_name"], False))].append(item)
    return by_full, by_short, items


def match_post2025_ward(ward_name: str, province_name: str, by_full: dict, by_short: dict):
    """Match a (ward_name, province_name) pair against post-2025 ward index."""
    p_norm = norm_province(province_name)
    item = by_full.get((p_norm, norm_admin(ward_name, False)))
    if item:
        return item
    cands = by_short.get((p_norm, norm_admin(ward_name, True)), [])
    if len(cands) == 1:
        return cands[0]
    if len(cands) > 1:
        want_prefix = ward_name.strip().split()[0].lower() if ward_name.strip() else ""
        for c in cands:
            if c["full_name"].lower().startswith(want_prefix):
                return c
        return cands[0]
    return None


def decode_u_escapes(s: str) -> str:
    return re.sub(r"<U\+([0-9A-Fa-f]{4})>", lambda m: chr(int(m.group(1), 16)), s)


def _read_shp_polygon(shp_f, offset_words: int):
    shp_f.seek(offset_words * 2)
    _, content_len_words = struct.unpack(">ii", shp_f.read(8))
    content = shp_f.read(content_len_words * 2)
    shape_type = struct.unpack("<i", content[:4])[0]
    if shape_type == 0:
        return None
    num_parts, num_points = struct.unpack("<ii", content[36:44])
    parts_end = 44 + 4 * num_parts
    parts = list(struct.unpack(f"<{num_parts}i", content[44:parts_end]))
    pts = [
        list(struct.unpack("<dd", content[parts_end + i * 16 : parts_end + (i + 1) * 16]))
        for i in range(num_points)
    ]
    rings = []
    for i, start in enumerate(parts):
        end = parts[i + 1] if i + 1 < num_parts else num_points
        ring = pts[start:end]
        if len(ring) >= 3:
            if ring[0] != ring[-1]:
                ring.append(ring[0])
            rings.append(ring)

    outers, holes = [], []
    for ring in rings:
        signed_a = sum(ring[j][0] * ring[j + 1][1] - ring[j + 1][0] * ring[j][1] for j in range(len(ring) - 1))
        (outers if signed_a <= 0 else holes).append(Polygon(ring))
    if not outers and rings:
        outers, holes = [Polygon(r) for r in rings], []
    polys = []
    for outer in outers:
        my_holes = [list(h.exterior.coords) for h in holes if outer.contains(h.representative_point())]
        p = Polygon(list(outer.exterior.coords), my_holes)
        if not p.is_valid:
            p = p.buffer(0)
        polys.append(p)
    return mapping(unary_union(polys))


def load_pre2025_wards(target_provinces=None):
    """Load pre-2025 wards from VNM_adm4 shapefile. Optionally filter by normalized province names."""
    ensure_pre2025_cache()
    csv_rows = list(csv.DictReader(PRE2025_CSV.open(encoding="utf-8", errors="replace")))
    shx_bytes = PRE2025_SHX.read_bytes()
    target_set = {norm_province(p) for p in target_provinces} if target_provinces else None

    index = {}
    with PRE2025_SHP.open("rb") as shp_f:
        for idx, r in enumerate(csv_rows):
            n2_raw = decode_u_escapes(r["NAME_2"])
            n3_raw = decode_u_escapes(r["NAME_3"])
            n4_raw = decode_u_escapes(r["NAME_4"])
            p_norm = norm_province(n2_raw)
            if target_set and p_norm not in target_set:
                continue
            d_norm = norm_admin(n3_raw, True)
            w_norm = norm_admin(n4_raw, True)
            offset_words = struct.unpack(">i", shx_bytes[100 + idx * 8 : 100 + idx * 8 + 4])[0]
            geom = _read_shp_polygon(shp_f, offset_words)
            if geom:
                index[(p_norm, d_norm, w_norm)] = {
                    "province": n2_raw,
                    "district": n3_raw,
                    "ward": n4_raw,
                    "geometry": geom,
                }
    return index


def match_pre2025_ward(ward_name: str, district_name: str, province_name: str, pre_index: dict):
    p_norm = norm_province(province_name)
    d_norm = norm_admin(district_name, True)
    w_norm = norm_admin(ward_name, True)
    for cand in [w_norm] + GADM_V2_ALIASES.get(w_norm, []):
        hit = pre_index.get((p_norm, d_norm, cand))
        if hit:
            return hit
    return None


def compute_yes_adjacency(units: list, is_yes_fn, geom_key: str = "shp", buffer_deg: float = 0.002):
    """Annotate each non-YES unit with bordering YES units using Shapely STRtree."""
    yes_units = [u for u in units if is_yes_fn(u)]
    if not yes_units:
        for u in units:
            u["adj_yes_units"] = []
        return units
    yes_geoms = [u[geom_key].buffer(buffer_deg) for u in yes_units]
    tree = STRtree(yes_geoms)
    for u in units:
        if is_yes_fn(u):
            u["adj_yes_units"] = []
        else:
            hits = tree.query(u[geom_key], predicate="intersects")
            u["adj_yes_units"] = [yes_units[int(i)] for i in hits]
    return units
