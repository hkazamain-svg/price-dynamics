"""Deep-dive analysis of Iron & Steel (鉄鋼) and Transport Equipment (輸送用機器) sub-items.

Tests why both sectors showed sticky / long-term-contract behavior in the 7-sector benchmark:
1. Sub-item explainability (OOS 2021-01..):
   - Steel: Electric furnace (scrap-linked) vs Blast furnace (iron ore/coking coal long-term) vs Special/Alloy steel
   - Transport: Finished vehicles vs Tier-1 auto parts vs Tires/Rubber/Other transport
2. Pass-through lag profiles (0..12m cross-correlations on YoY & MoM)
3. Price revision calendar (share of unchanged months + calendar-month revision spikes, revealing Apr/Oct contract resets)
4. Firm-size bargaining asymmetry (Tankan Large vs Small/Medium pass-through gap: output - input DI)
5. Export FX vs Domestic CGPI decomposition (pricing-to-market vs pure FX)

Outputs:
- data/processed/steel_transport_deepdive.json
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm

from src.analyze_electronics import log_mom, log_yoy, pct_yoy, round_list

RAW_DIR = Path("data/raw")
OUT_DIR = Path("data/processed")


def load_panel() -> pd.DataFrame:
    m_files = [
        "unified_monthly.csv",
        "electronics_monthly.csv",
        "layer4_monthly.csv",
        "sectors_epi_monthly.csv",
        "steel_transport_monthly.csv",
    ]
    q_files = [
        "electronics_tankan_quarterly.csv",
        "sectors_tankan_quarterly.csv",
        "steel_transport_tankan_quarterly.csv",
    ]
    m_dfs = [pd.read_csv(RAW_DIR / f, parse_dates=["date"], index_col="date") for f in m_files]
    q_dfs = [pd.read_csv(RAW_DIR / f, parse_dates=["date"], index_col="date") for f in q_files]

    for i, d in enumerate(m_dfs):
        d = d.copy()
        d.index = d.index.to_period("M").to_timestamp()
        m_dfs[i] = d.sort_index()
    for i, d in enumerate(q_dfs):
        d = d.copy()
        d.index = d.index.to_period("M").to_timestamp()
        q_dfs[i] = d.sort_index()

    full_idx = m_dfs[0].index
    for d in m_dfs[1:] + q_dfs:
        full_idx = full_idx.union(d.index)
    full_idx = full_idx.sort_values()

    parts = m_dfs + [qd.reindex(full_idx).ffill() for qd in q_dfs]
    merged = pd.concat(parts, axis=1)
    return merged.loc[:, ~merged.columns.duplicated()].sort_index()


def eval_ols(
    y: pd.Series,
    X_all: pd.DataFrame,
    cols: list[str],
    train_end: str = "2020-12",
    test_start: str = "2021-01",
    sample_start: str = "2002-01",
    include_series: bool = False,
) -> dict[str, Any]:
    cols = [c for c in cols if c in X_all.columns]
    if not cols:
        return {"ok": False}
    data = pd.concat([y.rename("y"), X_all[cols]], axis=1).loc[sample_start:].dropna()
    tr = data.loc[:train_end]
    te = data.loc[test_start:]
    if len(tr) < 48 or len(te) < 24:
        return {"ok": False}

    fit_tr = sm.OLS(tr["y"], sm.add_constant(tr[cols])).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
    pred_tr = fit_tr.predict(sm.add_constant(tr[cols]))
    pred_te = fit_tr.predict(sm.add_constant(te[cols], has_constant="add"))
    err_te = te["y"] - pred_te

    fit_full = sm.OLS(data["y"], sm.add_constant(data[cols])).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
    res: dict[str, Any] = {
        "ok": True,
        "vars": cols,
        "start": data.index.min().strftime("%Y-%m"),
        "end": data.index.max().strftime("%Y-%m"),
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "full_r2": round(float(fit_full.rsquared), 3),
        "train_r2": round(float(fit_tr.rsquared), 3),
        "test_mae": round(float(err_te.abs().mean()), 2),
        "test_rmse": round(float(np.sqrt((err_te**2).mean())), 2),
        "test_corr": round(float(te["y"].corr(pred_te)), 3),
        "coefs_full": {k: round(float(fit_full.params[k]), 4) for k in ["const"] + cols},
    }
    if include_series:
        pred_all = pd.concat([pred_tr, pred_te])
        sl = data.loc["2018-01":]
        res["dates"] = [d.strftime("%Y-%m") for d in sl.index]
        res["actual"] = round_list(sl["y"])
        res["pred_oos"] = round_list(pred_all.loc[sl.index])
    return res


def lag_profile(driver: pd.Series, target: pd.Series, max_lag: int = 12, start: str = "2002-01") -> dict[str, Any]:
    """Compute corr(driver_{t-lag}, target_t) for lag = 0..max_lag."""
    d = driver.loc[start:]
    t = target.loc[start:]
    corrs = []
    for lag in range(max_lag + 1):
        pair = pd.concat([d.shift(lag).rename("x"), t.rename("y")], axis=1).dropna()
        c = float(pair["x"].corr(pair["y"])) if len(pair) >= 36 else float("nan")
        corrs.append(round(c, 3) if not np.isnan(c) else None)
    valid = [(i, c) for i, c in enumerate(corrs) if c is not None]
    best_lag, best_corr = max(valid, key=lambda kv: abs(kv[1])) if valid else (None, None)
    return {
        "corrs": corrs,
        "best_lag": best_lag,
        "best_corr": best_corr,
    }


def revision_calendar(s: pd.Series, start: str = "2010-01") -> dict[str, Any]:
    """Measure price stickiness and calendar-month revision clustering."""
    mom = s.loc[start:].pct_change(fill_method=None) * 100.0
    mom = mom.dropna()
    if mom.empty:
        return {"ok": False}
    changed = mom.abs() >= 0.05
    big_move = mom.abs() >= 0.50
    by_month_freq = []
    by_month_abs = []
    for m in range(1, 13):
        sub = mom[mom.index.month == m]
        by_month_freq.append(round(float((sub.abs() >= 0.05).mean() * 100), 1) if len(sub) else None)
        by_month_abs.append(round(float(sub.abs().mean()), 2) if len(sub) else None)
    return {
        "ok": True,
        "n_months": int(len(mom)),
        "sticky_pct": round(float((~changed).mean() * 100), 1),
        "change_pct": round(float(changed.mean() * 100), 1),
        "big_move_pct": round(float(big_move.mean() * 100), 1),
        "mean_abs_mom": round(float(mom.abs().mean()), 2),
        "by_month_freq_pct": by_month_freq,
        "by_month_abs_mom": by_month_abs,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df = load_panel()

    # Build feature matrix (all YoY log-diffs unless noted)
    X = pd.DataFrame(index=df.index)
    yoy_cols = {
        "fx_usdjpy": "usd_jpy_avg",
        "scrap_dom": "st_cgpi_scrap",
        "scrap_epi": "st_epi_jpy_scrap",
        "iron_ore_ipi": "st_ipi_jpy_iron_ore",
        "coking_coal_ipi": "st_ipi_jpy_coking_coal",
        "iron_ore_wb": "wb_iron_ore",
        "coal_wb": "wb_coal_aus",
        "nickel_ipi": "st_ipi_jpy_nickel",
        "ferrochrome_ipi": "st_ipi_jpy_ferrochrome",
        "steel_total": "st_cgpi_total",
        "hot_coil_cgpi": "st_cgpi_hot_coil",
        "cold_coil_cgpi": "st_cgpi_cold_coil",
        "galvanized_cgpi": "st_cgpi_galvanized",
        "aluminum_wb": "wb_aluminum",
        "copper_wb": "wb_copper",
        "nat_rubber_ipi": "tr_ipi_jpy_natural_rubber",
        "synth_rubber_ipi": "tr_ipi_jpy_synth_rubber",
        "plastic_trans": "cgpi_item_plastic_transport",
        "electronics_cgpi": "el_cgpi_total",
        "utilities": "cgpi_utilities",
        "wage_sched": "wage_scheduled_yen",
        "us_steel_mill": "fred_us_ppi_steel_mill",
        "us_steel_scrap": "fred_us_ppi_steel_scrap",
        "us_motor_veh": "fred_us_ppi_motor_vehicles",
        "us_auto_parts": "fred_us_ppi_auto_parts",
        "st_epi_total": "st_epi_jpy_total",
        "st_ipi_total": "st_ipi_jpy_total",
    }
    for alias, src in yoy_cols.items():
        if src in df.columns:
            X[alias] = log_yoy(df[src])

    # Lagged electric-furnace, blast-furnace & steel-to-auto features (built cleanly without leakage)
    X["scrap_lag4"] = X["scrap_dom"].shift(4)
    X["iron_ore_lag6"] = X["iron_ore_ipi"].shift(6)
    X["coking_coal_lag6"] = X["coking_coal_ipi"].shift(6)
    X["hot_coil_lag6"] = X["hot_coil_cgpi"].shift(6)
    X["galvanized_lag6"] = X["galvanized_cgpi"].shift(6)
    X["gscpi"] = df["nyfed_gscpi"] if "nyfed_gscpi" in df.columns else np.nan
    X["tk_steel_out"] = df["tk_steel_out_px"]
    X["tk_steel_sd"] = df["tk_steel_dom_sd"]
    X["tk_steel_ov_sd"] = df["tk_steel_ov_sd"]
    X["tk_trans_out"] = df["tk_trans_out_px"]
    X["tk_trans_sd"] = df["tk_trans_dom_sd"]
    X["tk_trans_ov_sd"] = df["tk_trans_ov_sd"]
    X["tk_trans_in"] = df["tk_trans_in_px"]
    X["tk_steel_in"] = df["tk_steel_in_px"]

    # Check latest date coverage of key series
    latest_date = df["st_cgpi_total"].dropna().index.max().strftime("%Y-%m")

    # Sub-item specifications
    steel_specs = [
        {
            "key": "st_small_bars",
            "label": "小形棒鋼",
            "group": "電炉・市況系",
            "target": "st_cgpi_small_bars",
            "trade_proxy": "st_epi_jpy_sections",
            "trade_label": "形鋼EPI(円)",
            "m1_cols": ["scrap_lag4", "fx_usdjpy"],
            "core_mat": "scrap_lag4",
            "ext_cols": ["scrap_dom", "utilities", "us_steel_scrap", "tk_steel_in", "gscpi"],
        },
        {
            "key": "st_sections",
            "label": "形鋼（H形鋼等）",
            "group": "電炉・市況系",
            "target": "st_cgpi_sections",
            "trade_proxy": "st_epi_jpy_sections",
            "trade_label": "形鋼EPI(円)",
            "m1_cols": ["scrap_lag4", "fx_usdjpy"],
            "core_mat": "scrap_lag4",
            "ext_cols": ["scrap_dom", "utilities", "us_steel_scrap", "tk_steel_in", "gscpi"],
        },
        {
            "key": "st_shear_slit",
            "label": "鉄鋼シャースリット",
            "group": "流通加工系",
            "target": "st_cgpi_shear_slit",
            "trade_proxy": "st_epi_jpy_hot_coil",
            "trade_label": "熱延広幅帯鋼EPI(円)",
            "m1_cols": ["hot_coil_cgpi", "scrap_dom"],
            "core_mat": "hot_coil_cgpi",
            "ext_cols": ["wage_sched", "utilities", "tk_steel_in", "gscpi"],
        },
        {
            "key": "st_hot_coil",
            "label": "熱延広幅帯鋼",
            "group": "高炉・ヒモ付き系",
            "target": "st_cgpi_hot_coil",
            "trade_proxy": "st_epi_jpy_hot_coil",
            "trade_label": "熱延広幅帯鋼EPI(円)",
            "m1_cols": ["iron_ore_ipi", "coking_coal_ipi", "fx_usdjpy"],
            "core_mat": "coking_coal_ipi",
            "ext_cols": ["iron_ore_lag6", "us_steel_mill", "tk_steel_ov_sd", "gscpi"],
        },
        {
            "key": "st_heavy_plate",
            "label": "厚中板",
            "group": "高炉・ヒモ付き系",
            "target": "st_cgpi_heavy_plate",
            "trade_proxy": "st_epi_jpy_heavy_plate",
            "trade_label": "厚中板EPI(円)",
            "m1_cols": ["iron_ore_ipi", "coking_coal_ipi", "fx_usdjpy"],
            "core_mat": "coking_coal_ipi",
            "ext_cols": ["iron_ore_lag6", "us_steel_mill", "tk_steel_ov_sd", "gscpi"],
        },
        {
            "key": "st_cold_coil",
            "label": "冷延広幅帯鋼",
            "group": "高炉・ヒモ付き系",
            "target": "st_cgpi_cold_coil",
            "trade_proxy": "st_epi_jpy_hot_coil",
            "trade_label": "熱延広幅帯鋼EPI(円・代理)",
            "m1_cols": ["iron_ore_ipi", "coking_coal_ipi", "fx_usdjpy"],
            "core_mat": "coking_coal_ipi",
            "ext_cols": ["iron_ore_lag6", "us_steel_mill", "tk_steel_ov_sd", "gscpi"],
        },
        {
            "key": "st_galvanized",
            "label": "亜鉛めっき鋼板",
            "group": "高炉・ヒモ付き系",
            "target": "st_cgpi_galvanized",
            "trade_proxy": "st_epi_jpy_galvanized",
            "trade_label": "亜鉛めっき鋼板EPI(円)",
            "m1_cols": ["iron_ore_lag6", "coking_coal_ipi", "fx_usdjpy"],
            "core_mat": "iron_ore_lag6",
            "ext_cols": ["coking_coal_lag6", "us_steel_mill", "tk_steel_ov_sd", "gscpi"],
        },
        {
            "key": "st_elec_sheet",
            "label": "冷延電気鋼帯",
            "group": "高炉・高機能鋼材",
            "target": "st_cgpi_electrical_sheet",
            "trade_proxy": "st_epi_jpy_hot_coil",
            "trade_label": "熱延広幅帯鋼EPI(円・代理)",
            "m1_cols": ["iron_ore_ipi", "coking_coal_ipi", "fx_usdjpy"],
            "core_mat": "iron_ore_lag6",
            "ext_cols": ["coking_coal_lag6", "utilities", "tk_steel_ov_sd", "gscpi"],
        },
        {
            "key": "st_stainless",
            "label": "ステンレス冷延鋼板",
            "group": "特殊鋼・合金系",
            "target": "st_cgpi_stainless_cold",
            "trade_proxy": "st_epi_jpy_stainless_cold",
            "trade_label": "ステンレス冷延EPI(円)",
            "m1_cols": ["nickel_ipi", "ferrochrome_ipi", "fx_usdjpy"],
            "core_mat": "nickel_ipi",
            "ext_cols": ["ferrochrome_ipi", "utilities", "tk_steel_ov_sd", "gscpi"],
        },
        {
            "key": "st_struct_carbon",
            "label": "機械構造用炭素鋼",
            "group": "特殊鋼・合金系",
            "target": "st_cgpi_struct_carbon",
            "trade_proxy": "st_epi_jpy_struct_steel",
            "trade_label": "構造用鋼EPI(円)",
            "m1_cols": ["scrap_dom", "iron_ore_lag6", "fx_usdjpy"],
            "core_mat": "scrap_lag4",
            "ext_cols": ["coking_coal_lag6", "utilities", "tk_steel_ov_sd", "gscpi"],
        },
        {
            "key": "st_forging",
            "label": "鍛造品",
            "group": "加工・鋳鍛造系",
            "target": "st_cgpi_forging",
            "trade_proxy": "st_epi_jpy_struct_steel",
            "trade_label": "構造用鋼EPI(円)",
            "m1_cols": ["scrap_dom", "steel_total"],
            "core_mat": "steel_total",
            "ext_cols": ["wage_sched", "utilities", "tk_steel_in", "gscpi"],
        },
        {
            "key": "st_carbon_pipe",
            "label": "普通鋼鋼管",
            "group": "鋼管系",
            "target": "st_cgpi_carbon_pipe",
            "trade_proxy": "st_epi_jpy_carbon_pipe",
            "trade_label": "普通鋼鋼管EPI(円)",
            "m1_cols": ["iron_ore_ipi", "coking_coal_ipi", "fx_usdjpy"],
            "core_mat": "coking_coal_ipi",
            "ext_cols": ["iron_ore_lag6", "us_steel_mill", "tk_steel_ov_sd", "gscpi"],
        },
    ]

    transport_specs = [
        {
            "key": "tr_passenger_car",
            "label": "乗用車",
            "group": "完成車",
            "target": "tr_cgpi_passenger_car",
            "trade_proxy": "tr_epi_jpy_passenger_car",
            "trade_label": "乗用車EPI(円)",
            "m1_cols": ["hot_coil_lag6", "aluminum_wb", "fx_usdjpy"],
            "core_mat": "hot_coil_lag6",
            "ext_cols": ["wage_sched", "electronics_cgpi", "us_motor_veh", "tk_trans_ov_sd", "gscpi"],
        },
        {
            "key": "tr_truck",
            "label": "トラック",
            "group": "完成車",
            "target": "tr_cgpi_truck",
            "trade_proxy": "tr_epi_jpy_truck",
            "trade_label": "トラックEPI(円)",
            "m1_cols": ["steel_total", "aluminum_wb", "fx_usdjpy"],
            "core_mat": "steel_total",
            "ext_cols": ["wage_sched", "electronics_cgpi", "us_motor_veh", "tk_trans_ov_sd", "gscpi"],
        },
        {
            "key": "tr_motorcycle",
            "label": "二輪自動車",
            "group": "完成車",
            "target": "tr_cgpi_motorcycle",
            "trade_proxy": "tr_epi_jpy_motorcycle",
            "trade_label": "二輪車EPI(円)",
            "m1_cols": ["steel_total", "aluminum_wb", "fx_usdjpy"],
            "core_mat": "steel_total",
            "ext_cols": ["wage_sched", "tk_trans_ov_sd", "gscpi"],
        },
        {
            "key": "tr_auto_parts_all",
            "label": "自動車部品・同附属品",
            "group": "自動車部品（総計）",
            "target": "tr_cgpi_auto_parts_all",
            "trade_proxy": "tr_epi_jpy_auto_parts_all",
            "trade_label": "自動車部品EPI(円)",
            "m1_cols": ["galvanized_cgpi", "aluminum_wb", "fx_usdjpy"],
            "core_mat": "galvanized_lag6",
            "ext_cols": ["wage_sched", "plastic_trans", "us_auto_parts", "tk_trans_ov_sd", "gscpi"],
        },
        {
            "key": "tr_engine_parts",
            "label": "自動車用内燃機関部品",
            "group": "Tier-1部品",
            "target": "tr_cgpi_engine_parts",
            "trade_proxy": "tr_epi_jpy_engine",
            "trade_label": "内燃機関EPI(円)",
            "m1_cols": ["steel_total", "aluminum_wb", "fx_usdjpy"],
            "core_mat": "aluminum_wb",
            "ext_cols": ["wage_sched", "utilities", "us_auto_parts", "tk_trans_ov_sd", "gscpi"],
        },
        {
            "key": "tr_drivetrain",
            "label": "駆動・伝導・操縦装置部品",
            "group": "Tier-1部品",
            "target": "tr_cgpi_drivetrain",
            "trade_proxy": "tr_epi_jpy_drivetrain",
            "trade_label": "駆動・操縦部品EPI(円)",
            "m1_cols": ["steel_total", "aluminum_wb", "fx_usdjpy"],
            "core_mat": "steel_total",
            "ext_cols": ["wage_sched", "utilities", "us_auto_parts", "tk_trans_ov_sd", "gscpi"],
        },
        {
            "key": "tr_susp_brake",
            "label": "懸架・制動装置部品",
            "group": "Tier-1部品",
            "target": "tr_cgpi_susp_brake",
            "trade_proxy": "tr_epi_jpy_susp_brake",
            "trade_label": "懸架・制動部品EPI(円)",
            "m1_cols": ["steel_total", "aluminum_wb", "fx_usdjpy"],
            "core_mat": "steel_total",
            "ext_cols": ["wage_sched", "utilities", "us_auto_parts", "tk_trans_ov_sd", "gscpi"],
        },
        {
            "key": "tr_chassis_body",
            "label": "シャシー・車体構成部品",
            "group": "Tier-1部品",
            "target": "tr_cgpi_chassis_body",
            "trade_proxy": "tr_epi_jpy_chassis_body",
            "trade_label": "シャシー・車体EPI(円)",
            "m1_cols": ["hot_coil_lag6", "cold_coil_cgpi", "fx_usdjpy"],
            "core_mat": "hot_coil_lag6",
            "ext_cols": ["wage_sched", "plastic_trans", "us_auto_parts", "tk_trans_ov_sd", "gscpi"],
        },
        {
            "key": "tr_car_ac",
            "label": "カーエアコン・同部品",
            "group": "Tier-1部品",
            "target": "tr_cgpi_car_ac",
            "trade_proxy": "tr_epi_jpy_car_ac",
            "trade_label": "カーエアコン部品EPI(円)",
            "m1_cols": ["aluminum_wb", "copper_wb", "fx_usdjpy"],
            "core_mat": "aluminum_wb",
            "ext_cols": ["wage_sched", "electronics_cgpi", "tk_trans_ov_sd", "gscpi"],
        },
        {
            "key": "tr_auto_tire",
            "label": "自動車タイヤ",
            "group": "関連部材（ゴム）",
            "target": "tr_cgpi_auto_tire",
            "trade_proxy": "tr_epi_jpy_auto_tire",
            "trade_label": "自動車タイヤEPI(円)",
            "m1_cols": ["nat_rubber_ipi", "synth_rubber_ipi", "fx_usdjpy"],
            "core_mat": "nat_rubber_ipi",
            "ext_cols": ["synth_rubber_ipi", "utilities", "wage_sched", "gscpi"],
        },
        {
            "key": "tr_antivib_rubber",
            "label": "防振ゴム",
            "group": "関連部材（ゴム）",
            "target": "tr_cgpi_antivib_rubber",
            "trade_proxy": "epi_jpy_transport",
            "trade_label": "輸送用機器EPI(円・代理)",
            "m1_cols": ["nat_rubber_ipi", "synth_rubber_ipi", "steel_total"],
            "core_mat": "synth_rubber_ipi",
            "ext_cols": ["wage_sched", "utilities", "tk_trans_in", "gscpi"],
        },
        {
            "key": "tr_plastic_part",
            "label": "プラスチック輸送機器部品",
            "group": "関連部材（樹脂）",
            "target": "cgpi_item_plastic_transport",
            "trade_proxy": "epi_jpy_transport",
            "trade_label": "輸送用機器EPI(円・代理)",
            "m1_cols": ["fx_usdjpy", "utilities", "steel_total"],
            "core_mat": "synth_rubber_ipi",
            "ext_cols": ["wage_sched", "tk_trans_in", "gscpi"],
        },
        {
            "key": "tr_rail",
            "label": "鉄道車両",
            "group": "その他輸送機械",
            "target": "tr_cgpi_rail",
            "trade_proxy": "epi_jpy_transport",
            "trade_label": "輸送用機器EPI(円)",
            "m1_cols": ["steel_total", "aluminum_wb", "fx_usdjpy"],
            "core_mat": "steel_total",
            "ext_cols": ["wage_sched", "electronics_cgpi", "tk_trans_ov_sd", "gscpi"],
        },
    ]

    def run_sector(specs: list[dict[str, Any]], tk_out_col: str, tk_sd_col: str) -> list[dict[str, Any]]:
        out = []
        for sp in specs:
            tgt = sp["target"]
            if tgt not in df.columns:
                continue
            y = log_yoy(df[tgt])
            y_pct = pct_yoy(df[tgt]).dropna()
            Xs = X.copy()
            if sp["trade_proxy"] in df.columns:
                Xs["trade_epi"] = log_yoy(df[sp["trade_proxy"]])
            else:
                Xs["trade_epi"] = np.nan

            # Add sector-specific naphtha/chemicals if plastic transport part
            if sp["key"] == "tr_plastic_part" and "cgpi_chemicals" in df.columns:
                Xs["chem_proxy"] = log_yoy(df["cgpi_chemicals"])
                sp = {**sp, "m1_cols": ["chem_proxy", "fx_usdjpy"], "core_mat": "chem_proxy"}

            m1 = eval_ols(y, Xs, sp["m1_cols"])
            m2 = eval_ols(y, Xs, ["trade_epi"])
            m3 = eval_ols(y, Xs, [sp["core_mat"], "trade_epi", tk_out_col, tk_sd_col], include_series=True)
            m4_cols = list(dict.fromkeys([sp["core_mat"], "trade_epi", tk_out_col, tk_sd_col, "fx_usdjpy"] + sp["ext_cols"]))
            m4 = eval_ols(y, Xs, m4_cols)

            cal = revision_calendar(df[tgt])
            latest_val = round(float(y_pct.iloc[-1]), 2) if not y_pct.empty else None
            latest_dt = y_pct.index.max().strftime("%Y-%m") if not y_pct.empty else None

            out.append({
                "key": sp["key"],
                "label": sp["label"],
                "group": sp["group"],
                "trade_label": sp["trade_label"],
                "latest_date": latest_dt,
                "latest_yoy_pct": latest_val,
                "calendar": cal,
                "models": {
                    "M1_mat": m1,
                    "M2_epi": m2,
                    "M3_core": m3,
                    "M4_ext": m4,
                },
            })
        return out

    print("[Analysis] Running Steel sub-item models (12 items)...")
    steel_items = run_sector(steel_specs, "tk_steel_out", "tk_steel_sd")
    print("[Analysis] Running Transport sub-item models (13 items)...")
    transport_items = run_sector(transport_specs, "tk_trans_out", "tk_trans_sd")

    # Pass-through lag profiles (YoY, 0..12 months)
    lags = {
        "steel": [
            {"label": "鉄屑(国内) → 小形棒鋼（電炉）", **lag_profile(X["scrap_dom"], log_yoy(df["st_cgpi_small_bars"]))},
            {"label": "鉄屑(国内) → 形鋼（電炉）", **lag_profile(X["scrap_dom"], log_yoy(df["st_cgpi_sections"]))},
            {"label": "鉄屑(国内) → 熱延広幅帯鋼（参考）", **lag_profile(X["scrap_dom"], log_yoy(df["st_cgpi_hot_coil"]))},
            {"label": "鉄鉱石(IPI円) → 熱延広幅帯鋼（高炉）", **lag_profile(X["iron_ore_ipi"], log_yoy(df["st_cgpi_hot_coil"]))},
            {"label": "原料炭(IPI円) → 熱延広幅帯鋼（高炉）", **lag_profile(X["coking_coal_ipi"], log_yoy(df["st_cgpi_hot_coil"]))},
            {"label": "鉄鉱石(IPI円) → 亜鉛めっき鋼板（高炉）", **lag_profile(X["iron_ore_ipi"], log_yoy(df["st_cgpi_galvanized"]))},
            {"label": "鉄鉱石(IPI円) → 厚中板（造船・建機）", **lag_profile(X["iron_ore_ipi"], log_yoy(df["st_cgpi_heavy_plate"]))},
            {"label": "ニッケル(IPI円) → ステンレス冷延鋼板", **lag_profile(X["nickel_ipi"], log_yoy(df["st_cgpi_stainless_cold"]))},
            {"label": "熱延広幅帯鋼EPI(円) → 熱延(国内)", **lag_profile(log_yoy(df["st_epi_jpy_hot_coil"]), log_yoy(df["st_cgpi_hot_coil"]))},
            {"label": "米PPI鉄鋼ミル → 熱延(国内)", **lag_profile(X["us_steel_mill"], log_yoy(df["st_cgpi_hot_coil"]))},
            {"label": "鉄屑(国内) → 機械構造用炭素鋼", **lag_profile(X["scrap_dom"], log_yoy(df["st_cgpi_struct_carbon"]))},
        ],
        "transport": [
            {"label": "亜鉛めっき鋼板 → シャシー・車体部品", **lag_profile(log_yoy(df["st_cgpi_galvanized"]), log_yoy(df["tr_cgpi_chassis_body"]))},
            {"label": "亜鉛めっき鋼板 → 自動車部品全体", **lag_profile(log_yoy(df["st_cgpi_galvanized"]), log_yoy(df["tr_cgpi_auto_parts_all"]))},
            {"label": "亜鉛めっき鋼板 → 乗用車（完成車）", **lag_profile(log_yoy(df["st_cgpi_galvanized"]), log_yoy(df["tr_cgpi_passenger_car"]))},
            {"label": "鉄鋼全体 → 懸架・制動装置部品", **lag_profile(X["steel_total"], log_yoy(df["tr_cgpi_susp_brake"]))},
            {"label": "鉄鋼全体 → トラック（完成車）", **lag_profile(X["steel_total"], log_yoy(df["tr_cgpi_truck"]))},
            {"label": "アルミ(国際) → 内燃機関部品", **lag_profile(X["aluminum_wb"], log_yoy(df["tr_cgpi_engine_parts"]))},
            {"label": "天然ゴム(IPI円) → 自動車タイヤ", **lag_profile(X["nat_rubber_ipi"], log_yoy(df["tr_cgpi_auto_tire"]))},
            {"label": "自動車部品全体 → 乗用車（完成車）", **lag_profile(log_yoy(df["tr_cgpi_auto_parts_all"]), log_yoy(df["tr_cgpi_passenger_car"]))},
            {"label": "米PPI自動車部品 → 自動車部品(国内)", **lag_profile(X["us_auto_parts"], log_yoy(df["tr_cgpi_auto_parts_all"]))},
            {"label": "為替(USD/JPY) → 乗用車EPI(円)", **lag_profile(X["fx_usdjpy"], log_yoy(df["tr_epi_jpy_passenger_car"]))},
            {"label": "為替(USD/JPY) → 乗用車(国内CGPI)", **lag_profile(X["fx_usdjpy"], log_yoy(df["tr_cgpi_passenger_car"]))},
        ],
    }

    # Firm-size Tankan bargaining power (Large vs Small/Medium)
    q_idx = pd.read_csv(RAW_DIR / "steel_transport_tankan_quarterly.csv", parse_dates=["date"], index_col="date").index
    q_idx = q_idx.to_period("M").to_timestamp()
    q_df = df.loc[q_idx].copy().loc["2000-01":]
    q_dates = [d.strftime("%Y-%m") for d in q_df.index]

    def tk_pair(out_col: str, in_col: str, sd_col: str, ov_col: str) -> dict[str, Any]:
        gap = q_df[out_col] - q_df[in_col]
        return {
            "latest_quarter": q_dates[-1],
            "latest_out": float(q_df[out_col].dropna().iloc[-1]),
            "latest_in": float(q_df[in_col].dropna().iloc[-1]),
            "latest_gap": float(gap.dropna().iloc[-1]),
            "latest_dom_sd": float(q_df[sd_col].dropna().iloc[-1]),
            "latest_ov_sd": float(q_df[ov_col].dropna().iloc[-1]) if ov_col in q_df.columns and q_df[ov_col].notna().any() else None,
            "avg_gap_2021_2026": round(float(gap.loc["2021-01":].mean()), 1),
            "avg_gap_2005_2019": round(float(gap.loc["2005-01":"2019-12"].mean()), 1),
            "out_series": [None if pd.isna(v) else float(v) for v in q_df[out_col]],
            "in_series": [None if pd.isna(v) else float(v) for v in q_df[in_col]],
            "gap_series": [None if pd.isna(v) else float(v) for v in gap],
        }

    tankan_size = {
        "dates": q_dates,
        "steel": {
            "all": tk_pair("tk_steel_out_px", "tk_steel_in_px", "tk_steel_dom_sd", "tk_steel_ov_sd"),
            "large": tk_pair("tk_steel_lg_out_px", "tk_steel_lg_in_px", "tk_steel_lg_dom_sd", "tk_steel_lg_ov_sd"),
            "small": tk_pair("tk_steel_sm_out_px", "tk_steel_sm_in_px", "tk_steel_sm_dom_sd", "tk_steel_sm_ov_sd"),
        },
        "transport": {
            "all": tk_pair("tk_trans_out_px", "tk_trans_in_px", "tk_trans_dom_sd", "tk_trans_ov_sd"),
            "large": tk_pair("tk_trans_lg_out_px", "tk_trans_lg_in_px", "tk_trans_lg_dom_sd", "tk_trans_lg_ov_sd"),
            "small": tk_pair("tk_trans_sm_out_px", "tk_trans_sm_in_px", "tk_trans_sm_dom_sd", "tk_trans_sm_ov_sd"),
        },
    }

    # Export FX vs Domestic CGPI comparison (recent YoY + FX elasticity)
    fx_compare_defs = [
        ("乗用車", "tr_cgpi_passenger_car", "tr_epi_jpy_passenger_car", "tr_epi_fx_passenger_car"),
        ("自動車部品", "tr_cgpi_auto_parts_all", "tr_epi_jpy_auto_parts_all", "tr_epi_fx_auto_parts_all"),
        ("熱延広幅帯鋼", "st_cgpi_hot_coil", "st_epi_jpy_hot_coil", "st_epi_fx_hot_coil"),
        ("亜鉛めっき鋼板", "st_cgpi_galvanized", "st_epi_jpy_galvanized", "st_epi_fx_galvanized"),
        ("鉄屑", "st_cgpi_scrap", "st_epi_jpy_scrap", "st_epi_fx_scrap"),
    ]
    fx_compare = []
    fx_yoy = log_yoy(df["usd_jpy_avg"])
    for label, c_col, ej_col, ef_col in fx_compare_defs:
        pair = pd.concat([
            pct_yoy(df[c_col]).rename("dom"),
            pct_yoy(df[ej_col]).rename("epi_jpy"),
            pct_yoy(df[ef_col]).rename("epi_fx"),
            fx_yoy.rename("fx"),
        ], axis=1).loc["2002-01":].dropna()
        if pair.empty:
            continue
        # Simple FX beta (YoY)
        b_dom = sm.OLS(pair["dom"], sm.add_constant(pair["fx"])).fit().params["fx"]
        b_ej = sm.OLS(pair["epi_jpy"], sm.add_constant(pair["fx"])).fit().params["fx"]
        b_ef = sm.OLS(pair["epi_fx"], sm.add_constant(pair["fx"])).fit().params["fx"]
        fx_compare.append({
            "label": label,
            "latest_date": pair.index.max().strftime("%Y-%m"),
            "latest_dom_yoy": round(float(pair["dom"].iloc[-1]), 2),
            "latest_epi_jpy_yoy": round(float(pair["epi_jpy"].iloc[-1]), 2),
            "latest_epi_fx_yoy": round(float(pair["epi_fx"].iloc[-1]), 2),
            "latest_fx_yoy": round(float(pair["fx"].iloc[-1]), 2),
            "fx_beta_dom": round(float(b_dom), 3),
            "fx_beta_epi_jpy": round(float(b_ej), 3),
            "fx_beta_epi_fx": round(float(b_ef), 3),
            "dates": [d.strftime("%Y-%m") for d in pair.loc["2018-01":].index],
            "dom_series": round_list(pair.loc["2018-01":, "dom"]),
            "epi_jpy_series": round_list(pair.loc["2018-01":, "epi_jpy"]),
            "epi_fx_series": round_list(pair.loc["2018-01":, "epi_fx"]),
        })

    # Calendar month aggregate comparison (Scrap vs Electric Furnace vs Blast Furnace vs Auto Parts vs Passenger Car)
    cal_compare = {}
    for key, col, lbl in [
        ("scrap", "st_cgpi_scrap", "鉄屑（スポット）"),
        ("small_bars", "st_cgpi_small_bars", "小形棒鋼（電炉）"),
        ("hot_coil", "st_cgpi_hot_coil", "熱延広幅帯鋼（高炉）"),
        ("galvanized", "st_cgpi_galvanized", "亜鉛めっき鋼板（高炉）"),
        ("auto_parts", "tr_cgpi_auto_parts_all", "自動車部品"),
        ("passenger_car", "tr_cgpi_passenger_car", "乗用車"),
        ("auto_tire", "tr_cgpi_auto_tire", "自動車タイヤ"),
    ]:
        cal_compare[key] = {"label": lbl, **revision_calendar(df[col])}

    # 2020-base-only headline items (2021-01..2026-11 descriptive in-sample fit; NOT OOS)
    def short_fit(label: str, tgt: str, cols: list[str], extra_df: pd.DataFrame) -> dict[str, Any]:
        y = log_yoy(df[tgt])
        data = pd.concat([y.rename("y"), extra_df[cols]], axis=1).loc["2021-01":].dropna()
        fit = sm.OLS(data["y"], sm.add_constant(data[cols])).fit(cov_type="HAC", cov_kwds={"maxlags": 6})
        return {
            "label": label,
            "start": data.index.min().strftime("%Y-%m"),
            "end": data.index.max().strftime("%Y-%m"),
            "n_months": int(len(data)),
            "vars": cols,
            "in_sample_r2": round(float(fit.rsquared), 3),
            "in_sample_mae": round(float(fit.resid.abs().mean()), 2),
            "coefs": {k: round(float(fit.params[k]), 4) for k in ["const"] + cols},
        }

    Xs_short = X.copy()
    Xs_short["galv_epi"] = log_yoy(df["st_epi_jpy_galvanized"])
    Xs_short["car_epi"] = log_yoy(df["tr_epi_jpy_passenger_car"])
    Xs_short["parts_epi"] = log_yoy(df["tr_epi_jpy_auto_parts_all"])
    Xs_short["auto_parts_lag12"] = log_yoy(df["tr_cgpi_auto_parts_all"]).shift(12)
    short_2020 = [
        short_fit("亜鉛めっき鋼板（2020年基準〜）", "st_cgpi_galvanized", ["iron_ore_lag6", "galv_epi", "tk_steel_out", "tk_steel_sd"], Xs_short),
        short_fit("自動車部品・同附属品（2020年基準〜）", "tr_cgpi_auto_parts_all", ["galvanized_lag6", "parts_epi", "tk_trans_out", "tk_trans_sd"], Xs_short),
        short_fit("乗用車（2020年基準〜）", "tr_cgpi_passenger_car", ["galvanized_lag6", "car_epi", "tk_trans_out", "tk_trans_sd"], Xs_short),
        short_fit("乗用車（部品12mラグ＋賃金）", "tr_cgpi_passenger_car", ["auto_parts_lag12", "wage_sched", "tk_trans_out"], Xs_short),
    ]

    out_payload = {
        "meta": {
            "latest_date": latest_date,
            "train_end": "2020-12",
            "test_start": "2021-01",
            "steel_count": len(steel_items),
            "transport_count": len(transport_items),
        },
        "steel_items": steel_items,
        "transport_items": transport_items,
        "short_2020": short_2020,
        "lags": lags,
        "tankan_size": tankan_size,
        "fx_compare": fx_compare,
        "calendar_compare": cal_compare,
    }

    out_path = OUT_DIR / "steel_transport_deepdive.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out_payload, f, ensure_ascii=False, indent=2)
    print(f"Saved {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")

    # Print crisp console summary
    for title, items in [("=== 鉄鋼サブ品目 (OOS 2021-01〜) ===", steel_items), ("=== 輸送用機器サブ品目 (OOS 2021-01〜) ===", transport_items)]:
        print(f"\n{title}")
        print(f"{'品目':20s} | {'分類':12s} | {'YoY':>7s} | {'粘着%':>5s} | {'M1 R2/MAE':>11s} | {'M2(EPI) R2/MAE':>14s} | {'M3(4指) R2/MAE/r':>18s} | {'M4 MAE':>6s}")
        for it in items:
            m1, m2, m3, m4 = it["models"]["M1_mat"], it["models"]["M2_epi"], it["models"]["M3_core"], it["models"]["M4_ext"]
            def fmt(m):
                return f"{m['full_r2']:.2f}/{m['test_mae']:.2f}" if m.get("ok") else "N/A"
            m3s = f"{m3['full_r2']:.2f}/{m3['test_mae']:.2f}/{m3['test_corr']:+.2f}" if m3.get("ok") else "N/A"
            m4s = f"{m4['test_mae']:.2f}" if m4.get("ok") else "N/A"
            st = f"{it['calendar']['sticky_pct']:.0f}%" if it["calendar"].get("ok") else "-"
            yv = f"{it['latest_yoy_pct']:+.2f}%" if it["latest_yoy_pct"] is not None else "-"
            print(f"{it['label']:20s} | {it['group']:12s} | {yv:>7s} | {st:>5s} | {fmt(m1):>11s} | {fmt(m2):>14s} | {m3s:>18s} | {m4s:>6s}")

    print("\n=== ラグ分析 (最良相関ラグ 0..12m) ===")
    for sec in ["steel", "transport"]:
        print(f"[{sec}]")
        for row in lags[sec]:
            print(f"  {row['label']:34s} | best lag={row['best_lag']}m (r={row['best_corr']:+.3f}) | lag0={row['corrs'][0]:+.3f}, lag3={row['corrs'][3]:+.3f}, lag6={row['corrs'][6]:+.3f}, lag9={row['corrs'][9]:+.3f}, lag12={row['corrs'][12]:+.3f}")

    print("\n=== 短観 規模別価格転嫁差 (販売DI - 仕入DI) ===")
    for sec in ["steel", "transport"]:
        for sz in ["large", "all", "small"]:
            d = tankan_size[sec][sz]
            print(f"  {sec:10s} {sz:5s} | {d['latest_quarter']}: 販売={d['latest_out']:+.0f} 仕入={d['latest_in']:+.0f} 差={d['latest_gap']:+.0f}pt | 平均差 05-19:{d['avg_gap_2005_2019']:+.1f} -> 21-26:{d['avg_gap_2021_2026']:+.1f}")

    print("\n=== 内外価格差 & 為替感応度 ===")
    for r in fx_compare:
        print(f"  {r['label']:10s} ({r['latest_date']}) | 国内YoY={r['latest_dom_yoy']:+.2f}% 輸出円={r['latest_epi_jpy_yoy']:+.2f}% 輸出契約通貨={r['latest_epi_fx_yoy']:+.2f}% | FXβ 国内={r['fx_beta_dom']:+.2f} 輸出円={r['fx_beta_epi_jpy']:+.2f} 契約通貨={r['fx_beta_epi_fx']:+.2f}")


if __name__ == "__main__":
    main()
