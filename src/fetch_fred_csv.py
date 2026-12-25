"""Fetch global macro, US PPI/CPI, FX, rates, and industrial series from FRED public CSV endpoint.

No API key required for public fredgraph.csv downloads.
Note: For higher-volume or official API access, set FRED_API_KEY in .env (never commit it).
Attribution: Federal Reserve Economic Data (FRED), Federal Reserve Bank of St. Louis.
Raw outputs are written under data/raw/ (excluded from git via .gitignore).
"""

from __future__ import annotations

import io
import json
import time
from pathlib import Path
from typing import Any

import pandas as pd

BASE_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
RAW_DIR = Path("data/raw")
START_DATE = "1990-01-01"

# FRED series ID -> (alias, label_jp, unit_hint, native_freq)
FRED_CATALOG: dict[str, tuple[str, str, str, str]] = {
    # Energy & FX (daily -> monthly mean)
    "DCOILWTICO": ("fred_wti_daily_mavg", "WTI原油スポット（月平均）", "USD/bbl", "DAILY"),
    "DCOILBRENTEU": ("fred_brent_daily_mavg", "ブレント原油スポット（月平均）", "USD/bbl", "DAILY"),
    "DHHNGSP": ("fred_henryhub_daily_mavg", "ヘンリーハブ天然ガス（月平均）", "USD/mmbtu", "DAILY"),
    "DTWEXBGS": ("fred_usd_broad_idx", "米ドル実効指数（Broad・月平均）", "2006=100", "DAILY"),
    "DEXJPUS": ("fred_usd_jpy_daily_mavg", "ドル円（NY市場・月平均）", "JPY/USD", "DAILY"),
    # Global commodity indices (IMF via FRED, monthly)
    "PALLFNFINDEXM": ("fred_imf_all_commod", "IMF国際商品指数（総合）", "2016=100", "MONTHLY"),
    "PNRGINDEXM": ("fred_imf_energy", "IMF国際商品指数（エネルギー）", "2016=100", "MONTHLY"),
    "PFOODINDEXM": ("fred_imf_food", "IMF国際商品指数（食料）", "2016=100", "MONTHLY"),
    "PMETAINDEXM": ("fred_imf_metals", "IMF国際商品指数（金属）", "2016=100", "MONTHLY"),
    "PINDUINDEXM": ("fred_imf_industrial", "IMF国際商品指数（工業原材料）", "2016=100", "MONTHLY"),
    # US producer & consumer prices (upstream global benchmark)
    "PPIACO": ("fred_us_ppi_all", "米国PPI（全商品）", "1982=100", "MONTHLY"),
    "PPIFIS": ("fred_us_ppi_final_demand", "米国PPI（最終需要）", "Nov 2009=100", "MONTHLY"),
    "CPIAUCSL": ("fred_us_cpi_all", "米国CPI（総合・季調済）", "1982-84=100", "MONTHLY"),
    "CPILFESL": ("fred_us_cpi_core", "米国CPI（コア・季調済）", "1982-84=100", "MONTHLY"),
    # US interest rates & real activity
    "GS10": ("fred_us_10y", "米国10年国債利回り", "%", "MONTHLY"),
    "GS2": ("fred_us_2y", "米国2年国債利回り", "%", "MONTHLY"),
    "FEDFUNDS": ("fred_us_fedfunds", "米国FF金利（実効）", "%", "MONTHLY"),
    "INDPRO": ("fred_us_indpro", "米国鉱工業生産指数", "2017=100", "MONTHLY"),
    "MANEMP": ("fred_us_mfg_emp", "米国製造業雇用者数", "千人", "MONTHLY"),
}


def fetch_series(sid: str) -> pd.Series:
    import subprocess

    url = f"{BASE_URL}?id={sid}&cosd={START_DATE}"
    proc = subprocess.run(
        ["curl", "-sS", "-f", "--max-time", "25", url],
        capture_output=True,
        text=True,
        check=True,
    )
    text = proc.stdout
    df = pd.read_csv(io.StringIO(text))
    if df.shape[1] < 2:
        raise ValueError(f"Unexpected CSV format for {sid}")
    date_col, val_col = df.columns[0], df.columns[1]
    dates = pd.to_datetime(df[date_col], errors="coerce")
    vals = pd.to_numeric(df[val_col], errors="coerce")
    s = pd.Series(vals.values, index=dates, name=sid).dropna()
    # Aggregate to month-start mean for both daily and monthly series
    monthly = s.resample("MS").mean()
    monthly.index.name = "date"
    return monthly


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    series_dict: dict[str, pd.Series] = {}
    manifest: list[dict[str, Any]] = []

    for i, (sid, (alias, label_jp, unit_hint, freq)) in enumerate(FRED_CATALOG.items()):
        if i > 0:
            time.sleep(0.3)
        try:
            s = fetch_series(sid)
        except Exception as exc:
            print(f"  [WARN] {alias} ({sid}) failed: {exc}")
            continue
        if s.empty:
            print(f"  [WARN] {alias} ({sid}) returned empty")
            continue

        s.name = alias
        series_dict[alias] = s
        valid = s.dropna()
        manifest.append(
            {
                "alias": alias,
                "source": "FRED (public CSV)",
                "db": "FRED",
                "code": sid,
                "frequency": f"{freq}->MONTHLY",
                "name_jp": label_jp,
                "unit_jp": unit_hint,
                "start": valid.index.min().strftime("%Y-%m"),
                "end": valid.index.max().strftime("%Y-%m"),
                "count": int(len(valid)),
            }
        )
        print(f"  {alias:26s} | {valid.index.min():%Y-%m}..{valid.index.max():%Y-%m} ({len(valid):3d}m) | {label_jp}")

    df = pd.DataFrame(series_dict).sort_index()
    df.index.name = "date"
    csv_path = RAW_DIR / "fred_monthly.csv"
    df.to_csv(csv_path, date_format="%Y-%m")
    (RAW_DIR / "fred_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nSaved {csv_path} ({df.shape[0]} months x {df.shape[1]} series)")


if __name__ == "__main__":
    main()
