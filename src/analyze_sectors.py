"""Cross-sector manufacturing benchmark testing our parsimonious, interpretable price logic.

Covers 7 manufacturing categories (food explicitly excluded per research scope):
- 化学製品 (chemicals)
- プラスチック製品 (plastics)
- 鉄鋼 (iron_steel)
- 非鉄金属 (nonferrous)
- 金属製品 (metal_products)
- 輸送用機器 (transport_equip)
- 電子部品・デバイス (electronics benchmark)

Compares 4 clean models on log YoY (2002-01..2026-11, train <= 2020-12, OOS test >= 2021-01):
  M1: Raw materials + FX only (2-3 vars)
  M2: Sector Export Price Index (EPI, JPY) alone (1 var)
  M3: Parsimonious 4-var core logic (key material + EPI/FX + Tankan output price DI + Tankan dom S/D DI)
  M4: Kitchen-sink model (all 9 vars incl. GSCPI, utilities, Tankan input/inventory DIs)

Outputs:
- data/processed/sectors_benchmark.json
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
    dfs = [
        pd.read_csv(RAW_DIR / "unified_monthly.csv", parse_dates=["date"], index_col="date"),
        pd.read_csv(RAW_DIR / "electronics_monthly.csv", parse_dates=["date"], index_col="date"),
        pd.read_csv(RAW_DIR / "layer4_monthly.csv", parse_dates=["date"], index_col="date"),
        pd.read_csv(RAW_DIR / "sectors_epi_monthly.csv", parse_dates=["date"], index_col="date"),
    ]
    q_dfs = [
        pd.read_csv(RAW_DIR / "electronics_tankan_quarterly.csv", parse_dates=["date"], index_col="date"),
        pd.read_csv(RAW_DIR / "sectors_tankan_quarterly.csv", parse_dates=["date"], index_col="date"),
    ]
    for d in dfs + q_dfs:
        d.index = d.index.to_period("M").to_timestamp()
        d.sort_index(inplace=True)

    full_idx = dfs[0].index
    for d in dfs[1:] + q_dfs:
        full_idx = full_idx.union(d.index)
    full_idx = full_idx.sort_values()

    parts = dfs + [qd.reindex(full_idx).ffill() for qd in q_dfs]
    merged = pd.concat(parts, axis=1)
    return merged.loc[:, ~merged.columns.duplicated()].sort_index()


def eval_ols(
    y: pd.Series,
    X_all: pd.DataFrame,
    cols: list[str],
    train_end: str = "2020-12",
    test_start: str = "2021-01",
    sample_start: str = "2002-01",
) -> dict[str, Any]:
    cols = [c for c in cols if c in X_all.columns]
    data = pd.concat([y.rename("y"), X_all[cols]], axis=1).loc[sample_start:].dropna()
    tr = data.loc[:train_end]
    te = data.loc[test_start:]
    if len(tr) < 60 or len(te) < 24:
        return {"ok": False}

    fit_tr = sm.OLS(tr["y"], sm.add_constant(tr[cols])).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
    pred_tr = fit_tr.predict(sm.add_constant(tr[cols]))
    pred_te = fit_tr.predict(sm.add_constant(te[cols], has_constant="add"))
    err_te = te["y"] - pred_te

    fit_full = sm.OLS(data["y"], sm.add_constant(data[cols])).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
    return {
        "ok": True,
        "vars": cols,
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "full_r2": round(float(fit_full.rsquared), 3),
        "train_r2": round(float(fit_tr.rsquared), 3),
        "full_resid_std": round(float(fit_full.resid.std()), 2),
        "test_mae": round(float(err_te.abs().mean()), 2),
        "test_rmse": round(float(np.sqrt((err_te**2).mean())), 2),
        "test_bias": round(float(err_te.mean()), 2),
        "test_corr": round(float(te["y"].corr(pred_te)), 3),
        "coefs_full": {k: round(float(fit_full.params[k]), 4) for k in ["const"] + cols},
        "dates": [d.strftime("%Y-%m") for d in data.index],
        "actual": round_list(data["y"]),
        "pred_oos": round_list(pd.concat([pred_tr, pred_te])),
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df = load_panel()

    # Common macro/FX features
    common_X = pd.DataFrame(index=df.index)
    common_X["fx_usdjpy"] = log_yoy(df["usd_jpy_avg"])
    common_X["crude"] = log_yoy(df["wb_crude_dubai"])
    common_X["naphtha"] = log_yoy(df["cgpi_item_naphtha"])
    common_X["ethylene"] = log_yoy(df["cgpi_item_ethylene"])
    common_X["chemicals"] = log_yoy(df["cgpi_chemicals"])
    common_X["iron_ore"] = log_yoy(df["wb_iron_ore"])
    common_X["coal"] = log_yoy(df["wb_coal_aus"])
    common_X["copper"] = log_yoy(df["wb_copper"])
    common_X["aluminum"] = log_yoy(df["wb_aluminum"])
    common_X["iron_steel"] = log_yoy(df["cgpi_iron_steel"])
    common_X["nonferrous"] = log_yoy(df["cgpi_nonferrous"])
    common_X["utilities"] = log_yoy(df["cgpi_utilities"])
    common_X["gscpi"] = df["nyfed_gscpi"]
    common_X["us_ppi_elec"] = log_yoy(df["fred_us_ppi_elec_comp"])
    common_X["us_caputil_semi"] = df["fred_us_caputil_semi_elec"]

    # Sector configs
    sectors = [
        {
            "key": "chemicals",
            "label": "化学製品",
            "target": "cgpi_chemicals",
            "epi_jpy": "epi_jpy_chemicals",
            "epi_fx": "epi_fx_chemicals",
            "tk_out": "tk_chem_out_px",
            "tk_in": "tk_chem_in_px",
            "tk_sd": "tk_chem_dom_sd",
            "tk_inv": "tk_chem_inv",
            "m1_cols": ["naphtha", "crude", "fx_usdjpy"],
            "core_mat": "naphtha",
            "extra_mat": ["ethylene", "utilities", "gscpi"],
            "material_note": "ナフサ・原油・為替",
        },
        {
            "key": "plastics",
            "label": "プラスチック製品",
            "target": "cgpi_plastics",
            "epi_jpy": "epi_jpy_chemicals",
            "epi_fx": "epi_fx_chemicals",
            "tk_out": "tk_chem_out_px",
            "tk_in": "tk_chem_in_px",
            "tk_sd": "tk_chem_dom_sd",
            "tk_inv": "tk_chem_inv",
            "m1_cols": ["chemicals", "naphtha", "fx_usdjpy"],
            "core_mat": "chemicals",
            "extra_mat": ["ethylene", "utilities", "gscpi"],
            "material_note": "化学製品・ナフサ・為替（短観は化学代理）",
        },
        {
            "key": "iron_steel",
            "label": "鉄鋼",
            "target": "cgpi_iron_steel",
            "epi_jpy": "epi_jpy_metals",
            "epi_fx": "epi_fx_metals",
            "tk_out": "tk_steel_out_px",
            "tk_in": "tk_steel_in_px",
            "tk_sd": "tk_steel_dom_sd",
            "tk_inv": "tk_steel_inv",
            "m1_cols": ["iron_ore", "coal", "fx_usdjpy"],
            "core_mat": "iron_ore",
            "extra_mat": ["coal", "utilities", "gscpi"],
            "material_note": "鉄鉱石・豪州炭・為替（EPIは金属全体）",
        },
        {
            "key": "nonferrous",
            "label": "非鉄金属",
            "target": "cgpi_nonferrous",
            "epi_jpy": "epi_jpy_metals",
            "epi_fx": "epi_fx_metals",
            "tk_out": "tk_nf_out_px",
            "tk_in": "tk_nf_in_px",
            "tk_sd": "tk_nf_dom_sd",
            "tk_inv": "tk_nf_inv",
            "m1_cols": ["copper", "aluminum", "fx_usdjpy"],
            "core_mat": "copper",
            "extra_mat": ["aluminum", "utilities", "gscpi"],
            "material_note": "銅・アルミ・為替（EPIは金属全体）",
        },
        {
            "key": "metal_products",
            "label": "金属製品",
            "target": "cgpi_metal_products",
            "epi_jpy": "epi_jpy_metals",
            "epi_fx": "epi_fx_metals",
            "tk_out": "tk_mp_out_px",
            "tk_in": "tk_mp_in_px",
            "tk_sd": "tk_mp_dom_sd",
            "tk_inv": "tk_mp_inv",
            "m1_cols": ["iron_steel", "nonferrous", "fx_usdjpy"],
            "core_mat": "iron_steel",
            "extra_mat": ["nonferrous", "utilities", "gscpi"],
            "material_note": "国内鉄鋼・非鉄金属・為替（加工品）",
        },
        {
            "key": "transport_equip",
            "label": "輸送用機器",
            "target": "cgpi_transport_equip",
            "epi_jpy": "epi_jpy_transport",
            "epi_fx": "epi_fx_transport",
            "tk_out": "tk_trans_out_px",
            "tk_in": "tk_trans_in_px",
            "tk_sd": "tk_trans_dom_sd",
            "tk_inv": "tk_trans_inv",
            "m1_cols": ["iron_steel", "aluminum", "fx_usdjpy"],
            "core_mat": "iron_steel",
            "extra_mat": ["aluminum", "utilities", "gscpi"],
            "material_note": "国内鉄鋼・アルミ・為替（最終組立系）",
        },
        {
            "key": "electronics",
            "label": "電子部品・デバイス",
            "target": "el_cgpi_total",
            "epi_jpy": "el_ipi_jpy_discrete",
            "epi_fx": "el_ipi_fx_discrete",
            "tk_out": "tk_el_output_price_di",
            "tk_in": "tk_el_input_price_di",
            "tk_sd": "tk_el_dom_sd_di",
            "tk_inv": "tk_el_inventory_di",
            "m1_cols": ["copper", "aluminum", "fx_usdjpy"],
            "core_mat": "copper",
            "extra_mat": ["us_ppi_elec", "us_caputil_semi", "gscpi"],
            "material_note": "銅・アルミ・為替（比較基準：貿易価格は半導体素子輸入）",
        },
    ]

    results: list[dict[str, Any]] = []
    for cfg in sectors:
        y = log_yoy(df[cfg["target"]])
        y_pct = pct_yoy(df[cfg["target"]]).dropna()
        X = common_X.copy()
        X["epi_jpy"] = log_yoy(df[cfg["epi_jpy"]])
        X["tk_out"] = df[cfg["tk_out"]]
        X["tk_in"] = df[cfg["tk_in"]]
        X["tk_sd"] = df[cfg["tk_sd"]]
        X["tk_inv"] = df[cfg["tk_inv"]]

        m1 = eval_ols(y, X, cfg["m1_cols"])
        m2 = eval_ols(y, X, ["epi_jpy"])
        m3 = eval_ols(y, X, [cfg["core_mat"], "epi_jpy", "tk_out", "tk_sd"])
        m4 = eval_ols(y, X, list(dict.fromkeys([cfg["core_mat"], "fx_usdjpy", "epi_jpy", "tk_out", "tk_in", "tk_sd", "tk_inv"] + cfg["extra_mat"])))

        # Short-term MoM R2 with simple core (core mat MoM + epi_jpy MoM + tk_out diff)
        mf = pd.DataFrame(
            {
                "y": log_mom(df[cfg["target"]]),
                "mat": log_mom(df[cfg["target"]]).shift(999),  # placeholder
                "epi": log_mom(df[cfg["epi_jpy"]]),
                "fx": log_mom(df["usd_jpy_avg"]),
                "tk_out_d": df[cfg["tk_out"]].diff(3),
            }
        )
        # pick actual raw series for core_mat MoM
        mat_raw_map = {
            "naphtha": "cgpi_item_naphtha",
            "chemicals": "cgpi_chemicals",
            "iron_ore": "wb_iron_ore",
            "copper": "wb_copper",
            "iron_steel": "cgpi_iron_steel",
        }
        mf["mat"] = log_mom(df[mat_raw_map[cfg["core_mat"]]])
        mf = mf.loc["2002-01":].dropna()
        mom_r2 = float(sm.OLS(mf["y"], sm.add_constant(mf[["mat", "epi", "fx", "tk_out_d"]])).fit().rsquared)

        # Latest Tankan snapshot
        tk_out_v = float(df[cfg["tk_out"]].dropna().iloc[-1])
        tk_in_v = float(df[cfg["tk_in"]].dropna().iloc[-1])
        tk_sd_v = float(df[cfg["tk_sd"]].dropna().iloc[-1])
        tk_dt = df[cfg["tk_out"]].dropna().index.max().strftime("%Y-%m")

        # Classification based on empirical strengths
        if m1["full_r2"] >= 0.65:
            archetype = "素材直結型"
        elif m2["test_mae"] <= 3.0 and m2["full_r2"] >= 0.45:
            archetype = "国際価格連動型"
        elif m3["full_r2"] >= 0.70 and m3["test_mae"] <= 3.5:
            archetype = "転嫁・需給統合型"
        else:
            archetype = "長期契約・交渉粘着型"

        def strip(m: dict[str, Any]) -> dict[str, Any]:
            return {k: v for k, v in m.items() if k not in ("dates", "actual", "pred_oos")}

        results.append(
            {
                "key": cfg["key"],
                "label": cfg["label"],
                "material_note": cfg["material_note"],
                "archetype": archetype,
                "latest_date": y_pct.index.max().strftime("%Y-%m"),
                "latest_yoy_pct": round(float(y_pct.iloc[-1]), 2),
                "mom_r2_simple": round(mom_r2, 3),
                "tankan_latest": {
                    "date": tk_dt,
                    "output_price_di": tk_out_v,
                    "input_price_di": tk_in_v,
                    "spread_out_minus_in": round(tk_out_v - tk_in_v, 1),
                    "dom_sd_di": tk_sd_v,
                },
                "m1_materials": strip(m1),
                "m2_epi_only": strip(m2),
                "m3_simple4": strip(m3),
                "m4_kitchen_sink": strip(m4),
                "series_m3": {
                    "dates": m3["dates"],
                    "actual": m3["actual"],
                    "pred_oos": m3["pred_oos"],
                },
            }
        )

    out = {
        "sample_window": "2002-01 〜 2026-11（学習: 〜2020-12 / 未知検証: 2021-01〜）",
        "scope_note": "製造業向け7業種を比較（食料品は対象外）",
        "sectors": results,
    }
    out_path = OUT_DIR / "sectors_benchmark.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")

    print("\n=== CROSS-SECTOR MANUFACTURING BENCHMARK (2002-2026, OOS: 2021-2026) ===")
    for s in results:
        m1, m2, m3, m4 = s["m1_materials"], s["m2_epi_only"], s["m3_simple4"], s["m4_kitchen_sink"]
        tk = s["tankan_latest"]
        print(
            f"  {s['label']:11s} [{s['archetype']:9s}] | YoY {s['latest_yoy_pct']:+6.2f}% | "
            f"M1(素材) R2={m1['full_r2']:.2f} MAE={m1['test_mae']:.2f} | "
            f"M2(輸出単体) R2={m2['full_r2']:.2f} MAE={m2['test_mae']:.2f} | "
            f"M3(4変数) R2={m3['full_r2']:.2f} MAE={m3['test_mae']:.2f} r={m3['test_corr']:+.2f} | "
            f"M4(全部) MAE={m4['test_mae']:.2f} | MoM_R2={s['mom_r2_simple']:.2f} | "
            f"転嫁差={tk['spread_out_minus_in']:+.0f}pt"
        )


if __name__ == "__main__":
    main()
