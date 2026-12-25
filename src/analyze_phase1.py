"""Phase 1 exploratory & interpretable modeling analysis on BOJ CGPI/IPI/FX/SPPI/FD-ID data.

Produces compact derived JSON at data/processed/phase1_results.json
for both research review and the interactive Phase 1 HTML report / web app.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm

RAW_CSV = Path("data/raw/boj_monthly.csv")
MANIFEST_JSON = Path("data/raw/boj_manifest.json")
OUT_DIR = Path("data/processed")


def log_yoy(s: pd.Series) -> pd.Series:
    """Exact additive log year-over-year change in percent (100 * ln(x_t / x_{t-12}))."""
    return 100.0 * np.log(s / s.shift(12))


def pct_yoy(s: pd.Series) -> pd.Series:
    """Standard percentage year-over-year change."""
    return 100.0 * (s / s.shift(12) - 1.0)


def log_mom(s: pd.Series) -> pd.Series:
    """Log month-over-month change in percent."""
    return 100.0 * np.log(s / s.shift(1))


def cross_corr(lead: pd.Series, target: pd.Series, max_lag: int = 18) -> list[dict[str, Any]]:
    """Compute corr(lead_{t-k}, target_t) for k = 0..max_lag."""
    out: list[dict[str, Any]] = []
    for k in range(max_lag + 1):
        pair = pd.concat([lead.shift(k), target], axis=1).dropna()
        if len(pair) < 36:
            continue
        r = float(pair.iloc[:, 0].corr(pair.iloc[:, 1]))
        out.append({"lag": k, "corr": round(r, 4), "n": int(len(pair))})
    return out


def best_lag(cc: list[dict[str, Any]]) -> dict[str, Any]:
    if not cc:
        return {"lag": None, "corr": None, "n": 0}
    return max(cc, key=lambda x: abs(x["corr"]))


def round_list(s: pd.Series, ndigits: int = 2) -> list[float | None]:
    return [None if pd.isna(v) else round(float(v), ndigits) for v in s]


def compute_snapshot(df: pd.DataFrame) -> dict[str, Any]:
    key_labels = {
        "ipi_jpy_total": "輸入物価（円ベース・総平均）",
        "ipi_fx_total": "輸入物価（契約通貨ベース・総平均）",
        "cgpi_ex_tax_total": "国内企業物価（除く消費税・総平均）",
        "cgpi_total": "国内企業物価（税込・総平均）",
        "epi_jpy_total": "輸出物価（円ベース・総平均）",
        "usd_jpy_avg": "ドル円（東京市場・月中平均）",
        "sppi_ex_tax_total": "企業向けサービス価格（除く消費税）",
        "sppi_ocean_freight": "外航貨物輸送（SPPI）",
        "stage1_total": "FD-ID ステージ1（総合）",
        "stage2_total": "FD-ID ステージ2（総合）",
        "stage3_total": "FD-ID ステージ3（総合）",
        "stage4_total": "FD-ID ステージ4（総合）",
        "final_total": "FD-ID 最終需要（除輸出・総合）",
        "final_dom_goods": "FD-ID 最終需要（国内財）",
        "final_services": "FD-ID 最終需要（サービス）",
    }
    items: list[dict[str, Any]] = []
    for col, label in key_labels.items():
        if col not in df.columns:
            continue
        s = df[col].dropna()
        if len(s) < 13:
            continue
        latest_dt = s.index[-1]
        val = float(s.iloc[-1])
        yoy = float(100.0 * (s.iloc[-1] / s.iloc[-13] - 1.0))
        mom = float(100.0 * (s.iloc[-1] / s.iloc[-2] - 1.0))
        mom3_ann = float(100.0 * ((s.iloc[-1] / s.iloc[-4]) ** 4 - 1.0))
        items.append(
            {
                "key": col,
                "label": label,
                "date": latest_dt.strftime("%Y-%m"),
                "value": round(val, 2),
                "yoy_pct": round(yoy, 2),
                "mom_pct": round(mom, 2),
                "mom3_ann_pct": round(mom3_ann, 2),
            }
        )
    return {"items": items}


def build_fx_decomposition(df: pd.DataFrame) -> dict[str, Any]:
    """Decompose IPI (JPY) log YoY into contract-currency component + FX component."""
    jpy_yoy = log_yoy(df["ipi_jpy_total"])
    fx_base_yoy = log_yoy(df["ipi_fx_total"])
    fx_contrib = jpy_yoy - fx_base_yoy
    usdjpy_yoy = log_yoy(df["usd_jpy_avg"])

    sub = pd.DataFrame(
        {
            "ipi_jpy_log_yoy": jpy_yoy,
            "contract_ccy_log_yoy": fx_base_yoy,
            "fx_effect_log_yoy": fx_contrib,
            "usdjpy_log_yoy": usdjpy_yoy,
            "cgpi_ex_tax_log_yoy": log_yoy(df["cgpi_ex_tax_total"]),
            "sppi_ex_tax_log_yoy": log_yoy(df["sppi_ex_tax_total"]),
        }
    ).loc["2000-01":]

    # Category decomposition at latest common date
    cat_pairs = [
        ("total", "総平均", "ipi_jpy_total", "ipi_fx_total"),
        ("energy", "石油・石炭・天然ガス", "ipi_jpy_energy", "ipi_fx_energy"),
        ("food", "飲食料品・農水産物", "ipi_jpy_food", "ipi_fx_food"),
        ("metals", "金属・同製品", "ipi_jpy_metals", "ipi_fx_metals"),
        ("chemicals", "化学製品", "ipi_jpy_chemicals", "ipi_fx_chemicals"),
        ("electronics", "電気・電子機器", "ipi_jpy_electronics", "ipi_fx_electronics"),
    ]
    categories: list[dict[str, Any]] = []
    for key, label, cj, cf in cat_pairs:
        s_j = log_yoy(df[cj]).dropna()
        s_f = log_yoy(df[cf]).dropna()
        common = s_j.index.intersection(s_f.index)
        dt = common.max()
        tot = float(s_j.loc[dt])
        ccy = float(s_f.loc[dt])
        fxe = tot - ccy
        categories.append(
            {
                "key": key,
                "label": label,
                "date": dt.strftime("%Y-%m"),
                "total_log_yoy": round(tot, 2),
                "contract_ccy_log_yoy": round(ccy, 2),
                "fx_effect_log_yoy": round(fxe, 2),
                "total_pct_yoy": round(float(pct_yoy(df[cj]).loc[dt]), 2),
            }
        )

    # FX pass-through from USD/JPY MoM -> implied FX factor MoM
    implied_fx_mom = log_mom(df["ipi_jpy_total"] / df["ipi_fx_total"])
    usdjpy_mom = log_mom(df["usd_jpy_avg"])
    fx_mom_cc = cross_corr(usdjpy_mom.loc["2000-01":], implied_fx_mom.loc["2000-01":], max_lag=6)

    # Bucket OLS on USD/JPY MoM -> implied FX factor MoM (how fast USD/JPY moves hit IPI)
    reg_df = pd.DataFrame(
        {
            "y": implied_fx_mom,
            "x0": usdjpy_mom,
            "x1": usdjpy_mom.shift(1),
            "x2": usdjpy_mom.shift(2),
            "x3": usdjpy_mom.shift(3),
        }
    ).loc["2000-01":].dropna()
    X = sm.add_constant(reg_df[["x0", "x1", "x2", "x3"]])
    res = sm.OLS(reg_df["y"], X).fit(cov_type="HAC", cov_kwds={"maxlags": 6})
    fx_passthrough_coefs = [
        {"lag": k, "coef": round(float(res.params[f"x{k}"]), 4), "se": round(float(res.bse[f"x{k}"]), 4)}
        for k in range(4)
    ]

    return {
        "dates": [d.strftime("%Y-%m") for d in sub.index],
        "ipi_jpy_log_yoy": round_list(sub["ipi_jpy_log_yoy"]),
        "contract_ccy_log_yoy": round_list(sub["contract_ccy_log_yoy"]),
        "fx_effect_log_yoy": round_list(sub["fx_effect_log_yoy"]),
        "usdjpy_log_yoy": round_list(sub["usdjpy_log_yoy"]),
        "cgpi_ex_tax_log_yoy": round_list(sub["cgpi_ex_tax_log_yoy"]),
        "sppi_ex_tax_log_yoy": round_list(sub["sppi_ex_tax_log_yoy"]),
        "categories_latest": categories,
        "usdjpy_to_implied_fx_mom_cc": fx_mom_cc,
        "usdjpy_to_implied_fx_ols": {
            "r2": round(float(res.rsquared), 4),
            "n": int(res.nobs),
            "cum_coef_0_3": round(float(sum(res.params[f"x{k}"] for k in range(4))), 4),
            "coefs": fx_passthrough_coefs,
        },
    }


def build_pass_through(df: pd.DataFrame) -> dict[str, Any]:
    """Cross-correlations across the domestic supply chain (PR01/PR02/PR04)."""
    pairs = [
        ("ipi_to_cgpi", "輸入物価（円） → 国内企業物価（除税）", "ipi_jpy_total", "cgpi_ex_tax_total"),
        ("ipi_to_stage1", "輸入物価（円） → ステージ1（総合）", "ipi_jpy_total", "stage1_total"),
        ("ipi_to_stage2", "輸入物価（円） → ステージ2（総合）", "ipi_jpy_total", "stage2_total"),
        ("ipi_to_stage3", "輸入物価（円） → ステージ3（総合）", "ipi_jpy_total", "stage3_total"),
        ("ipi_to_stage4", "輸入物価（円） → ステージ4（総合）", "ipi_jpy_total", "stage4_total"),
        ("ipi_to_final_dom", "輸入物価（円） → 最終需要（国内財）", "ipi_jpy_total", "final_dom_goods"),
        ("ipi_to_final_svc", "輸入物価（円） → 最終需要（サービス）", "ipi_jpy_total", "final_services"),
        ("ipi_to_sppi", "輸入物価（円） → 企業向けサービス（除国際運輸）", "ipi_jpy_total", "sppi_ex_intl_trans"),
        ("ocean_to_ipi", "外航貨物輸送 → 輸入物価（円）", "sppi_ocean_freight", "ipi_jpy_total"),
        ("stage1_to_stage4", "ステージ1 → ステージ4（総合）", "stage1_total", "stage4_total"),
        ("cgpi_to_sppi", "国内企業物価（除税） → 企業向けサービス（除国際運輸）", "cgpi_ex_tax_total", "sppi_ex_intl_trans"),
        # Category pairs
        ("cat_energy", "輸入エネルギー → 国内石油・石炭製品", "ipi_jpy_energy", "cgpi_petroleum_coal"),
        ("cat_utilities", "輸入エネルギー → 国内電力・都市ガス・水道", "ipi_jpy_energy", "cgpi_utilities"),
        ("cat_chemicals", "輸入化学製品 → 国内化学製品", "ipi_jpy_chemicals", "cgpi_chemicals"),
        ("cat_iron", "輸入金属 → 国内鉄鋼", "ipi_jpy_metals", "cgpi_iron_steel"),
        ("cat_nonferrous", "輸入金属 → 国内非鉄金属", "ipi_jpy_metals", "cgpi_nonferrous"),
        ("cat_food", "輸入飲食料品 → 国内飲食料品", "ipi_jpy_food", "cgpi_food"),
    ]

    results: list[dict[str, Any]] = []
    for key, label, lead_col, tgt_col in pairs:
        yoy_cc = cross_corr(log_yoy(df[lead_col]).loc["2000-01":], log_yoy(df[tgt_col]).loc["2000-01":], max_lag=18)
        mom_cc = cross_corr(log_mom(df[lead_col]).loc["2000-01":], log_mom(df[tgt_col]).loc["2000-01":], max_lag=12)
        results.append(
            {
                "key": key,
                "label": label,
                "lead_col": lead_col,
                "target_col": tgt_col,
                "yoy_best": best_lag(yoy_cc),
                "mom_best": best_lag(mom_cc),
                "yoy_cc": yoy_cc,
                "mom_cc": mom_cc,
            }
        )

    # Supply chain YoY time series for visualization (2015-01 onwards for clarity)
    stage_cols = ["ipi_jpy_total", "stage1_total", "stage2_total", "stage3_total", "stage4_total", "final_dom_goods", "final_services"]
    st = pd.DataFrame({c: log_yoy(df[c]) for c in stage_cols}).loc["2015-01":]

    return {
        "pairs": results,
        "stage_series": {
            "dates": [d.strftime("%Y-%m") for d in st.index],
            **{c: round_list(st[c]) for c in stage_cols},
        },
    }


def build_interpretable_models(df: pd.DataFrame) -> dict[str, Any]:
    """Build simple, transparent econometric models + out-of-sample backtest (2021-2026)."""
    y_mom = log_mom(df["cgpi_ex_tax_total"])
    ccy_mom = log_mom(df["ipi_fx_total"])
    fx_mom = log_mom(df["ipi_jpy_total"] / df["ipi_fx_total"])
    ipi_mom = log_mom(df["ipi_jpy_total"])

    # --- Model A: Monthly pass-through decomposition (bucketed distributed lag OLS) ---
    # Using non-overlapping lag buckets keeps coefficients interpretable and reduces collinearity.
    mdf = pd.DataFrame(
        {
            "y": y_mom,
            "ccy_0": ccy_mom,
            "ccy_1_2": (ccy_mom.shift(1) + ccy_mom.shift(2)) / 2.0,
            "ccy_3_6": sum(ccy_mom.shift(k) for k in range(3, 7)) / 4.0,
            "ccy_7_12": sum(ccy_mom.shift(k) for k in range(7, 13)) / 6.0,
            "fx_0": fx_mom,
            "fx_1_2": (fx_mom.shift(1) + fx_mom.shift(2)) / 2.0,
            "fx_3_6": sum(fx_mom.shift(k) for k in range(3, 7)) / 4.0,
            "fx_7_12": sum(fx_mom.shift(k) for k in range(7, 13)) / 6.0,
        }
    ).loc["1996-01":].dropna()

    # Check if consumption tax-excluded CGPI removes 1997/2014/2019 tax jumps cleanly!
    train_a = mdf.loc[:"2020-12"]
    test_a = mdf.loc["2021-01":]

    cols_a = ["ccy_0", "ccy_1_2", "ccy_3_6", "ccy_7_12", "fx_0", "fx_1_2", "fx_3_6", "fx_7_12"]
    fit_a = sm.OLS(train_a["y"], sm.add_constant(train_a[cols_a])).fit(cov_type="HAC", cov_kwds={"maxlags": 12})

    # Also fit on full sample to inspect stable structural coefficients (and compare regimes!)
    fit_a_full = sm.OLS(mdf["y"], sm.add_constant(mdf[cols_a])).fit(cov_type="HAC", cov_kwds={"maxlags": 12})

    # Cumulative pass-through weights by horizon (per +1% shock to ccy or fx at t=0)
    def expand_cumulative(model_fit: sm.regression.linear_model.RegressionResultsWrapper, prefix: str) -> list[float]:
        # Per-month marginal impact at lag k=0..12
        marginal = []
        for k in range(13):
            if k == 0:
                marginal.append(float(model_fit.params[f"{prefix}_0"]))
            elif k in (1, 2):
                marginal.append(float(model_fit.params[f"{prefix}_1_2"]) / 2.0)
            elif 3 <= k <= 6:
                marginal.append(float(model_fit.params[f"{prefix}_3_6"]) / 4.0)
            else:
                marginal.append(float(model_fit.params[f"{prefix}_7_12"]) / 6.0)
        return [round(float(v), 4) for v in np.cumsum(marginal)]

    # Backtest: predict monthly log change, reconstruct 12m rolling YoY log change
    pred_mom_all = fit_a.predict(sm.add_constant(mdf[cols_a]))
    yoy_actual = mdf["y"].rolling(12).sum()
    yoy_pred = pred_mom_all.rolling(12).sum()
    # Dynamic YoY decomposition contributions
    const_yoy = pd.Series(float(fit_a.params["const"]), index=mdf.index).rolling(12).sum()
    ccy_yoy_contrib = (
        sum(fit_a.params[c] * mdf[c] for c in ["ccy_0", "ccy_1_2", "ccy_3_6", "ccy_7_12"])
    ).rolling(12).sum()
    fx_yoy_contrib = (
        sum(fit_a.params[c] * mdf[c] for c in ["fx_0", "fx_1_2", "fx_3_6", "fx_7_12"])
    ).rolling(12).sum()

    bt = pd.DataFrame(
        {
            "actual_yoy": yoy_actual,
            "pred_yoy": yoy_pred,
            "resid_yoy": yoy_actual - yoy_pred,
            "ccy_contrib": ccy_yoy_contrib,
            "fx_contrib": fx_yoy_contrib,
            "const_contrib": const_yoy,
        }
    ).loc["2000-01":].dropna()

    bt_train = bt.loc[:"2020-12"]
    bt_test = bt.loc["2021-01":]

    def metrics(sub: pd.DataFrame) -> dict[str, Any]:
        err = sub["actual_yoy"] - sub["pred_yoy"]
        return {
            "n": int(len(sub)),
            "mae": round(float(err.abs().mean()), 2),
            "rmse": round(float(np.sqrt((err ** 2).mean())), 2),
            "bias": round(float(err.mean()), 2),
            "corr": round(float(sub["actual_yoy"].corr(sub["pred_yoy"])), 3),
        }

    # --- Model B: Regime comparison (long-term structural shift in pass-through!) ---
    regimes = [
        ("deflation_1996_2012", "1996-2012（デフレ期）", "1996-01", "2012-12"),
        ("abenomics_2013_2019", "2013-2019（緩和・円安期）", "2013-01", "2019-12"),
        ("post_covid_2020_2026", "2020-2026（コロナ後・転嫁期）", "2020-01", "2026-12"),
    ]
    regime_stats: list[dict[str, Any]] = []
    for rkey, rlabel, rs, re in regimes:
        sub_r = pd.DataFrame(
            {
                "y": y_mom,
                "ipi_0_2": sum(ipi_mom.shift(k) for k in range(0, 3)) / 3.0,
                "ipi_3_6": sum(ipi_mom.shift(k) for k in range(3, 7)) / 4.0,
                "ipi_7_12": sum(ipi_mom.shift(k) for k in range(7, 13)) / 6.0,
            }
        ).loc[rs:re].dropna()
        fit_r = sm.OLS(sub_r["y"], sm.add_constant(sub_r[["ipi_0_2", "ipi_3_6", "ipi_7_12"]])).fit(
            cov_type="HAC", cov_kwds={"maxlags": 6}
        )
        cum_pt = float(fit_r.params["ipi_0_2"] + fit_r.params["ipi_3_6"] + fit_r.params["ipi_7_12"])
        ann_const = float(fit_r.params["const"] * 12.0)
        regime_stats.append(
            {
                "key": rkey,
                "label": rlabel,
                "n": int(fit_r.nobs),
                "cum_passthrough_12m": round(cum_pt, 3),
                "annualized_baseline_pct": round(ann_const, 2),
                "r2": round(float(fit_r.rsquared), 3),
                "avg_cgpi_yoy": round(float(log_yoy(df["cgpi_ex_tax_total"]).loc[rs:re].mean()), 2),
                "avg_sppi_yoy": round(float(log_yoy(df["sppi_ex_tax_total"]).loc[rs:re].mean()), 2),
                "avg_ipi_yoy": round(float(log_yoy(df["ipi_jpy_total"]).loc[rs:re].mean()), 2),
            }
        )

    # --- Model C: Medium-term direct forecast (6 months ahead CGPI YoY) ---
    # Uses only information available at month t to predict CGPI (ex-tax) YoY at t+6.
    y_cgpi_yoy = log_yoy(df["cgpi_ex_tax_total"])
    y_ipi_yoy = log_yoy(df["ipi_jpy_total"])
    y_sppi_yoy = log_yoy(df["sppi_ex_intl_trans"])
    gap_s1_s4 = log_yoy(df["stage1_total"]) - log_yoy(df["stage4_total"])

    fdf = pd.DataFrame(
        {
            "target_t6": y_cgpi_yoy.shift(-6),
            "cgpi_yoy_t": y_cgpi_yoy,
            "ipi_yoy_t": y_ipi_yoy,
            "sppi_yoy_t": y_sppi_yoy,
            "stage_gap_t": gap_s1_s4,
        }
    ).loc["2000-01":].dropna()
    train_f = fdf.loc[:"2020-12"]
    test_f = fdf.loc["2021-01":]
    fcols = ["cgpi_yoy_t", "ipi_yoy_t", "sppi_yoy_t", "stage_gap_t"]
    fit_f = sm.OLS(train_f["target_t6"], sm.add_constant(train_f[fcols])).fit(
        cov_type="HAC", cov_kwds={"maxlags": 12}
    )
    pred_f_test = fit_f.predict(sm.add_constant(test_f[fcols]))
    err_f = test_f["target_t6"] - pred_f_test

    # Latest 6m-ahead projection from the newest common observation
    latest_row_df = pd.DataFrame(
        {
            "cgpi_yoy_t": y_cgpi_yoy,
            "ipi_yoy_t": y_ipi_yoy,
            "sppi_yoy_t": y_sppi_yoy,
            "stage_gap_t": gap_s1_s4,
        }
    ).dropna()
    latest_dt = latest_row_df.index[-1]
    latest_x = latest_row_df.iloc[[-1]]
    latest_x_const = sm.add_constant(latest_x, has_constant="add")
    latest_pred_6m = float(fit_f.predict(latest_x_const).iloc[0])

    # Largest error months in 2021-2026 backtest (for "why did it miss?" analysis)
    abs_err = bt_test["resid_yoy"].abs().sort_values(ascending=False)
    top_misses = [
        {
            "date": d.strftime("%Y-%m"),
            "actual_yoy": round(float(bt_test.loc[d, "actual_yoy"]), 2),
            "pred_yoy": round(float(bt_test.loc[d, "pred_yoy"]), 2),
            "resid_yoy": round(float(bt_test.loc[d, "resid_yoy"]), 2),
        }
        for d in abs_err.head(6).index
    ]

    return {
        "model_a_passthrough": {
            "description": "国内企業物価（除く消費税）前月比を、契約通貨ベース輸入物価と為替要因のラグ・バケットで説明",
            "train_period": "1996-01 to 2020-12",
            "test_period": f"{test_a.index.min().strftime('%Y-%m')} to {test_a.index.max().strftime('%Y-%m')}",
            "train_r2": round(float(fit_a.rsquared), 3),
            "full_r2": round(float(fit_a_full.rsquared), 3),
            "coefs_train": {
                k: {"coef": round(float(fit_a.params[k]), 4), "se": round(float(fit_a.bse[k]), 4), "p": round(float(fit_a.pvalues[k]), 4)}
                for k in ["const"] + cols_a
            },
            "coefs_full": {
                k: {"coef": round(float(fit_a_full.params[k]), 4), "se": round(float(fit_a_full.bse[k]), 4), "p": round(float(fit_a_full.pvalues[k]), 4)}
                for k in ["const"] + cols_a
            },
            "cum_passthrough_train": {
                "horizons": list(range(13)),
                "contract_ccy": expand_cumulative(fit_a, "ccy"),
                "fx_effect": expand_cumulative(fit_a, "fx"),
            },
            "cum_passthrough_full": {
                "horizons": list(range(13)),
                "contract_ccy": expand_cumulative(fit_a_full, "ccy"),
                "fx_effect": expand_cumulative(fit_a_full, "fx"),
            },
            "metrics_train_yoy": metrics(bt_train),
            "metrics_test_yoy": metrics(bt_test),
            "top_misses_2021_2026": top_misses,
            "backtest_series": {
                "dates": [d.strftime("%Y-%m") for d in bt.index],
                "actual_yoy": round_list(bt["actual_yoy"]),
                "pred_yoy": round_list(bt["pred_yoy"]),
                "resid_yoy": round_list(bt["resid_yoy"]),
                "ccy_contrib": round_list(bt["ccy_contrib"]),
                "fx_contrib": round_list(bt["fx_contrib"]),
                "const_contrib": round_list(bt["const_contrib"]),
            },
        },
        "model_b_regimes": regime_stats,
        "model_c_6m_forecast": {
            "description": "t月の国内企業物価・輸入物価・サービス価格・上流下流ギャップから t+6か月後の国内企業物価前年比を予測",
            "train_period": "2000-01 to 2020-12",
            "train_r2": round(float(fit_f.rsquared), 3),
            "test_mae": round(float(err_f.abs().mean()), 2),
            "test_rmse": round(float(np.sqrt((err_f ** 2).mean())), 2),
            "test_n": int(len(test_f)),
            "coefs": {
                k: {"coef": round(float(fit_f.params[k]), 4), "se": round(float(fit_f.bse[k]), 4), "p": round(float(fit_f.pvalues[k]), 4)}
                for k in ["const"] + fcols
            },
            "latest_input_date": latest_dt.strftime("%Y-%m"),
            "latest_target_date": (latest_dt + pd.DateOffset(months=6)).strftime("%Y-%m"),
            "latest_inputs": {k: round(float(latest_x[k].iloc[0]), 2) for k in fcols},
            "latest_pred_log_yoy": round(latest_pred_6m, 2),
        },
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(RAW_CSV, parse_dates=["date"], index_col="date").sort_index()
    manifest = json.loads(MANIFEST_JSON.read_text(encoding="utf-8"))

    results = {
        "attribution": {
            "source": "日本銀行 時系列統計データ検索サイト API",
            "url": "https://www.stat-search.boj.or.jp/",
            "disclaimer": "この分析は、日本銀行時系列統計データ検索サイトのAPI機能を使用しています。内容は日本銀行によって保証されたものではありません。",
        },
        "data_range": {
            "start": df.index.min().strftime("%Y-%m"),
            "end": df.index.max().strftime("%Y-%m"),
            "months": int(len(df)),
            "series_count": int(df.shape[1]),
        },
        "snapshot": compute_snapshot(df),
        "fx_decomposition": build_fx_decomposition(df),
        "pass_through": build_pass_through(df),
        "models": build_interpretable_models(df),
        "manifest": manifest,
    }

    out_path = OUT_DIR / "phase1_results.json"
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")

    # Print executive summary to stdout
    print("\n=== LATEST SNAPSHOT ===")
    for it in results["snapshot"]["items"][:8]:
        print(f"  {it['date']} | {it['label']}: {it['value']} (YoY {it['yoy_pct']:+.2f}%, MoM {it['mom_pct']:+.2f}%)")

    print("\n=== IPI CATEGORY DECOMPOSITION (log YoY %) ===")
    for c in results["fx_decomposition"]["categories_latest"]:
        print(f"  {c['date']} | {c['label']}: 合計 {c['total_log_yoy']:+.2f}% = 契約通貨 {c['contract_ccy_log_yoy']:+.2f}% + 為替 {c['fx_effect_log_yoy']:+.2f}%")

    print("\n=== USD/JPY -> IMPLIED FX FACTOR PASS-THROUGH ===")
    fx_ols = results["fx_decomposition"]["usdjpy_to_implied_fx_ols"]
    print(f"  R2={fx_ols['r2']}, cum(0-3m)={fx_ols['cum_coef_0_3']}, coefs={fx_ols['coefs']}")

    print("\n=== TOP PASS-THROUGH LAGS (YoY / MoM) ===")
    for p in results["pass_through"]["pairs"][:11]:
        yb, mb = p["yoy_best"], p["mom_best"]
        print(f"  {p['label']}: YoY lag={yb['lag']}m (r={yb['corr']}), MoM lag={mb['lag']}m (r={mb['corr']})")

    ma = results["models"]["model_a_passthrough"]
    print("\n=== MODEL A: INTERPRETABLE PASS-THROUGH ===")
    print(f"  Train R2={ma['train_r2']}, Full R2={ma['full_r2']}")
    print(f"  Cum 12m (train): ccy={ma['cum_passthrough_train']['contract_ccy'][-1]}, fx={ma['cum_passthrough_train']['fx_effect'][-1]}")
    print(f"  Cum 12m (full):  ccy={ma['cum_passthrough_full']['contract_ccy'][-1]}, fx={ma['cum_passthrough_full']['fx_effect'][-1]}")
    print(f"  Backtest YoY train: {ma['metrics_train_yoy']}")
    print(f"  Backtest YoY test (2021-2026): {ma['metrics_test_yoy']}")
    print(f"  Top misses (2021-2026): {ma['top_misses_2021_2026']}")

    print("\n=== MODEL B: STRUCTURAL REGIMES ===")
    for r in results["models"]["model_b_regimes"]:
        print(f"  {r['label']}: 12m転嫁率={r['cum_passthrough_12m']}, 年率ベースライン={r['annualized_baseline_pct']:+.2f}%, R2={r['r2']}, 平均CGPI={r['avg_cgpi_yoy']:+.2f}%, 平均SPPI={r['avg_sppi_yoy']:+.2f}%")

    mc = results["models"]["model_c_6m_forecast"]
    print("\n=== MODEL C: 6M AHEAD DIRECT FORECAST ===")
    print(f"  Train R2={mc['train_r2']}, Test MAE={mc['test_mae']}pt, RMSE={mc['test_rmse']}pt (n={mc['test_n']})")
    print(f"  From {mc['latest_input_date']} -> target {mc['latest_target_date']}: predicted CGPI ex-tax log YoY = {mc['latest_pred_log_yoy']:+.2f}%")


if __name__ == "__main__":
    main()
