"""Explore and fetch detailed e-Stat REST API 3.0 tables using ESTAT_APP_ID.

Target official surveys (exact statsCode values verified on e-Stat):
- 00550200: 経済産業省生産動態統計調査 (METI Current Survey of Production: electronic components, semiconductors, chemicals, etc.)
- 00350300: 普通貿易統計 (MOF Trade Statistics of Japan: trade index / commodity values & quantities)
- 00450071: 毎月勤労統計調査 (Monthly Labour Survey: manufacturing-only wages & hours)

Usage:
  export ESTAT_APP_ID="<your_free_estat_app_id>"
  python src/fetch_estat_detailed.py --discover   # list candidate table IDs & titles (safe metadata only)

Security:
  NEVER commit ESTAT_APP_ID to git. Provide it via environment variable or local .env file.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

import requests

API_BASE = "https://api.e-stat.go.jp/rest/3.0/app/json"
OUT_DIR = Path("data/raw/estat_detailed")
CATALOG_OUT = Path("data/processed/estat_detailed_tables.json")

TARGET_SURVEYS: dict[str, list[str]] = {
    "00550200": ["電子部品", "集積回路", "半導体", "コンデンサ", "プリント配線"],
    "00350300": ["貿易指数", "概況品", "電子部品", "半導体"],
    "00450071": ["製造業", "現金給与", "長期時系列"],
}


def get_app_id() -> str:
    app_id = os.environ.get("ESTAT_APP_ID", "").strip()
    if not app_id:
        raise RuntimeError(
            "ESTAT_APP_ID is not set in the environment. "
            "Register a free appId at https://www.e-stat.go.jp/api/ and export ESTAT_APP_ID."
        )
    return app_id


def search_tables(
    session: requests.Session,
    app_id: str,
    stats_code: str,
    keyword: str,
    limit: int = 30,
) -> list[dict[str, Any]]:
    params = {
        "appId": app_id,
        "lang": "J",
        "statsCode": stats_code,
        "searchWord": keyword,
        "surveyYears": "202001-202612",
        "limit": limit,
    }
    resp = session.get(f"{API_BASE}/getStatsList", params=params, timeout=30)
    resp.raise_for_status()
    payload = resp.json()
    status = payload.get("GET_STATS_LIST", {}).get("RESULT", {}).get("STATUS")
    if status != 0:
        msg = payload.get("GET_STATS_LIST", {}).get("RESULT", {}).get("ERROR_MSG", "")
        print(f"  [WARN] {stats_code} / {keyword}: status={status} {msg}")
        return []

    tables = (
        payload.get("GET_STATS_LIST", {})
        .get("DATALIST_INF", {})
        .get("TABLE_INF", [])
    )
    if isinstance(tables, dict):
        tables = [tables]

    results: list[dict[str, Any]] = []
    for t in tables:
        title = t.get("TITLE", {})
        if isinstance(title, dict):
            title = title.get("$", "")
        stat_name = t.get("STAT_NAME", {})
        if isinstance(stat_name, dict):
            stat_name = stat_name.get("$", "")
        results.append(
            {
                "id": t.get("@id", ""),
                "stats_code": stats_code,
                "stat_name": stat_name,
                "keyword": keyword,
                "title": str(title),
                "cycle": t.get("CYCLE", ""),
                "survey_date": t.get("SURVEY_DATE", ""),
                "open_date": t.get("OPEN_DATE", ""),
                "updated_date": t.get("UPDATED_DATE", ""),
                "overall_total_number": t.get("OVERALL_TOTAL_NUMBER", ""),
            }
        )
    return results


def discover_all(session: requests.Session, app_id: str) -> dict[str, Any]:
    discovered: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for stats_code, keywords in TARGET_SURVEYS.items():
        print(f"\n[e-Stat] Searching statsCode={stats_code} ...")
        for kw in keywords:
            rows = search_tables(session, app_id, stats_code, kw, limit=20)
            added = 0
            for r in rows:
                tid = r["id"]
                if tid and tid not in seen_ids:
                    seen_ids.add(tid)
                    discovered.append(r)
                    added += 1
            print(f"  keyword='{kw}': {len(rows)} hits ({added} new)")

    summary = {
        "total_tables_discovered": len(discovered),
        "by_stats_code": {
            sc: sum(1 for r in discovered if r["stats_code"] == sc)
            for sc in TARGET_SURVEYS
        },
        "tables": discovered,
    }
    CATALOG_OUT.parent.mkdir(parents=True, exist_ok=True)
    CATALOG_OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {CATALOG_OUT} ({len(discovered)} unique candidate tables)")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="e-Stat REST API 3.0 discovery & fetch helper")
    parser.add_argument("--discover", action="store_true", help="Discover candidate statsDataId tables")
    args = parser.parse_args()

    app_id = get_app_id()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({"User-Agent": "price-dynamics-research/0.5"})

    if args.discover or True:
        discover_all(session, app_id)


if __name__ == "__main__":
    main()
