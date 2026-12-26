"""Fetch sub-item BOJ PR01 (CGPI/EPI/IPI), BOJ CO (Tankan by firm size), and FRED global steel/auto benchmarks.

Deep-dive scope:
- 鉄鋼 (Iron & Steel): Electric furnace (scrap-linked) vs Blast furnace (iron ore / coking coal long-term contract) vs Alloy/Special steel
- 輸送用機器 (Transport Equipment): Finished vehicles vs Tier-1 auto parts vs Tires/Rubber/Other transport

Zero API keys required. Outputs written to data/raw/ (excluded from git via .gitignore):
- data/raw/steel_transport_monthly.csv
- data/raw/steel_transport_tankan_quarterly.csv
- data/raw/steel_transport_manifest.json
"""

from __future__ import annotations

import io
import json
import subprocess
import time
from pathlib import Path
from typing import Any

import pandas as pd
import requests

BOJ_BASE_URL = "https://www.stat-search.boj.or.jp/api/v1/getDataCode"
FRED_BASE_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
RAW_DIR = Path("data/raw")
START_DATE = "199001"
FRED_START = "1990-01-01"

BOJ_PR01_STEEL: dict[str, str] = {
    # Domestic CGPI: 鉄鋼 主要サブ品目
    "PRCG20_2200920001": "st_cgpi_total",            # 鉄鋼（類別）
    "PRCG20_2200930001": "st_cgpi_pig_crude",        # 銑鉄・粗鋼
    "PRCG20_2200930002": "st_cgpi_rolled_all",       # 鋼材
    "PRCG20_2200930003": "st_cgpi_cast_forged",      # 鋳鍛造品
    "PRCG20_2200950002": "st_cgpi_sections",         # 形鋼（H形鋼など電炉代表）
    "PRCG20_2200950003": "st_cgpi_small_bars",       # 小形棒鋼（電炉・異形棒鋼）
    "PRCG20_2200950004": "st_cgpi_wire_rod",         # 線材
    "PRCG20_2200950005": "st_cgpi_heavy_plate",      # 厚中板（造船・建機向けヒモ付き）
    "PRCG20_2200950006": "st_cgpi_hot_coil",         # 熱延広幅帯鋼（ホットコイル）
    "PRCG20_2200950008": "st_cgpi_struct_carbon",    # 機械構造用炭素鋼（特殊鋼・自動車向け）
    "PRCG20_2200950009": "st_cgpi_struct_alloy",     # 構造用合金鋼
    "PRCG20_2200950011": "st_cgpi_carbon_pipe",      # 普通鋼鋼管
    "PRCG20_2200950013": "st_cgpi_cold_coil",        # 冷延広幅帯鋼（コールドコイル）
    "PRCG20_2200950014": "st_cgpi_electrical_sheet", # 冷延電気鋼帯（電磁鋼板：EV/変圧器）
    "PRCG20_2200950016": "st_cgpi_stainless_cold",   # ステンレス冷延鋼板
    "PRCG20_2200950019": "st_cgpi_galvanized",       # 亜鉛めっき鋼板（自動車ボデー代表）
    "PRCG20_2200950020": "st_cgpi_tinplate",         # ブリキ・クロムめっき鋼板
    "PRCG20_2200950021": "st_cgpi_forging",          # 鍛造品
    "PRCG20_2200950023": "st_cgpi_cast_iron_pipe",   # 鋳鉄管
    "PRCG20_2200950024": "st_cgpi_shear_slit",       # 鉄鋼シャースリット
    "PRCG20_2202350002": "st_cgpi_scrap",            # 鉄屑（国内）
    # Export Price Index (JPY base)
    "PRCG20_2400330001": "st_epi_jpy_total",         # 鉄鋼（輸出・円）
    "PRCG20_2400350003": "st_epi_jpy_sections",      # 形鋼（輸出・円）
    "PRCG20_2400350005": "st_epi_jpy_heavy_plate",   # 厚中板（輸出・円）
    "PRCG20_2400350006": "st_epi_jpy_hot_coil",      # 熱延広幅帯鋼（輸出・円）
    "PRCG20_2400350007": "st_epi_jpy_struct_steel",  # 構造用鋼（輸出・円）
    "PRCG20_2400350009": "st_epi_jpy_carbon_pipe",   # 普通鋼鋼管（輸出・円）
    "PRCG20_2400350012": "st_epi_jpy_cold_elec",     # 冷延電気鋼帯・広幅帯鋼（輸出・円）
    "PRCG20_2400350013": "st_epi_jpy_stainless_cold",# ステンレス冷延鋼板（輸出・円）
    "PRCG20_2400350014": "st_epi_jpy_galvanized",    # 亜鉛めっき鋼板（輸出・円）
    "PRCG20_2400350025": "st_epi_jpy_scrap",         # 鉄屑（輸出・円）
    # Export Price Index (Contract FX base) for selected items
    "PRCG20_2300330001": "st_epi_fx_total",          # 鉄鋼（輸出・契約通貨）
    "PRCG20_2300350006": "st_epi_fx_hot_coil",       # 熱延広幅帯鋼（輸出・契約通貨）
    "PRCG20_2300350014": "st_epi_fx_galvanized",     # 亜鉛めっき鋼板（輸出・契約通貨）
    "PRCG20_2300350025": "st_epi_fx_scrap",          # 鉄屑（輸出・契約通貨）
    # Import Price Index (JPY base): inputs & competing steel imports
    "PRCG20_2600330001": "st_ipi_jpy_total",         # 鉄鋼（輸入・円）
    "PRCG20_2600350024": "st_ipi_jpy_iron_ore",      # 鉄鉱石（輸入・円）
    "PRCG20_2600550008": "st_ipi_jpy_coking_coal",   # 原料炭（輸入・円）
    "PRCG20_2600350017": "st_ipi_jpy_nickel",        # ニッケル地金（輸入・円）
    "PRCG20_2600350002": "st_ipi_jpy_ferrochrome",   # フェロクロム（輸入・円）
    "PRCG20_2600350004": "st_ipi_jpy_hot_coil",      # 熱延広幅帯鋼（輸入・円）
    "PRCG20_2600350005": "st_ipi_jpy_cold_coil",     # 冷延広幅帯鋼（輸入・円）
    "PRCG20_2600350006": "st_ipi_jpy_stainless",     # ステンレス鋼板（輸入・円）
    "PRCG20_2600350007": "st_ipi_jpy_coated_sheet",  # めっき鋼板（輸入・円）
    # Import Price Index (Contract FX base): raw materials
    "PRCG20_2500350024": "st_ipi_fx_iron_ore",       # 鉄鉱石（輸入・契約通貨）
    "PRCG20_2500550008": "st_ipi_fx_coking_coal",    # 原料炭（輸入・契約通貨）
}

