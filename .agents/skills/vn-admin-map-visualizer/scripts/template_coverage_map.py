#!/usr/bin/env python3
"""Build self-contained interactive Leaflet Canvas map for all 12,439 SPE 2H rows (34 provinces, YES/NO Pickup + YES-adjacent NO expansion candidates)."""

import json
import math
import re
import unicodedata
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import openpyxl
from shapely.geometry import shape, mapping
from shapely.strtree import STRtree

EXCEL_PATH = Path("/Users/ts-1148/Desktop/Pulu-workspace/data/sources/Cập nhật khu vực hoat đông_SPE 2H.xlsx")
ZIP_PATH = Path("/Users/ts-1148/.gemini/antigravity/brain/5927a877-f781-4318-9b3f-79a7cc40c963/scratch/vn_provinces_wards_geojson.zip")
OUTPUT_HTML = Path("/Users/ts-1148/Desktop/Pulu-workspace/Output/Ahamove/05. ANALYSIS_REPORTS/2026-12-spe2h-pickup-coverage-map.html")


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
    # Remove leading numeric folder prefix like 79_ho_chi_minh
    s = re.sub(r"^\d+_", "", s)
    return "".join(ch for ch in s if ch.isalnum())


def norm_ward(s: str, strip_prefix: bool = False) -> str:
    s = strip_accents(s).lower().strip()
    if strip_prefix:
        for p in ("phuong ", "xa ", "thi tran ", "dac khu "):
            if s.startswith(p):
                s = s[len(p):]
    return "".join(ch for ch in s if ch.isalnum())


def round_coords(coords, decimals=4):
    if isinstance(coords[0], (int, float)):
        return [round(coords[0], decimals), round(coords[1], decimals)]
    return [round_coords(c, decimals) for c in coords]


def load_excel_grouped():
    wb = openpyxl.load_workbook(EXCEL_PATH, data_only=True, read_only=True)
    ws = wb["4H_Marketplace"]
    raw_rows = [r for r in list(ws.iter_rows(values_only=True))[2:] if r[1] is not None]
    print(f"Loaded {len(raw_rows)} rows from Excel.")

    grouped = defaultdict(list)
    for idx, r in enumerate(raw_rows, start=1):
        reg = str(r[0] or "").strip()
        old_ward = str(r[1] or "").strip()
        old_dist = str(r[2] or "").strip()
        old_city = str(r[3] or "").strip()
        new_ward = str(r[4] or "").strip()
        new_city = str(r[5] or "").strip()
        urban_type = str(r[7] or "").strip()
        pickup = str(r[8] or "NO").strip().upper()
        cod_pickup = str(r[9] or "NO").strip().upper()
        deliver = str(r[10] or "NO").strip().upper()
        expand = bool(r[14])

        grouped[(new_ward, new_city)].append({
            "id": idx,
            "reg": reg,
            "ow": old_ward,
            "od": old_dist,
            "oc": old_city,
            "ut": urban_type,
            "pk": pickup,
            "cp": cod_pickup,
            "dl": deliver,
            "ex": expand,
        })

    print(f"Grouped into {len(grouped)} unique (new_ward, new_city) units.")
    return raw_rows, grouped


def load_zip_geoms():
    zf = zipfile.ZipFile(ZIP_PATH, "r")
    ward_files = [n for n in zf.namelist() if "/wards/" in n and n.endswith(".geojson")]
    print(f"Loading {len(ward_files)} ward GeoJSON files from zip...")

    by_full = {}
    by_short = defaultdict(list)
    all_items = []

    for fname in ward_files:
        parts = fname.split("/")
        prov_folder = parts[1]  # e.g. 79_ho_chi_minh
        prov_norm = norm_province(prov_folder)
        data = json.loads(zf.read(fname))
        feat = data["features"][0]
        props = feat["properties"]
        full_name = props.get("fullName", "")
        short_name = props.get("name", "")
        area_km2 = props.get("areaKm2", 0)
        geom = feat["geometry"]

        item = {
            "prov_norm": prov_norm,
            "code": props.get("code", ""),
            "full_name": full_name,
            "short_name": short_name,
            "area_km2": round(float(area_km2), 2) if area_km2 else 0.0,
            "geometry": geom,
        }
        all_items.append(item)
        by_full[(prov_norm, norm_ward(full_name, False))] = item
        by_short[(prov_norm, norm_ward(short_name, False))].append(item)

    return by_full, by_short, all_items


