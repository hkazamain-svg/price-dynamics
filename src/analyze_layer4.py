"""Layer 4 test: Did adding NY Fed GSCPI, BOJ Export Prices (EPI), and manufacturing capacity
actually reduce the unexplained residual / OOS error on electronic components?

Outputs:
- data/processed/layer4_results.json
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm

from src.analyze_electronics import build_feature_table, eval_layered_ols, load_all, log_mom, log_yoy, best_cross_corr

RAW_DIR = Path("data/raw")
OUT_DIR = Path("data/processed")


def load_with_layer4() -> pd.DataFrame:
    df = load_all()
    l4 = pd.read_csv(RAW_DIR / "layer4_monthly.csv", parse_dates=["date"], index_col="date").sort_index()
    l4.index = l4.index.to_period("M").to_timestamp()
    out = pd.concat([df, l4], axis=1)
    return out.loc[:, ~out.columns.duplicated()].sort_index()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df = load_with_layer4()
    feats = build_feature_table(df)

    # New Layer 4 features
    feats["sc_gscpi"] = df["nyfed_gscpi"]
    feats["sc_gscpi_lag3"] = df["nyfed_gscpi"].shift(3)
    feats["sc_gscpi_lag6"] = df["nyfed_gscpi"].shift(6)
    feats["jp_iip_capacity_yoy"] = log_yoy(df["iip_capacity_2020"])
    feats["gl_us_ppi_elec_mach_yoy"] = log_yoy(df["fred_us_ppi_electrical_mach"])

    # Same-item export price (contract currency!) — captures global market price & bargaining benchmark
    epi_fx_map = {
        "el_cgpi_pcb": "el_epi_fx_pcb",
        "el_cgpi_resistor": "el_epi_fx_resistor",
        "el_cgpi_capacitor": "el_epi_fx_capacitor",
        "el_cgpi_crystal": "el_epi_fx_crystal",
        "el_cgpi_silicon_wafer": "el_epi_fx_silicon_wafer",
    }
    epi_jpy_map = {
        "el_cgpi_pcb": "el_epi_jpy_pcb",
        "el_cgpi_resistor": "el_epi_jpy_resistor",
        "el_cgpi_capacitor": "el_epi_jpy_capacitor",
        "el_cgpi_crystal": "el_epi_jpy_crystal",
        "el_cgpi_silicon_wafer": "el_epi_jpy_silicon_wafer",
    }

    layer3_base = [
        "fx_usdjpy_yoy", "mat_copper_yoy", "mat_gold_yoy", "mat_silver_yoy",
        "mat_al_yoy", "mat_plastics_yoy", "mat_utilities_yoy", "mat_wafer_yoy",
        "gl_us_ppi_elec_yoy", "gl_us_caputil_semi", "gl_el_ipi_fx_yoy",
        "tk_el_out_px", "tk_el_in_px", "tk_el_dom_sd", "tk_el_ov_sd", "tk_el_inv",
    ]
    layer4_sc_only = layer3_base + ["sc_gscpi", "sc_gscpi_lag6", "jp_iip_capacity_yoy", "gl_us_ppi_elec_mach_yoy"]

    # Compare L3 vs L4 (+GSCPI & Capacity) vs L4b (+Same-item Export Price, contract currency)
    targets = [
        ("el_cgpi_total", "電子部品・デバイス（総合）"),
        ("el_cgpi_ic", "集積回路（IC）"),
        ("el_cgpi_pcb", "プリント配線板（PCB）"),
        ("el_cgpi_capacitor", "電子機器用コンデンサ"),
        ("el_cgpi_resistor", "電子機器用抵抗器"),
        ("el_cgpi_crystal", "水晶振動子"),
        ("el_cgpi_silicon_wafer", "シリコンウエハ"),
    ]

    comparison: list[dict[str, Any]] = []
    for col, label in targets:
        y = log_yoy(df[col])
        l3_cols = [c for c in layer3_base if not (col == "el_cgpi_silicon_wafer" and c == "mat_wafer_yoy")]
        l4_cols = [c for c in layer4_sc_only if not (col == "el_cgpi_silicon_wafer" and c == "mat_wafer_yoy")]

        m_l3 = eval_layered_ols(y, feats, l3_cols)
        m_l4 = eval_layered_ols(y, feats, l4_cols)

        entry: dict[str, Any] = {
            "key": col,
            "label": label,
            "l3": {k: m_l3[k] for k in ("full_r2", "full_resid_std", "test_mae", "test_corr")},
            "l4_plus_gscpi": {k: m_l4[k] for k in ("full_r2", "full_resid_std", "test_mae", "test_corr")},
        }

        if col in epi_fx_map:
            epi_col = epi_fx_map[col]
            epi_jpy_col = epi_jpy_map[col]
            feats_tmp = feats.copy()
            feats_tmp["same_epi_fx_yoy"] = log_yoy(df[epi_col])
            feats_tmp["same_epi_jpy_yoy"] = log_yoy(df[epi_jpy_col])
            m_l4b = eval_layered_ols(y, feats_tmp, l4_cols + ["same_epi_fx_yoy"])
            m_epi_only = eval_layered_ols(y, feats_tmp, ["same_epi_jpy_yoy"])
            m_epi_fx_only = eval_layered_ols(y, feats_tmp, ["same_epi_fx_yoy", "fx_usdjpy_yoy"])
            entry["l4b_plus_same_epi_fx"] = {k: m_l4b[k] for k in ("full_r2", "full_resid_std", "test_mae", "test_corr")}
            entry["same_epi_jpy_only"] = {k: m_epi_only[k] for k in ("full_r2", "full_resid_std", "test_mae", "test_corr")}
            entry["same_epi_fx_plus_usdjpy"] = {k: m_epi_fx_only[k] for k in ("full_r2", "full_resid_std", "test_mae", "test_corr")}

            # Domestic vs Export JPY correlation & latest gap
            d_yoy = log_yoy(df[col]).dropna()
            e_yoy = log_yoy(df[epi_jpy_col]).dropna()
            efx_yoy = log_yoy(df[epi_col]).dropna()
            common = d_yoy.index.intersection(e_yoy.index)
            entry["dom_vs_epi_jpy"] = {
                "corr_yoy": round(float(d_yoy.loc[common].corr(e_yoy.loc[common])), 3),
                "corr_mom": round(float(log_mom(df[col]).loc["2002-01":].corr(log_mom(df[epi_jpy_col]).loc["2002-01":])), 3),
                "latest_date": common.max().strftime("%Y-%m"),
                "latest_dom_yoy": round(float(d_yoy.loc[common.max()]), 2),
                "latest_epi_jpy_yoy": round(float(e_yoy.loc[common.max()]), 2),
                "latest_epi_fx_yoy": round(float(efx_yoy.loc[common.max()]), 2),
            }

        comparison.append(entry)

    # GSCPI lead-lag checks
    gscpi_lags = []
    for col, label in [
        ("el_cgpi_total", "電子部品・デバイス（総合）"),
        ("el_cgpi_ic", "集積回路（IC）"),
        ("el_cgpi_pcb", "プリント配線板（PCB）"),
        ("el_cgpi_capacitor", "電子機器用コンデンサ"),
        ("sppi_ocean_freight", "外航貨物輸送（SPPI）"),
        ("ipi_jpy_total", "輸入物価（円・総平均）"),
    ]:
        cc = best_cross_corr(df["nyfed_gscpi"].loc["1998-01":], log_yoy(df[col]).loc["1998-01":], max_lag=12)
        gscpi_lags.append({"key": col, "label": label, "best_lag": cc["lag"], "best_r": cc["corr"]})

    # Short-term MoM limit with Layer 4 added
    mf = pd.DataFrame(
        {
            "y": log_mom(df["el_cgpi_total"]),
            "fx_m": log_mom(df["usd_jpy_avg"]),
            "cu_m": log_mom(df["wb_copper"]),
            "au_m": log_mom(df["mat_cgpi_gold"]),
            "ag_m": log_mom(df["mat_cgpi_silver"]),
            "pl_m": log_mom(df["cgpi_plastics"]),
            "el_ipi_fx_m": log_mom(df["el_ipi_fx_discrete"]),
            "us_ppi_el_m": log_mom(df["fred_us_ppi_elec_comp"]),
            "tk_out_d": df["tk_el_output_price_di"].diff(3),
            "tk_sd_d": df["tk_el_dom_sd_di"].diff(3),
            "gscpi_d": df["nyfed_gscpi"].diff(1),
            "gscpi_lvl": df["nyfed_gscpi"],
            "cap_m": log_mom(df["iip_capacity_2020"]),
        }
    ).loc["2002-01":].dropna()
    r2_mom_l3 = float(sm.OLS(mf["y"], sm.add_constant(mf[["fx_m","cu_m","au_m","ag_m","pl_m","el_ipi_fx_m","us_ppi_el_m","tk_out_d","tk_sd_d"]])).fit().rsquared)
    r2_mom_l4 = float(sm.OLS(mf["y"], sm.add_constant(mf.drop(columns=["y"]))).fit().rsquared)

    # Check latest GSCPI
    g_valid = df["nyfed_gscpi"].dropna()
    out = {
        "gscpi_latest": {
            "date": g_valid.index.max().strftime("%Y-%m"),
            "value": round(float(g_valid.iloc[-1]), 3),
            "yoy_diff": round(float(g_valid.iloc[-1] - g_valid.iloc[-13]), 3),
        },
        "gscpi_lags": gscpi_lags,
        "comparison": comparison,
        "mom_limit_comparison": {
            "n": int(len(mf)),
            "l3_r2": round(r2_mom_l3, 3),
            "l4_r2": round(r2_mom_l4, 3),
        },
    }
    out_path = OUT_DIR / "layer4_results.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")

    print(f"\n=== NY Fed GSCPI LATEST: {out['gscpi_latest']} ===")
    for g in gscpi_lags:
        print(f"  GSCPI -> {g['label']:22s} | lag={g['best_lag']:2d}m | r={g['best_r']:+.3f}")

    print("\n=== L3 vs L4 (+GSCPI/Cap) vs L4b (+Same-item EPI contract ccy) ===")
    for c in comparison:
        l3, l4 = c["l3"], c["l4_plus_gscpi"]
        line = f"  {c['label']:18s} | L3: R2={l3['full_r2']:.3f} σ={l3['full_resid_std']:.2f} OOS_MAE={l3['test_mae']:.2f} r={l3['test_corr']:+.2f} | L4: R2={l4['full_r2']:.3f} σ={l4['full_resid_std']:.2f} OOS_MAE={l4['test_mae']:.2f} r={l4['test_corr']:+.2f}"
        if "l4b_plus_same_epi_fx" in c:
            b = c["l4b_plus_same_epi_fx"]
            e = c["same_epi_jpy_only"]
            line += f" | L4b(+EPI): R2={b['full_r2']:.3f} σ={b['full_resid_std']:.2f} OOS_MAE={b['test_mae']:.2f} r={b['test_corr']:+.2f} | EPI単体 R2={e['full_r2']:.3f} OOS_MAE={e['test_mae']:.2f}"
        print(line)

    print("\n=== DOMESTIC vs EXPORT (SAME ITEM, LATEST & CORR) ===")
    for c in comparison:
        if "dom_vs_epi_jpy" in c:
            dv = c["dom_vs_epi_jpy"]
            print(f"  {c['label']:18s} | YoY r={dv['corr_yoy']:+.3f}, MoM r={dv['corr_mom']:+.3f} | {dv['latest_date']} 国内 {dv['latest_dom_yoy']:+.2f}% vs 輸出(円) {dv['latest_epi_jpy_yoy']:+.2f}% / 輸出(契約) {dv['latest_epi_fx_yoy']:+.2f}%")

    print("\n=== SHORT-TERM MoM LIMIT (L3 vs L4) ===")
    print(" ", out["mom_limit_comparison"])


if __name__ == "__main__":
    main()