BOJ_PR01_TRANSPORT: dict[str, str] = {
    # Domestic CGPI: 輸送用機器・関連部材
    "PRCG20_2201820001": "tr_cgpi_total",            # 輸送用機器（類別）
    "PRCG20_2201830001": "tr_cgpi_passenger_car",    # 乗用車
    "PRCG20_2201830003": "tr_cgpi_auto_parts_all",   # 自動車部品・同附属品（小類別）
    "PRCG20_2201850002": "tr_cgpi_bus",              # バス
    "PRCG20_2201850003": "tr_cgpi_truck",            # トラック
    "PRCG20_2201850005": "tr_cgpi_motorcycle",       # 二輪自動車
    "PRCG20_2201850006": "tr_cgpi_engine_parts",     # 自動車用内燃機関部品
    "PRCG20_2201850007": "tr_cgpi_drivetrain",       # 駆動・伝導・操縦装置部品
    "PRCG20_2201850008": "tr_cgpi_susp_brake",       # 懸架・制動装置部品
    "PRCG20_2201850009": "tr_cgpi_chassis_body",     # シャシー・車体構成部品
    "PRCG20_2201850010": "tr_cgpi_car_ac",           # カーエアコン・同部品
    "PRCG20_2201850012": "tr_cgpi_rail",             # 鉄道車両
    "PRCG20_2201850013": "tr_cgpi_aircraft_parts",   # 航空機部品
    "PRCG20_2201850016": "tr_cgpi_forklift",         # フォークリフトトラック・同部品
    "PRCG20_2201950014": "tr_cgpi_auto_tire",        # 自動車タイヤ（ゴム製品類別）
    "PRCG20_2201950017": "tr_cgpi_antivib_rubber",   # 防振ゴム（自動車向け代表）
    # Export Price Index (JPY base)
    "PRCG20_2400650001": "tr_epi_jpy_passenger_car", # 乗用車（輸出・円）
    "PRCG20_2400650003": "tr_epi_jpy_truck",         # トラック（輸出・円）
    "PRCG20_2400650004": "tr_epi_jpy_motorcycle",    # 二輪自動車（輸出・円）
    "PRCG20_2400640005": "tr_epi_jpy_auto_parts_all",# 自動車部品（輸出・円）
    "PRCG20_2400650005": "tr_epi_jpy_engine",        # 自動車用内燃機関（輸出・円）
    "PRCG20_2400650006": "tr_epi_jpy_drivetrain",    # 駆動・伝導・操縦装置部品（輸出・円）
    "PRCG20_2400650007": "tr_epi_jpy_susp_brake",    # 懸架・制動装置部品（輸出・円）
    "PRCG20_2400650008": "tr_epi_jpy_chassis_body",  # シャシー・車体構成部品（輸出・円）
    "PRCG20_2400650009": "tr_epi_jpy_car_ac",        # カーエアコン部品（輸出・円）
    "PRCG20_2400650014": "tr_epi_jpy_aircraft_parts",# 航空機部品（輸出・円）
    "PRCG20_2400750017": "tr_epi_jpy_auto_tire",     # 自動車タイヤ（輸出・円）
    # Export Price Index (Contract FX base)
    "PRCG20_2300620001": "tr_epi_fx_total",          # 輸送用機器（輸出・契約通貨）
    "PRCG20_2300650001": "tr_epi_fx_passenger_car",  # 乗用車（輸出・契約通貨）
    "PRCG20_2300640005": "tr_epi_fx_auto_parts_all", # 自動車部品（輸出・契約通貨）
    # Import Price Index (JPY base)
    "PRCG20_2600950001": "tr_ipi_jpy_passenger_car", # 乗用車（輸入・円）
    "PRCG20_2600950004": "tr_ipi_jpy_auto_parts_all",# 自動車部品（輸入・円）
    "PRCG20_2601050014": "tr_ipi_jpy_auto_tire",     # 自動車タイヤ（輸入・円）
    "PRCG20_2601050028": "tr_ipi_jpy_natural_rubber",# 天然ゴム（輸入・円）
    "PRCG20_2600650006": "tr_ipi_jpy_synth_rubber",  # 合成ゴム（輸入・円）
}

