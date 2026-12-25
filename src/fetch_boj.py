"""Fetch monthly price, FX, and supply-chain stage series from BOJ Time-Series Data Search API.

API manual: https://www.stat-search.boj.or.jp/info/api_manual.pdf
Attribution: 日本銀行 時系列統計データ検索サイト (https://www.stat-search.boj.or.jp/)
Note: This script accesses the public BOJ API politely (gzip + sleep between requests).
Raw outputs are written under data/raw/ (excluded from git via .gitignore).
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pandas as pd
import requests

BASE_URL = "https://www.stat-search.boj.or.jp/api/v1/getDataCode"
RAW_DIR = Path("data/raw")
START_DATE = "199001"

# Curated core series for Phase 1 analysis (all MONTHLY frequency per DB).
SERIES_CATALOG: dict[str, dict[str, str]] = {
    "FM08": {
        "FXERM07": "usd_jpy_avg",   # 東京市場 ドル・円 スポット 17時時点/月中平均
        "FXERM06": "usd_jpy_eom",   # 東京市場 ドル・円 スポット 17時時点/月末
    },
    "PR01": {
        # Overall indices (2020=100)
        "PRCG20_2200000000": "cgpi_total",            # 国内企業物価指数 総平均
        "PRCG20_1200000000": "cgpi_ex_tax_total",     # 消費税を除く国内企業物価指数 総平均
        "PRCG20_22G2200000": "cgpi_adj_summer_total", # 参考: 夏季電力料金調整後 総平均
        "PRCG20_2600000000": "ipi_jpy_total",         # 輸入物価指数 円ベース 総平均
        "PRCG20_2500000000": "ipi_fx_total",          # 輸入物価指数 契約通貨ベース 総平均
        "PRCG20_2400000000": "epi_jpy_total",         # 輸出物価指数 円ベース 総平均
        "PRCG20_2300000000": "epi_fx_total",          # 輸出物価指数 契約通貨ベース 総平均
        # Major CGPI categories (国内企業物価 類別)
        "PRCG20_2200120001": "cgpi_food",             # 飲食料品
        "PRCG20_2200520001": "cgpi_chemicals",        # 化学製品
        "PRCG20_2200620001": "cgpi_petroleum_coal",   # 石油・石炭製品
        "PRCG20_2200920001": "cgpi_iron_steel",       # 鉄鋼
        "PRCG20_2201020001": "cgpi_nonferrous",       # 非鉄金属
        "PRCG20_2201520001": "cgpi_electronics",      # 電子部品・デバイス
        "PRCG20_2202220001": "cgpi_utilities",        # 電力・都市ガス・水道
        # Major IPI categories (輸入物価 円ベース)
        "PRCG20_2600120001": "ipi_jpy_food",          # 飲食料品・食料用農水産物
        "PRCG20_2600320001": "ipi_jpy_metals",        # 金属・同製品
        "PRCG20_2600520001": "ipi_jpy_energy",        # 石油・石炭・天然ガス
        "PRCG20_2600620001": "ipi_jpy_chemicals",     # 化学製品
        "PRCG20_2600820001": "ipi_jpy_electronics",   # 電気・電子機器
        # Major IPI categories (輸入物価 契約通貨ベース)
        "PRCG20_2500120001": "ipi_fx_food",           # 飲食料品・食料用農水産物
        "PRCG20_2500320001": "ipi_fx_metals",         # 金属・同製品
        "PRCG20_2500520001": "ipi_fx_energy",         # 石油・石炭・天然ガス
        "PRCG20_2500620001": "ipi_fx_chemicals",      # 化学製品
        "PRCG20_2500820001": "ipi_fx_electronics",    # 電気・電子機器
    },
    "PR02": {
        "PRCS20_5200000000": "sppi_total",            # 企業向けサービス価格指数 総平均
        "PRCS20_4200000000": "sppi_ex_tax_total",     # 消費税を除く総平均
        "PRCS20_52B0000000": "sppi_ex_intl_trans",    # 総平均（除く国際運輸）
        "PRCS20_5200730001": "sppi_ocean_freight",    # 外航貨物輸送
        "PRCS20_5200830001": "sppi_intl_air_freight", # 国際航空貨物輸送
        "PRCS20_5200630002": "sppi_road_freight",     # 道路貨物輸送
    },
    "PR04": {
        # Final & Intermediate Demand (Stages 1 -> 4 -> Final Demand)
        "PRFI20_1I1A00000": "stage1_total",
        "PRFI20_1I1GD0000": "stage1_dom_goods",
        "PRFI20_1I1GM0000": "stage1_imp_goods",
        "PRFI20_1I1SD0000": "stage1_services",
        "PRFI20_1I2A00000": "stage2_total",
        "PRFI20_1I2GD0000": "stage2_dom_goods",
        "PRFI20_1I2SD0000": "stage2_services",
        "PRFI20_1I3A00000": "stage3_total",
        "PRFI20_1I3GD0000": "stage3_dom_goods",
        "PRFI20_1I3SD0000": "stage3_services",
        "PRFI20_1I4A00000": "stage4_total",
        "PRFI20_1I4GD0000": "stage4_dom_goods",
        "PRFI20_1I4SD0000": "stage4_services",
        "PRFI20_1FXA00000": "final_total",
        "PRFI20_1FXGD0000": "final_dom_goods",
        "PRFI20_1FXGD0100": "final_dom_food",
        "PRFI20_1FXGD0200": "final_dom_energy",
        "PRFI20_1FXGD0300": "final_dom_other",
        "PRFI20_1FXSD0000": "final_services",
    },
}


def fetch_db_series(
    session: requests.Session,
    db: str,
    codes: list[str],
    start_date: str = START_DATE,
) -> list[dict[str, Any]]:
    """Fetch all requested series codes from a BOJ DB, following NEXTPOSITION if needed."""
    all_rows: list[dict[str, Any]] = []
    next_pos: str | None = None

    while True:
        params: dict[str, Any] = {
            "format": "json",
            "lang": "jp",
            "db": db,
            "code": ",".join(codes),
            "startDate": start_date,
        }
        if next_pos:
            params["startPosition"] = next_pos

        resp = session.get(BASE_URL, params=params, timeout=30)
        resp.raise_for_status()
        payload = resp.json()

        status = payload.get("STATUS")
        if status != 200:
            raise RuntimeError(f"BOJ API error for {db}: {status} {payload.get('MESSAGE')}")

        all_rows.extend(payload.get("RESULTSET", []))
        next_pos = payload.get("NEXTPOSITION")
        if not next_pos:
            break
        time.sleep(1.0)

    return all_rows


def to_monthly_dataframe(records_by_db: dict[str, list[dict[str, Any]]]) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Convert BOJ API result sets into a clean YYYY-MM wide DataFrame plus metadata list."""
    series_dict: dict[str, pd.Series] = {}
    meta_list: list[dict[str, Any]] = []

    for db, rows in records_by_db.items():
        code_map = SERIES_CATALOG[db]
        for row in rows:
            code = row.get("SERIES_CODE", "")
            alias = code_map.get(code)
            if not alias:
                continue

            dates = row.get("VALUES", {}).get("SURVEY_DATES", [])
            vals = row.get("VALUES", {}).get("VALUES", [])
            idx = pd.to_datetime([f"{str(d)[:4]}-{str(d)[4:6]}-01" for d in dates])
            s = pd.Series(pd.to_numeric(vals, errors="coerce"), index=idx, name=alias)
            series_dict[alias] = s

            valid = s.dropna()
            meta_list.append(
                {
                    "alias": alias,
                    "db": db,
                    "code": code,
                    "name_jp": row.get("NAME_OF_TIME_SERIES_J", ""),
                    "unit_jp": row.get("UNIT_J", ""),
                    "last_update": row.get("LAST_UPDATE", ""),
                    "start": valid.index.min().strftime("%Y-%m") if not valid.empty else None,
                    "end": valid.index.max().strftime("%Y-%m") if not valid.empty else None,
                    "count": int(len(valid)),
                }
            )

    df = pd.DataFrame(series_dict).sort_index()
    df.index.name = "date"
    return df, meta_list


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({"Accept-Encoding": "gzip", "User-Agent": "price-dynamics-research/0.1"})

    records_by_db: dict[str, list[dict[str, Any]]] = {}
    for i, (db, mapping) in enumerate(SERIES_CATALOG.items()):
        if i > 0:
            time.sleep(1.2)
        codes = list(mapping.keys())
        print(f"Fetching {db} ({len(codes)} series)...")
        rows = fetch_db_series(session, db, codes)
        records_by_db[db] = rows
        (RAW_DIR / f"boj_{db}.json").write_text(
            json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"  -> received {len(rows)} series")

    df, meta_list = to_monthly_dataframe(records_by_db)
    csv_path = RAW_DIR / "boj_monthly.csv"
    df.to_csv(csv_path, date_format="%Y-%m")

    meta_path = RAW_DIR / "boj_manifest.json"
    meta_path.write_text(json.dumps(meta_list, ensure_ascii=False, indent=2), encoding="utf-8")

    missing = []
    for db, mapping in SERIES_CATALOG.items():
        for code, alias in mapping.items():
            if alias not in df.columns:
                missing.append((db, code, alias))

    print(f"\nSaved {csv_path} ({df.shape[0]} months x {df.shape[1]} series)")
    print(f"Date range: {df.index.min().strftime('%Y-%m')} to {df.index.max().strftime('%Y-%m')}")
    if missing:
        print("WARNING - missing series:", missing)
    else:
        print("All catalog series fetched successfully.")


if __name__ == "__main__":
    main()
