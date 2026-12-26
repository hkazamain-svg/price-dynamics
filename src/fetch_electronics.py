"""Fetch electronics-specific public series from BOJ API (PR01/CO) and FRED public CSV.

Zero API keys required. Outputs written to data/raw/ (excluded from git via .gitignore):
- data/raw/electronics_monthly.csv
- data/raw/electronics_tankan_quarterly.csv
- data/raw/electronics_manifest.json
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

BOJ_PR01_ELECTRONICS: dict[str, str] = {
    # Domestic CGPI: 電子部品・デバイス 類別・品目
    "PRCG20_2201520001": "el_cgpi_total",             # 電子部品・デバイス（類別）
    "PRCG20_2201530001": "el_cgpi_devices",           # 電子デバイス（小類別）
    "PRCG20_2201530002": "el_cgpi_other_parts",       # その他電子部品（小類別）
    "PRCG20_2201550001": "el_cgpi_opto",              # 光電変換素子
    "PRCG20_2201550002": "el_cgpi_diode",             # ダイオード・整流素子
    "PRCG20_2201550003": "el_cgpi_transistor",        # トランジスタ
    "PRCG20_2201550004": "el_cgpi_thermistor",        # サーミスタ
    "PRCG20_2201550005": "el_cgpi_ic",                # 集積回路
    "PRCG20_2201550006": "el_cgpi_lcd",               # 液晶パネル
    "PRCG20_2201550007": "el_cgpi_pcb",               # プリント配線板
    "PRCG20_2201550008": "el_cgpi_resistor",          # 電子機器用抵抗器
    "PRCG20_2201550009": "el_cgpi_capacitor",         # 電子機器用コンデンサ
    "PRCG20_2201550010": "el_cgpi_transformer",       # 電子機器用変成器
    "PRCG20_2201550011": "el_cgpi_converter",         # 変換部品
    "PRCG20_2201550012": "el_cgpi_connector",         # 接続部品
    "PRCG20_2201550014": "el_cgpi_control_unit",      # コントロールユニット
    "PRCG20_2201550015": "el_cgpi_magnetic",          # 磁性材部品
    "PRCG20_2201550016": "el_cgpi_crystal",           # 水晶振動子
    "PRCG20_2201550017": "el_cgpi_silicon_wafer",     # シリコンウエハ
    # Related domestic raw materials (gold, silver, aluminum rolled, glass fiber, scrap)
    "PRCG20_2201050004": "mat_cgpi_gold",             # 金地金
    "PRCG20_2201050005": "mat_cgpi_silver",           # 銀地金
    "PRCG20_2201050013": "mat_cgpi_al_rolled",        # アルミ圧延製品
    "PRCG20_2200850005": "mat_cgpi_glass_fiber",      # ガラス繊維・同製品
    # Import Price Index (JPY base)
    "PRCG20_2600830001": "el_ipi_jpy_total",          # 電子部品・デバイス（輸入・円）
    "PRCG20_2600850002": "el_ipi_jpy_discrete",       # 半導体素子（輸入・円）
    "PRCG20_2600850004": "el_ipi_jpy_mos_logic",      # モス型ロジックIC（輸入・円）
    "PRCG20_2600850005": "el_ipi_jpy_mos_memory",     # モス型メモリIC（輸入・円）
    "PRCG20_2600850006": "el_ipi_jpy_hybrid_ic",      # 混成IC（輸入・円）
    "PRCG20_2600850009": "el_ipi_jpy_pcb",            # プリント配線板（輸入・円）
    "PRCG20_2600850010": "el_ipi_jpy_capacitor",      # 電子機器用コンデンサ（輸入・円）
    # Import Price Index (Contract currency base)
    "PRCG20_2500830001": "el_ipi_fx_total",           # 電子部品・デバイス（輸入・契約通貨）
    "PRCG20_2500850002": "el_ipi_fx_discrete",        # 半導体素子（輸入・契約通貨）
    "PRCG20_2500850004": "el_ipi_fx_mos_logic",       # モス型ロジックIC（輸入・契約通貨）
    "PRCG20_2500850005": "el_ipi_fx_mos_memory",      # モス型メモリIC（輸入・契約通貨）
    "PRCG20_2500850006": "el_ipi_fx_hybrid_ic",       # 混成IC（輸入・契約通貨）
    "PRCG20_2500850009": "el_ipi_fx_pcb",             # プリント配線板（輸入・契約通貨）
    "PRCG20_2500850010": "el_ipi_fx_capacitor",       # 電子機器用コンデンサ（輸入・契約通貨）
}

BOJ_CO_ELECTRICAL: dict[str, str] = {
    # 短観 電気機械 全規模 実績
    "TK99F1150601GCQ00000": "tk_el_business_di",      # 業況判断DI
    "TK99F1150602GCQ00000": "tk_el_dom_sd_di",        # 国内需給判断DI
    "TK99F1150603GCQ00000": "tk_el_ov_sd_di",         # 海外需給判断DI
    "TK99F1150604GCQ00000": "tk_el_inventory_di",     # 製商品在庫判断DI
    "TK99F1150605GCQ00000": "tk_el_dist_inv_di",      # 流通在庫判断DI
    "TK99F1150607GCQ00000": "tk_el_capacity_di",      # 生産設備判断DI
    "TK99F1150608GCQ00000": "tk_el_employment_di",    # 雇用人員判断DI
    "TK99F1150614GCQ00000": "tk_el_output_price_di",  # 販売価格判断DI
    "TK99F1150615GCQ00000": "tk_el_input_price_di",   # 仕入価格判断DI
    # 大企業 電気機械（価格交渉力の比較用）
    "TK99F1150614GCQ01000": "tk_el_lg_output_price_di",
    "TK99F1150615GCQ01000": "tk_el_lg_input_price_di",
    "TK99F1150602GCQ01000": "tk_el_lg_dom_sd_di",
    "TK99F1150604GCQ01000": "tk_el_lg_inventory_di",
}

FRED_ELECTRONICS: dict[str, tuple[str, str]] = {
    "WPU1178": ("fred_us_ppi_elec_comp", "米国PPI 電子部品・付属品"),
    "PCU33443344": ("fred_us_ppi_semi_elec_mfg", "米国PPI 半導体・その他電子部品製造"),
    "PCU334413334413": ("fred_us_ppi_semi_dev", "米国PPI 半導体・関連デバイス製造"),
    "IPG3344S": ("fred_us_ip_semi_elec", "米国鉱工業生産 半導体・電子部品"),
    "CAPUTLG3344S": ("fred_us_caputil_semi_elec", "米国稼働率 半導体・電子部品"),
}


def fetch_boj(session: requests.Session, db: str, codes: list[str]) -> list[dict[str, Any]]:
    params = {
        "format": "json",
        "lang": "jp",
        "db": db,
        "code": ",".join(codes),
        "startDate": START_DATE,
    }
    resp = session.get(BOJ_BASE_URL, params=params, timeout=45)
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
    session.headers.update({"Accept-Encoding": "gzip", "User-Agent": "price-dynamics-research/0.3"})

    manifest: list[dict[str, Any]] = []
    monthly_dict: dict[str, pd.Series] = {}

    print(f"[BOJ PR01] Fetching {len(BOJ_PR01_ELECTRONICS)} electronics & material series...")
    pr01_rows = fetch_boj(session, "PR01", list(BOJ_PR01_ELECTRONICS.keys()))
    for row in pr01_rows:
        code = row.get("SERIES_CODE", "")
        alias = BOJ_PR01_ELECTRONICS.get(code)
        if not alias:
            continue
        dates = row.get("VALUES", {}).get("SURVEY_DATES", [])
        vals = row.get("VALUES", {}).get("VALUES", [])
        idx = pd.DatetimeIndex([pd.Timestamp(int(str(d)[:4]), int(str(d)[4:6]), 1) for d in dates])
        s = pd.Series(pd.to_numeric(vals, errors="coerce").astype("float64"), index=idx, name=alias)
        monthly_dict[alias] = s
        v = s.dropna()
        manifest.append(
            {
                "alias": alias,
                "source": "BOJ PR01",
                "code": code,
                "name_jp": row.get("NAME_OF_TIME_SERIES_J", ""),
                "start": v.index.min().strftime("%Y-%m") if not v.empty else None,
                "end": v.index.max().strftime("%Y-%m") if not v.empty else None,
                "count": int(len(v)),
            }
        )
    print(f"  -> received {len(monthly_dict)} monthly BOJ series")

    time.sleep(0.8)
    print(f"[FRED] Fetching {len(FRED_ELECTRONICS)} global semiconductor/electronics series...")
    for i, (sid, (alias, label_jp)) in enumerate(FRED_ELECTRONICS.items()):
        if i > 0:
            time.sleep(0.3)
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
        print(f"  {alias:26s} | {v.index.min():%Y-%m}..{v.index.max():%Y-%m} ({len(v):3d}m)")

    df_m = pd.DataFrame(monthly_dict).sort_index()
    df_m.index.name = "date"
    df_m.to_csv(RAW_DIR / "electronics_monthly.csv", date_format="%Y-%m")

    time.sleep(1.0)
    print(f"[BOJ CO] Fetching {len(BOJ_CO_ELECTRICAL)} Tankan electrical machinery DIs...")
    co_rows = fetch_boj(session, "CO", list(BOJ_CO_ELECTRICAL.keys()))
    q_dict: dict[str, pd.Series] = {}
    for row in co_rows:
        code = row.get("SERIES_CODE", "")
        alias = BOJ_CO_ELECTRICAL.get(code)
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
                "source": "BOJ CO (Tankan)",
                "code": code,
                "name_jp": row.get("NAME_OF_TIME_SERIES_J", ""),
                "start": v.index.min().strftime("%Y-%m") if not v.empty else None,
                "end": v.index.max().strftime("%Y-%m") if not v.empty else None,
                "count": int(len(v)),
            }
        )
    df_q = pd.DataFrame(q_dict).sort_index()
    df_q.index.name = "date"
    df_q.to_csv(RAW_DIR / "electronics_tankan_quarterly.csv", date_format="%Y-%m")

    (RAW_DIR / "electronics_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nSaved data/raw/electronics_monthly.csv ({df_m.shape[0]}m x {df_m.shape[1]} cols)")
    print(f"Saved data/raw/electronics_tankan_quarterly.csv ({df_q.shape[0]}q x {df_q.shape[1]} cols)")


if __name__ == "__main__":
    main()
