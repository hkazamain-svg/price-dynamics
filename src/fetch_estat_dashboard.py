"""Fetch Japanese macro, wage, production, inventory, labor, and CPI series from e-Stat Dashboard API.

No API key or registration required.
API docs: https://dashboard.e-stat.go.jp/static/api
Credit notice: このサービスは、統計ダッシュボードのAPI機能を使用していますが、サービスの内容は国によって保証されたものではありません。
Raw outputs are written under data/raw/ (excluded from git via .gitignore).
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pandas as pd
import requests

BASE_URL = "https://dashboard.e-stat.go.jp/api/1.0/Json/getData"
RAW_DIR = Path("data/raw")
TIME_FROM = "19900100"

# IndicatorCode -> (alias, label_jp, unit_hint, prefer_seasonal)
# prefer_seasonal: "2" = seasonally adjusted, "1" = original, None = first available
INDICATOR_CATALOG: dict[str, tuple[str, str, str, str | None]] = {
    # 毎月勤労統計調査（賃金・労働時間）
    "0302020000000010000": ("wage_total_cash_yen", "現金給与総額（実額）", "円", "1"),
    "0302020000000030000": ("wage_total_cash_yoy", "現金給与総額（前年同月比）", "%", "1"),
    "0302020001000010000": ("wage_contract_yen", "きまって支給する給与（実額）", "円", "1"),
    "0302020001000030000": ("wage_contract_yoy", "きまって支給する給与（前年同月比）", "%", "1"),
    "0302020002000010000": ("wage_scheduled_yen", "所定内給与（実額）", "円", "1"),
    "0302020002000030000": ("wage_scheduled_yoy", "所定内給与（前年同月比）", "%", "1"),
    "0302020002000110010": ("wage_sched_fulltime_yen", "所定内給与・一般労働者（実額）", "円", "1"),
    "0302020002000110020": ("wage_sched_parttime_yen", "所定内給与・パート（実額）", "円", "1"),
    "0302020003000010010": ("wage_overtime_yen", "所定外給与（実額）", "円", "1"),
    "0302020003000030010": ("wage_overtime_yoy", "所定外給与（前年同月比）", "%", "1"),
    "0302030202010090010": ("wage_nominal_idx", "名目賃金指数（現金給与総額）", "指数", "1"),
    "0302030202020090010": ("wage_nominal_contract_idx", "名目賃金指数（きまって支給）", "指数", "1"),
    "0302030201010090010": ("wage_real_idx", "実質賃金指数（現金給与総額）", "指数", "1"),
    "0302030201020090010": ("wage_real_contract_idx", "実質賃金指数（きまって支給）", "指数", "1"),
    "0302010000000010000": ("hours_total", "総実労働時間", "時間", "1"),
    "0302010002000010000": ("hours_overtime", "所定外労働時間", "時間", "1"),
    # 鉱工業指数（2020年基準：製造業の需給・在庫・稼働率）
    "0502070301000090010": ("iip_production_2020", "鉱工業生産指数（2020=100）", "2020=100", "2"),
    "0502070303000090010": ("iip_inventory_2020", "鉱工業在庫指数（2020=100）", "2020=100", "2"),
    "0502070304000090010": ("iip_inv_ratio_2020", "鉱工業在庫率指数（2020=100）", "2020=100", "2"),
    "0502070306000090010": ("iip_cap_util_2020", "製造工業稼働率指数（2020=100）", "2020=100", "2"),
    # 労働需給
    "0301020001000010010": ("job_openings_ratio", "有効求人倍率", "倍", "2"),
    "0301010000020020010": ("unemployment_rate", "完全失業率（男女計）", "%", "2"),
    # 景気動向・設備投資先行
    "0706010500000090020": ("ci_leading_2020", "景気動向指数・先行（2020=100）", "2020=100", "1"),
    "0706010500000090010": ("ci_coincident_2020", "景気動向指数・一致（2020=100）", "2020=100", "1"),
    "0701030000000010010": ("machinery_orders", "機械受注額（船舶・電力除く民需）", "百万円", "2"),
    # 消費者物価指数（2025年基準 & 2020年基準：川下波及確認用）
    "0703010601010090000": ("cpi_all_2025", "CPI総合（2025=100）", "2025=100", "1"),
    "0703010601010090010": ("cpi_core_2025", "CPI生鮮除く総合（2025=100）", "2025=100", "1"),
    "0703010601010090020": ("cpi_corecore_2025", "CPI食料(除酒)・エネ除く（2025=100）", "2025=100", "1"),
    "0703010601010030000": ("cpi_all_yoy_2025", "CPI総合・前年同月比（2025基準）", "%", "1"),
    "0703010601010030010": ("cpi_core_yoy_2025", "CPIコア・前年同月比（2025基準）", "%", "1"),
    "0703010601010030020": ("cpi_corecore_yoy_2025", "CPIコアコア・前年同月比（2025基準）", "%", "1"),
    "0703010501010090000": ("cpi_all_2020", "CPI総合（2020=100）", "2020=100", "1"),
    "0703010501010090010": ("cpi_core_2020", "CPI生鮮除く総合（2020=100）", "2020=100", "1"),
    "0703010501010090020": ("cpi_corecore_2020", "CPI食料(除酒)・エネ除く（2020=100）", "2020=100", "1"),
}


def fetch_indicator(
    session: requests.Session,
    code: str,
    prefer_seasonal: str | None,
) -> tuple[pd.Series, dict[str, Any]]:
    params = {
        "Lang": "JP",
        "IndicatorCode": code,
        "RegionCode": "00000",
        "Cycle": "1",  # Monthly
        "TimeFrom": TIME_FROM,
    }
    resp = session.get(BASE_URL, params=params, timeout=30)
    resp.raise_for_status()
    payload = resp.json()

    data_obj = (
        payload.get("GET_STATS", {})
        .get("STATISTICAL_DATA", {})
        .get("DATA_INF", {})
        .get("DATA_OBJ", [])
    )
    if isinstance(data_obj, dict):
        data_obj = [data_obj]

    stat_info = (
        payload.get("GET_STATS", {})
        .get("STATISTICAL_DATA", {})
        .get("TABLE_INF", {})
        .get("STAT_NAME", [])
    )
    stat_name = stat_info[0].get("$", "") if isinstance(stat_info, list) and stat_info else ""

    rows: list[tuple[pd.Timestamp, float, str]] = []
    for obj in data_obj:
        val_node = obj.get("VALUE", {})
        t = str(val_node.get("@time", ""))
        if len(t) < 6 or not t[:6].isdigit():
            continue
        seasonal = str(val_node.get("@isSeasonal", ""))
        raw_v = val_node.get("$")
        try:
            v = float(raw_v)
        except (TypeError, ValueError):
            continue
        dt = pd.Timestamp(year=int(t[:4]), month=int(t[4:6]), day=1)
        rows.append((dt, v, seasonal))

    if not rows:
        return pd.Series(dtype="float64"), {"stat_name": stat_name, "seasonal": None}

    available_seasonal = sorted({r[2] for r in rows})
    chosen_seasonal = prefer_seasonal if prefer_seasonal in available_seasonal else available_seasonal[0]
    filtered = [(dt, v) for dt, v, s in rows if s == chosen_seasonal]
    # Keep last in case of duplicate timestamps
    s_map = {dt: v for dt, v in filtered}
    s = pd.Series(s_map, dtype="float64").sort_index()
    return s, {"stat_name": stat_name, "seasonal": chosen_seasonal}


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({"User-Agent": "price-dynamics-research/0.2"})

    series_dict: dict[str, pd.Series] = {}
    manifest: list[dict[str, Any]] = []

    for i, (code, (alias, label_jp, unit_hint, pref_s)) in enumerate(INDICATOR_CATALOG.items()):
        if i > 0:
            time.sleep(0.35)
        try:
            s, info = fetch_indicator(session, code, pref_s)
        except Exception as exc:
            print(f"  [WARN] {alias} ({code}) failed: {exc}")
            continue
        if s.empty:
            print(f"  [WARN] {alias} ({code}) returned empty")
            continue

        s.name = alias
        series_dict[alias] = s
        valid = s.dropna()
        manifest.append(
            {
                "alias": alias,
                "source": "e-Stat Dashboard",
                "db": info["stat_name"],
                "code": code,
                "frequency": "MONTHLY",
                "name_jp": label_jp,
                "unit_jp": unit_hint,
                "seasonal": "季節調整済" if info["seasonal"] == "2" else "原数値",
                "start": valid.index.min().strftime("%Y-%m"),
                "end": valid.index.max().strftime("%Y-%m"),
                "count": int(len(valid)),
            }
        )
        print(f"  {alias:28s} | {valid.index.min():%Y-%m}..{valid.index.max():%Y-%m} ({len(valid):3d}m) | {label_jp}")

    df = pd.DataFrame(series_dict).sort_index()
    df.index.name = "date"
    csv_path = RAW_DIR / "estat_dashboard_monthly.csv"
    df.to_csv(csv_path, date_format="%Y-%m")
    (RAW_DIR / "estat_dashboard_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nSaved {csv_path} ({df.shape[0]} months x {df.shape[1]} series)")


if __name__ == "__main__":
    main()
