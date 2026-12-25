"""Merge all public datasets into a unified monthly research panel and generate catalog metadata.

Inputs (under data/raw/, excluded from git):
- boj_monthly.csv (+ boj_manifest.json)
- boj_tankan_quarterly.csv
- estat_dashboard_monthly.csv (+ estat_dashboard_manifest.json)
- worldbank_commodities_monthly.csv (+ worldbank_manifest.json)
- fred_monthly.csv (+ fred_manifest.json)

Outputs:
- data/raw/unified_monthly.csv (gitignored analysis panel)
- data/processed/data_catalog.json (committed metadata & coverage summary)
- docs/data_catalog.md (committed human-readable Japanese catalog)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

RAW_DIR = Path("data/raw")
PROCESSED_DIR = Path("data/processed")
DOCS_DIR = Path("docs")


def load_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["date"], index_col="date").sort_index()
    # Normalize index to month-start timestamp
    df.index = df.index.to_period("M").to_timestamp()
    df.index.name = "date"
    return df


def load_json(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def build_markdown(catalog: dict[str, Any]) -> str:
    lines: list[str] = [
        "# データカタログ（price-dynamics 研究基盤）",
        "",
        "すべての指標は**認証キー不要・公開の公的データソース**からスクリプトで再現取得できます。",
        "生データ（`data/raw/`）は GitHub リポジトリには含めず、手元や自動更新時に再取得する運用としています。",
        "",
        f"- **総系列数**：**{catalog['total_series']} 系列**（月次パネル **{catalog['unified_monthly_cols']} 列** ＋ 短観四半期 **{catalog['tankan_quarterly_cols']} 列**）",
        f"- **収録期間**：{catalog['date_range']['start']} 〜 {catalog['date_range']['end']}（{catalog['date_range']['months']} か月）",
        "",
        "## ソース別サマリー",
        "",
        "| データソース | 系列数 | 主な内容 | 取得スクリプト |",
        "| :--- | ---: | :--- | :--- |",
    ]
    script_map = {
        "BOJ": "`src/fetch_boj.py`",
        "e-Stat Dashboard": "`src/fetch_estat_dashboard.py`",
        "World Bank Pink Sheet": "`src/fetch_worldbank_pinksheet.py`",
        "FRED (public CSV)": "`src/fetch_fred_csv.py`",
    }
    desc_map = {
        "BOJ": "企業物価（総平均・類別・製造業主要調達品目）、輸入・輸出物価（円/契約通貨）、SPPI、FD-ID、短観DI・物価見通し、実効為替、M2/M3",
        "e-Stat Dashboard": "毎月勤労統計（現金給与総額・所定内・所定外・実質賃金・労働時間）、鉱工業指数（生産・在庫・在庫率・稼働率）、有効求人倍率、失業率、景気動向、機械受注、CPI（2020/2025基準）",
        "World Bank Pink Sheet": "原油（Brent/Dubai/WTI）、日本向けLNG、石炭、非鉄金属（銅・アルミ・ニッケル・亜鉛・すず・鉛）、鉄鉱石、天然ゴム、木材・合板、化学肥料（尿素・DAP）、主要穀物",
        "FRED (public CSV)": "原油・天然ガス月平均、米ドル実効指数、IMF国際商品指数、米国PPI/CPI、米10年/2年国債・FF金利、米鉱工業生産・製造業雇用",
    }
    for src, cnt in catalog["source_counts"].items():
        lines.append(f"| {src} | {cnt} | {desc_map.get(src, '')} | {script_map.get(src, '')} |")

    lines.extend(
        [
            "",
            "## 今後の拡張で追加できるデータ（任意・無料APIキー等）",
            "",
            "- **e-Stat 本体の詳細API**（無料appId）：毎月勤労統計の**製造業限定**・規模別内訳、鉱工業生産の**業種別稼働率・在庫**など。",
            "- **財務省 貿易統計**：品目別輸入数量・単価（HSコードベース）。",
            "- **FRED 公式API**（無料APIキー）：高頻度・大量取得や最新リリース日メタデータが必要な場合。",
            "",
            "## 収録系列一覧",
            "",
            "| エイリアス | ソース | DB/コード | 周期 | 名称 | 単位 | 期間 | 件数 |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: |",
        ]
    )
    for row in catalog["series"]:
        period = f"{row.get('start') or '-'} 〜 {row.get('end') or '-'}"
        lines.append(
            f"| `{row['alias']}` | {row['source']} | `{row['code']}` | {row.get('frequency', '')} | "
            f"{row.get('name_jp', '')} | {row.get('unit_jp', '')} | {period} | {row.get('count', 0)} |"
        )

    lines.extend(
        [
            "",
            "## 出典・クレジット表記",
            "",
            "- **日本銀行**：このプロジェクトは、日本銀行時系列統計データ検索サイトのAPI機能を使用しています。内容は日本銀行によって保証されたものではありません。",
            "- **統計ダッシュボード（e-Stat）**：このプロジェクトは、統計ダッシュボードのAPI機能を使用していますが、サービスの内容は国によって保証されたものではありません。",
            "- **World Bank**：World Bank Commodity Price Data (The Pink Sheet), CC BY 4.0.",
            "- **FRED**：Federal Reserve Economic Data (FRED), Federal Reserve Bank of St. Louis.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    df_boj = load_csv(RAW_DIR / "boj_monthly.csv")
    df_tankan = load_csv(RAW_DIR / "boj_tankan_quarterly.csv")
    df_estat = load_csv(RAW_DIR / "estat_dashboard_monthly.csv")
    df_wb = load_csv(RAW_DIR / "worldbank_commodities_monthly.csv")
    df_fred = load_csv(RAW_DIR / "fred_monthly.csv")

    # Align quarterly Tankan onto monthly grid via forward-fill (explicitly keeps quarterly CSV separate too)
    tankan_m = df_tankan.reindex(df_boj.index.union(df_tankan.index).sort_values()).ffill()
    # Keep only months <= latest BOJ monthly or latest Tankan quarter
    unified = pd.concat([df_boj, df_estat, df_wb, df_fred, tankan_m], axis=1).sort_index()
    # Avoid duplicate column names if any
    unified = unified.loc[:, ~unified.columns.duplicated()]
    unified.index.name = "date"

    unified_path = RAW_DIR / "unified_monthly.csv"
    unified.to_csv(unified_path, date_format="%Y-%m")

    # Combine manifests
    manifest = (
        load_json(RAW_DIR / "boj_manifest.json")
        + load_json(RAW_DIR / "estat_dashboard_manifest.json")
        + load_json(RAW_DIR / "worldbank_manifest.json")
        + load_json(RAW_DIR / "fred_manifest.json")
    )

    source_counts: dict[str, int] = {}
    for row in manifest:
        src = row["source"]
        source_counts[src] = source_counts.get(src, 0) + 1

    # Quality check: summarize latest values & missingness on 2020-01 onward
    recent = unified.loc["2020-01":]
    missing_recent = (recent.isna().mean() * 100).sort_values(ascending=False)
    high_missing = [
        {"alias": k, "missing_pct_since_2020": round(float(v), 1)}
        for k, v in missing_recent.items()
        if v > 5.0
    ]

    catalog = {
        "total_series": int(len(manifest)),
        "unified_monthly_cols": int(unified.shape[1]),
        "tankan_quarterly_cols": int(df_tankan.shape[1]),
        "date_range": {
            "start": unified.index.min().strftime("%Y-%m"),
            "end": unified.index.max().strftime("%Y-%m"),
            "months": int(len(unified)),
        },
        "source_counts": source_counts,
        "high_missing_since_2020": high_missing,
        "series": manifest,
    }

    cat_json = PROCESSED_DIR / "data_catalog.json"
    cat_json.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")

    cat_md = DOCS_DIR / "data_catalog.md"
    cat_md.write_text(build_markdown(catalog), encoding="utf-8")

    print(f"Saved {unified_path} ({unified.shape[0]} months x {unified.shape[1]} cols)")
    print(f"Saved {cat_json} ({cat_json.stat().st_size / 1024:.1f} KB)")
    print(f"Saved {cat_md}")
    print("\nSource counts:", source_counts)
    print("Series with >5% missing since 2020:", high_missing[:10])


if __name__ == "__main__":
    main()
