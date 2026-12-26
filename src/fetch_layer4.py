"""Fetch Layer 4 supply-chain pressure, export-pricing gap (BOJ EPI), and bilateral trade price proxies.

Zero API keys required:
- NY Fed Global Supply Chain Pressure Index (GSCPI, 1998-01 to latest)
- BOJ PR01 Export Price Index (EPI, JPY & contract currency) for electronic components
- FRED US Import Price Index from Japan: Computer & Electronic Products (COJPNZ334) + WPU117
- e-Stat Dashboard: Manufacturing Production Capacity Index (2020=100)

Outputs under data/raw/ (excluded from git via .gitignore):
- data/raw/layer4_monthly.csv
- data/raw/layer4_manifest.json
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
import xlrd

RAW_DIR = Path("data/raw")
CACHE_DIR = Path("data/cache")

GSCPI_URL = "https://www.newyorkfed.org/medialibrary/research/interactives/gscpi/downloads/gscpi_data.xls"
GSCPI_CACHE = CACHE_DIR / "gscpi_data.xls"
BOJ_BASE_URL = "https://www.stat-search.boj.or.jp/api/v1/getDataCode"
FRED_BASE_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
ESTAT_BASE_URL = "https://dashboard.e-stat.go.jp/api/1.0/Json/getData"

BOJ_EPI_ELECTRONICS: dict[str, str] = {
    # Export Price Index (JPY base)
    "PRCG20_2400550008": "el_epi_jpy_pcb",
    "PRCG20_2400550009": "el_epi_jpy_resistor",
    "PRCG20_2400550010": "el_epi_jpy_capacitor",
    "PRCG20_2400550015": "el_epi_jpy_crystal",
    "PRCG20_2400550016": "el_epi_jpy_silicon_wafer",
    "PRCG20_2400550004": "el_epi_jpy_hybrid_ic",
    "PRCG20_2400550005": "el_epi_jpy_mos_logic",
    "PRCG20_2400550006": "el_epi_jpy_mos_memory",
    # Export Price Index (Contract currency base)
    "PRCG20_2300550008": "el_epi_fx_pcb",
    "PRCG20_2300550009": "el_epi_fx_resistor",
    "PRCG20_2300550010": "el_epi_fx_capacitor",
    "PRCG20_2300550015": "el_epi_fx_crystal",
    "PRCG20_2300550016": "el_epi_fx_silicon_wafer",
    "PRCG20_2300550004": "el_epi_fx_hybrid_ic",
    "PRCG20_2300550005": "el_epi_fx_mos_logic",
    "PRCG20_2300550006": "el_epi_fx_mos_memory",
}

FRED_EXTRA: dict[str, tuple[str, str]] = {
    "COJPNZ334": ("fred_us_imp_px_jp_elec", "米国輸入物価（日本産コンピュータ・電子製品）"),
    "WPU117": ("fred_us_ppi_electrical_mach", "米国PPI 電気機械・機器"),
}


def fetch_gscpi() -> pd.Series:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if not (GSCPI_CACHE.exists() and GSCPI_CACHE.stat().st_size > 50_000):
        print("[NY Fed] Downloading GSCPI...")
        subprocess.run(["curl", "-sS", "-L", "-f", "--max-time", "30", GSCPI_URL, "-o", str(GSCPI_CACHE)], check=True)
    else:
        print(f"[NY Fed] Using cached {GSCPI_CACHE}")

    wb = xlrd.open_workbook(str(GSCPI_CACHE))
    sh = wb.sheet_by_name("GSCPI Monthly Data")
    dates: list[pd.Timestamp] = []
    vals: list[float] = []
    for r in range(5, sh.nrows):
        raw_d = str(sh.cell_value(r, 0)).strip()
        raw_v = sh.cell_value(r, 1)
        if not raw_d or raw_v == "":
            continue
        dt = pd.to_datetime(raw_d, errors="coerce")
        if pd.isna(dt):
            continue
        dates.append(dt.to_period("M").to_timestamp())
        vals.append(float(raw_v))
    s = pd.Series(vals, index=pd.DatetimeIndex(dates, name="date"), name="nyfed_gscpi").sort_index()
    return s


def fetch_boj_epi(session: requests.Session) -> tuple[dict[str, pd.Series], list[dict[str, Any]]]:
    params = {
        "format": "json",
        "lang": "jp",
        "db": "PR01",
        "code": ",".join(BOJ_EPI_ELECTRONICS.keys()),
        "startDate": "199001",
    }
    resp = session.get(BOJ_BASE_URL, params=params, timeout=45)
    resp.raise_for_status()
    payload = resp.json()
    if payload.get("STATUS") != 200:
        raise RuntimeError(f"BOJ API error: {payload.get('MESSAGE')}")

    out: dict[str, pd.Series] = {}
    manifest: list[dict[str, Any]] = []
    for row in payload.get("RESULTSET", []):
        code = row.get("SERIES_CODE", "")
        alias = BOJ_EPI_ELECTRONICS.get(code)
        if not alias:
            continue
        dates = row.get("VALUES", {}).get("SURVEY_DATES", [])
        vals = row.get("VALUES", {}).get("VALUES", [])
        idx = pd.DatetimeIndex([pd.Timestamp(int(str(d)[:4]), int(str(d)[4:6]), 1) for d in dates])
        s = pd.Series(pd.to_numeric(vals, errors="coerce").astype("float64"), index=idx, name=alias)
        out[alias] = s
        v = s.dropna()
        manifest.append(
            {
                "alias": alias,
                "source": "BOJ PR01 (EPI)",
                "code": code,
                "name_jp": row.get("NAME_OF_TIME_SERIES_J", ""),
                "start": v.index.min().strftime("%Y-%m") if not v.empty else None,
                "end": v.index.max().strftime("%Y-%m") if not v.empty else None,
                "count": int(len(v)),
            }
        )
    return out, manifest


def fetch_fred(sid: str) -> pd.Series:
    url = f"{FRED_BASE_URL}?id={sid}&cosd=1990-01-01"
    proc = subprocess.run(["curl", "-sS", "-f", "--max-time", "25", url], capture_output=True, text=True, check=True)
    df = pd.read_csv(io.StringIO(proc.stdout))
    dates = pd.to_datetime(df.iloc[:, 0], errors="coerce")
    vals = pd.to_numeric(df.iloc[:, 1], errors="coerce")
    s = pd.Series(vals.values, index=dates).dropna().resample("MS").mean()
    s.index.name = "date"
    return s


def fetch_estat_capacity(session: requests.Session) -> pd.Series:
    params = {
        "Lang": "JP",
        "IndicatorCode": "0502070305000090010",  # 製造工業生産能力指数 2020=100
        "RegionCode": "00000",
        "Cycle": "1",
        "TimeFrom": "19900100",
    }
    resp = session.get(ESTAT_BASE_URL, params=params, timeout=30)
    resp.raise_for_status()
    objs = (
        resp.json()
        .get("GET_STATS", {})
        .get("STATISTICAL_DATA", {})
        .get("DATA_INF", {})
        .get("DATA_OBJ", [])
    )
    rows: dict[pd.Timestamp, float] = {}
    for o in objs:
        vn = o.get("VALUE", {})
        t = str(vn.get("@time", ""))
        if len(t) >= 6 and t[:6].isdigit():
            try:
                rows[pd.Timestamp(int(t[:4]), int(t[4:6]), 1)] = float(vn.get("$"))
            except (TypeError, ValueError):
                pass
    s = pd.Series(rows, dtype="float64", name="iip_capacity_2020").sort_index()
    s.index.name = "date"
    return s


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({"Accept-Encoding": "gzip", "User-Agent": "price-dynamics-research/0.4"})

    series_dict: dict[str, pd.Series] = {}
    manifest: list[dict[str, Any]] = []

    gscpi = fetch_gscpi()
    series_dict["nyfed_gscpi"] = gscpi
    manifest.append(
        {
            "alias": "nyfed_gscpi",
            "source": "NY Fed",
            "code": "GSCPI",
            "name_jp": "NY連銀 グローバル・サプライチェーン圧力指数（σ）",
            "start": gscpi.index.min().strftime("%Y-%m"),
            "end": gscpi.index.max().strftime("%Y-%m"),
            "count": int(len(gscpi.dropna())),
        }
    )
    print(f"  nyfed_gscpi                | {gscpi.index.min():%Y-%m}..{gscpi.index.max():%Y-%m} ({len(gscpi)}m)")

    epi_dict, epi_manifest = fetch_boj_epi(session)
    series_dict.update(epi_dict)
    manifest.extend(epi_manifest)
    print(f"[BOJ EPI] received {len(epi_dict)} export price series")

    for i, (sid, (alias, label_jp)) in enumerate(FRED_EXTRA.items()):
        if i > 0:
            time.sleep(0.3)
        s = fetch_fred(sid)
        s.name = alias
        series_dict[alias] = s
        v = s.dropna()
        manifest.append(
            {
                "alias": alias,
                "source": "FRED",
                "code": sid,
                "name_jp": label_jp,
                "start": v.index.min().strftime("%Y-%m"),
                "end": v.index.max().strftime("%Y-%m"),
                "count": int(len(v)),
            }
        )
        print(f"  {alias:26s} | {v.index.min():%Y-%m}..{v.index.max():%Y-%m} ({len(v)}m)")

    cap = fetch_estat_capacity(session)
    series_dict["iip_capacity_2020"] = cap
    manifest.append(
        {
            "alias": "iip_capacity_2020",
            "source": "e-Stat Dashboard",
            "code": "0502070305000090010",
            "name_jp": "製造工業生産能力指数（2020=100）",
            "start": cap.index.min().strftime("%Y-%m"),
            "end": cap.index.max().strftime("%Y-%m"),
            "count": int(len(cap.dropna())),
        }
    )
    print(f"  iip_capacity_2020          | {cap.index.min():%Y-%m}..{cap.index.max():%Y-%m} ({len(cap)}m)")

    df = pd.DataFrame(series_dict).sort_index()
    df.index.name = "date"
    df.to_csv(RAW_DIR / "layer4_monthly.csv", date_format="%Y-%m")
    (RAW_DIR / "layer4_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nSaved data/raw/layer4_monthly.csv ({df.shape[0]}m x {df.shape[1]} cols)")


if __name__ == "__main__":
    main()
