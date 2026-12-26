"""Deep explainability & limit analysis for electronic components & devices (BOJ CGPI/IPI/Tankan + global data).

Directly measures how much of composite electronic component prices can be explained
by successive layers of public indicators:
  Layer 1: Raw materials, energy, FX, freight
  Layer 2: + Global semiconductor/electronics prices & cycle (FRED US PPI/IP/CapUtil, IPI)
  Layer 3: + Bargaining power / psychology / inventory friction proxies (Tankan Electrical Machinery DIs, wages, IIP)

Outputs:
- data/processed/electronics_analysis.json
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm

RAW_DIR = Path("data/raw")
OUT_DIR = Path("data/processed")


def log_yoy(s: pd.Series) -> pd.Series:
    return 100.0 * np.log(s / s.shift(12))


def pct_yoy(s: pd.Series) -> pd.Series:
    return 100.0 * (s / s.shift(12) - 1.0)


def log_mom(s: pd.Series) -> pd.Series:
    return 100.0 * np.log(s / s.shift(1))


def round_list(s: pd.Series, nd: int = 2) -> list[float | None]:
    return [None if pd.isna(v) else round(float(v), nd) for v in s]


def best_cross_corr(lead: pd.Series, target: pd.Series, max_lag: int = 12) -> dict[str, Any]:
    best = {"lag": None, "corr": None, "n": 0}
    best_abs = -1.0
    for k in range(max_lag + 1):
        pair = pd.concat([lead.shift(k), target], axis=1).dropna()
        if len(pair) < 48:
            continue
        r = float(pair.iloc[:, 0].corr(pair.iloc[:, 1]))
        if abs(r) > best_abs:
            best_abs = abs(r)
            best = {"lag": k, "corr": round(r, 4), "n": int(len(pair))}
    return best


def load_all() -> pd.DataFrame:
    u = pd.read_csv(RAW_DIR / "unified_monthly.csv", parse_dates=["date"], index_col="date").sort_index()
    el = pd.read_csv(RAW_DIR / "electronics_monthly.csv", parse_dates=["date"], index_col="date").sort_index()
    tk = pd.read_csv(RAW_DIR / "electronics_tankan_quarterly.csv", parse_dates=["date"], index_col="date").sort_index()
    for d in (u, el, tk):
        d.index = d.index.to_period("M").to_timestamp()
    tk_m = tk.reindex(u.index.union(tk.index).sort_values()).ffill()
    df = pd.concat([u, el, tk_m], axis=1)
    df = df.loc[:, ~df.columns.duplicated()].sort_index()
    return df


def build_feature_table(df: pd.DataFrame) -> pd.DataFrame:
    """Create YoY log-change & level features representing the 3 explanatory layers."""
    feats = pd.DataFrame(index=df.index)
    # Layer 1: Raw materials, energy, FX, freight (YoY log %)
    feats["fx_usdjpy_yoy"] = log_yoy(df["usd_jpy_avg"])
    feats["mat_copper_yoy"] = log_yoy(df["wb_copper"])
    feats["mat_gold_yoy"] = log_yoy(df["mat_cgpi_gold"])
    feats["mat_silver_yoy"] = log_yoy(df["mat_cgpi_silver"])
    feats["mat_al_yoy"] = log_yoy(df["wb_aluminum"])
    feats["mat_tin_yoy"] = log_yoy(df["wb_tin"])
    feats["mat_nickel_yoy"] = log_yoy(df["wb_nickel"])
    feats["mat_crude_yoy"] = log_yoy(df["wb_crude_dubai"])
    feats["mat_plastics_yoy"] = log_yoy(df["cgpi_plastics"])
    feats["mat_utilities_yoy"] = log_yoy(df["cgpi_utilities"])
    feats["mat_wafer_yoy"] = log_yoy(df["el_cgpi_silicon_wafer"])
    feats["mat_ocean_freight_yoy"] = log_yoy(df["sppi_ocean_freight"])

    # Layer 2: Global electronics & semiconductor market cycle
    feats["gl_us_ppi_elec_yoy"] = log_yoy(df["fred_us_ppi_elec_comp"])
    feats["gl_us_ppi_semi_mfg_yoy"] = log_yoy(df["fred_us_ppi_semi_elec_mfg"])
    feats["gl_us_ip_semi_yoy"] = log_yoy(df["fred_us_ip_semi_elec"])
    feats["gl_us_caputil_semi"] = df["fred_us_caputil_semi_elec"]
    feats["gl_el_ipi_fx_yoy"] = log_yoy(df["el_ipi_fx_discrete"])
    feats["gl_el_ipi_jpy_yoy"] = log_yoy(df["el_ipi_jpy_discrete"])

    # Layer 3: Bargaining power / psychology / inventory friction proxies (Tankan Electrical Machinery)
    feats["tk_el_out_px"] = df["tk_el_output_price_di"]
    feats["tk_el_in_px"] = df["tk_el_input_price_di"]
    feats["tk_el_spread"] = df["tk_el_output_price_di"] - df["tk_el_input_price_di"]
    feats["tk_el_dom_sd"] = df["tk_el_dom_sd_di"]
    feats["tk_el_ov_sd"] = df["tk_el_ov_sd_di"]
    feats["tk_el_inv"] = df["tk_el_inventory_di"]
    feats["tk_el_cap"] = df["tk_el_capacity_di"]
    feats["tk_el_emp"] = df["tk_el_employment_di"]
    feats["jp_iip_caputil"] = df["iip_cap_util_2020"]
    feats["jp_iip_invratio"] = df["iip_inv_ratio_2020"]
    return feats


def eval_layered_ols(
    target_yoy: pd.Series,
    feats: pd.DataFrame,
    cols: list[str],
    train_end: str = "2020-12",
    test_start: str = "2021-01",
    sample_start: str = "2002-01",
) -> dict[str, Any]:
    data = pd.concat([target_yoy.rename("y"), feats[cols]], axis=1).loc[sample_start:].dropna()
    train = data.loc[:train_end]
    test = data.loc[test_start:]
    if len(train) < 60 or len(test) < 24:
        return {"ok": False, "n_train": int(len(train)), "n_test": int(len(test))}

    # Fit train -> predict test (strict out-of-sample)
    X_tr = sm.add_constant(train[cols])
    fit = sm.OLS(train["y"], X_tr).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
    pred_tr = fit.predict(X_tr)
    pred_te = fit.predict(sm.add_constant(test[cols], has_constant="add"))

    err_tr = train["y"] - pred_tr
    err_te = test["y"] - pred_te

    # Full-sample fit to see structural variance explained (upper bound in-sample)
    fit_full = sm.OLS(data["y"], sm.add_constant(data[cols])).fit(cov_type="HAC", cov_kwds={"maxlags": 12})

    return {
        "ok": True,
        "n_train": int(len(train)),
        "n_test": int(len(test)),
        "train_r2": round(float(fit.rsquared), 3),
        "train_adj_r2": round(float(fit.rsquared_adj), 3),
        "full_r2": round(float(fit_full.rsquared), 3),
        "full_adj_r2": round(float(fit_full.rsquared_adj), 3),
        "train_mae": round(float(err_tr.abs().mean()), 2),
        "train_rmse": round(float(np.sqrt((err_tr**2).mean())), 2),
        "test_mae": round(float(err_te.abs().mean()), 2),
        "test_rmse": round(float(np.sqrt((err_te**2).mean())), 2),
        "test_bias": round(float(err_te.mean()), 2),
        "test_corr": round(float(test["y"].corr(pred_te)), 3),
        "full_resid_std": round(float(fit_full.resid.std()), 2),
        "y_std_full": round(float(data["y"].std()), 2),
        "y_std_test": round(float(test["y"].std()), 2),
        "pred_series_dates": [d.strftime("%Y-%m") for d in data.index],
        "actual_yoy": round_list(data["y"]),
        "pred_oos": round_list(pd.concat([pred_tr, pred_te])),
        "pred_full": round_list(fit_full.predict(sm.add_constant(data[cols]))),
        "resid_full": round_list(fit_full.resid),
        "coefs_full": {
            k: {
                "coef": round(float(fit_full.params[k]), 4),
                "se": round(float(fit_full.bse[k]), 4),
                "p": round(float(fit_full.pvalues[k]), 4),
            }
            for k in ["const"] + cols
        },
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df = load_all()
    feats = build_feature_table(df)

    # 1. Sub-item snapshot & volatility profile
    items_catalog = [
        ("el_cgpi_total", "電子部品・デバイス（類別総合）"),
        ("el_cgpi_ic", "集積回路（IC）"),
        ("el_cgpi_silicon_wafer", "シリコンウエハ"),
        ("el_cgpi_pcb", "プリント配線板（PCB）"),
        ("el_cgpi_capacitor", "電子機器用コンデンサ"),
        ("el_cgpi_resistor", "電子機器用抵抗器"),
        ("el_cgpi_diode", "ダイオード・整流素子"),
        ("el_cgpi_transistor", "トランジスタ"),
        ("el_cgpi_opto", "光電変換素子"),
        ("el_cgpi_crystal", "水晶振動子"),
        ("el_cgpi_lcd", "液晶パネル"),
        ("el_cgpi_transformer", "電子機器用変成器"),
        ("el_cgpi_connector", "接続部品（2015-）"),
        ("el_cgpi_magnetic", "磁性材部品（2015-）"),
    ]
    item_profiles: list[dict[str, Any]] = []
    for col, label in items_catalog:
        if col not in df.columns:
            continue
        s = df[col].dropna()
        if len(s) < 24:
            continue
        yoy = pct_yoy(s).dropna()
        mom = log_mom(s).dropna()
        recent_yoy = yoy.loc["2020-01":]
        # FX sensitivity (MoM lag 0)
        fx_corr = best_cross_corr(log_mom(df["usd_jpy_avg"]).loc["2015-01":], mom.loc["2015-01":], max_lag=6)
        cu_corr = best_cross_corr(log_yoy(df["wb_copper"]).loc["2015-01":], log_yoy(s).loc["2015-01":], max_lag=12)
        item_profiles.append(
            {
                "key": col,
                "label": label,
                "start": s.index.min().strftime("%Y-%m"),
                "end": s.index.max().strftime("%Y-%m"),
                "latest_index": round(float(s.iloc[-1]), 1),
                "latest_yoy_pct": round(float(yoy.iloc[-1]), 2),
                "std_yoy_2020": round(float(recent_yoy.std()), 2),
                "fx_mom_best_lag": fx_corr["lag"],
                "fx_mom_best_r": fx_corr["corr"],
                "cu_yoy_best_lag": cu_corr["lag"],
                "cu_yoy_best_r": cu_corr["corr"],
            }
        )

    # 2. Lead-lag scan for 電子部品・デバイス (類別総合)
    target_total = log_yoy(df["el_cgpi_total"])
    target_total_mom = log_mom(df["el_cgpi_total"])
    drivers = [
        ("usd_jpy_avg", "ドル円（月中平均）", "level"),
        ("wb_copper", "銅（世銀）", "level"),
        ("wb_aluminum", "アルミ（世銀）", "level"),
        ("mat_cgpi_gold", "金地金（国内CGPI）", "level"),
        ("mat_cgpi_silver", "銀地金（国内CGPI）", "level"),
        ("wb_tin", "すず（世銀）", "level"),
        ("wb_nickel", "ニッケル（世銀）", "level"),
        ("cgpi_plastics", "プラスチック製品（国内）", "level"),
        ("cgpi_utilities_adj_summer", "電力・ガス・水道（除夏季）", "level"),
        ("el_cgpi_silicon_wafer", "シリコンウエハ（国内）", "level"),
        ("sppi_ocean_freight", "外航貨物輸送（SPPI）", "level"),
        ("el_ipi_fx_total", "電子部品輸入（契約通貨）", "level"),
        ("el_ipi_jpy_total", "電子部品輸入（円ベース）", "level"),
        ("fred_us_ppi_elec_comp", "米国PPI 電子部品", "level"),
        ("fred_us_ppi_semi_elec_mfg", "米国PPI 半導体・電子部品", "level"),
        ("fred_us_ip_semi_elec", "米国鉱工業生産 半導体・電子", "level"),
        ("tk_el_output_price_di", "短観・電気機械 販売価格DI", "di"),
        ("tk_el_input_price_di", "短観・電気機械 仕入価格DI", "di"),
        ("tk_el_dom_sd_di", "短観・電気機械 国内需給DI", "di"),
        ("tk_el_ov_sd_di", "短観・電気機械 海外需給DI", "di"),
        ("tk_el_inventory_di", "短観・電気機械 在庫水準DI", "di"),
    ]
    driver_lags: list[dict[str, Any]] = []
    for col, label, kind in drivers:
        if col not in df.columns:
            continue
        if kind == "level":
            yoy_cc = best_cross_corr(log_yoy(df[col]).loc["2002-01":], target_total.loc["2002-01":], max_lag=12)
            mom_cc = best_cross_corr(log_mom(df[col]).loc["2002-01":], target_total_mom.loc["2002-01":], max_lag=9)
        else:
            yoy_cc = best_cross_corr(df[col].loc["2002-01":], target_total.loc["2002-01":], max_lag=12)
            mom_cc = best_cross_corr(df[col].diff(3).loc["2002-01":], target_total_mom.loc["2002-01":], max_lag=9)
        driver_lags.append(
            {
                "key": col,
                "label": label,
                "kind": kind,
                "yoy_lag": yoy_cc["lag"],
                "yoy_r": yoy_cc["corr"],
                "mom_lag": mom_cc["lag"],
                "mom_r": mom_cc["corr"],
            }
        )

    # 3. Layered explainability experiment (where is the limit?)
    layer1_cols = [
        "fx_usdjpy_yoy",
        "mat_copper_yoy",
        "mat_gold_yoy",
        "mat_silver_yoy",
        "mat_al_yoy",
        "mat_plastics_yoy",
        "mat_utilities_yoy",
        "mat_wafer_yoy",
    ]
    layer2_cols = layer1_cols + [
        "gl_us_ppi_elec_yoy",
        "gl_us_caputil_semi",
        "gl_el_ipi_fx_yoy",
    ]
    layer3_cols = layer2_cols + [
        "tk_el_out_px",
        "tk_el_in_px",
        "tk_el_dom_sd",
        "tk_el_ov_sd",
        "tk_el_inv",
    ]

    def run_all_layers(target_col: str, label: str) -> dict[str, Any]:
        y = log_yoy(df[target_col])
        l1 = [c for c in layer1_cols if not (target_col == "el_cgpi_silicon_wafer" and c == "mat_wafer_yoy")]
        l2 = [c for c in layer2_cols if not (target_col == "el_cgpi_silicon_wafer" and c == "mat_wafer_yoy")]
        l3 = [c for c in layer3_cols if not (target_col == "el_cgpi_silicon_wafer" and c == "mat_wafer_yoy")]
        return {
            "key": target_col,
            "label": label,
            "layer1_materials": eval_layered_ols(y, feats, l1),
            "layer2_plus_global": eval_layered_ols(y, feats, l2),
            "layer3_plus_tankan": eval_layered_ols(y, feats, l3),
        }

    layered_targets = [
        ("el_cgpi_total", "電子部品・デバイス（総合）"),
        ("el_cgpi_ic", "集積回路（IC）"),
        ("el_cgpi_pcb", "プリント配線板（PCB）"),
        ("el_cgpi_capacitor", "電子機器用コンデンサ"),
        ("el_cgpi_resistor", "電子機器用抵抗器"),
        ("el_cgpi_diode", "ダイオード・整流素子"),
        ("el_cgpi_crystal", "水晶振動子"),
        ("el_cgpi_silicon_wafer", "シリコンウエハ"),
    ]
    layered_results = [run_all_layers(c, lbl) for c, lbl in layered_targets]

    # Also test short-run monthly change (MoM) R² to show the strict short-term predictability limit!
    mom_cols = [
        "fx_usdjpy_m", "cu_m", "au_m", "ag_m", "pl_m", "el_ipi_fx_m", "us_ppi_el_m", "tk_out_d", "tk_sd_d"
    ]
    mf = pd.DataFrame(
        {
            "y": log_mom(df["el_cgpi_total"]),
            "fx_usdjpy_m": log_mom(df["usd_jpy_avg"]),
            "cu_m": log_mom(df["wb_copper"]),
            "au_m": log_mom(df["mat_cgpi_gold"]),
            "ag_m": log_mom(df["mat_cgpi_silver"]),
            "pl_m": log_mom(df["cgpi_plastics"]),
            "el_ipi_fx_m": log_mom(df["el_ipi_fx_discrete"]),
            "us_ppi_el_m": log_mom(df["fred_us_ppi_elec_comp"]),
            "tk_out_d": df["tk_el_output_price_di"].diff(3),
            "tk_sd_d": df["tk_el_dom_sd_di"].diff(3),
        }
    ).loc["2002-01":].dropna()
    fit_mom_l1 = sm.OLS(mf["y"], sm.add_constant(mf[["fx_usdjpy_m", "cu_m", "au_m", "ag_m", "pl_m"]])).fit()
    fit_mom_all = sm.OLS(mf["y"], sm.add_constant(mf[mom_cols])).fit()

    # 4. Asymmetry & bargaining-power regime test (up vs down copper/FX, tight vs loose Tankan demand)
    asym_df = pd.DataFrame(
        {
            "y": log_mom(df["el_cgpi_total"]),
            "fx_pos": log_mom(df["usd_jpy_avg"]).clip(lower=0),
            "fx_neg": log_mom(df["usd_jpy_avg"]).clip(upper=0),
            "cu_pos": log_mom(df["wb_copper"]).clip(lower=0),
            "cu_neg": log_mom(df["wb_copper"]).clip(upper=0),
            "au_pos": log_mom(df["mat_cgpi_gold"]).clip(lower=0),
            "au_neg": log_mom(df["mat_cgpi_gold"]).clip(upper=0),
            "sd_di": df["tk_el_dom_sd_di"],
            "cu_yoy": log_yoy(df["wb_copper"]),
            "y_yoy": log_yoy(df["el_cgpi_total"]),
        }
    ).loc["2002-01":].dropna()
    fit_asym = sm.OLS(
        asym_df["y"],
        sm.add_constant(asym_df[["fx_pos", "fx_neg", "cu_pos", "cu_neg", "au_pos", "au_neg"]]),
    ).fit(cov_type="HAC", cov_kwds={"maxlags": 6})

    # Tight vs loose demand regime for YoY cost pass-through (using copper + FX + gold composite shock)
    sd_med = float(asym_df["sd_di"].median())
    tight = asym_df[asym_df["sd_di"] >= sd_med]
    loose = asym_df[asym_df["sd_di"] < sd_med]
    tight_fit = sm.OLS(tight["y_yoy"], sm.add_constant(tight[["cu_yoy"]])).fit(cov_type="HAC", cov_kwds={"maxlags": 6})
    loose_fit = sm.OLS(loose["y_yoy"], sm.add_constant(loose[["cu_yoy"]])).fit(cov_type="HAC", cov_kwds={"maxlags": 6})

    # 5. Residual inspection on main target (el_cgpi_total Layer 3)
    main_l3 = layered_results[0]["layer3_plus_tankan"]
    res_pairs = [
        {"date": d, "actual": a, "pred": p, "resid": r}
        for d, a, p, r in zip(
            main_l3["pred_series_dates"],
            main_l3["actual_yoy"],
            main_l3["pred_full"],
            main_l3["resid_full"],
        )
        if r is not None
    ]
    top_resid = sorted(res_pairs, key=lambda x: abs(x["resid"]), reverse=True)[:8]

    # Slim down per-item series for JSON (keep full series only for main target)
    compact_layered = []
    for lr in layered_results:
        entry = {"key": lr["key"], "label": lr["label"]}
        for lk in ("layer1_materials", "layer2_plus_global", "layer3_plus_tankan"):
            m = dict(lr[lk])
            if lr["key"] != "el_cgpi_total":
                for drop_k in ("pred_series_dates", "actual_yoy", "pred_oos", "pred_full", "resid_full"):
                    m.pop(drop_k, None)
            entry[lk] = m
        compact_layered.append(entry)

    output = {
        "target_description": "日本の電子部品・デバイス（国内企業物価指数・2020=100）および主要サブ品目",
        "sample_window": "2002-01 〜 2026-11（学習: 〜2020-12 / 検証: 2021-01〜）",
        "item_profiles": item_profiles,
        "driver_lags": driver_lags,
        "layered_models": compact_layered,
        "mom_limit": {
            "n": int(len(mf)),
            "layer1_r2": round(float(fit_mom_l1.rsquared), 3),
            "layer3_r2": round(float(fit_mom_all.rsquared), 3),
            "y_mom_std": round(float(mf["y"].std()), 2),
        },
        "asymmetry": {
            "n": int(len(asym_df)),
            "fx_up_coef": round(float(fit_asym.params["fx_pos"]), 4),
            "fx_down_coef": round(float(fit_asym.params["fx_neg"]), 4),
            "cu_up_coef": round(float(fit_asym.params["cu_pos"]), 4),
            "cu_down_coef": round(float(fit_asym.params["cu_neg"]), 4),
            "au_up_coef": round(float(fit_asym.params["au_pos"]), 4),
            "au_down_coef": round(float(fit_asym.params["au_neg"]), 4),
            "tankan_sd_median": sd_med,
            "copper_beta_when_tight": round(float(tight_fit.params["cu_yoy"]), 4),
            "copper_r2_when_tight": round(float(tight_fit.rsquared), 3),
            "copper_beta_when_loose": round(float(loose_fit.params["cu_yoy"]), 4),
            "copper_r2_when_loose": round(float(loose_fit.rsquared), 3),
        },
        "top_unexplained_months": top_resid,
        "tankan_latest": {
            "date": df["tk_el_output_price_di"].dropna().index.max().strftime("%Y-%m"),
            "output_price_di": float(df["tk_el_output_price_di"].dropna().iloc[-1]),
            "input_price_di": float(df["tk_el_input_price_di"].dropna().iloc[-1]),
            "dom_sd_di": float(df["tk_el_dom_sd_di"].dropna().iloc[-1]),
            "ov_sd_di": float(df["tk_el_ov_sd_di"].dropna().iloc[-1]),
            "inventory_di": float(df["tk_el_inventory_di"].dropna().iloc[-1]),
        },
    }

    out_path = OUT_DIR / "electronics_analysis.json"
    out_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")

    print("\n=== SUB-ITEM PROFILES (latest YoY & FX/Cu corr) ===")
    for p in item_profiles:
        print(f"  {p['label']:22s} | YoY {p['latest_yoy_pct']:+6.2f}% | std(2020-)={p['std_yoy_2020']:5.2f} | FX lag={p['fx_mom_best_lag']}m r={p['fx_mom_best_r']:+.3f} | Cu lag={p['cu_yoy_best_lag']:2d}m r={p['cu_yoy_best_r']:+.3f}")

    print("\n=== LAYERED EXPLAINABILITY (In-sample R2 / OOS 2021-2026 MAE & r) ===")
    for lr in layered_results:
        l1, l2, l3 = lr["layer1_materials"], lr["layer2_plus_global"], lr["layer3_plus_tankan"]
        print(f"  {lr['label']:18s} | L1(素材): R2={l1['full_r2']:.3f} OOS_MAE={l1['test_mae']:.2f} r={l1['test_corr']:+.3f} | L2(+海外): R2={l2['full_r2']:.3f} OOS_MAE={l2['test_mae']:.2f} r={l2['test_corr']:+.3f} | L3(+短観): R2={l3['full_r2']:.3f} OOS_MAE={l3['test_mae']:.2f} r={l3['test_corr']:+.3f}")

    print("\n=== SHORT-TERM MoM LIMIT ===")
    print(" ", output["mom_limit"])
    print("\n=== ASYMMETRY & DEMAND REGIME ===")
    print(" ", output["asymmetry"])
    print("\n=== TOP UNEXPLAINED RESIDUAL MONTHS (Layer 3 full) ===")
    for m in top_resid[:6]:
        print(f"  {m['date']} | actual={m['actual']:+.2f}% pred={m['pred']:+.2f}% resid={m['resid']:+.2f}pt")


if __name__ == "__main__":
    main()
