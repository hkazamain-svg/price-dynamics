# price-dynamics

国内外の市況データから日本の**企業物価指数（CGPI）・輸入物価指数（IPI）**を深く解析し、人間が理解できるロジックで短期・中期・長期の見通しを示す研究・可視化アプリです。

## 目指す機能

- **波及フローの可視化**：原油・資源・為替・賃金などが、何か月後に輸入物価・企業物価へどれだけ効くか
- **要因分解**：足元・過去の物価変動を「為替要因」「エネルギー・資源要因」「国内需給・コスト要因」などに分解
- **シナリオ別シミュレーター**：「円安が進んだら」「原油が+10%動いたら」といった前提変更の影響を試算
- **過去データとの答え合わせ（バックテスト）**：予測ロジックがどの局面で当たり、どこで外れたかを検証

## 公開リポジトリの運用ルール

- APIキーや認証情報は絶対にコミットしません（`.env` 等は `.gitignore` で除外）。
- 外部から取得する生データ（`data/raw/`、`data/cache/`）は原則コミットせず、取得スクリプト経由で再現できるようにします。
- 統計データを利用する際は各提供元の利用規約・出典表記に従います。

## ドキュメント

- [研究・アプリ設計ドラフト](docs/research_design.md)
- [データカタログ（全収録指標・出典）](docs/data_catalog.md)
- [Phase 1 探索的分析レポート（日銀API実データ）](docs/phase1_findings.md)
- [複合品目の価格捕捉力と限界テスト：電子部品・デバイス](docs/electronics_limit_study.md)
- [製造業7業種・横展開ベンチマーク（食料品除く）](docs/manufacturing_benchmark.md)
- [鉄鋼・輸送用機器サブ品目の深掘り分析（電炉/高炉・18か月波及時計・規模別交渉力）](docs/steel_transport_deepdive.md)

## 再現方法（データ取得・解析環境）

すべて**認証キー不要**の公開API・公的データから再現できます。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python src/fetch_boj.py                 # 日銀API（企業物価・調達品目・SPPI・FD-ID・短観・為替・M2/M3）
python src/fetch_estat_dashboard.py     # 統計ダッシュボードAPI（毎月勤労統計・鉱工業指数・稼働率・CPI等）
python src/fetch_worldbank_pinksheet.py # 世銀Pink Sheet（原油・LNG・石炭・非鉄・鉄鉱石・ゴム・穀物等）
python src/fetch_fred_csv.py            # FRED公開CSV（米PPI/CPI・ドル実効・IMF商品指数・米金利・鉱工業生産）
python src/build_dataset.py             # 全ソースを統合パネル（data/raw/unified_monthly.csv）とカタログへ出力

python src/analyze_phase1.py            # Phase 1 要因分解・ラグ分析・バックテストを実行

python src/fetch_electronics.py         # 電子部品特化（PR01サブ品目・短観電気機械・米半導体指標）
python src/analyze_electronics.py       # 電子部品の3層説明力・限界テストを実行
python src/fetch_layer4.py              # Layer 4（NY連銀GSCPI・電子部品輸出物価EPI・生産能力指数）
python -m src.analyze_layer4            # Layer 4 残差縮小・内外価格差・過学習検証を実行

python src/fetch_sectors.py             # 製造業各業種（化学・金属・輸送機器）のEPI・短観DI取得
python -m src.analyze_sectors           # 製造業7業種ベンチマーク（少数4指標ロジックの横展開検証）

python src/fetch_steel_transport.py     # 鉄鋼・輸送用機器サブ品目・規模別短観・FRED鉄鋼/自動車PPI取得
python -m src.analyze_steel_transport   # 25サブ品目のラグ・改定カレンダー・交渉力・内外価格差を解析

python -m src.build_app_data            # 本番Webアプリ用データ（web/data/app_data.json）を生成
```

## 本番Webアプリ（`web/`）

営業・設計・調達部門など**非専門家にも一目で伝わる**ように専門用語をかみ砕いた静的Webアプリです（ビルド不要・GitHub Pages対応）。

- **① いまの全体像**：30秒でわかる結論・値札の伝言ゲーム図・会議用3行メモ（ワンクリックコピー）
- **② 業種・品目カルテ**：製造業7分野＋鉄鋼/輸送の代表サブ品目（4つの手がかり・答え合わせグラフ・営業/設計向けメモ）
- **③ もし〇〇動いたら？**：為替・原油・銅・鉄鋼のスライダー試算シミュレーター（半年後／1年後）
- **④ 時間差と値段のクセ**：ラグ一覧・1〜12月の改定カレンダー・規模別の値上げ進捗
- **⑤ 正直な成績表と限界**：昔と今の違い・4指標にしぼる理由・公的データだけでは難しい品目

ローカルで確認する場合：

```bash
python3 -m http.server 8000 --directory web
```

## データ出典・注記

- このプロジェクトは、日本銀行時系列統計データ検索サイトのAPI機能を使用しています。内容は日本銀行によって保証されたものではありません。
- このプロジェクトは、統計ダッシュボードのAPI機能を使用していますが、サービスの内容は国によって保証されたものではありません。
- World Bank Commodity Price Data (The Pink Sheet), CC BY 4.0.
- Federal Reserve Economic Data (FRED), Federal Reserve Bank of St. Louis.