def match_and_build_features(grouped, by_full, by_short):
    matched_units = []
    unmatched = []

    for (nw, nc), members in sorted(grouped.items(), key=lambda x: (x[0][1], x[0][0])):
        p_norm = norm_province(nc)
        w_full = norm_ward(nw, False)
        w_short = norm_ward(nw, True)

        item = by_full.get((p_norm, w_full))
        if not item:
            cands = by_short.get((p_norm, w_short), [])
            if len(cands) == 1:
                item = cands[0]
            elif len(cands) > 1:
                # Prefer matching prefix (Phường vs Xã)
                want_prefix = nw.split()[0].lower() if nw else ""
                for c in cands:
                    if c["full_name"].lower().startswith(want_prefix):
                        item = c
                        break
                if not item:
                    item = cands[0]

        if not item:
            unmatched.append((nw, nc, len(members)))
            continue

        shp = shape(item["geometry"])
        if not shp.is_valid:
            shp = shp.buffer(0)
        simp_shp = shp.simplify(0.0012, preserve_topology=True)
        if simp_shp.is_empty:
            simp_shp = shp
        simp_geom = mapping(simp_shp)
        simp_geom = {"type": simp_geom["type"], "coordinates": round_coords(simp_geom["coordinates"], 4)}

        cent = shp.representative_point()
        pickups = {m["pk"] for m in members}
        if pickups == {"YES"}:
            pk_status = "YES"
        elif pickups == {"NO"}:
            pk_status = "NO"
        else:
            pk_status = "MIX"

        urban_types = Counter(m["ut"] for m in members)
        primary_ut = urban_types.most_common(1)[0][0]
        regs = Counter(m["reg"] for m in members)
        primary_reg = regs.most_common(1)[0][0]
        old_cities = sorted({m["oc"] for m in members})
        old_dists = sorted({m["od"] for m in members})
        has_expand = any(m["ex"] for m in members)

        matched_units.append({
            "key": f"{nw}|{nc}",
            "nw": nw,
            "nc": nc,
            "reg": primary_reg,
            "pk": pk_status,
            "ut": primary_ut,
            "ex": has_expand,
            "oc": old_cities,
            "od": old_dists,
            "rc": len(members),
            "area": item["area_km2"],
            "cent": [round(cent.y, 4), round(cent.x, 4)],
            "ow_list": [f"{m['ow']} ({m['od']})" for m in members],
            "ow_search": " ".join(m["ow"] for m in members),
            "shp": shp,
            "geometry": simp_geom,
        })

    print(f"Matched {len(matched_units)}/{len(grouped)} new wards. Unmatched: {len(unmatched)}")
    if unmatched[:15]:
        print("  Sample unmatched:", unmatched[:15])

    # Compute spatial adjacency: which NO wards border YES wards (within ~0.002 deg ~220m tolerance)
    yes_units = [u for u in matched_units if u["pk"] in ("YES", "MIX")]
    yes_geoms = [u["shp"].buffer(0.002) for u in yes_units]
    tree = STRtree(yes_geoms)

    adj_count = 0
    for u in matched_units:
        if u["pk"] == "NO":
            hit_idxs = tree.query(u["shp"], predicate="intersects")
            neighbors = []
            for hi in hit_idxs:
                yu = yes_units[int(hi)]
                neighbors.append(f"{yu['nw']} ({yu['nc']})" if yu["nc"] != u["nc"] else yu["nw"])
            neighbors = sorted(set(neighbors))
            u["adj_n"] = len(neighbors)
            u["adj_list"] = neighbors
            if neighbors:
                u["tier"] = "NO_ADJ"
                adj_count += 1
            else:
                u["tier"] = "NO_FAR"
        else:
            u["adj_n"] = 0
            u["adj_list"] = []
            u["tier"] = u["pk"]

    print(f"Spatial adjacency complete: YES={len(yes_units)}, NO_ADJ={adj_count}, NO_FAR={len(matched_units) - len(yes_units) - adj_count}")

    features = []
    for u in matched_units:
        features.append({
            "type": "Feature",
            "properties": {
                "k": u["key"],
                "nw": u["nw"],
                "nc": u["nc"],
                "reg": u["reg"],
                "pk": u["pk"],
                "tier": u["tier"],
                "ut": u["ut"],
                "ex": u["ex"],
                "oc": u["oc"],
                "od": u["od"],
                "rc": u["rc"],
                "area": u["area"],
                "cent": u["cent"],
                "adj_n": u["adj_n"],
                "adj": u["adj_list"][:8],
                "ow": u["ow_list"],
            },
            "geometry": u["geometry"],
        })

    return features, unmatched


