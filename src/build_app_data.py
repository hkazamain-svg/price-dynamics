"""Build the unified, plain-language JSON bundle consumed by the production Web app (web/).

Reads processed research outputs and latest raw series, producing:
- web/data/app_data.json (compact, zero-jargon structured data for Sales, Design, and Procurement users)

Run:
    python -m src.build_app_data
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

RAW_DIR = Path("data/raw")
PROC_DIR = Path("data/processed")
OUT_PATH = Path("web/data/app_data.json")

# Human-friendly plain-language metadata for each of the 7 manufacturing sectors
SECTOR_PLAIN: dict[str, dict[str, Any]] = {
    "nonferrous": {
        "short": "非鉄金属",
        "examples": "銅線・アルミ板・電線・めっき材",
        "signal_labels": ["銅の国際価格", "金属の輸出値札", "売値の気配（短観）", "国内の売れ行き（短観）"],
        "plain_archetype": "材料にすぐ反応するタイプ",
        "plain_badge": "◎ かなり追える",
        "tier": "high",
        "lag_note": "0〜2か月",
        "one_liner": "銅やアルミなどの国際相場にとても素直に連動します。材料が上がると、比較的すぐ国内の値札にも反映されます。",
        "sales_tip": "銅・アルミの相場が大きく動いたら、早めに見積もり期限やスライド条項を確認するのが安心です。",
        "design_tip": "銅・アルミの使用量を減らす設計変更や代替材の検討は、材料高が続く局面でそのまま効きやすい分野です。",
        # Empirical elasticities (for transparent scenario simulator)
        "sim": {"fx_0": 0.44, "fx_6": 0.56, "fx_12": 0.59, "crude_6": 0.04, "crude_12": 0.06, "copper_0": 0.25, "copper_6": 0.35, "copper_12": 0.40, "steel_6": 0.0, "steel_12": 0.0},
    },
    "chemicals": {
        "short": "化学製品",
        "examples": "樹脂原料・塗料・溶剤・接着剤",
        "signal_labels": ["ナフサ（原油由来）", "化学の輸出値札", "売値の気配（短観）", "国内の売れ行き（短観）"],
        "plain_archetype": "材料にすぐ反応するタイプ",
        "plain_badge": "◎ かなり追える",
        "tier": "high",
        "lag_note": "1〜3か月",
        "one_liner": "原油から作られる「ナフサ」の値段と、海外向けの輸出価格の動きで、ほとんどの流れが説明できます。",
        "sales_tip": "原油高・円安が続くと1〜3か月後にコスト圧力が届きやすいため、価格改定の説明根拠が作りやすい分野です。",
        "design_tip": "石油由来材料の比率が高い部品ほど相場の波を受けます。標準グレードの共通化で仕入れの振れを抑えやすくなります。",
        "sim": {"fx_0": 0.08, "fx_6": 0.14, "fx_12": 0.18, "crude_6": 0.18, "crude_12": 0.24, "copper_0": 0.0, "copper_6": 0.0, "copper_12": 0.0, "steel_6": 0.0, "steel_12": 0.0},
    },
    "plastics": {
        "short": "プラスチック製品",
        "examples": "成形品・筐体・フィルム・樹脂部品",
        "signal_labels": ["化学原料の値札", "化学の輸出値札", "売値の気配（短観）", "国内の売れ行き（短観）"],
        "plain_archetype": "材料にすぐ反応するタイプ",
        "plain_badge": "○ 流れは追える",
        "tier": "high",
        "lag_note": "2〜4か月",
        "one_liner": "すぐ上の「化学製品（樹脂原料）」の値段に強く引きずられます。原油→化学→プラの順で少しずつ遅れて届きます。",
        "sales_tip": "原油や化学原料が上がっていても、成形品への反映は少し遅れます。次の四半期の値上げ打診に備えやすい分野です。",
        "design_tip": "肉厚削減やリサイクル材の採用は、原料価格が上がったときのコスト吸収クッションになります。",
        "sim": {"fx_0": 0.04, "fx_6": 0.10, "fx_12": 0.14, "crude_6": 0.12, "crude_12": 0.19, "copper_0": 0.0, "copper_6": 0.0, "copper_12": 0.0, "steel_6": 0.0, "steel_12": 0.0},
    },
    "metal_products": {
        "short": "金属製品",
        "examples": "ボルト・ナット・バネ・板金・筐体",
        "signal_labels": ["国内の鉄鋼値札", "金属の輸出値札", "売値の気配（短観）", "国内の売れ行き（短観）"],
        "plain_archetype": "交渉・売れ行きがカギのタイプ",
        "plain_badge": "○ 流れは追える",
        "tier": "mid",
        "lag_note": "3〜6か月",
        "one_liner": "材料（鉄・非鉄）だけでは半分くらいしか説明できず、「売れ行きの強さ」と「値上げの進み具合」を足すとグッと当てやすくなります。",
        "sales_tip": "材料高をまだ飲み込み中の企業が多め（仕入より売値が伸びにくい）です。急な値上げより段階的な交渉が現実的です。",
        "design_tip": "特注サイズの金具や板金を減らし、標準ねじ・共通金型に寄せることで、交渉余地が生まれやすくなります。",
        "sim": {"fx_0": 0.04, "fx_6": 0.09, "fx_12": 0.12, "crude_6": 0.03, "crude_12": 0.05, "copper_0": 0.02, "copper_6": 0.05, "copper_12": 0.07, "steel_6": 0.21, "steel_12": 0.29},
    },
    "electronics": {
        "short": "電子部品・デバイス",
        "examples": "半導体・コンデンサ・抵抗器・基板",
        "signal_labels": ["銅の国際価格", "半導体の輸入値札", "売値の気配（短観）", "国内の売れ行き（短観）"],
        "plain_archetype": "交渉・売れ行きがカギのタイプ",
        "plain_badge": "○ 流れは追える",
        "tier": "mid",
        "lag_note": "3〜6か月",
        "one_liner": "金・銅・アルミなどの材料費だけでは約2〜4割しか説明できません。世界の半導体サイクルや部品の需給・交渉力が値段を左右します。",
        "sales_tip": "仕入高と売値の開きが大きく、値上げ圧力が下にたまりやすい分野です。納期・調達リスクも含めて説明するのが有効です。",
        "design_tip": "特定メーカー1社にしか作れない特注品は価格が読めません。互換品（セカンドソース）を持てる設計が最大の保険になります。",
        "sim": {"fx_0": 0.06, "fx_6": 0.11, "fx_12": 0.14, "crude_6": 0.02, "crude_12": 0.03, "copper_0": 0.04, "copper_6": 0.08, "copper_12": 0.10, "steel_6": 0.0, "steel_12": 0.0},
    },
    "iron_steel": {
        "short": "鉄鋼",
        "examples": "鋼板・棒鋼・H形鋼・ステンレス",
        "signal_labels": ["鉄鉱石・原料炭・鉄屑", "金属の輸出値札", "売値の気配（短観）", "国内の売れ行き（短観）"],
        "plain_archetype": "まとめて改定されるタイプ",
        "plain_badge": "○ 流れは追える（注意あり）",
        "tier": "mid",
        "lag_note": "1・4・7・10月に改定集中",
        "one_liner": "実は中身が2つに分かれます。建築用の電炉品（棒鋼など）は鉄屑に合わせてすぐ動き、自動車向けの鋼板（高炉品）は1・4・7・10月に階段みたいにまとめて動きます。",
        "sales_tip": "鉄鋼の大手は値上げがかなり進んだ一方、中小の加工メーカーはまだ苦戦中です。誰と交渉しているかで温度差が大きい分野です。",
        "design_tip": "鉄屑やニッケルに連動する材料（棒鋼・ステンレス）と、長期契約の鋼板（めっき鋼板・電磁鋼板）では価格の動き方がまるで違います。",
        "sim": {"fx_0": 0.03, "fx_6": 0.08, "fx_12": 0.12, "crude_6": 0.04, "crude_12": 0.07, "copper_0": 0.0, "copper_6": 0.0, "copper_12": 0.0, "steel_6": 0.45, "steel_12": 0.65},
    },
    "transport_equip": {
        "short": "輸送用機器",
        "examples": "乗用車・トラック・自動車部品",
        "signal_labels": ["鋼材（半年おくれ）", "輸送機器の輸出値札", "売値の気配（短観）", "国内の売れ行き（短観）"],
        "plain_archetype": "ゆっくり届く・粘り強いタイプ",
        "plain_badge": "△ 部品は追えるが完成車は難しい",
        "tier": "low",
        "lag_note": "鋼材→部品6か月→完成車12か月",
        "one_liner": "一番うしろの完成車ほど値札がなかなか動きません。鋼板の値上がりが部品に届くのに半年、さらに完成車に届くのに1年（合計約1年半）かかります。",
        "sales_tip": "「材料がもう下がり始めたのに部品や車が高い理由」は、半年〜1年半前のコストが今やっと届いているため。時間差を伝えると納得されやすいです。",
        "design_tip": "車体や駆動部品は半年前の鋼材コストに強く影響されます。量産前のVE（原価見直し）では足元ではなく半年〜1年先を見込むのがポイントです。",
        "sim": {"fx_0": 0.01, "fx_6": 0.03, "fx_12": 0.05, "crude_6": 0.01, "crude_12": 0.02, "copper_0": 0.0, "copper_6": 0.01, "copper_12": 0.02, "steel_6": 0.06, "steel_12": 0.14},
    },
}

PLAIN_TERMS = [
    {"term": "企業物価（CGPI）", "meaning": "スーパーのレジ価格ではなく、工場や会社どうしが取引するときの「おろし値札」です。"},
    {"term": "輸入物価（IPI）", "meaning": "海外から日本に買うときの値札です。為替（円安）と海外の資源価格がすぐに反映されます。"},
    {"term": "輸出物価（EPI）", "meaning": "日本から海外に売るときの値札です。国内の値札より先に動きやすく、世界の相場のヒントになります。"},
    {"term": "当てはまり度（100点満点）", "meaning": "むずかしい言葉でいう「R²」のこと。100点に近いほど、少ない手がかりだけで値札の動きをうまく説明できています。"},
    {"term": "平均のズレ（±◯%）", "meaning": "過去のデータで「未来当てテスト」をしたとき、予想と実際の値札が平均どれくらいズレたかです。"},
    {"term": "値上げの進み具合（短観の差）", "meaning": "日銀のアンケート（短観）で「売値が上がった会社 − 仕入れが上がった会社」を引いた数字。マイナスが大きいほど、値上げが追いつかず会社が我慢しています。"},
    {"term": "時間差（ラグ）", "meaning": "材料が値上がりしてから、部品や完成品の値札に届くまでの「おくれ時間」です。交渉や在庫があるため、翌日すぐには上がりません。"},
    {"term": "丸暗記の失敗（過学習）", "meaning": "指標を10個以上も詰め込むと、過去のテストだけ満点で本番（未来）に弱くなる現象です。だから私たちはシンプルな4つにしぼっています。"},
]

def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    p1 = json.loads((PROC_DIR / "phase1_results.json").read_text(encoding="utf-8"))
    sb = json.loads((PROC_DIR / "sectors_benchmark.json").read_text(encoding="utf-8"))
    st = json.loads((PROC_DIR / "steel_transport_deepdive.json").read_text(encoding="utf-8"))
    l4 = json.loads((PROC_DIR / "layer4_results.json").read_text(encoding="utf-8"))
    df_u = pd.read_csv(RAW_DIR / "unified_monthly.csv", parse_dates=["date"], index_col="date")

    def latest_metric(col: str) -> dict[str, Any] | None:
        if col not in df_u.columns:
            return None
        s = df_u[col].dropna()
        if len(s) < 13:
            return None
        val = float(s.iloc[-1])
        yoy = (val / float(s.iloc[-13]) - 1.0) * 100.0
        return {"date": s.index.max().strftime("%Y-%m"), "value": round(val, 2), "yoy": round(yoy, 1)}

    # Build sector cards ordered from easiest to hardest (or upstream to downstream)
    order = ["nonferrous", "chemicals", "plastics", "metal_products", "electronics", "iron_steel", "transport_equip"]
    sec_map = {s["key"]: s for s in sb["sectors"]}
    sectors_out = []
    for k in order:
        s = sec_map[k]
        meta = SECTOR_PLAIN[k]
        m1 = s["m1_materials"]
        m3 = s["m3_simple4"]
        m4 = s["m4_kitchen_sink"]
        tk = s["tankan_latest"]
        ser = s["series_m3"]
        # Trim series to 2018-01.. for clean, readable chart
        idx_start = next((i for i, dt in enumerate(ser["dates"]) if dt >= "2018-01"), 0)
        dates_s = ser["dates"][idx_start:]
        act_s = ser["actual"][idx_start:]
        pred_s = ser["pred_oos"][idx_start:]
        # Sub-items hint if iron_steel or transport_equip
        sub_items = []
        if k == "iron_steel":
            for it in st["steel_items"]:
                if it["models"]["M3_core"].get("ok"):
                    sub_items.append({
                        "label": it["label"],
                        "group": it["group"],
                        "yoy": round(it["latest_yoy_pct"], 1) if it["latest_yoy_pct"] is not None else None,
                        "score": round(it["models"]["M3_core"]["full_r2"] * 100),
                        "mae": round(it["models"]["M3_core"]["test_mae"], 1),
                        "sticky_pct": round(it["calendar"]["sticky_pct"]) if it["calendar"].get("ok") else None,
                    })
        elif k == "transport_equip":
            for it in st["transport_items"]:
                if it["models"]["M3_core"].get("ok"):
                    sub_items.append({
                        "label": it["label"],
                        "group": it["group"],
                        "yoy": round(it["latest_yoy_pct"], 1) if it["latest_yoy_pct"] is not None else None,
                        "score": round(it["models"]["M3_core"]["full_r2"] * 100),
                        "mae": round(it["models"]["M3_core"]["test_mae"], 1),
                        "sticky_pct": round(it["calendar"]["sticky_pct"]) if it["calendar"].get("ok") else None,
                    })

        sectors_out.append({
            "key": k,
            "label": meta["short"],
            "examples": meta["examples"],
            "yoy": round(float(s["latest_yoy_pct"]), 1),
            "latest_date": s["latest_date"],
            "score_m1": round(float(m1["full_r2"]) * 100),
            "score_m3": round(float(m3["full_r2"]) * 100),
            "mae_m1": round(float(m1["test_mae"]), 1),
            "mae_m3": round(float(m3["test_mae"]), 1),
            "mae_m4": round(float(m4["test_mae"]), 1),
            "m3_beats_m4": bool(m3["test_mae"] < m4["test_mae"]),
            "corr_m3": round(float(m3["test_corr"]), 2),
            "mom_score": round(float(s["mom_r2_simple"]) * 100),
            "signal_labels": meta["signal_labels"],
            "plain_archetype": meta["plain_archetype"],
            "plain_badge": meta["plain_badge"],
            "tier": meta["tier"],
            "lag_note": meta["lag_note"],
            "one_liner": meta["one_liner"],
            "sales_tip": meta["sales_tip"],
            "design_tip": meta["design_tip"],
            "tankan_gap": round(float(tk["spread_out_minus_in"])),
            "tankan_out": round(float(tk["output_price_di"])),
            "tankan_in": round(float(tk["input_price_di"])),
            "tankan_sd": round(float(tk["dom_sd_di"])),
            "sim": meta["sim"],
            "dates": dates_s,
            "actual": [None if v is None else round(v, 1) for v in act_s],
            "pred": [None if v is None else round(v, 1) for v in pred_s],
            "sub_items": sub_items,
        })

    # Key lags for "時間差" tab (curated plain-language labels)
    plain_lags = [
        {"from": "ニッケル（海外）", "to": "ステンレス鋼板", "months": 1, "corr": 0.82, "note": "合金の値動きがほぼ翌月に反映"},
        {"from": "鉄屑（スクラップ）", "to": "小形棒鋼（電炉）", "months": 4, "corr": 0.83, "note": "建築用スチールは1四半期ちょっとで反映"},
        {"from": "鉄屑（スクラップ）", "to": "形鋼・H形鋼（電炉）", "months": 5, "corr": 0.80, "note": "在庫と出荷の順番で少しおくれる"},
        {"from": "亜鉛めっき鋼板", "to": "車体・シャシー部品", "months": 6, "corr": 0.90, "note": "鉄鋼から自動車部品はぴったり半年！"},
        {"from": "米国の自動車部品", "to": "日本の自動車部品", "months": 7, "corr": 0.91, "note": "世界の部品高が半年強で日本にも波及"},
        {"from": "鉄鉱石（輸入）", "to": "亜鉛めっき鋼板", "months": 8, "corr": 0.65, "note": "高炉の長期契約と在庫を通るため長め"},
        {"from": "天然ゴム（輸入）", "to": "自動車タイヤ", "months": 11, "corr": 0.54, "note": "原料在庫が厚く約1年かけて届く"},
        {"from": "自動車部品（全体）", "to": "乗用車（完成車）", "months": 12, "corr": 0.62, "note": "部品から完成車へさらに丸1年！"},
    ]

    # Calendar heatmap (plain labels)
    cal_order = ["scrap", "small_bars", "hot_coil", "galvanized", "auto_parts", "passenger_car", "auto_tire"]
    cal_out = []
    for key in cal_order:
        if key in st["calendar_compare"]:
            c = st["calendar_compare"][key]
            cal_out.append({
                "label": c["label"],
                "sticky_pct": round(c["sticky_pct"]),
                "months": [round(x) for x in c["by_month_freq_pct"]],
            })

    # Firm-size bargaining comparison (Tankan 2026-12 latest + time series)
    tk_sz = st["tankan_size"]
    tk_ladder = [
        {"label": "鉄鋼・大企業", "gap": round(tk_sz["steel"]["large"]["latest_gap"]), "old": round(tk_sz["steel"]["large"]["avg_gap_2005_2019"]), "group": "改善トップ"},
        {"label": "非鉄金属", "gap": round(sec_map["nonferrous"]["tankan_latest"]["spread_out_minus_in"]), "old": None, "group": "川上"},
        {"label": "鉄鋼・中小企業", "gap": round(tk_sz["steel"]["small"]["latest_gap"]), "old": round(tk_sz["steel"]["small"]["avg_gap_2005_2019"]), "group": "格差あり"},
        {"label": "化学・プラスチック", "gap": round(sec_map["chemicals"]["tankan_latest"]["spread_out_minus_in"]), "old": None, "group": "中間"},
        {"label": "輸送用機械・大企業", "gap": round(tk_sz["transport"]["large"]["latest_gap"]), "old": round(tk_sz["transport"]["large"]["avg_gap_2005_2019"]), "group": "吸収中"},
        {"label": "金属製品", "gap": round(sec_map["metal_products"]["tankan_latest"]["spread_out_minus_in"]), "old": None, "group": "川下"},
        {"label": "輸送用機械・中小", "gap": round(tk_sz["transport"]["small"]["latest_gap"]), "old": round(tk_sz["transport"]["small"]["avg_gap_2005_2019"]), "group": "吸収中"},
        {"label": "電子部品・電気機械", "gap": round(sec_map["electronics"]["tankan_latest"]["spread_out_minus_in"]), "old": None, "group": "最も苦戦"},
    ]

    # Regime shift (plain language from Phase 1)
    regimes = [
        {
            "label": "むかし（1996〜2012年・デフレ期）",
            "pass_12m_pct": round(p1["models"]["model_b_regimes"][0]["cum_passthrough_12m"] * 100),
            "base_pct": round(p1["models"]["model_b_regimes"][0]["annualized_baseline_pct"], 1),
            "note": "「値上げしたら売れなくなる」空気が強く、輸入高の約16%しか届かず。"
        },
        {
            "label": "コロナ前（2013〜2019年）",
            "pass_12m_pct": round(p1["models"]["model_b_regimes"][1]["cum_passthrough_12m"] * 100),
            "base_pct": round(p1["models"]["model_b_regimes"][1]["annualized_baseline_pct"], 1),
            "note": "少し上向いたが、まだ土台の値上げはほぼゼロ（+0.0%）。"
        },
        {
            "label": "いま（2020〜2026年・転嫁期）",
            "pass_12m_pct": round(p1["models"]["model_b_regimes"][2]["cum_passthrough_12m"] * 100),
            "base_pct": round(p1["models"]["model_b_regimes"][2]["annualized_baseline_pct"], 1),
            "note": "同じ輸入高でも約22%が届き、人手不足や物流費で土台も年+2.6%上がる時代に。"
        },
    ]

    # FX sensitivity summary
    fx_notes = [
        {"label": "乗用車", "dom": 1.5, "exp_jpy": 2.2, "exp_fx": 0.0, "fx_dom": 0.0, "fx_exp": 1.01, "takeaway": "海外向けの円価格は為替とほぼ1対1。国内はほぼ動かない。"},
        {"label": "鉄屑", "dom": 19.4, "exp_jpy": 19.5, "exp_fx": 19.5, "fx_dom": -0.19, "fx_exp": -0.12, "takeaway": "国内も海外もほぼ同じ値段で動く世界市場。"},
        {"label": "亜鉛めっき鋼板", "dom": 7.9, "exp_jpy": 7.5, "exp_fx": 4.8, "fx_dom": 1.30, "fx_exp": 1.27, "takeaway": "為替の波を受けやすいが、国内は四半期リセット。"},
    ]

    payload = {
        "meta": {
            "updated_month": st["meta"]["latest_date"],
            "tankan_survey": "2026年12月調査",
            "test_window": "2021年1月〜2026年11月",
            "scope": "製造業向け（食料品は対象外）",
        },
        "snapshot": {
            "ipi": latest_metric("ipi_jpy_total"),
            "cgpi": latest_metric("cgpi_ex_tax_total"),
            "usdjpy": latest_metric("usd_jpy_avg"),
            "crude": latest_metric("wb_crude_dubai"),
            "copper": latest_metric("wb_copper"),
            "aluminum": latest_metric("wb_aluminum"),
            "iron_ore": latest_metric("wb_iron_ore"),
            "gscpi": l4.get("gscpi_latest"),
        },
        "sectors": sectors_out,
        "lags": plain_lags,
        "calendar": cal_out,
        "tankan_ladder": tk_ladder,
        "tankan_series": {
            "dates": tk_sz["dates"],
            "steel_large": tk_sz["steel"]["large"]["gap_series"],
            "steel_small": tk_sz["steel"]["small"]["gap_series"],
            "trans_large": tk_sz["transport"]["large"]["gap_series"],
            "trans_small": tk_sz["transport"]["small"]["gap_series"],
        },
        "regimes": regimes,
        "fx_notes": fx_notes,
        "hard_limits": [
            {"label": "トラック（完成車）", "sticky": 85, "score": 38, "reason": "個別の法人契約・モデル切替が多く、材料費だけで動きにくい"},
            {"label": "二輪自動車", "sticky": 78, "score": 14, "reason": "国内は値札が変わらない月が約8割"},
            {"label": "冷延電気鋼帯（電磁鋼板）", "sticky": 64, "score": 32, "reason": "EV・変圧器向けの高機能材で、個別仕様の長期枠が中心"},
            {"label": "鉄道車両", "sticky": 4, "score": 9, "reason": "1案件ごとの受注生産のため、公的市況では追えない"},
            {"label": "特注の電子部品", "sticky": None, "score": 35, "reason": "1社しか作れない部品は、材料より需給や納期交渉しだい"},
        ],
        "terms": PLAIN_TERMS,
    }

    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
