"""Fetch BOJ PR01 Export Price Index (EPI) and BOJ CO Tankan sector DIs for manufacturing cross-sector study.

Sectors covered (manufacturing only, excluding food):
- 化学製品 (chemicals) / プラスチック製品 (plastics uses chemical/naphtha proxies)
- 鉄鋼 (iron_steel)
- 非鉄金属 (nonferrous)
- 金属製品 (metal_products)
- 輸送用機器 (transport_equip)

Zero API keys required. Outputs under data/raw/ (excluded from git via .gitignore).
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pandas as pd
import requests

BOJ_BASE_URL = "https://www.stat-search.boj.or.jp/api/v1/getDataCode"
RAW_DIR = Path("data/raw")
START_DATE = "199001"

BOJ_EPI_SECTORS: dict[str, str] = {
    "PRCG20_2400220001": "epi_jpy_chemicals",
    "PRCG20_2300220001": "epi_fx_chemicals",
    "PRCG20_2400320001": "epi_jpy_metals",
    "PRCG20_2300320001": "epi_fx_metals",
    "PRCG20_2400620001": "epi_jpy_transport",
    "PRCG20_2300620001": "epi_fx_transport",
}

BOJ_TANKAN_SECTORS: dict[str, str] = {
    # 化学
    "TK99F1060602GCQ00000": "tk_chem_dom_sd",
    "TK99F1060604GCQ00000": "tk_chem_inv",
    "TK99F1060614GCQ00000": "tk_chem_out_px",
    "TK99F1060615GCQ00000": "tk_chem_in_px",
    # 鉄鋼
    "TK99F1110602GCQ00000": "tk_steel_dom_sd",
    "TK99F1110604GCQ00000": "tk_steel_inv",
    "TK99F1110614GCQ00000": "tk_steel_out_px",
    "TK99F1110615GCQ00000": "tk_steel_in_px",
    # 非鉄金属
    "TK99F1120602GCQ00000": "tk_nf_dom_sd",
    "TK99F1120604GCQ00000": "tk_nf_inv",
    "TK99F1120614GCQ00000": "tk_nf_out_px",
    "TK99F1120615GCQ00000": "tk_nf_in_px",
    # 金属製品
    "TK99F1130602GCQ00000": "tk_mp_dom_sd",
    "TK99F1130604GCQ00000": "tk_mp_inv",
    "TK99F1130614GCQ00000": "tk_mp_out_px",
    "TK99F1130615GCQ00000": "tk_mp_in_px",
    # 輸送用機械
    "TK99F1160602GCQ00000": "tk_trans_dom_sd",
    "TK99F1160604GCQ00000": "tk_trans_inv",
    "TK99F1160614GCQ00000": "tk_trans_out_px",
    "TK99F1160615GCQ00000": "tk_trans_in_px",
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


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({"Accept-Encoding": "gzip", "User-Agent": "price-dynamics-research/0.6"})

    print(f"[BOJ PR01] Fetching {len(BOJ_EPI_SECTORS)} sector EPI series...")
    epi_rows = fetch_boj(session, "PR01", list(BOJ_EPI_SECTORS.keys()))
    m_dict: dict[str, pd.Series] = {}
    for row in epi_rows:
        code = row.get("SERIES_CODE", "")
        alias = BOJ_EPI_SECTORS.get(code)
        if not alias:
            continue
        dates = row.get("VALUES", {}).get("SURVEY_DATES", [])
        vals = row.get("VALUES", {}).get("VALUES", [])
        idx = pd.DatetimeIndex([pd.Timestamp(int(str(d)[:4]), int(str(d)[4:6]), 1) for d in dates])
        m_dict[alias] = pd.Series(pd.to_numeric(vals, errors="coerce").astype("float64"), index=idx, name=alias)
    df_m = pd.DataFrame(m_dict).sort_index()
    df_m.index.name = "date"
    df_m.to_csv(RAW_DIR / "sectors_epi_monthly.csv", date_format="%Y-%m")

    time.sleep(0.8)
    print(f"[BOJ CO] Fetching {len(BOJ_TANKAN_SECTORS)} sector Tankan DI series...")
    co_rows = fetch_boj(session, "CO", list(BOJ_TANKAN_SECTORS.keys()))
    q_dict: dict[str, pd.Series] = {}
    for row in co_rows:
        code = row.get("SERIES_CODE", "")
        alias = BOJ_TANKAN_SECTORS.get(code)
        if not alias:
            continue
        dates = row.get("VALUES", {}).get("SURVEY_DATES", [])
        vals = row.get("VALUES", {}).get("VALUES", [])
        idx = pd.DatetimeIndex([pd.Timestamp(int(str(d)[:4]), int(str(d)[4:6]) * 3, 1) for d in dates])
        q_dict[alias] = pd.Series(pd.to_numeric(vals, errors="coerce").astype("float64"), index=idx, name=alias)
    df_q = pd.DataFrame(q_dict).sort_index()
    df_q.index.name = "date"
    df_q.to_csv(RAW_DIR / "sectors_tankan_quarterly.csv", date_format="%Y-%m")

    print(f"Saved data/raw/sectors_epi_monthly.csv ({df_m.shape[0]}m x {df_m.shape[1]} cols)")
    print(f"Saved data/raw/sectors_tankan_quarterly.csv ({df_q.shape[0]}q x {df_q.shape[1]} cols)")


if __name__ == "__main__":
    main()