BOJ_TANKAN_SIZE: dict[str, str] = {
    # 鉄鋼: 全規模(00000)・大企業(01000)・中小企業(03000)
    "TK99F1110602GCQ01000": "tk_steel_lg_dom_sd",
    "TK99F1110603GCQ00000": "tk_steel_ov_sd",
    "TK99F1110603GCQ01000": "tk_steel_lg_ov_sd",
    "TK99F1110607GCQ00000": "tk_steel_capacity",
    "TK99F1110614GCQ01000": "tk_steel_lg_out_px",
    "TK99F1110615GCQ01000": "tk_steel_lg_in_px",
    "TK99F1110602GCQ03000": "tk_steel_sm_dom_sd",
    "TK99F1110603GCQ03000": "tk_steel_sm_ov_sd",
    "TK99F1110614GCQ03000": "tk_steel_sm_out_px",
    "TK99F1110615GCQ03000": "tk_steel_sm_in_px",
    # 輸送用機械: 全規模(00000)・大企業(01000)・中小企業(03000)
    "TK99F1160602GCQ01000": "tk_trans_lg_dom_sd",
    "TK99F1160603GCQ00000": "tk_trans_ov_sd",
    "TK99F1160603GCQ01000": "tk_trans_lg_ov_sd",
    "TK99F1160607GCQ00000": "tk_trans_capacity",
    "TK99F1160614GCQ01000": "tk_trans_lg_out_px",
    "TK99F1160615GCQ01000": "tk_trans_lg_in_px",
    "TK99F1160602GCQ03000": "tk_trans_sm_dom_sd",
    "TK99F1160603GCQ03000": "tk_trans_sm_ov_sd",
    "TK99F1160614GCQ03000": "tk_trans_sm_out_px",
    "TK99F1160615GCQ03000": "tk_trans_sm_in_px",
}

