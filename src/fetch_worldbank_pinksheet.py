"""Fetch and parse World Bank Commodity Price Data ('The Pink Sheet', Monthly).

No API key required. Uses CC BY 4.0 public data from the World Bank Prospects Group.
Source page: https://www.worldbank.org/en/research/commodity-markets
Raw outputs are written under data/raw/ and data/cache/ (excluded from git via .gitignore).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd
import requests

SOURCE_PAGE = "https://www.worldbank.org/en/research/commodity-markets"
FALLBACK_XLSX_URL = (
    "https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/"
    "related/CMO-Historical-Data-Monthly.xlsx"
)
CACHE_XLSX = Path("data/cache/wb_pink_sheet.xlsx")
RAW_DIR = Path("data/raw")
START_DATE = "1990-01"

# Exact column header prefix -> (alias, label_jp)
PRICE_SERIES_MAP: dict[str, tuple[str, str]] = {
    "Crude oil, average": ("wb_crude_avg", "原油（平均・USD/bbl）"),
    "Crude oil, Brent": ("wb_crude_brent", "原油（ブレント・USD/bbl）"),
    "Crude oil, Dubai": ("wb_crude_dubai", "原油（ドバイ・USD/bbl）"),
    "Crude oil, WTI": ("wb_crude_wti", "原油（WTI・USD/bbl）"),
    "Coal, Australian": ("wb_coal_aus", "石炭（豪州・USD/mt）"),
    "Natural gas, US": ("wb_ng_us", "天然ガス（米国・USD/mmbtu）"),
    "Natural gas, Europe": ("wb_ng_eu", "天然ガス（欧州・USD/mmbtu）"),
    "Liquefied natural gas, Japan": ("wb_lng_jp", "LNG（日本輸入・USD/mmbtu）"),
    "Natural gas index": ("wb_ng_idx", "天然ガス指数（2010=100）"),
    # Metals & industrial inputs
    "Aluminum": ("wb_aluminum", "アルミニウム（USD/mt）"),
    "Iron ore, cfr spot": ("wb_iron_ore", "鉄鉱石（CFRスポット・USD/dmtu）"),
    "Copper": ("wb_copper", "銅（USD/mt）"),
    "Lead": ("wb_lead", "鉛（USD/mt）"),
    "Tin": ("wb_tin", "すず（USD/mt）"),
    "Nickel": ("wb_nickel", "ニッケル（USD/mt）"),
    "Zinc": ("wb_zinc", "亜鉛（USD/mt）"),
    "Gold": ("wb_gold", "金（USD/troy oz）"),
    "Silver": ("wb_silver", "銀（USD/troy oz）"),
    "Platinum": ("wb_platinum", "プラチナ（USD/troy oz）"),
    # Rubber, timber, cotton, fertilizers
    "Rubber, TSR20": ("wb_rubber_tsr20", "天然ゴム TSR20（USD/kg）"),
    "Rubber, RSS3": ("wb_rubber_rss3", "天然ゴム RSS3（USD/kg）"),
    "Sawnwood, Malaysian": ("wb_sawnwood_my", "製材・マレーシア（USD/m3）"),
    "Plywood": ("wb_plywood", "合板（cents/sheet）"),
    "Cotton, A Index": ("wb_cotton", "綿花（USD/kg）"),
    "Urea": ("wb_urea", "尿素・化学肥料（USD/mt）"),
    "DAP": ("wb_dap", "リン酸二アンモニウム（USD/mt）"),
    # Key grains & food raw materials
    "Wheat, US HRW": ("wb_wheat_hrw", "小麦・米国HRW（USD/mt）"),
    "Maize": ("wb_maize", "トウモロコシ（USD/mt）"),
    "Soybeans": ("wb_soybeans", "大豆（USD/mt）"),
    "Palm oil": ("wb_palm_oil", "パーム油（USD/mt）"),
    "Sugar, world": ("wb_sugar_world", "砂糖・国際（USD/kg）"),
    "Coffee, Arabica": ("wb_coffee_arabica", "コーヒー・アラビカ（USD/kg）"),
    "Cocoa": ("wb_cocoa", "カカオ（USD/kg）"),
    "Rice, Thai 5%": ("wb_rice_thai5", "コメ・タイ5%（USD/mt）"),
}


def discover_xlsx_url(session: requests.Session) -> str:
    """Auto-discover the latest Monthly Pink Sheet XLSX URL from the World Bank page."""
    try:
        resp = session.get(SOURCE_PAGE, timeout=20)
        resp.raise_for_status()
        matches = re.findall(
            r"https://thedocs\.worldbank\.org/[^\"'>\s]+CMO-Historical-Data-Monthly\.xlsx",
            resp.text,
        )
        if matches:
            return matches[0]
    except Exception as exc:
        print(f"  [WARN] Auto-discovery failed ({exc}); using fallback URL.")
    return FALLBACK_XLSX_URL


def download_xlsx(session: requests.Session, url: str) -> Path:
    CACHE_XLSX.parent.mkdir(parents=True, exist_ok=True)
    print(f"[World Bank] Downloading {url} ...")
    resp = session.get(url, timeout=60)
    resp.raise_for_status()
    CACHE_XLSX.write_bytes(resp.content)
    print(f"  -> saved {CACHE_XLSX} ({len(resp.content) / 1024:.1f} KB)")
    return CACHE_XLSX


def _clean_num(val: Any) -> float:
    if val is None:
        return float("nan")
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if s in ("", "…", "...", "..", "—", "-", "n.a."):
        return float("nan")
    try:
        return float(s)
    except ValueError:
        return float("nan")


def _parse_wb_month(raw: Any) -> pd.Timestamp | None:
    if raw is None:
        return None
    s = str(raw).strip()
    m = re.match(r"^(\d{4})M(\d{2})$", s)
    if not m:
        return None
    return pd.Timestamp(year=int(m.group(1)), month=int(m.group(2)), day=1)


def parse_monthly_prices(xlsx_path: Path) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    ws = wb["Monthly Prices"]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()

    headers = [str(x).strip() if x is not None else "" for x in rows[4]]
    units = [str(x).strip() if x is not None else "" for x in rows[5]]

    # Match target columns by exact or prefix match (to tolerate trailing '**' markers)
    col_matches: list[tuple[int, str, str, str]] = []
    for raw_key, (alias, label_jp) in PRICE_SERIES_MAP.items():
        for idx, h in enumerate(headers):
            h_norm = re.sub(r"\s+\*{1,2}$", "", h).strip()
            if h_norm == raw_key:
                col_matches.append((idx, alias, label_jp, units[idx] if idx < len(units) else ""))
                break

    dates: list[pd.Timestamp] = []
    data: dict[str, list[float]] = {alias: [] for _, alias, _, _ in col_matches}
    for row in rows[6:]:
        dt = _parse_wb_month(row[0] if row else None)
        if dt is None:
            continue
        if dt < pd.Timestamp(f"{START_DATE}-01"):
            continue
        dates.append(dt)
        for idx, alias, _, _ in col_matches:
            val = row[idx] if idx < len(row) else None
            data[alias].append(_clean_num(val))

    df = pd.DataFrame(data, index=pd.DatetimeIndex(dates, name="date")).sort_index()
    manifest: list[dict[str, Any]] = []
    for _, alias, label_jp, unit in col_matches:
        s = df[alias].dropna()
        manifest.append(
            {
                "alias": alias,
                "source": "World Bank Pink Sheet",
                "db": "CMO-Historical-Data-Monthly",
                "code": alias,
                "frequency": "MONTHLY",
                "name_jp": label_jp,
                "unit_jp": unit,
                "start": s.index.min().strftime("%Y-%m") if not s.empty else None,
                "end": s.index.max().strftime("%Y-%m") if not s.empty else None,
                "count": int(len(s)),
            }
        )
    return df, manifest


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({"User-Agent": "price-dynamics-research/0.2"})

    if CACHE_XLSX.exists() and CACHE_XLSX.stat().st_size > 100_000:
        print(f"[World Bank] Using cached {CACHE_XLSX} ({CACHE_XLSX.stat().st_size / 1024:.1f} KB)")
        xlsx_path = CACHE_XLSX
    else:
        url = discover_xlsx_url(session)
        xlsx_path = download_xlsx(session, url)

    df, manifest = parse_monthly_prices(xlsx_path)
    csv_path = RAW_DIR / "worldbank_commodities_monthly.csv"
    df.to_csv(csv_path, date_format="%Y-%m")
    (RAW_DIR / "worldbank_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Saved {csv_path} ({df.shape[0]} months x {df.shape[1]} series)")
    print(f"Date range: {df.index.min():%Y-%m} to {df.index.max():%Y-%m}")


if __name__ == "__main__":
    main()
