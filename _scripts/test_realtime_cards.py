#!/usr/bin/env python3
"""Diagnostic & Verification Script for @DMAIChat_Bot 12 Realtime Metabase Cards (7 Supply + 5 Demand).

Usage:
  py _scripts/test_realtime_cards.py --mock          # Offline unit test (parsers, formatters, routing)
  py _scripts/test_realtime_cards.py --city SGN      # Live query via METABASE_API_KEY or Sheet fallback
  py _scripts/test_realtime_cards.py --inspect       # Dump exact filter template-tags & column names from Metabase
"""

import argparse
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOT_DIR = ROOT / "projects" / "dmai-chat-bot"
sys.path.insert(0, str(BOT_DIR))


def _load_env() -> None:
    for env_path in (ROOT / ".env", BOT_DIR / ".env"):
        if env_path.exists():
            for raw in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip() and not os.environ.get(k.strip()):
                        os.environ[k.strip()] = v.strip().strip('"').strip("'")


def run_mock_test() -> None:
    import realtime_metrics as rm

    # 1. Test argument & intent parser
    assert rm.parse_realtime_args("") == {"cities": ["SGN"], "type_filter": "Included WH&GHN", "force_refresh": False}
    assert rm.parse_realtime_args("han exclude refresh") == {"cities": ["HAN"], "type_filter": "Exclude WH&GHN", "force_refresh": True}
    assert rm.parse_realtime_args("all wh") == {"cities": ["SGN", "HAN"], "type_filter": "Include WH", "force_refresh": False}
    assert rm.parse_realtime_args("sgn ghn") == {"cities": ["SGN"], "type_filter": "Include GHN", "force_refresh": False}
    assert rm.is_realtime_query("SGN bây giờ quận nào cạn tài xế?") is True
    assert rm.is_realtime_query("Đơn đang treo assigning dịch vụ nào nhiều nhất?") is True
    assert rm.is_realtime_query("Sell owner nào tăng mạnh hôm nay?") is True
    assert rm.is_realtime_query("Báo cáo tháng 10 vừa rồi") is False

    # 2. Mock realistic rows across all 7 cards
    mock_bundle = {
        "city": "SGN",
        "type_filter": "Included WH&GHN",
        "fetched_at": "11:55 12/12/2026",
        "elapsed_ms": 1820,
        "mode": "direct_api",
        "from_cache": False,
        "cards": {
            "72103": [{"today_active": 8420, "prev_day_active": 8050}],
            "74720": [{"online": 420, "busy": 3890, "open_app": 4310, "enabled_1h": 3650, "enabled_2h": 2910, "enabled_4h": 1480}],
            "72095": [
                {"block_hour": "09:00", "today": 3810, "yesterday": 3620, "last_week": 3700},
                {"block_hour": "10:00", "today": 4150, "yesterday": 3980, "last_week": 4050},
                {"block_hour": "11:00", "today": 4420, "yesterday": 4190, "last_week": 4280},
            ],
            "75589": [
                {"block_10m": "11:20", "today": 4180, "yesterday": 4010, "last_week": 4100},
                {"block_10m": "11:30", "today": 4290, "yesterday": 4060, "last_week": 4140},
                {"block_10m": "11:40", "today": 4380, "yesterday": 4120, "last_week": 4190},
                {"block_10m": "11:50", "today": 4490, "yesterday": 4150, "last_week": 4220},
            ],
            "72096": [
                {"district": "Quận 1", "busy": 388, "total_active": 410, "busy_rate": 0.9463},
                {"district": "Quận 3", "busy": 292, "total_active": 315, "busy_rate": 0.9270},
                {"district": "Bình Thạnh", "busy": 412, "total_active": 450, "busy_rate": 0.9156},
                {"district": "Tân Bình", "busy": 355, "total_active": 400, "busy_rate": 0.8875},
                {"district": "Quận 7", "busy": 265, "total_active": 340, "busy_rate": 0.7794},
            ],
            "72220": [{"busy_rate": 0.9025}],
            "77533": [
                {"period": "Today", "active": 8420, "prod": 4.35, "capacity": 36627},
                {"period": "Yesterday", "active": 8050, "prod": 4.20, "capacity": 33810},
                {"period": "Last Week", "active": 8180, "prod": 4.28, "capacity": 35010},
            ],
            "72090": [{"today_volume": 41250, "prev_day_volume": 38400}],
            "72209": [
                {"service_id": "SGN-BIKE", "assigning": 148},
                {"service_id": "SGN-ECO", "assigning": 92},
                {"service_id": "SGN-EXPRESS-2H", "assigning": 64},
                {"service_id": "SGN-POOL", "assigning": 31},
            ],
            "74726": [
                {"sell_owner": "SME_Organic", "today": 18200, "yesterday": 17100, "last_week": 17500},
                {"sell_owner": "KA_Ecommerce", "today": 11850, "yesterday": 10300, "last_week": 10900},
                {"sell_owner": "KA_F&B", "today": 6400, "yesterday": 6850, "last_week": 6600},
                {"sell_owner": "WH_Partner", "today": 4800, "yesterday": 4150, "last_week": 4400},
            ],
            "72094": [
                {"block_hour": "09:00", "today": 7820, "yesterday": 7300, "last_week": 7500},
                {"block_hour": "10:00", "today": 9140, "yesterday": 8450, "last_week": 8700},
                {"block_hour": "11:00", "today": 10420, "yesterday": 9520, "last_week": 9850},
            ],
            "75591": [
                {"block_10m": "11:20", "today": 1620, "yesterday": 1510, "last_week": 1560},
                {"block_10m": "11:30", "today": 1710, "yesterday": 1550, "last_week": 1600},
                {"block_10m": "11:40", "today": 1820, "yesterday": 1590, "last_week": 1640},
                {"block_10m": "11:50", "today": 1950, "yesterday": 1630, "last_week": 1680},
            ],
        },
        "sources": {str(c): "Mock" for c in rm.ALL_CARD_IDS},
        "errors": {},
        "notes": [],
    }

    parsed = rm._parse_bundle(mock_bundle)
    assert parsed["72103"]["today"] == 8420
    assert parsed["74720"]["open_app"] == 4310
    assert parsed["74720"]["enabled_1h"] == 3650
    assert len(parsed["72096"]["hot_over_91"]) == 3
    assert parsed["72220"]["busy_rate"] == 90.25
    assert parsed["77533"]["periods"]["today"]["capacity"] == 36627.0
    assert parsed["72090"]["today"] == 41250
    assert parsed["72209"]["total_assigning"] == 335
    assert parsed["72209"]["services"][0]["service_id"] == "SGN-BIKE"
    assert parsed["74726"]["top_gainer"]["owner"] == "KA_Ecommerce"
    assert parsed["74726"]["top_loser"]["owner"] == "KA_F&B"
    assert parsed["72094"]["latest"]["today"] == 10420.0
    assert parsed["75591"]["latest"]["today"] == 1950.0

    report_html = rm._format_single_city_report(mock_bundle)
    assert "REALTIME OPS PULSE — SGN" in report_html
    assert "41,250" in report_html
    assert "SGN-BIKE" in report_html
    assert "KA_Ecommerce" in report_html
    assert "Quận 1" in report_html
    assert "36,627" in report_html

    print("=== MOCK 12-CARD UNIT TEST PASSED 100% ===")
    print(re.sub(r"<[^>]+>", "", report_html))


