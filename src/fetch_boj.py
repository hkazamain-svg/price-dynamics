"""Fetch monthly & quarterly price, FX, money, procurement, and Tankan series from BOJ API.

API manual: https://www.stat-search.boj.or.jp/info/api_manual.pdf
Attribution: 日本銀行 時系列統計データ検索サイト (https://www.stat-search.boj.or.jp/)
Note: Uses gzip + polite sleep between requests.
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
START_DATE_MONTHLY = "199001"
START_DATE_QUARTERLY = "199001"

# Monthly BOJ series catalog (preserves all Phase 1 aliases + adds manufacturing procurement & macro).
MONTHLY_CATALOG: dict[str, dict[str, str]] = {
    "FM08": {
        "FXERM07": "usd_jpy_avg",   # 東京市場 ドル・円 スポット 17時時点/月中平均
        "FXERM06": "usd_jpy_eom",   # 東京市場 ドル・円 スポット 17時時点/月末
    },
    "FM09": {
        "FX180110001": "neer_boj",  # 名目実効為替レート指数 (2020=100)
        "FX180110002": "reer_boj",  # 実質実効為替レート指数 (2020=100)
    },
    "MD02": {
        "MAM1YAM2M2MO": "m2_yoy",   # M2 平残前年比 (%)
        "MAM1YAM3M3MO": "m3_yoy",   # M3 平残前年比 (%)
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
        "PRCG20_2200220001": "cgpi_textiles",         # 繊維製品
        "PRCG20_2200320001": "cgpi_wood",             # 木材・木製品
        "PRCG20_2200420001": "cgpi_pulp_paper",       # パルプ・紙・同製品
        "PRCG20_2200520001": "cgpi_chemicals",        # 化学製品
        "PRCG20_2200620001": "cgpi_petroleum_coal",   # 石油・石炭製品
        "PRCG20_2200720001": "cgpi_plastics",         # プラスチック製品
        "PRCG20_2200820001": "cgpi_ceramics",         # 窯業・土石製品
        "PRCG20_2200920001": "cgpi_iron_steel",       # 鉄鋼
        "PRCG20_2201020001": "cgpi_nonferrous",       # 非鉄金属
        "PRCG20_2201120001": "cgpi_metal_products",   # 金属製品
        "PRCG20_2201320001": "cgpi_prod_machinery",   # 生産用機器
        "PRCG20_2201520001": "cgpi_electronics",      # 電子部品・デバイス
        "PRCG20_2201620001": "cgpi_electrical",       # 電気機器
        "PRCG20_2201820001": "cgpi_transport_equip",  # 輸送用機器
        "PRCG20_2202220001": "cgpi_utilities",        # 電力・都市ガス・水道
        "PRCG20_2202320001": "cgpi_scrap",            # スクラップ類
        # Key manufacturing procurement items (製造業の主要調達品目)
        "PRCG20_2200450010": "cgpi_item_corrugated",          # 段ボール
        "PRCG20_2200450014": "cgpi_item_corrugated_box",      # 段ボール箱
        "PRCG20_2200550007": "cgpi_item_ethylene",            # エチレン
        "PRCG20_2200550022": "cgpi_item_polyethylene",        # ポリエチレン
        "PRCG20_2200550042": "cgpi_item_resin_paint",         # 合成樹脂塗料
        "PRCG20_2200550044": "cgpi_item_printing_ink",        # 印刷インキ
        "PRCG20_2200650002": "cgpi_item_naphtha",             # ナフサ
        "PRCG20_2200650005": "cgpi_item_diesel",              # 軽油
        "PRCG20_2200650006": "cgpi_item_fuel_oil_a",          # A重油
        "PRCG20_2200650007": "cgpi_item_fuel_oil_bc",         # B重油・C重油
        "PRCG20_2200750005": "cgpi_item_plastic_film",        # プラスチックフィルム・シート
        "PRCG20_2200750008": "cgpi_item_plastic_elec",        # 電気機器用プラスチック製品
        "PRCG20_2200750009": "cgpi_item_plastic_transport",   # 輸送機械用プラスチック製品
        "PRCG20_2200750017": "cgpi_item_plastic_container",   # プラスチック製容器
        "PRCG20_2200950018": "cgpi_item_steel_wire",          # 普通鋼鋼線・特殊鋼鋼線
        "PRCG20_2201050003": "cgpi_item_aluminum_ingot",      # アルミニウム合金・同二次合金地金
        "PRCG20_2201050008": "cgpi_item_copper_wire",         # プラスチック被覆銅線
        "PRCG20_2201050014": "cgpi_item_cu_al_casting",       # 銅・アルミニウム鋳物
        "PRCG20_2201150010": "cgpi_item_bolts_nuts",          # ボルト・ナット
        "PRCG20_2201550005": "cgpi_item_ic",                  # 集積回路
        "PRCG20_2202250002": "cgpi_item_city_gas",            # 都市ガス
        "PRCG20_2202350003": "cgpi_item_cu_al_scrap",         # 銅・アルミニウム屑
        "PRCG20_22G2220001": "cgpi_utilities_adj_summer",     # 夏季電力料金調整後/電力・都市ガス・水道
        # Major IPI categories (輸入物価 円ベース)
        "PRCG20_2600120001": "ipi_jpy_food",          # 飲食料品・食料用農水産物
        "PRCG20_2600220001": "ipi_jpy_textiles",      # 繊維品
        "PRCG20_2600320001": "ipi_jpy_metals",        # 金属・同製品
        "PRCG20_2600420001": "ipi_jpy_wood",          # 木材・木製品・林産物
        "PRCG20_2600520001": "ipi_jpy_energy",        # 石油・石炭・天然ガス
        "PRCG20_2600620001": "ipi_jpy_chemicals",     # 化学製品
        "PRCG20_2600720001": "ipi_jpy_machinery",     # はん用・生産用・業務用機器
        "PRCG20_2600820001": "ipi_jpy_electronics",   # 電気・電子機器
        # Major IPI categories (輸入物価 契約通貨ベース)
        "PRCG20_2500120001": "ipi_fx_food",           # 飲食料品・食料用農水産物
        "PRCG20_2500220001": "ipi_fx_textiles",       # 繊維品
        "PRCG20_2500320001": "ipi_fx_metals",         # 金属・同製品
        "PRCG20_2500420001": "ipi_fx_wood",           # 木材・木製品・林産物
        "PRCG20_2500520001": "ipi_fx_energy",         # 石油・石炭・天然ガス
        "PRCG20_2500620001": "ipi_fx_chemicals",      # 化学製品
        "PRCG20_2500720001": "ipi_fx_machinery",      # はん用・生産用・業務用機器
        "PRCG20_2500820001": "ipi_fx_electronics",    # 電気・電子機器
    },
    "PR02": {
        "PRCS20_5200000000": "sppi_total",            # 企業向けサービス価格指数 総平均
        "PRCS20_4200000000": "sppi_ex_tax_total",     # 消費税を除く総平均
        "PRCS20_52B0000000": "sppi_ex_intl_trans",    # 総平均（除く国際運輸）
        "PRCS20_5200730001": "sppi_ocean_freight",    # 外航貨物輸送
        "PRCS20_5200830001": "sppi_intl_air_freight", # 国際航空貨物輸送
        "PRCS20_5200630002": "sppi_road_freight",     # 道路貨物輸送
        "PRCS20_5200920001": "sppi_warehousing",      # 倉庫・運輸附帯サービス
        "PRCS20_5202420001": "sppi_staffing",         # 職業紹介・労働者派遣サービス
        "PRCS20_5201720001": "sppi_leasing",          # リース
        "PRCS20_5201920001": "sppi_advertising",      # 広告
        "PRCS20_5202520001": "sppi_building_svc",     # 建物サービス・警備
        "PRCS20_5200420001": "sppi_real_estate_rent", # 不動産賃貸
    },
    "PR04": {
        # Final & Intermediate Demand (Stages 1 -> 4 -> Final Demand)
        "PRFI20_1I1A00000": "stage1_total",
        "PRFI20_1I1LD0000": "stage1_ex_import",
        "PRFI20_1I1GD0000": "stage1_dom_goods",
        "PRFI20_1I1GM0000": "stage1_imp_goods",
        "PRFI20_1I1G00100": "stage1_food",
        "PRFI20_1I1G00200": "stage1_energy",
        "PRFI20_1I1SD0000": "stage1_services",
        "PRFI20_1I2A00000": "stage2_total",
        "PRFI20_1I2GD0000": "stage2_dom_goods",
        "PRFI20_1I2GM0000": "stage2_imp_goods",
        "PRFI20_1I2SD0000": "stage2_services",
        "PRFI20_1I3A00000": "stage3_total",
        "PRFI20_1I3GD0000": "stage3_dom_goods",
        "PRFI20_1I3GM0000": "stage3_imp_goods",
        "PRFI20_1I3SD0000": "stage3_services",
        "PRFI20_1I4A00000": "stage4_total",
        "PRFI20_1I4GD0000": "stage4_dom_goods",
        "PRFI20_1I4GM0000": "stage4_imp_goods",
        "PRFI20_1I4SD0000": "stage4_services",
        "PRFI20_1FXA00000": "final_total",
        "PRFI20_1FXGD0000": "final_dom_goods",
        "PRFI20_1FXGD0100": "final_dom_food",
        "PRFI20_1FXGD0200": "final_dom_energy",
        "PRFI20_1FXGD0300": "final_dom_other",
        "PRFI20_1FXSD0000": "final_services",
    },
}

# Quarterly BOJ Tankan series (DI + corporate inflation expectations).
QUARTERLY_CATALOG: dict[str, dict[str, str]] = {
    "CO": {
        # 全規模・製造業（実績）
        "TK99F1000601GCQ00000": "tankan_mfg_business_di",     # 業況判断DI
        "TK99F1000602GCQ00000": "tankan_mfg_dom_sd_di",       # 国内需給判断DI
        "TK99F1000603GCQ00000": "tankan_mfg_ov_sd_di",        # 海外需給判断DI
        "TK99F1000604GCQ00000": "tankan_mfg_inventory_di",    # 製商品在庫水準判断DI
        "TK99F1000605GCQ00000": "tankan_mfg_dist_inv_di",     # 製商品流通在庫水準判断DI
        "TK99F1000607GCQ00000": "tankan_mfg_capacity_di",     # 生産・営業用設備判断DI
        "TK99F1000608GCQ00000": "tankan_mfg_employment_di",   # 雇用人員判断DI
        "TK99F1000614GCQ00000": "tankan_mfg_output_price_di", # 販売価格判断DI
        "TK99F1000615GCQ00000": "tankan_mfg_input_price_di",  # 仕入価格判断DI
        # 全規模・製造業（先行き予測）
        "TK99F1000614GCQ10000": "tankan_mfg_output_price_di_fcst",
        "TK99F1000615GCQ10000": "tankan_mfg_input_price_di_fcst",
        # 全規模・全産業（実績＋先行き）
        "TK99F0000614GCQ00000": "tankan_all_output_price_di",
        "TK99F0000615GCQ00000": "tankan_all_input_price_di",
        "TK99F0000608GCQ00000": "tankan_all_employment_di",
        "TK99F0000614GCQ10000": "tankan_all_output_price_di_fcst",
        "TK99F0000615GCQ10000": "tankan_all_input_price_di_fcst",
        # 企業の物価全般の見通し（全規模・全産業・平均 %）
        "TK99F0000204HCQ00000": "tankan_cpi_exp_1y",
        "TK99F0000205HCQ00000": "tankan_cpi_exp_3y",
        "TK99F0000206HCQ00000": "tankan_cpi_exp_5y",
    }
}


def fetch_db_series(
    session: requests.Session,
    db: str,
    codes: list[str],
    start_date: str,
) -> list[dict[str, Any]]:
    """Fetch requested series codes from a BOJ DB, chunking <= 80 codes and following NEXTPOSITION."""
    all_rows: list[dict[str, Any]] = []
    chunk_size = 80
    for start in range(0, len(codes), chunk_size):
        chunk = codes[start : start + chunk_size]
        next_pos: str | None = None
        while True:
            params: dict[str, Any] = {
                "format": "json",
                "lang": "jp",
                "db": db,
                "code": ",".join(chunk),
                "startDate": start_date,
            }
            if next_pos:
                params["startPosition"] = next_pos

            resp = session.get(BASE_URL, params=params, timeout=40)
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
        if start + chunk_size < len(codes):
            time.sleep(1.0)
    return all_rows


def _parse_survey_date(raw_date: Any, freq: str) -> pd.Timestamp:
    s = str(raw_date)
    year = int(s[:4])
    if freq == "QUARTERLY":
        q = int(s[4:6])
        # Map quarter end month: Q1->03, Q2->06, Q3->09, Q4->12 (standard Tankan survey month)
        month = q * 3
    else:
        month = int(s[4:6])
    return pd.Timestamp(year=year, month=month, day=1)


def to_dataframe(
    records_by_db: dict[str, list[dict[str, Any]]],
    catalog: dict[str, dict[str, str]],
    freq: str,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    series_dict: dict[str, pd.Series] = {}
    meta_list: list[dict[str, Any]] = []

    for db, rows in records_by_db.items():
        code_map = catalog[db]
        for row in rows:
            code = row.get("SERIES_CODE", "")
            alias = code_map.get(code)
            if not alias:
                continue

            dates = row.get("VALUES", {}).get("SURVEY_DATES", [])
            vals = row.get("VALUES", {}).get("VALUES", [])
            idx = pd.DatetimeIndex([_parse_survey_date(d, freq) for d in dates])
            s = pd.Series(pd.to_numeric(vals, errors="coerce").astype("float64"), index=idx, name=alias)
            series_dict[alias] = s

            valid = s.dropna()
            meta_list.append(
                {
                    "alias": alias,
                    "source": "BOJ",
                    "db": db,
                    "code": code,
                    "frequency": freq,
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
    session.headers.update({"Accept-Encoding": "gzip", "User-Agent": "price-dynamics-research/0.2"})

    # 1. Monthly series
    monthly_records: dict[str, list[dict[str, Any]]] = {}
    for i, (db, mapping) in enumerate(MONTHLY_CATALOG.items()):
        if i > 0:
            time.sleep(1.2)
        codes = list(mapping.keys())
        print(f"[BOJ monthly] Fetching {db} ({len(codes)} series)...")
        rows = fetch_db_series(session, db, codes, START_DATE_MONTHLY)
        monthly_records[db] = rows
        (RAW_DIR / f"boj_{db}.json").write_text(
            json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"  -> received {len(rows)} series")

    df_m, meta_m = to_dataframe(monthly_records, MONTHLY_CATALOG, "MONTHLY")
    df_m.to_csv(RAW_DIR / "boj_monthly.csv", date_format="%Y-%m")

    # 2. Quarterly series (Tankan)
    time.sleep(1.2)
    quarterly_records: dict[str, list[dict[str, Any]]] = {}
    for db, mapping in QUARTERLY_CATALOG.items():
        codes = list(mapping.keys())
        print(f"[BOJ quarterly] Fetching {db} ({len(codes)} series)...")
        rows = fetch_db_series(session, db, codes, START_DATE_QUARTERLY)
        quarterly_records[db] = rows
        (RAW_DIR / f"boj_{db}.json").write_text(
            json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"  -> received {len(rows)} series")

    df_q, meta_q = to_dataframe(quarterly_records, QUARTERLY_CATALOG, "QUARTERLY")
    df_q.to_csv(RAW_DIR / "boj_tankan_quarterly.csv", date_format="%Y-%m")

    meta_all = meta_m + meta_q
    (RAW_DIR / "boj_manifest.json").write_text(
        json.dumps(meta_all, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    missing = []
    for cat, df_check in [(MONTHLY_CATALOG, df_m), (QUARTERLY_CATALOG, df_q)]:
        for db, mapping in cat.items():
            for code, alias in mapping.items():
                if alias not in df_check.columns:
                    missing.append((db, code, alias))

    print(f"\nSaved data/raw/boj_monthly.csv ({df_m.shape[0]} months x {df_m.shape[1]} series)")
    print(f"Saved data/raw/boj_tankan_quarterly.csv ({df_q.shape[0]} quarters x {df_q.shape[1]} series)")
    if missing:
        print("WARNING - missing series:", missing)
    else:
        print("All BOJ catalog series fetched successfully.")


if __name__ == "__main__":
    main()