FRED_SERIES: dict[str, tuple[str, str]] = {
    "WPU1017": ("fred_us_ppi_steel_mill", "米国PPI 鉄鋼ミル製品"),
    "WPU1012": ("fred_us_ppi_steel_scrap", "米国PPI 鉄屑"),
    "WPU1411": ("fred_us_ppi_motor_vehicles", "米国PPI 自動車（完成車）"),
    "WPU1412": ("fred_us_ppi_auto_parts", "米国PPI 自動車部品"),
    "IPG3361T3S": ("fred_us_ip_motor_vehicles", "米国鉱工業生産 自動車・同部品"),
}


def fetch_boj(session: requests.Session, db: str, codes: list[str]) -> list[dict[str, Any]]:
    params = {
        "format": "json",
        "lang": "jp",
        "db": db,
        "code": ",".join(codes),
        "startDate": START_DATE,
    }
    resp = session.get(BOJ_BASE_URL, params=params, timeout=60)
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("STATUS") != 200:
        raise RuntimeError(f"BOJ API error {db}: {payload.get('MESSAGE')}")
    return payload.get("RESULTSET", [])


def fetch_fred(sid: str) -> pd.Series:
    url = f"{FRED_BASE_URL}?id={sid}&cosd={FRED_START}"
    proc = subprocess.run(["curl", "-sS", "-f", "--max-time", "25", url], capture_output=True, text=True, check=True)
    df = pd.read_csv(io.StringIO(proc.stdout))
    dates = pd.to_datetime(df.iloc[:, 0], errors="coerce")
    vals = pd.to_numeric(df.iloc[:, 1], errors="coerce")
    s = pd.Series(vals.values, index=dates).dropna().resample("MS").mean()
    s.index.name = "date"
    return s


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({"Accept-Encoding": "gzip", "User-Agent": "price-dynamics-research/0.7"})

    manifest: list[dict[str, Any]] = []
    monthly_dict: dict[str, pd.Series] = {}

    for group_name, mapping in [("BOJ PR01 Steel", BOJ_PR01_STEEL), ("BOJ PR01 Transport", BOJ_PR01_TRANSPORT)]:
        print(f"[{group_name}] Fetching {len(mapping)} series...")
        rows = fetch_boj(session, "PR01", list(mapping.keys()))
        got = 0
        for row in rows:
            code = row.get("SERIES_CODE", "")
            alias = mapping.get(code)
            if not alias:
                continue
            dates = row.get("VALUES", {}).get("SURVEY_DATES", [])
            vals = row.get("VALUES", {}).get("VALUES", [])
            idx = pd.DatetimeIndex([pd.Timestamp(int(str(d)[:4]), int(str(d)[4:6]), 1) for d in dates])
            s = pd.Series(pd.to_numeric(vals, errors="coerce").astype("float64"), index=idx, name=alias)
            monthly_dict[alias] = s
            got += 1
            v = s.dropna()
            manifest.append(
                {
                    "alias": alias,
                    "source": group_name,
                    "code": code,
                    "name_jp": row.get("NAME_OF_TIME_SERIES_J", ""),
                    "start": v.index.min().strftime("%Y-%m") if not v.empty else None,
                    "end": v.index.max().strftime("%Y-%m") if not v.empty else None,
                    "count": int(len(v)),
                }
            )
        print(f"  -> received {got}/{len(mapping)}")
        time.sleep(0.8)

    print(f"[FRED] Fetching {len(FRED_SERIES)} global steel/auto benchmarks...")
    for i, (sid, (alias, label_jp)) in enumerate(FRED_SERIES.items()):
        if i > 0:
            time.sleep(0.3)
        try:
            s = fetch_fred(sid)
            s.name = alias
            monthly_dict[alias] = s
            v = s.dropna()
            manifest.append(
                {
                    "alias": alias,
                    "source": "FRED",
                    "code": sid,
                    "name_jp": label_jp,
                    "start": v.index.min().strftime("%Y-%m") if not v.empty else None,
                    "end": v.index.max().strftime("%Y-%m") if not v.empty else None,
                    "count": int(len(v)),
                }
            )
            print(f"  {alias:28s} | {v.index.min():%Y-%m}..{v.index.max():%Y-%m} ({len(v):3d}m)")
        except Exception as exc:
            print(f"  WARNING: failed to fetch {sid}: {exc}")

    df_m = pd.DataFrame(monthly_dict).sort_index()
    df_m.index.name = "date"
    df_m.to_csv(RAW_DIR / "steel_transport_monthly.csv", date_format="%Y-%m")

    time.sleep(0.8)
    print(f"[BOJ CO] Fetching {len(BOJ_TANKAN_SIZE)} size-split Tankan DI series...")
    co_rows = fetch_boj(session, "CO", list(BOJ_TANKAN_SIZE.keys()))
    q_dict: dict[str, pd.Series] = {}
    for row in co_rows:
        code = row.get("SERIES_CODE", "")
        alias = BOJ_TANKAN_SIZE.get(code)
        if not alias:
            continue
        dates = row.get("VALUES", {}).get("SURVEY_DATES", [])
        vals = row.get("VALUES", {}).get("VALUES", [])
        idx = pd.DatetimeIndex([pd.Timestamp(int(str(d)[:4]), int(str(d)[4:6]) * 3, 1) for d in dates])
        s = pd.Series(pd.to_numeric(vals, errors="coerce").astype("float64"), index=idx, name=alias)
        q_dict[alias] = s
        v = s.dropna()
        manifest.append(
            {
                "alias": alias,
                "source": "BOJ CO",
                "code": code,
                "name_jp": row.get("NAME_OF_TIME_SERIES_J", ""),
                "start": v.index.min().strftime("%Y-%m") if not v.empty else None,
                "end": v.index.max().strftime("%Y-%m") if not v.empty else None,
                "count": int(len(v)),
            }
        )
    df_q = pd.DataFrame(q_dict).sort_index()
    df_q.index.name = "date"
    df_q.to_csv(RAW_DIR / "steel_transport_tankan_quarterly.csv", date_format="%Y-%m")

    with open(RAW_DIR / "steel_transport_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"Saved data/raw/steel_transport_monthly.csv ({df_m.shape[0]}m x {df_m.shape[1]} cols)")
    print(f"Saved data/raw/steel_transport_tankan_quarterly.csv ({df_q.shape[0]}q x {df_q.shape[1]} cols)")


if __name__ == "__main__":
    main()