def run_live_check(city: str, type_filter: str, inspect_schema: bool) -> None:
    import realtime_metrics as rm

    print(f"Realtime transport mode: {rm.get_realtime_mode()}")
    if inspect_schema and rm._get_direct_auth_headers():
        print("\n=== METABASE CARD FILTER METADATA ===")
        for cid in rm.ALL_CARD_IDS:
            meta = rm._get_card_metadata(cid)
            tags = list((meta.get("template_tags") or {}).keys())
            params = [p.get("slug") or p.get("name") for p in (meta.get("parameters") or [])]
            print(f"  Card {cid} ({meta.get('name', '?')}): template_tags={tags} | parameters={params}")

    bundle = rm.fetch_realtime_bundle(city=city, type_filter=type_filter, force_refresh=True)
    print(f"\nFetched {len(bundle['cards'])}/{len(rm.ALL_CARD_IDS)} cards in {bundle['elapsed_ms']}ms (mode={bundle['mode']})")
    for cid in rm.ALL_CARD_IDS:
        rows = bundle["cards"].get(str(cid))
        if rows is not None:
            cols = list(rows[0].keys()) if rows else []
            print(f"  Card {cid}: {len(rows)} rows | cols={cols} | src={bundle['sources'].get(str(cid))}")
        else:
            print(f"  Card {cid}: MISSING | err={bundle['errors'].get(str(cid))}")

    print("\n=== RENDERED REPORT PREVIEW ===")
    print(re.sub(r"<[^>]+>", "", rm._format_single_city_report(bundle)))


def main() -> None:
    _load_env()
    parser = argparse.ArgumentParser(description="Verify @DMAIChat_Bot 7 Realtime Metabase Cards.")
    parser.add_argument("--mock", action="store_true", help="Run offline mock test")
    parser.add_argument("--city", default="SGN", help="City filter (SGN or HAN)")
    parser.add_argument("--type", dest="type_filter", default="Included WH&GHN", help="Type filter")
    parser.add_argument("--inspect", action="store_true", help="Inspect Metabase card filter tags & columns")
    args = parser.parse_args()

    if args.mock:
        run_mock_test()
    else:
        run_live_check(args.city.upper(), args.type_filter, args.inspect)


if __name__ == "__main__":
    main()