def build_html(features, total_excel_rows, unmatched):
    # Precompute city summary stats
    city_stats = defaultdict(lambda: {"yes": 0, "no_adj": 0, "no_far": 0, "rows": 0, "yes_rows": 0})
    for f in features:
        p = f["properties"]
        cs = city_stats[p["nc"]]
        cs["rows"] += p["rc"]
        if p["tier"] == "YES":
            cs["yes"] += 1
            cs["yes_rows"] += p["rc"]
        elif p["tier"] == "NO_ADJ":
            cs["no_adj"] += 1
        else:
            cs["no_far"] += 1

    active_cities = sorted([c for c, s in city_stats.items() if s["yes"] > 0], key=lambda c: (-city_stats[c]["yes"], c))
    all_cities = sorted(city_stats.keys(), key=lambda c: (0 if city_stats[c]["yes"] > 0 else 1, -city_stats[c]["yes"], c))

    payload = {
        "meta": {
            "totalRows": total_excel_rows,
            "matchedWards": len(features),
            "unmatchedCount": len(unmatched),
            "activeCities": active_cities,
            "allCities": all_cities,
            "cityStats": dict(city_stats),
        },
        "fc": {"type": "FeatureCollection", "features": features},
    }
    payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))

    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>SPE 2H Coverage &amp; Expansion Visualizer — Support Pickup YES / NO</title>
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
      --yes: #10B981;
      --yes-bg: #ECFDF5;
      --yes-text: #065F46;
      --adj: #FF6B00;
      --adj-bg: #FFF3EB;
      --adj-text: #9A3412;
      --far: #94A3B8;
      --far-bg: #F1F5F9;
      --far-text: #475569;
      --font-sans: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      --font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace;
      --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.06);
      --shadow-md: 0 4px 16px rgba(15, 23, 42, 0.12);
    }}

    *, *::before, *::after {{ box-sizing: border-box; }}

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
      grid-template-columns: 420px minmax(0, 1fr);
      block-size: 100dvh;
      inline-size: 100%;
      overflow: hidden;
    }}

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
      padding: 14px 16px 12px;
      border-block-end: 1px solid var(--border);
      background: linear-gradient(180deg, #FFFFFF 0%, #FFFBF8 100%);
    }}

    .brand-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-block-end: 5px;
    }}

    .brand-pill {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 10.5px;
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
      font-size: 16px;
      font-weight: 800;
      color: var(--text);
      line-height: 1.25;
    }}

    .header-sub {{
      margin: 3px 0 0;
      font-size: 12px;
      color: var(--text-dim);
      line-height: 1.35;
    }}

    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 7px;
      padding: 10px 16px;
      border-block-end: 1px solid var(--border);
      background: var(--bg);
    }}

    .kpi-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 9px;
      padding: 7px 9px;
      min-inline-size: 0;
    }}

    .kpi-card.is-yes {{ background: var(--yes-bg); border-color: #6EE7B7; }}
    .kpi-card.is-adj {{ background: var(--adj-bg); border-color: var(--brand-border); }}

    .kpi-val {{
      font-family: var(--font-mono);
      font-size: 16px;
      font-weight: 700;
      color: var(--text);
      line-height: 1.15;
    }}

    .kpi-card.is-yes .kpi-val {{ color: var(--yes-text); }}
    .kpi-card.is-adj .kpi-val {{ color: var(--adj-text); }}

    .kpi-lbl {{
      font-size: 10.5px;
      color: var(--text-dim);
      margin-block-start: 2px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}

    .controls-box {{
      padding: 11px 16px;
      border-block-end: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 9px;
      background: var(--surface);
    }}

    .ctrl-row {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }}

    .ctrl-label {{
      font-size: 10.5px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--text-dim);
      margin-block-end: 4px;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}

    .select-input {{
      inline-size: 100%;
      font-family: inherit;
      font-size: 12.5px;
      font-weight: 600;
      color: var(--text);
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 7px 9px;
      outline: none;
    }}

    .select-input:focus {{
      border-color: var(--brand);
      background: var(--surface);
    }}

    .segmented-4 {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 3px;
      background: var(--surface-muted);
      padding: 3px;
      border-radius: 9px;
      border: 1px solid var(--border);
    }}

    .segmented-3 {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 3px;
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
      font-size: 11px;
      font-weight: 600;
      color: var(--text-secondary);
      padding: 6px 4px;
      border-radius: 7px;
      cursor: pointer;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      transition: background 0.12s ease, color 0.12s ease;
    }}

    .seg-btn:hover {{ color: var(--text); }}

    .seg-btn.active {{
      background: var(--surface);
      color: var(--brand);
      box-shadow: var(--shadow-sm);
      font-weight: 700;
    }}

    .seg-btn.active[data-pickup="YES"] {{ color: var(--yes-text); background: var(--yes-bg); }}
    .seg-btn.active[data-pickup="NO_ADJ"] {{ color: var(--adj-text); background: var(--adj-bg); }}

    .search-row {{
      display: flex;
      gap: 6px;
      align-items: center;
    }}

    .search-wrap {{
      position: relative;
      flex: 1;
      min-inline-size: 0;
    }}

    .search-input {{
      inline-size: 100%;
      padding: 7px 26px 7px 10px;
      font-family: inherit;
      font-size: 12.5px;
      color: var(--text);
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 8px;
      outline: none;
    }}

    .search-input:focus {{
      border-color: var(--brand);
      background: var(--surface);
      box-shadow: 0 0 0 3px rgba(255, 107, 0, 0.14);
    }}

    .clear-btn {{
      position: absolute;
      inset-inline-end: 5px;
      inset-block-start: 50%;
      transform: translateY(-50%);
      border: none;
      background: transparent;
      color: var(--text-dim);
      cursor: pointer;
      font-size: 13px;
      display: none;
    }}

    .clear-btn.visible {{ display: block; }}

    .mini-btn {{
      appearance: none;
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--text-secondary);
      font-family: inherit;
      font-size: 11px;
      font-weight: 700;
      padding: 7px 9px;
      border-radius: 8px;
      cursor: pointer;
      white-space: nowrap;
    }}

    .mini-btn.active {{
      background: var(--brand-soft);
      border-color: var(--brand-border);
      color: var(--adj-text);
    }}

    .mini-btn.is-export {{
      background: var(--brand);
      border-color: var(--brand);
      color: #FFFFFF;
    }}

    .mini-btn.is-export:hover {{ opacity: 0.92; }}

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
      font-size: 12px;
      font-weight: 700;
      color: var(--text-dim);
      padding: 9px 6px;
      cursor: pointer;
    }}

    .tab-btn.active {{
      color: var(--brand);
      border-block-end-color: var(--brand);
    }}

    .tab-panel {{
      display: none;
      flex: 1;
      min-block-size: 0;
      overflow-y: auto;
      scrollbar-gutter: stable;
      overscroll-behavior: contain;
      padding: 10px 14px 18px;
      background: var(--bg);
    }}

    .tab-panel.active {{ display: block; }}

    .ward-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px 11px;
      margin-block-end: 8px;
      cursor: pointer;
      transition: border-color 0.12s ease, box-shadow 0.12s ease;
    }}

    .ward-card:hover {{
      border-color: #CBD5E1;
      box-shadow: var(--shadow-sm);
    }}

    .ward-card.selected {{
      border-color: var(--brand);
      box-shadow: 0 0 0 2px rgba(255, 107, 0, 0.2);
      background: #FFFDFB;
    }}

    .card-top {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 8px;
    }}

    .card-title {{
      font-size: 13px;
      font-weight: 700;
      color: var(--text);
    }}

    .card-sub {{
      font-size: 11px;
      color: var(--text-dim);
      margin-block-start: 2px;
    }}

    .pill {{
      display: inline-block;
      font-size: 10px;
      font-weight: 700;
      padding: 2px 7px;
      border-radius: 999px;
      white-space: nowrap;
    }}

    .pill-yes {{ background: var(--yes-bg); color: var(--yes-text); border: 1px solid #6EE7B7; }}
    .pill-adj {{ background: var(--adj-bg); color: var(--adj-text); border: 1px solid var(--brand-border); }}
    .pill-far {{ background: var(--far-bg); color: var(--far-text); border: 1px solid #CBD5E1; }}
    .pill-ut {{ background: #EFF6FF; color: #1D4ED8; }}

    .adj-box {{
      margin-block-start: 7px;
      padding: 5px 8px;
      background: #FFF8F3;
      border: 1px dashed var(--brand-border);
      border-radius: 7px;
      font-size: 11px;
      color: #9A3412;
      line-height: 1.4;
    }}

    .city-table {{
      inline-size: 100%;
      border-collapse: collapse;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      font-size: 11.5px;
    }}

    .city-table th {{
      background: var(--surface-muted);
      color: var(--text-secondary);
      text-align: start;
      padding: 7px 8px;
      font-weight: 700;
      border-block-end: 1px solid var(--border);
    }}

    .city-table td {{
      padding: 7px 8px;
      border-block-end: 1px solid #F1F5F9;
    }}

    .city-table tbody tr {{ cursor: pointer; }}
    .city-table tbody tr:hover {{ background: #FFF8F3; }}

    .load-more-btn {{
      inline-size: 100%;
      margin-block-start: 6px;
      padding: 8px;
      border: 1px solid var(--border);
      background: var(--surface);
      border-radius: 8px;
      font-family: inherit;
      font-size: 12px;
      font-weight: 700;
      color: var(--brand);
      cursor: pointer;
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

    .camera-bar {{
      position: absolute;
      inset-block-start: 12px;
      inset-inline-start: 54px;
      inset-inline-end: 14px;
      z-index: 450;
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      align-items: center;
      pointer-events: none;
    }}

    .cam-btn {{
      pointer-events: auto;
      appearance: none;
      border: 1px solid rgba(15, 23, 42, 0.14);
      background: rgba(255, 255, 255, 0.94);
      backdrop-filter: blur(8px);
      color: var(--text);
      font-family: inherit;
      font-size: 11.5px;
      font-weight: 600;
      padding: 5px 10px;
      border-radius: 999px;
      box-shadow: var(--shadow-sm);
      cursor: pointer;
    }}

    .cam-btn:hover {{ border-color: var(--brand); color: var(--brand); }}
    .cam-btn.active {{ background: var(--text); color: #FFFFFF; border-color: var(--text); }}

    .basemap-switch {{
      position: absolute;
      inset-block-start: 52px;
      inset-inline-end: 14px;
      z-index: 450;
      display: flex;
      gap: 3px;
      background: rgba(255, 255, 255, 0.95);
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

    .bm-btn.active {{ background: var(--brand); color: #FFFFFF; }}

    .map-hud {{
      position: absolute;
      inset-block-end: 16px;
      inset-inline-start: 14px;
      z-index: 450;
      max-inline-size: 360px;
      background: rgba(255, 255, 255, 0.96);
      backdrop-filter: blur(8px);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 10px 13px;
      box-shadow: var(--shadow-md);
      pointer-events: none;
    }}

    .hud-title {{ font-size: 13.5px; font-weight: 800; color: var(--text); }}
    .hud-sub {{ font-size: 11.5px; color: var(--text-dim); margin-block-start: 2px; }}
    .hud-stats {{
      display: flex;
      flex-wrap: wrap;
      gap: 7px;
      margin-block-start: 6px;
      font-size: 11px;
      font-weight: 700;
    }}

    .map-legend {{
      position: absolute;
      inset-block-end: 16px;
      inset-inline-end: 14px;
      z-index: 450;
      background: rgba(255, 255, 255, 0.95);
      backdrop-filter: blur(8px);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 10px 12px;
      box-shadow: var(--shadow-md);
      font-size: 11.5px;
      max-inline-size: 250px;
    }}

    .legend-title {{
      font-weight: 700;
      font-size: 10.5px;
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

    .swatch {{
      inline-size: 12px;
      block-size: 12px;
      border-radius: 3px;
      flex-shrink: 0;
      border: 1px solid rgba(15, 23, 42, 0.2);
    }}

    .ward-label {{
      background: rgba(255, 255, 255, 0.90);
      border: 1px solid rgba(15, 23, 42, 0.16);
      border-radius: 5px;
      padding: 1px 5px;
      font-family: var(--font-sans);
      font-size: 9.5px;
      font-weight: 700;
      color: #0F172A;
      white-space: nowrap;
      pointer-events: none;
    }}

    .popup-box {{
      min-inline-size: 250px;
      max-inline-size: 320px;
      font-family: var(--font-sans);
    }}

    .popup-title {{ font-size: 14px; font-weight: 800; color: var(--text); }}
    .popup-sub {{ font-size: 11.5px; color: var(--text-dim); margin: 2px 0 7px; }}
    .popup-list {{
      margin: 6px 0 0;
      padding: 6px 0 0;
      list-style: none;
      max-block-size: 160px;
      overflow-y: auto;
      border-block-start: 1px solid var(--border);
      font-size: 11.5px;
    }}
    .popup-list li {{ padding: 3px 0; border-block-end: 1px solid #F1F5F9; }}

    @media (max-width: 960px) {{
      .app-shell {{
        grid-template-columns: 1fr;
        grid-template-rows: 52dvh 48dvh;
      }}
      .sidebar {{ order: 2; border-inline-end: none; border-block-start: 1px solid var(--border); }}
      .map-pane {{ order: 1; }}
      .map-legend, .basemap-switch {{ display: none; }}
    }}
  </style>
</head>
<body>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="sidebar-header">
        <div class="brand-row">
          <span class="brand-pill"><span class="brand-dot"></span> SPE 2H Network Expansion</span>
          <span style="font-size:10.5px;color:var(--text-dim);font-family:var(--font-mono);" id="metaBadge"></span>
        </div>
        <h1 class="header-title">Bản đồ Phủ sóng Pickup YES / NO</h1>
        <p class="header-sub">Đánh giá toàn bộ 12.439 dòng quy hoạch &amp; nhận diện tự động các vùng NO tiếp giáp vùng YES.</p>
      </div>

      <div class="kpi-grid">
        <div class="kpi-card">
          <div class="kpi-val" id="kpiTotal">0</div>
          <div class="kpi-lbl">Xã mới lọc</div>
        </div>
        <div class="kpi-card is-yes">
          <div class="kpi-val" id="kpiYes">0</div>
          <div class="kpi-lbl">Pickup YES</div>
        </div>
        <div class="kpi-card is-adj">
          <div class="kpi-val" id="kpiAdj">0</div>
          <div class="kpi-lbl">NO Giáp YES</div>
        </div>
        <div class="kpi-card">
          <div class="kpi-val" id="kpiFar">0</div>
          <div class="kpi-lbl">NO Vùng xa</div>
        </div>
      </div>

      <div class="controls-box">
        <div class="ctrl-row">
          <div>
            <div class="ctrl-label"><span>Tỉnh / Thành phố mới</span></div>
            <select id="citySelect" class="select-input"></select>
          </div>
          <div>
            <div class="ctrl-label"><span>Đô thị hóa (Thay đổi)</span></div>
            <select id="urbanSelect" class="select-input">
              <option value="ALL">Tất cả loại hình</option>
              <option value="Urban">Urban (Đô thị)</option>
              <option value="Rural + Urban">Rural + Urban (Hỗn hợp)</option>
              <option value="Rural">Rural (Nông thôn)</option>
            </select>
          </div>
        </div>

        <div>
          <div class="ctrl-label">
            <span>Lọc Support Pickup</span>
            <label style="display:inline-flex;align-items:center;gap:4px;font-weight:600;text-transform:none;cursor:pointer;">
              <input type="checkbox" id="expandOnlyChk" /> Chỉ Expand=True
            </label>
          </div>
          <div class="segmented-4" id="pickupFilterGroup">
            <button type="button" class="seg-btn active" data-pickup="ALL">Tất cả</button>
            <button type="button" class="seg-btn" data-pickup="YES">YES</button>
            <button type="button" class="seg-btn" data-pickup="NO_ADJ">NO Giáp YES</button>
            <button type="button" class="seg-btn" data-pickup="NO_ALL">Tất cả NO</button>
          </div>
        </div>

        <div>
          <div class="ctrl-label"><span>Chế độ tô màu</span></div>
          <div class="segmented-3" id="colorModeGroup">
            <button type="button" class="seg-btn active" data-color="expansion">Mở rộng (3 mức)</button>
            <button type="button" class="seg-btn" data-color="binary">YES vs NO</button>
            <button type="button" class="seg-btn" data-color="urban">Urban / Rural</button>
          </div>
        </div>

        <div class="search-row">
          <div class="search-wrap">
            <input type="text" id="searchInput" class="search-input" placeholder="Tìm xã cũ, xã mới, quận/huyện..." autocomplete="off" />
            <button type="button" id="clearSearchBtn" class="clear-btn">✕</button>
          </div>
          <button type="button" id="labelsBtn" class="mini-btn active">Nhãn</button>
          <button type="button" id="exportBtn" class="mini-btn is-export">Xuất CSV</button>
        </div>
      </div>

      <div class="tabs-bar">
        <button type="button" class="tab-btn active" data-tab="candidates">Ứng viên NO (<span id="candCount">0</span>)</button>
        <button type="button" class="tab-btn" data-tab="all">Danh sách (<span id="allCount">0</span>)</button>
        <button type="button" class="tab-btn" data-tab="cities">13 TP Hoạt động</button>
      </div>

      <div id="tab-candidates" class="tab-panel active"></div>
      <div id="tab-all" class="tab-panel"></div>
      <div id="tab-cities" class="tab-panel"></div>
    </aside>

    <main class="map-pane">
      <div class="camera-bar" id="cameraBar">
        <button type="button" class="cam-btn active" data-city="TP. Hồ Chí Minh">TP.HCM</button>
        <button type="button" class="cam-btn" data-city="Hà Nội">Hà Nội</button>
        <button type="button" class="cam-btn" data-city="Đà Nẵng">Đà Nẵng</button>
        <button type="button" class="cam-btn" data-city="Hải Phòng">Hải Phòng</button>
        <button type="button" class="cam-btn" data-city="Cần Thơ">Cần Thơ</button>
        <button type="button" class="cam-btn" data-city="Đồng Nai">Đồng Nai</button>
        <button type="button" class="cam-btn" data-city="Bắc Ninh">Bắc Ninh</button>
        <button type="button" class="cam-btn" data-city="Huế">Huế</button>
        <button type="button" class="cam-btn" data-city="ACTIVE_13">13 TP Hoạt động</button>
        <button type="button" class="cam-btn" data-city="ALL">Toàn quốc (34)</button>
      </div>

      <div class="basemap-switch" id="basemapSwitch">
        <button type="button" class="bm-btn active" data-bm="gmap">Google Maps</button>
        <button type="button" class="bm-btn" data-bm="osm">OSM</button>
        <button type="button" class="bm-btn" data-bm="sat">Vệ tinh</button>
      </div>

      <div id="map"></div>

      <div class="map-hud" id="mapHud">
        <div class="hud-title">Rê chuột vào bất kỳ xã/phường nào</div>
        <div class="hud-sub">Màu xanh lá = đang Pickup YES · Màu cam = NO tiếp giáp trực tiếp với YES (ưu tiên đánh giá mở rộng).</div>
      </div>

      <div class="map-legend" id="mapLegend"></div>
    </main>
  </div>

  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" crossorigin=""></script>
  <script>
    const SPE_DATA = {payload_json};

    function stripAccents(s) {{
      return (s || '')
        .replace(/đ/g, 'd').replace(/Đ/g, 'D')
        .normalize('NFD').replace(/[\\u0300-\\u036f]/g, '')
        .toLowerCase();
    }}

    function escapeHtml(s) {{
      return String(s || '')
        .replace(/&/g, '&amp;').replace(/</g, '&lt;')
        .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }}

    // Precompute normalized search strings for instant filtering across 3,300+ wards
    SPE_DATA.fc.features.forEach(f => {{
      const p = f.properties;
      p._q = stripAccents([p.nw, p.nc, ...p.od, ...p.oc, ...p.ow].join(' '));
    }});

    const state = {{
      city: 'TP. Hồ Chí Minh',
      pickup: 'ALL',
      urban: 'ALL',
      expandOnly: false,
      colorMode: 'expansion',
      search: '',
      showLabels: true,
      selectedKey: null,
      candLimit: 80,
      allLimit: 80
    }};

    const canvasRenderer = L.canvas({{ padding: 0.5 }});
    const map = L.map('map', {{
      preferCanvas: true,
      zoomControl: true
    }});

    const basemaps = {{
      gmap: L.tileLayer('https://mt{{s}}.google.com/vt/lyrs=m&x={{x}}&y={{y}}&z={{z}}', {{
        subdomains: ['0', '1', '2', '3'],
        attribution: '&copy; Google Maps',
        maxZoom: 20
      }}),
      osm: L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
        attribution: '&copy; OpenStreetMap',
        maxZoom: 19
      }}),
      sat: L.tileLayer('https://mt{{s}}.google.com/vt/lyrs=y&x={{x}}&y={{y}}&z={{z}}', {{
        subdomains: ['0', '1', '2', '3'],
        attribution: '&copy; Google Satellite',
        maxZoom: 20
      }})
    }};
    let currentBasemap = basemaps.gmap.addTo(map);

    const wardLayerGroup = L.layerGroup().addTo(map);
    const labelLayerGroup = L.layerGroup().addTo(map);
    const layersByKey = new Map();
    const activeCitySet = new Set(SPE_DATA.meta.activeCities);
    let currentFiltered = [];

    function getStyle(p) {{
      const isSel = state.selectedKey === p.k;
      let fillColor = '#94A3B8';
      let fillOpacity = 0.34;
      let color = '#475569';
      let weight = 1;

      if (state.colorMode === 'expansion') {{
        if (p.tier === 'YES') {{
          fillColor = '#10B981';
          fillOpacity = 0.48;
          color = '#065F46';
          weight = 1.2;
        }} else if (p.tier === 'NO_ADJ') {{
          fillColor = '#FF6B00';
          fillOpacity = 0.52;
          color = '#9A3412';
          weight = 1.5;
        }} else {{
          fillColor = '#CBD5E1';
          fillOpacity = 0.28;
          color = '#94A3B8';
          weight = 0.8;
        }}
      }} else if (state.colorMode === 'binary') {{
        if (p.pk === 'YES') {{
          fillColor = '#10B981';
          fillOpacity = 0.50;
          color = '#065F46';
        }} else {{
          fillColor = '#EF4444';
          fillOpacity = 0.30;
          color = '#B91C1C';
        }}
      }} else {{
        if (p.ut === 'Urban') {{
          fillColor = '#2563EB';
          fillOpacity = 0.52;
          color = '#1E3A8A';
        }} else if (p.ut === 'Rural + Urban') {{
          fillColor = '#F59E0B';
          fillOpacity = 0.48;
          color = '#92400E';
        }} else {{
          fillColor = '#94A3B8';
          fillOpacity = 0.30;
          color = '#64748B';
        }}
      }}

      if (isSel) {{
        color = '#0F172A';
        weight = 3;
        fillOpacity = 0.72;
      }}

      return {{ renderer: canvasRenderer, color, weight, opacity: 0.9, fillColor, fillOpacity }};
    }}

    function filterFeatures() {{
      const q = stripAccents(state.search.trim());
      return SPE_DATA.fc.features.filter(f => {{
        const p = f.properties;
        if (state.city === 'ACTIVE_13') {{
          if (!activeCitySet.has(p.nc)) return false;
        }} else if (state.city !== 'ALL') {{
          if (p.nc !== state.city) return false;
        }}

        if (state.pickup === 'YES' && p.pk !== 'YES') return false;
        if (state.pickup === 'NO_ADJ' && p.tier !== 'NO_ADJ') return false;
        if (state.pickup === 'NO_ALL' && p.pk !== 'NO') return false;

        if (state.urban !== 'ALL' && p.ut !== state.urban) return false;
        if (state.expandOnly && !p.ex) return false;
        if (q && !p._q.includes(q)) return false;
        return true;
      }});
    }}

    function buildPopup(p) {{
      const statusBadge = p.tier === 'YES'
        ? '<span class="pill pill-yes">Pickup: YES</span>'
        : (p.tier === 'NO_ADJ'
            ? `<span class="pill pill-adj">NO · Giáp ${{p.adj_n}} vùng YES</span>`
            : '<span class="pill pill-far">Pickup: NO (Vùng xa)</span>');

      const adjBlock = p.adj.length
        ? `<div class="adj-box"><strong>Tiếp giáp vùng YES:</strong> ${{escapeHtml(p.adj.join(', '))}}</div>`
        : '';

      const owItems = p.ow.map(x => `<li>${{escapeHtml(x)}}</li>`).join('');
      return `
        <div class="popup-box">
          <div class="popup-title">${{escapeHtml(p.nw)}}</div>
          <div class="popup-sub">${{escapeHtml(p.nc)}} · ${{escapeHtml(p.ut)}} · ~${{p.area}} km² ${{p.ex ? '· <strong>Expand=True</strong>' : ''}}</div>
          <div>${{statusBadge}} <span class="pill pill-ut">${{p.rc}} xã cũ</span></div>
          ${{adjBlock}}
          <ul class="popup-list">${{owItems}}</ul>
        </div>
      `;
    }}

    function updateHud(p) {{
      const hud = document.getElementById('mapHud');
      if (!p) {{
        hud.innerHTML = `
          <div class="hud-title">Rê chuột vào bất kỳ xã/phường nào</div>
          <div class="hud-sub">Xanh lá = Pickup YES · Cam = NO tiếp giáp trực tiếp với YES · Xám = NO vùng xa.</div>
        `;
        return;
      }}
      const badge = p.tier === 'YES'
        ? '<span style="color:#065F46;">● Pickup YES</span>'
        : (p.tier === 'NO_ADJ'
            ? `<span style="color:#C2410C;">● NO — Tiếp giáp ${{p.adj_n}} vùng YES</span>`
            : '<span style="color:#64748B;">● NO — Vùng xa</span>');
      hud.innerHTML = `
        <div class="hud-title">${{escapeHtml(p.nw)}} (${{escapeHtml(p.nc)}})</div>
        <div class="hud-sub">Tỉnh cũ: ${{escapeHtml(p.oc.join(', '))}} · ${{escapeHtml(p.ut)}} · ~${{p.area}} km²</div>
        <div class="hud-stats">${{badge}}<span>${{p.rc}} xã cũ</span>${{p.adj.length ? `<span>Giáp: ${{escapeHtml(p.adj.slice(0, 3).join(', '))}}</span>` : ''}}</div>
      `;
    }}

    function renderLabels() {{
      labelLayerGroup.clearLayers();
      if (!state.showLabels) return;
      const z = map.getZoom();
      if (z < 11) return;
      const bounds = map.getBounds();
      let shown = 0;
      for (const f of currentFiltered) {{
        if (shown >= 140) break;
        const p = f.properties;
        const ll = L.latLng(p.cent[0], p.cent[1]);
        if (!bounds.contains(ll)) continue;
        L.tooltip({{
          permanent: true,
          direction: 'center',
          className: 'ward-label'
        }})
          .setLatLng(ll)
          .setContent(p.nw.replace(/^(Xã |Phường |Thị trấn |Đặc khu )/, ''))
          .addTo(labelLayerGroup);
        shown++;
      }}
    }}

    function renderLegend() {{
      const el = document.getElementById('mapLegend');
      if (state.colorMode === 'expansion') {{
        el.innerHTML = `
          <div class="legend-title">Đánh giá Mở rộng SPE 2H</div>
          <div class="legend-item"><span class="swatch" style="background:#10B981"></span><span><strong>YES</strong> — Đang hoạt động</span></div>
          <div class="legend-item"><span class="swatch" style="background:#FF6B00"></span><span><strong>NO Giáp YES</strong> — Ưu tiên mở rộng</span></div>
          <div class="legend-item"><span class="swatch" style="background:#CBD5E1"></span><span><strong>NO Vùng xa</strong> — Chưa giáp YES</span></div>
        `;
      }} else if (state.colorMode === 'binary') {{
        el.innerHTML = `
          <div class="legend-title">Support Pickup</div>
          <div class="legend-item"><span class="swatch" style="background:#10B981"></span><span>Support Pickup = YES</span></div>
          <div class="legend-item"><span class="swatch" style="background:#EF4444"></span><span>Support Pickup = NO</span></div>
        `;
      }} else {{
        el.innerHTML = `
          <div class="legend-title">Phân loại Đô thị (Thay đổi)</div>
          <div class="legend-item"><span class="swatch" style="background:#2563EB"></span><span>Urban (Đô thị)</span></div>
          <div class="legend-item"><span class="swatch" style="background:#F59E0B"></span><span>Rural + Urban (Hỗn hợp)</span></div>
          <div class="legend-item"><span class="swatch" style="background:#94A3B8"></span><span>Rural (Nông thôn)</span></div>
        `;
      }}
    }}

    function renderMap(fit = false) {{
      wardLayerGroup.clearLayers();
      layersByKey.clear();

      currentFiltered = filterFeatures();

      let cYes = 0, cAdj = 0, cFar = 0;
      for (const f of currentFiltered) {{
        const t = f.properties.tier;
        if (t === 'YES') cYes++;
        else if (t === 'NO_ADJ') cAdj++;
        else cFar++;
      }}
      document.getElementById('kpiTotal').textContent = currentFiltered.length.toLocaleString('vi-VN');
      document.getElementById('kpiYes').textContent = cYes.toLocaleString('vi-VN');
      document.getElementById('kpiAdj').textContent = cAdj.toLocaleString('vi-VN');
      document.getElementById('kpiFar').textContent = cFar.toLocaleString('vi-VN');

      const geo = L.geoJSON({{ type: 'FeatureCollection', features: currentFiltered }}, {{
        style: f => getStyle(f.properties),
        onEachFeature: (feature, layer) => {{
          const p = feature.properties;
          layersByKey.set(p.k, layer);
          layer.bindPopup(() => buildPopup(p), {{ maxWidth: 340 }});
          layer.on({{
            mouseover: e => {{
              e.target.setStyle({{ weight: 2.5, color: '#0F172A', fillOpacity: 0.72 }});
              updateHud(p);
            }},
            mouseout: e => {{
              geo.resetStyle(e.target);
            }},
            click: () => {{
              state.selectedKey = p.k;
              updateHud(p);
            }}
          }});
        }}
      }});
      wardLayerGroup.addLayer(geo);

      if (fit && currentFiltered.length > 0) {{
        const b = geo.getBounds();
        if (b.isValid()) {{
          map.fitBounds(b, {{ padding: [36, 36], maxZoom: 12 }});
        }}
      }}

      renderLegend();
      renderLabels();
      renderSidebarLists();
    }}

    function focusWard(key) {{
      state.selectedKey = key;
      const layer = layersByKey.get(key);
      if (layer) {{
        map.fitBounds(layer.getBounds(), {{ padding: [70, 70], maxZoom: 13 }});
        layer.openPopup();
        updateHud(layer.feature.properties);
      }}
    }}

    function renderWardCard(p) {{
      const badge = p.tier === 'YES'
        ? '<span class="pill pill-yes">YES</span>'
        : (p.tier === 'NO_ADJ'
            ? `<span class="pill pill-adj">NO · Giáp ${{p.adj_n}} YES</span>`
            : '<span class="pill pill-far">NO</span>');
      const adjHtml = p.adj.length
        ? `<div class="adj-box"><strong>Giáp vùng YES:</strong> ${{escapeHtml(p.adj.slice(0, 4).join(', '))}}${{p.adj.length > 4 ? '…' : ''}}</div>`
        : '';
      return `
        <div class="ward-card ${{state.selectedKey === p.k ? 'selected' : ''}}" data-key="${{escapeHtml(p.k)}}">
          <div class="card-top">
            <div>
              <div class="card-title">${{escapeHtml(p.nw)}}</div>
              <div class="card-sub">${{escapeHtml(p.nc)}} · ${{escapeHtml(p.ut)}} · ${{p.rc}} xã cũ · ~${{p.area}} km²</div>
            </div>
            ${{badge}}
          </div>
          ${{adjHtml}}
        </div>
      `;
    }}

    function renderSidebarLists() {{
      // Tab 1: NO expansion candidates sorted by (adj_n desc, urban priority, area)
      const utRank = {{ 'Urban': 0, 'Rural + Urban': 1, 'Rural': 2 }};
      const candidates = currentFiltered
        .filter(f => f.properties.pk === 'NO')
        .sort((a, b) => {{
          const pa = a.properties, pb = b.properties;
          if (pb.adj_n !== pa.adj_n) return pb.adj_n - pa.adj_n;
          const ua = utRank[pa.ut] ?? 9, ub = utRank[pb.ut] ?? 9;
          if (ua !== ub) return ua - ub;
          return pb.rc - pa.rc;
        }});

      document.getElementById('candCount').textContent = candidates.length.toLocaleString('vi-VN');
      const candEl = document.getElementById('tab-candidates');
      if (!candidates.length) {{
        candEl.innerHTML = '<div style="padding:18px;text-align:center;color:var(--text-dim);font-size:12.5px;">Không có vùng NO nào trong bộ lọc hiện tại.</div>';
      }} else {{
        const slice = candidates.slice(0, state.candLimit);
        candEl.innerHTML = slice.map(f => renderWardCard(f.properties)).join('') +
          (candidates.length > state.candLimit
            ? `<button type="button" class="load-more-btn" id="moreCandBtn">Xem thêm (${{candidates.length - state.candLimit}} vùng nữa)</button>`
            : '');
        candEl.querySelectorAll('.ward-card').forEach(c => c.addEventListener('click', () => focusWard(c.dataset.key)));
        const mb = document.getElementById('moreCandBtn');
        if (mb) mb.addEventListener('click', () => {{ state.candLimit += 100; renderSidebarLists(); }});
      }}

      // Tab 2: All filtered wards
      document.getElementById('allCount').textContent = currentFiltered.length.toLocaleString('vi-VN');
      const allEl = document.getElementById('tab-all');
      const allSlice = currentFiltered.slice(0, state.allLimit);
      allEl.innerHTML = allSlice.map(f => renderWardCard(f.properties)).join('') +
        (currentFiltered.length > state.allLimit
          ? `<button type="button" class="load-more-btn" id="moreAllBtn">Xem thêm (${{currentFiltered.length - state.allLimit}} vùng nữa)</button>`
          : '');
      allEl.querySelectorAll('.ward-card').forEach(c => c.addEventListener('click', () => focusWard(c.dataset.key)));
      const mab = document.getElementById('moreAllBtn');
      if (mab) mab.addEventListener('click', () => {{ state.allLimit += 100; renderSidebarLists(); }});
    }}

    function renderCitiesSummary() {{
      const el = document.getElementById('tab-cities');
      const rowsHtml = SPE_DATA.meta.activeCities.map(c => {{
        const s = SPE_DATA.meta.cityStats[c];
        const tot = s.yes + s.no_adj + s.no_far;
        const pct = tot ? Math.round((s.yes / tot) * 100) : 0;
        return `
          <tr data-city="${{escapeHtml(c)}}">
            <td><strong>${{escapeHtml(c)}}</strong></td>
            <td style="font-family:var(--font-mono);color:#065F46;font-weight:700;">${{s.yes}}</td>
            <td style="font-family:var(--font-mono);color:#C2410C;font-weight:700;">${{s.no_adj}}</td>
            <td style="font-family:var(--font-mono);color:#64748B;">${{s.no_far}}</td>
            <td style="font-family:var(--font-mono);">${{pct}}%</td>
          </tr>
        `;
      }}).join('');

      el.innerHTML = `
        <table class="city-table">
          <thead>
            <tr>
              <th>Tỉnh/TP mới</th>
              <th>YES</th>
              <th>NO Giáp</th>
              <th>NO Xa</th>
              <th>Phủ</th>
            </tr>
          </thead>
          <tbody>${{rowsHtml}}</tbody>
        </table>
      `;
      el.querySelectorAll('tbody tr').forEach(tr => {{
        tr.addEventListener('click', () => setCityFilter(tr.dataset.city));
      }});
    }}

    function setCityFilter(cityVal) {{
      state.city = cityVal;
      state.candLimit = 80;
      state.allLimit = 80;
      document.getElementById('citySelect').value = cityVal;
      document.querySelectorAll('#cameraBar .cam-btn').forEach(b => b.classList.toggle('active', b.dataset.city === cityVal));
      renderMap(true);
    }}

    function exportFilteredCsv() {{
      const headers = ['flm_new_ward_name', 'flm_new_final_city', 'Support_Pickup', 'Expansion_Tier', 'Adjacent_YES_Count', 'Adjacent_YES_Wards', 'Thay_doi', 'Expand', 'Area_km2', 'Old_Ward_Count', 'Old_Wards'];
      const lines = [headers.join(',')];
      currentFiltered.forEach(f => {{
        const p = f.properties;
        const vals = [
          p.nw, p.nc, p.pk, p.tier, p.adj_n, p.adj.join(' | '),
          p.ut, p.ex, p.area, p.rc, p.ow.join(' | ')
        ].map(v => '"' + String(v ?? '').replace(/"/g, '""') + '"');
        lines.push(vals.join(','));
      }});
      const blob = new Blob(['\\uFEFF' + lines.join('\\n')], {{ type: 'text/csv;charset=utf-8;' }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `spe2h_pickup_${{stripAccents(state.city).replace(/\\s+/g, '_')}}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    }}

    // Populate City Dropdown
    (function initCitySelect() {{
      const sel = document.getElementById('citySelect');
      const opts = [
        `<option value="TP. Hồ Chí Minh">TP. Hồ Chí Minh (${{SPE_DATA.meta.cityStats['TP. Hồ Chí Minh'].yes}} YES / ${{SPE_DATA.meta.cityStats['TP. Hồ Chí Minh'].no_adj}} NO Giáp)</option>`,
        `<option value="ACTIVE_13">13 Tỉnh/TP đang có YES</option>`,
        `<option value="ALL">Toàn quốc (34 Tỉnh/TP — ${{SPE_DATA.meta.matchedWards}} xã)</option>`,
        `<option disabled>──────────────</option>`
      ];
      SPE_DATA.meta.allCities.forEach(c => {{
        const s = SPE_DATA.meta.cityStats[c];
        opts.push(`<option value="${{escapeHtml(c)}}">${{escapeHtml(c)}} (YES:${{s.yes}} · Giáp:${{s.no_adj}} · Xa:${{s.no_far}})</option>`);
      }});
      sel.innerHTML = opts.join('');
      sel.value = state.city;
    }})();

    // Events
    document.getElementById('citySelect').addEventListener('change', e => setCityFilter(e.target.value));
    document.getElementById('urbanSelect').addEventListener('change', e => {{ state.urban = e.target.value; renderMap(false); }});
    document.getElementById('expandOnlyChk').addEventListener('change', e => {{ state.expandOnly = e.target.checked; renderMap(false); }});

    document.querySelectorAll('#pickupFilterGroup .seg-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        state.pickup = btn.dataset.pickup;
        document.querySelectorAll('#pickupFilterGroup .seg-btn').forEach(b => b.classList.toggle('active', b === btn));
        renderMap(false);
      }});
    }});

    document.querySelectorAll('#colorModeGroup .seg-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        state.colorMode = btn.dataset.color;
        document.querySelectorAll('#colorModeGroup .seg-btn').forEach(b => b.classList.toggle('active', b === btn));
        renderMap(false);
      }});
    }});

    const searchInput = document.getElementById('searchInput');
    const clearBtn = document.getElementById('clearSearchBtn');
    searchInput.addEventListener('input', () => {{
      state.search = searchInput.value;
      clearBtn.classList.toggle('visible', state.search.length > 0);
      renderMap(false);
    }});
    clearBtn.addEventListener('click', () => {{
      searchInput.value = '';
      state.search = '';
      clearBtn.classList.remove('visible');
      renderMap(false);
    }});

    document.getElementById('labelsBtn').addEventListener('click', e => {{
      state.showLabels = !state.showLabels;
      e.currentTarget.classList.toggle('active', state.showLabels);
      renderLabels();
    }});

    document.getElementById('exportBtn').addEventListener('click', exportFilteredCsv);

    document.querySelectorAll('.tab-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        const tab = btn.dataset.tab;
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b === btn));
        document.querySelectorAll('.tab-panel').forEach(p => p.classList.toggle('active', p.id === 'tab-' + tab));
      }});
    }});

    document.querySelectorAll('#cameraBar .cam-btn').forEach(btn => {{
      btn.addEventListener('click', () => setCityFilter(btn.dataset.city));
    }});

    document.querySelectorAll('#basemapSwitch .bm-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        const bm = btn.dataset.bm;
        document.querySelectorAll('#basemapSwitch .bm-btn').forEach(b => b.classList.toggle('active', b === btn));
        map.removeLayer(currentBasemap);
        currentBasemap = basemaps[bm].addTo(map);
      }});
    }});

    map.on('zoomend moveend', renderLabels);

    // Boot
    document.getElementById('metaBadge').textContent = `${{SPE_DATA.meta.matchedWards.toLocaleString('vi-VN')}} xã · 34 TP`;
    renderCitiesSummary();
    renderMap(true);
  </script>
</body>
</html>
"""

    OUTPUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_HTML.write_text(html, encoding="utf-8")
    print(f"Generated SPE 2H HTML map: {OUTPUT_HTML} ({OUTPUT_HTML.stat().st_size / (1024 * 1024):.2f} MB)")


def main():
    raw_rows, grouped = load_excel_grouped()
    by_full, by_short, _ = load_zip_geoms()
    features, unmatched = match_and_build_features(grouped, by_full, by_short)
    build_html(features, len(raw_rows), unmatched)


if __name__ == "__main__":
    main()
