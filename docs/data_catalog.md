# データカタログ（price-dynamics 研究基盤）

すべての指標は**認証キー不要・公開の公的データソース**からスクリプトで再現取得できます。
生データ（`data/raw/`）は GitHub リポジトリには含めず、手元や自動更新時に再取得する運用としています。

- **総系列数**：**212 系列**（月次パネル **212 列** ＋ 短観四半期 **19 列**）
- **収録期間**：1990-01 〜 2027-03（445 か月）

## ソース別サマリー

| データソース | 系列数 | 主な内容 | 取得スクリプト |
| :--- | ---: | :--- | :--- |
| BOJ | 125 | 企業物価（総平均・類別・製造業主要調達品目）、輸入・輸出物価（円/契約通貨）、SPPI、FD-ID、短観DI・物価見通し、実効為替、M2/M3 | `src/fetch_boj.py` |
| e-Stat Dashboard | 34 | 毎月勤労統計（現金給与総額・所定内・所定外・実質賃金・労働時間）、鉱工業指数（生産・在庫・在庫率・稼働率）、有効求人倍率、失業率、景気動向、機械受注、CPI（2020/2025基準） | `src/fetch_estat_dashboard.py` |
| World Bank Pink Sheet | 34 | 原油（Brent/Dubai/WTI）、日本向けLNG、石炭、非鉄金属（銅・アルミ・ニッケル・亜鉛・すず・鉛）、鉄鉱石、天然ゴム、木材・合板、化学肥料（尿素・DAP）、主要穀物 | `src/fetch_worldbank_pinksheet.py` |
| FRED (public CSV) | 19 | 原油・天然ガス月平均、米ドル実効指数、IMF国際商品指数、米国PPI/CPI、米10年/2年国債・FF金利、米鉱工業生産・製造業雇用 | `src/fetch_fred_csv.py` |

## 今後の拡張で追加できるデータ（任意・無料APIキー等）

- **e-Stat 本体の詳細API**（無料appId）：毎月勤労統計の**製造業限定**・規模別内訳、鉱工業生産の**業種別稼働率・在庫**など。
- **財務省 貿易統計**：品目別輸入数量・単価（HSコードベース）。
- **FRED 公式API**（無料APIキー）：高頻度・大量取得や最新リリース日メタデータが必要な場合。

## 収録系列一覧

| エイリアス | ソース | DB/コード | 周期 | 名称 | 単位 | 期間 | 件数 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | ---: |
| `usd_jpy_avg` | BOJ | `FXERM07` | MONTHLY | 東京市場　ドル・円　スポット　17時時点/月中平均 | 1ドルにつき円 | 1990-01 〜 2026-11 | 443 |
| `usd_jpy_eom` | BOJ | `FXERM06` | MONTHLY | 東京市場　ドル・円　スポット　17時時点/月末 | 1ドルにつき円 | 1990-01 〜 2026-11 | 443 |
| `neer_boj` | BOJ | `FX180110001` | MONTHLY | 名目実効為替レート指数 | ２０２０年＝１００ | 1990-01 〜 2026-11 | 443 |
| `reer_boj` | BOJ | `FX180110002` | MONTHLY | 実質実効為替レート指数 | ２０２０年＝１００ | 1990-01 〜 2026-11 | 443 |
| `m2_yoy` | BOJ | `MAM1YAM2M2MO` | MONTHLY | Ｍ２／平残前年比／マネーストック（2004年3月以前はマネーサプライ） | ％ | 1990-01 〜 2026-11 | 443 |
| `m3_yoy` | BOJ | `MAM1YAM3M3MO` | MONTHLY | Ｍ３／平残前年比／マネーストック（2004年3月以前はマネーサプライ） | ％ | 1997-01 〜 2026-11 | 359 |
| `cgpi_total` | BOJ | `PRCG20_2200000000` | MONTHLY | [国内企業物価指数] 総平均 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_ex_tax_total` | BOJ | `PRCG20_1200000000` | MONTHLY | [消費税を除く国内企業物価指数] 総平均 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_adj_summer_total` | BOJ | `PRCG20_22G2200000` | MONTHLY | (参考)夏季電力料金調整後/総平均 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_jpy_total` | BOJ | `PRCG20_2600000000` | MONTHLY | [輸入物価指数/円ベース] 総平均 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_fx_total` | BOJ | `PRCG20_2500000000` | MONTHLY | [輸入物価指数/契約通貨ベース] 総平均 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `epi_jpy_total` | BOJ | `PRCG20_2400000000` | MONTHLY | [輸出物価指数/円ベース] 総平均 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `epi_fx_total` | BOJ | `PRCG20_2300000000` | MONTHLY | [輸出物価指数/契約通貨ベース] 総平均 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_food` | BOJ | `PRCG20_2200120001` | MONTHLY | 類別/_飲食料品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_textiles` | BOJ | `PRCG20_2200220001` | MONTHLY | 類別/_繊維製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_wood` | BOJ | `PRCG20_2200320001` | MONTHLY | 類別/_木材・木製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_pulp_paper` | BOJ | `PRCG20_2200420001` | MONTHLY | 類別/_パルプ・紙・同製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_chemicals` | BOJ | `PRCG20_2200520001` | MONTHLY | 類別/_化学製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_petroleum_coal` | BOJ | `PRCG20_2200620001` | MONTHLY | 類別/_石油・石炭製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_plastics` | BOJ | `PRCG20_2200720001` | MONTHLY | 類別/_プラスチック製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_ceramics` | BOJ | `PRCG20_2200820001` | MONTHLY | 類別/_窯業・土石製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_iron_steel` | BOJ | `PRCG20_2200920001` | MONTHLY | 類別/_鉄鋼 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_nonferrous` | BOJ | `PRCG20_2201020001` | MONTHLY | 類別/_非鉄金属 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_metal_products` | BOJ | `PRCG20_2201120001` | MONTHLY | 類別/_金属製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_prod_machinery` | BOJ | `PRCG20_2201320001` | MONTHLY | 類別/_生産用機器 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_electronics` | BOJ | `PRCG20_2201520001` | MONTHLY | 類別/_電子部品・デバイス | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_electrical` | BOJ | `PRCG20_2201620001` | MONTHLY | 類別/_電気機器 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_transport_equip` | BOJ | `PRCG20_2201820001` | MONTHLY | 類別/_輸送用機器 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_utilities` | BOJ | `PRCG20_2202220001` | MONTHLY | 類別/_電力・都市ガス・水道 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_scrap` | BOJ | `PRCG20_2202320001` | MONTHLY | 類別/_スクラップ類 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_corrugated` | BOJ | `PRCG20_2200450010` | MONTHLY | 品目/____段ボール | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_corrugated_box` | BOJ | `PRCG20_2200450014` | MONTHLY | 品目/____段ボール箱 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_ethylene` | BOJ | `PRCG20_2200550007` | MONTHLY | 品目/____エチレン | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_polyethylene` | BOJ | `PRCG20_2200550022` | MONTHLY | 品目/____ポリエチレン | 2020年=100 | 2020-01 〜 2026-11 | 83 |
| `cgpi_item_resin_paint` | BOJ | `PRCG20_2200550042` | MONTHLY | 品目/____合成樹脂塗料 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_printing_ink` | BOJ | `PRCG20_2200550044` | MONTHLY | 品目/____印刷インキ | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_naphtha` | BOJ | `PRCG20_2200650002` | MONTHLY | 品目/____ナフサ | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_diesel` | BOJ | `PRCG20_2200650005` | MONTHLY | 品目/____軽油 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_fuel_oil_a` | BOJ | `PRCG20_2200650006` | MONTHLY | 品目/____Ａ重油 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_fuel_oil_bc` | BOJ | `PRCG20_2200650007` | MONTHLY | 品目/____Ｂ重油・Ｃ重油 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_plastic_film` | BOJ | `PRCG20_2200750005` | MONTHLY | 品目/____プラスチックフィルム・シート | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_plastic_elec` | BOJ | `PRCG20_2200750008` | MONTHLY | 品目/____電気機器用プラスチック製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_plastic_transport` | BOJ | `PRCG20_2200750009` | MONTHLY | 品目/____輸送機械用プラスチック製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_plastic_container` | BOJ | `PRCG20_2200750017` | MONTHLY | 品目/____プラスチック製容器（除中空成形） | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_steel_wire` | BOJ | `PRCG20_2200950018` | MONTHLY | 品目/____普通鋼鋼線・特殊鋼鋼線 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_aluminum_ingot` | BOJ | `PRCG20_2201050003` | MONTHLY | 品目/____アルミニウム合金・同二次合金地金 | 2020年=100 | 2000-01 〜 2026-11 | 323 |
| `cgpi_item_copper_wire` | BOJ | `PRCG20_2201050008` | MONTHLY | 品目/____プラスチック被覆銅線 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_cu_al_casting` | BOJ | `PRCG20_2201050014` | MONTHLY | 品目/____銅・アルミニウム鋳物 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_bolts_nuts` | BOJ | `PRCG20_2201150010` | MONTHLY | 品目/____ボルト・ナット | 2020年=100 | 2010-01 〜 2026-11 | 203 |
| `cgpi_item_ic` | BOJ | `PRCG20_2201550005` | MONTHLY | 品目/____集積回路 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_city_gas` | BOJ | `PRCG20_2202250002` | MONTHLY | 品目/____都市ガス | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_item_cu_al_scrap` | BOJ | `PRCG20_2202350003` | MONTHLY | 品目/____銅・アルミニウム屑 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `cgpi_utilities_adj_summer` | BOJ | `PRCG20_22G2220001` | MONTHLY | (参考)夏季電力料金調整後/類別/_電力・都市ガス・水道 | 2020年=100 | 2005-01 〜 2026-11 | 263 |
| `ipi_jpy_food` | BOJ | `PRCG20_2600120001` | MONTHLY | 類別/_飲食料品・食料用農水産物 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_jpy_textiles` | BOJ | `PRCG20_2600220001` | MONTHLY | 類別/_繊維品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_jpy_metals` | BOJ | `PRCG20_2600320001` | MONTHLY | 類別/_金属・同製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_jpy_wood` | BOJ | `PRCG20_2600420001` | MONTHLY | 類別/_木材・木製品・林産物 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_jpy_energy` | BOJ | `PRCG20_2600520001` | MONTHLY | 類別/_石油・石炭・天然ガス | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_jpy_chemicals` | BOJ | `PRCG20_2600620001` | MONTHLY | 類別/_化学製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_jpy_machinery` | BOJ | `PRCG20_2600720001` | MONTHLY | 類別/_はん用・生産用・業務用機器 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_jpy_electronics` | BOJ | `PRCG20_2600820001` | MONTHLY | 類別/_電気・電子機器 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_fx_food` | BOJ | `PRCG20_2500120001` | MONTHLY | 類別/_飲食料品・食料用農水産物 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_fx_textiles` | BOJ | `PRCG20_2500220001` | MONTHLY | 類別/_繊維品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_fx_metals` | BOJ | `PRCG20_2500320001` | MONTHLY | 類別/_金属・同製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_fx_wood` | BOJ | `PRCG20_2500420001` | MONTHLY | 類別/_木材・木製品・林産物 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_fx_energy` | BOJ | `PRCG20_2500520001` | MONTHLY | 類別/_石油・石炭・天然ガス | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_fx_chemicals` | BOJ | `PRCG20_2500620001` | MONTHLY | 類別/_化学製品 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_fx_machinery` | BOJ | `PRCG20_2500720001` | MONTHLY | 類別/_はん用・生産用・業務用機器 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `ipi_fx_electronics` | BOJ | `PRCG20_2500820001` | MONTHLY | 類別/_電気・電子機器 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `sppi_total` | BOJ | `PRCS20_5200000000` | MONTHLY | [基本分類指数]  総平均 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `sppi_ex_tax_total` | BOJ | `PRCS20_4200000000` | MONTHLY | [消費税を除く基本分類指数]  総平均 | 2020年=100 | 2000-01 〜 2026-11 | 323 |
| `sppi_ex_intl_trans` | BOJ | `PRCS20_52B0000000` | MONTHLY | [基本分類指数]  総平均（除く国際運輸） | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `sppi_ocean_freight` | BOJ | `PRCS20_5200730001` | MONTHLY | 小類別/__外航貨物輸送 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `sppi_intl_air_freight` | BOJ | `PRCS20_5200830001` | MONTHLY | 小類別/__国際航空貨物輸送 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `sppi_road_freight` | BOJ | `PRCS20_5200630002` | MONTHLY | 小類別/__道路貨物輸送 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `sppi_warehousing` | BOJ | `PRCS20_5200920001` | MONTHLY | 類別/_倉庫・運輸附帯サービス | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `sppi_staffing` | BOJ | `PRCS20_5202420001` | MONTHLY | 類別/_職業紹介・労働者派遣サービス | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `sppi_leasing` | BOJ | `PRCS20_5201720001` | MONTHLY | 類別/_リース | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `sppi_advertising` | BOJ | `PRCS20_5201920001` | MONTHLY | 類別/_広告 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `sppi_building_svc` | BOJ | `PRCS20_5202520001` | MONTHLY | 類別/_建物サービス・警備 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `sppi_real_estate_rent` | BOJ | `PRCS20_5200420001` | MONTHLY | 類別/_不動産賃貸 | 2020年=100 | 1990-01 〜 2026-11 | 443 |
| `stage1_total` | BOJ | `PRFI20_1I1A00000` | MONTHLY | ステージ1/総合 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage1_ex_import` | BOJ | `PRFI20_1I1LD0000` | MONTHLY | ステージ1/輸入財除く総合 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage1_dom_goods` | BOJ | `PRFI20_1I1GD0000` | MONTHLY | ステージ1/国内財 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage1_imp_goods` | BOJ | `PRFI20_1I1GM0000` | MONTHLY | ステージ1/輸入財 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage1_food` | BOJ | `PRFI20_1I1G00100` | MONTHLY | ステージ1/財_食料品 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage1_energy` | BOJ | `PRFI20_1I1G00200` | MONTHLY | ステージ1/財_エネルギー | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage1_services` | BOJ | `PRFI20_1I1SD0000` | MONTHLY | ステージ1/サービス | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage2_total` | BOJ | `PRFI20_1I2A00000` | MONTHLY | ステージ2/総合 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage2_dom_goods` | BOJ | `PRFI20_1I2GD0000` | MONTHLY | ステージ2/国内財 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage2_imp_goods` | BOJ | `PRFI20_1I2GM0000` | MONTHLY | ステージ2/輸入財 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage2_services` | BOJ | `PRFI20_1I2SD0000` | MONTHLY | ステージ2/サービス | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage3_total` | BOJ | `PRFI20_1I3A00000` | MONTHLY | ステージ3/総合 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage3_dom_goods` | BOJ | `PRFI20_1I3GD0000` | MONTHLY | ステージ3/国内財 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage3_imp_goods` | BOJ | `PRFI20_1I3GM0000` | MONTHLY | ステージ3/輸入財 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage3_services` | BOJ | `PRFI20_1I3SD0000` | MONTHLY | ステージ3/サービス | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage4_total` | BOJ | `PRFI20_1I4A00000` | MONTHLY | ステージ4/総合 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage4_dom_goods` | BOJ | `PRFI20_1I4GD0000` | MONTHLY | ステージ4/国内財 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage4_imp_goods` | BOJ | `PRFI20_1I4GM0000` | MONTHLY | ステージ4/輸入財 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `stage4_services` | BOJ | `PRFI20_1I4SD0000` | MONTHLY | ステージ4/サービス | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `final_total` | BOJ | `PRFI20_1FXA00000` | MONTHLY | 最終需要（除く輸出）/総合 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `final_dom_goods` | BOJ | `PRFI20_1FXGD0000` | MONTHLY | 最終需要（除く輸出）/国内財 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `final_dom_food` | BOJ | `PRFI20_1FXGD0100` | MONTHLY | 最終需要（除く輸出）/国内財_国内食料品 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `final_dom_energy` | BOJ | `PRFI20_1FXGD0200` | MONTHLY | 最終需要（除く輸出）/国内財_国内エネルギー | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `final_dom_other` | BOJ | `PRFI20_1FXGD0300` | MONTHLY | 最終需要（除く輸出）/国内財_国内その他財 | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `final_services` | BOJ | `PRFI20_1FXSD0000` | MONTHLY | 最終需要（除く輸出）/サービス | 2020年=100 | 2015-01 〜 2026-10 | 142 |
| `tankan_mfg_business_di` | BOJ | `TK99F1000601GCQ00000` | QUARTERLY | D.I./業況/全規模/製造業/実績 | %ポイント | 1990-03 〜 2026-12 | 148 |
| `tankan_mfg_dom_sd_di` | BOJ | `TK99F1000602GCQ00000` | QUARTERLY | D.I./国内需給/全規模/製造業/実績 | %ポイント | 1990-03 〜 2026-12 | 148 |
| `tankan_mfg_ov_sd_di` | BOJ | `TK99F1000603GCQ00000` | QUARTERLY | D.I./海外需給/全規模/製造業/実績 | %ポイント | 1997-03 〜 2026-12 | 120 |
| `tankan_mfg_inventory_di` | BOJ | `TK99F1000604GCQ00000` | QUARTERLY | D.I./製商品在庫/全規模/製造業/実績 | %ポイント | 1990-03 〜 2026-12 | 148 |
| `tankan_mfg_dist_inv_di` | BOJ | `TK99F1000605GCQ00000` | QUARTERLY | D.I./製商品流通在庫/全規模/製造業/実績 | %ポイント | 1997-03 〜 2026-12 | 120 |
| `tankan_mfg_capacity_di` | BOJ | `TK99F1000607GCQ00000` | QUARTERLY | D.I./生産設備/全規模/製造業/実績 | %ポイント | 1990-03 〜 2026-12 | 148 |
| `tankan_mfg_employment_di` | BOJ | `TK99F1000608GCQ00000` | QUARTERLY | D.I./雇用人員/全規模/製造業/実績 | %ポイント | 1990-03 〜 2026-12 | 148 |
| `tankan_mfg_output_price_di` | BOJ | `TK99F1000614GCQ00000` | QUARTERLY | D.I./販売価格/全規模/製造業/実績 | %ポイント | 1990-03 〜 2026-12 | 148 |
| `tankan_mfg_input_price_di` | BOJ | `TK99F1000615GCQ00000` | QUARTERLY | D.I./仕入価格/全規模/製造業/実績 | %ポイント | 1990-03 〜 2026-12 | 148 |
| `tankan_mfg_output_price_di_fcst` | BOJ | `TK99F1000614GCQ10000` | QUARTERLY | D.I./販売価格/全規模/製造業/予測 | %ポイント | 1990-03 〜 2027-03 | 149 |
| `tankan_mfg_input_price_di_fcst` | BOJ | `TK99F1000615GCQ10000` | QUARTERLY | D.I./仕入価格/全規模/製造業/予測 | %ポイント | 1990-03 〜 2027-03 | 149 |
| `tankan_all_output_price_di` | BOJ | `TK99F0000614GCQ00000` | QUARTERLY | D.I./販売価格/全規模/全産業/実績 | %ポイント | 1990-03 〜 2026-12 | 148 |
| `tankan_all_input_price_di` | BOJ | `TK99F0000615GCQ00000` | QUARTERLY | D.I./仕入価格/全規模/全産業/実績 | %ポイント | 1990-03 〜 2026-12 | 148 |
| `tankan_all_employment_di` | BOJ | `TK99F0000608GCQ00000` | QUARTERLY | D.I./雇用人員/全規模/全産業/実績 | %ポイント | 1990-03 〜 2026-12 | 148 |
| `tankan_all_output_price_di_fcst` | BOJ | `TK99F0000614GCQ10000` | QUARTERLY | D.I./販売価格/全規模/全産業/予測 | %ポイント | 1990-03 〜 2027-03 | 149 |
| `tankan_all_input_price_di_fcst` | BOJ | `TK99F0000615GCQ10000` | QUARTERLY | D.I./仕入価格/全規模/全産業/予測 | %ポイント | 1990-03 〜 2027-03 | 149 |
| `tankan_cpi_exp_1y` | BOJ | `TK99F0000204HCQ00000` | QUARTERLY | 物価全般の見通し/１年後/企業の物価見通しの平均/全規模/全産業 | 企業の物価見通しの平均 | 2014-03 〜 2026-12 | 52 |
| `tankan_cpi_exp_3y` | BOJ | `TK99F0000205HCQ00000` | QUARTERLY | 物価全般の見通し/３年後/企業の物価見通しの平均/全規模/全産業 | 企業の物価見通しの平均 | 2014-03 〜 2026-12 | 52 |
| `tankan_cpi_exp_5y` | BOJ | `TK99F0000206HCQ00000` | QUARTERLY | 物価全般の見通し/５年後/企業の物価見通しの平均/全規模/全産業 | 企業の物価見通しの平均 | 2014-03 〜 2026-12 | 52 |
| `wage_total_cash_yen` | e-Stat Dashboard | `0302020000000010000` | MONTHLY | 現金給与総額（実額） | 円 | 2012-01 〜 2026-10 | 178 |
| `wage_total_cash_yoy` | e-Stat Dashboard | `0302020000000030000` | MONTHLY | 現金給与総額（前年同月比） | % | 2013-01 〜 2026-10 | 166 |
| `wage_contract_yen` | e-Stat Dashboard | `0302020001000010000` | MONTHLY | きまって支給する給与（実額） | 円 | 2012-01 〜 2026-10 | 178 |
| `wage_contract_yoy` | e-Stat Dashboard | `0302020001000030000` | MONTHLY | きまって支給する給与（前年同月比） | % | 2013-01 〜 2026-10 | 166 |
| `wage_scheduled_yen` | e-Stat Dashboard | `0302020002000010000` | MONTHLY | 所定内給与（実額） | 円 | 2012-01 〜 2026-10 | 178 |
| `wage_scheduled_yoy` | e-Stat Dashboard | `0302020002000030000` | MONTHLY | 所定内給与（前年同月比） | % | 2013-01 〜 2026-10 | 166 |
| `wage_sched_fulltime_yen` | e-Stat Dashboard | `0302020002000110010` | MONTHLY | 所定内給与・一般労働者（実額） | 円 | 2012-01 〜 2026-10 | 178 |
| `wage_sched_parttime_yen` | e-Stat Dashboard | `0302020002000110020` | MONTHLY | 所定内給与・パート（実額） | 円 | 2012-01 〜 2026-10 | 178 |
| `wage_overtime_yen` | e-Stat Dashboard | `0302020003000010010` | MONTHLY | 所定外給与（実額） | 円 | 2012-01 〜 2026-10 | 178 |
| `wage_overtime_yoy` | e-Stat Dashboard | `0302020003000030010` | MONTHLY | 所定外給与（前年同月比） | % | 2013-01 〜 2026-10 | 166 |
| `wage_nominal_idx` | e-Stat Dashboard | `0302030202010090010` | MONTHLY | 名目賃金指数（現金給与総額） | 指数 | 2012-01 〜 2026-10 | 178 |
| `wage_nominal_contract_idx` | e-Stat Dashboard | `0302030202020090010` | MONTHLY | 名目賃金指数（きまって支給） | 指数 | 2012-01 〜 2026-10 | 178 |
| `wage_real_idx` | e-Stat Dashboard | `0302030201010090010` | MONTHLY | 実質賃金指数（現金給与総額） | 指数 | 2012-01 〜 2026-10 | 178 |
| `wage_real_contract_idx` | e-Stat Dashboard | `0302030201020090010` | MONTHLY | 実質賃金指数（きまって支給） | 指数 | 2012-01 〜 2026-10 | 178 |
| `hours_total` | e-Stat Dashboard | `0302010000000010000` | MONTHLY | 総実労働時間 | 時間 | 2012-01 〜 2026-10 | 178 |
| `hours_overtime` | e-Stat Dashboard | `0302010002000010000` | MONTHLY | 所定外労働時間 | 時間 | 2012-01 〜 2026-10 | 178 |
| `iip_production_2020` | e-Stat Dashboard | `0502070301000090010` | MONTHLY | 鉱工業生産指数（2020=100） | 2020=100 | 1990-01 〜 2026-10 | 442 |
| `iip_inventory_2020` | e-Stat Dashboard | `0502070303000090010` | MONTHLY | 鉱工業在庫指数（2020=100） | 2020=100 | 1990-01 〜 2026-10 | 442 |
| `iip_inv_ratio_2020` | e-Stat Dashboard | `0502070304000090010` | MONTHLY | 鉱工業在庫率指数（2020=100） | 2020=100 | 1990-01 〜 2026-10 | 442 |
| `iip_cap_util_2020` | e-Stat Dashboard | `0502070306000090010` | MONTHLY | 製造工業稼働率指数（2020=100） | 2020=100 | 1990-01 〜 2026-10 | 442 |
| `job_openings_ratio` | e-Stat Dashboard | `0301020001000010010` | MONTHLY | 有効求人倍率 | 倍 | 1990-01 〜 2026-11 | 443 |
| `unemployment_rate` | e-Stat Dashboard | `0301010000020020010` | MONTHLY | 完全失業率（男女計） | % | 1990-01 〜 2026-11 | 443 |
| `ci_leading_2020` | e-Stat Dashboard | `0706010500000090020` | MONTHLY | 景気動向指数・先行（2020=100） | 2020=100 | 1990-01 〜 2026-10 | 442 |
| `ci_coincident_2020` | e-Stat Dashboard | `0706010500000090010` | MONTHLY | 景気動向指数・一致（2020=100） | 2020=100 | 1990-01 〜 2026-10 | 442 |
| `machinery_orders` | e-Stat Dashboard | `0701030000000010010` | MONTHLY | 機械受注額（船舶・電力除く民需） | 百万円 | 2005-04 〜 2026-10 | 259 |
| `cpi_all_2025` | e-Stat Dashboard | `0703010601010090000` | MONTHLY | CPI総合（2025=100） | 2025=100 | 1990-01 〜 2026-11 | 443 |
| `cpi_core_2025` | e-Stat Dashboard | `0703010601010090010` | MONTHLY | CPI生鮮除く総合（2025=100） | 2025=100 | 1990-01 〜 2026-11 | 443 |
| `cpi_corecore_2025` | e-Stat Dashboard | `0703010601010090020` | MONTHLY | CPI食料(除酒)・エネ除く（2025=100） | 2025=100 | 1990-01 〜 2026-11 | 443 |
| `cpi_all_yoy_2025` | e-Stat Dashboard | `0703010601010030000` | MONTHLY | CPI総合・前年同月比（2025基準） | % | 1990-01 〜 2026-11 | 443 |
| `cpi_core_yoy_2025` | e-Stat Dashboard | `0703010601010030010` | MONTHLY | CPIコア・前年同月比（2025基準） | % | 1990-01 〜 2026-11 | 443 |
| `cpi_corecore_yoy_2025` | e-Stat Dashboard | `0703010601010030020` | MONTHLY | CPIコアコア・前年同月比（2025基準） | % | 1990-01 〜 2026-11 | 443 |
| `cpi_all_2020` | e-Stat Dashboard | `0703010501010090000` | MONTHLY | CPI総合（2020=100） | 2020=100 | 1990-01 〜 2026-11 | 443 |
| `cpi_core_2020` | e-Stat Dashboard | `0703010501010090010` | MONTHLY | CPI生鮮除く総合（2020=100） | 2020=100 | 1990-01 〜 2026-11 | 443 |
| `cpi_corecore_2020` | e-Stat Dashboard | `0703010501010090020` | MONTHLY | CPI食料(除酒)・エネ除く（2020=100） | 2020=100 | 1990-01 〜 2026-11 | 443 |
| `wb_crude_avg` | World Bank Pink Sheet | `wb_crude_avg` | MONTHLY | 原油（平均・USD/bbl） | ($/bbl) | 1990-01 〜 2026-11 | 443 |
| `wb_crude_brent` | World Bank Pink Sheet | `wb_crude_brent` | MONTHLY | 原油（ブレント・USD/bbl） | ($/bbl) | 1990-01 〜 2026-11 | 443 |
| `wb_crude_dubai` | World Bank Pink Sheet | `wb_crude_dubai` | MONTHLY | 原油（ドバイ・USD/bbl） | ($/bbl) | 1990-01 〜 2026-11 | 443 |
| `wb_crude_wti` | World Bank Pink Sheet | `wb_crude_wti` | MONTHLY | 原油（WTI・USD/bbl） | ($/bbl) | 1990-01 〜 2026-11 | 443 |
| `wb_coal_aus` | World Bank Pink Sheet | `wb_coal_aus` | MONTHLY | 石炭（豪州・USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `wb_ng_us` | World Bank Pink Sheet | `wb_ng_us` | MONTHLY | 天然ガス（米国・USD/mmbtu） | ($/mmbtu) | 1990-01 〜 2026-11 | 443 |
| `wb_ng_eu` | World Bank Pink Sheet | `wb_ng_eu` | MONTHLY | 天然ガス（欧州・USD/mmbtu） | ($/mmbtu) | 1990-01 〜 2026-11 | 443 |
| `wb_lng_jp` | World Bank Pink Sheet | `wb_lng_jp` | MONTHLY | LNG（日本輸入・USD/mmbtu） | ($/mmbtu) | 1990-01 〜 2026-11 | 443 |
| `wb_ng_idx` | World Bank Pink Sheet | `wb_ng_idx` | MONTHLY | 天然ガス指数（2010=100） | (2010=100) | 1990-01 〜 2026-11 | 443 |
| `wb_aluminum` | World Bank Pink Sheet | `wb_aluminum` | MONTHLY | アルミニウム（USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `wb_iron_ore` | World Bank Pink Sheet | `wb_iron_ore` | MONTHLY | 鉄鉱石（CFRスポット・USD/dmtu） | ($/dmtu) | 1990-01 〜 2026-11 | 443 |
| `wb_copper` | World Bank Pink Sheet | `wb_copper` | MONTHLY | 銅（USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `wb_lead` | World Bank Pink Sheet | `wb_lead` | MONTHLY | 鉛（USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `wb_tin` | World Bank Pink Sheet | `wb_tin` | MONTHLY | すず（USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `wb_nickel` | World Bank Pink Sheet | `wb_nickel` | MONTHLY | ニッケル（USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `wb_zinc` | World Bank Pink Sheet | `wb_zinc` | MONTHLY | 亜鉛（USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `wb_gold` | World Bank Pink Sheet | `wb_gold` | MONTHLY | 金（USD/troy oz） | ($/troy oz) | 1990-01 〜 2026-11 | 443 |
| `wb_silver` | World Bank Pink Sheet | `wb_silver` | MONTHLY | 銀（USD/troy oz） | ($/troy oz) | 1990-01 〜 2026-11 | 443 |
| `wb_platinum` | World Bank Pink Sheet | `wb_platinum` | MONTHLY | プラチナ（USD/troy oz） | ($/troy oz) | 1990-01 〜 2026-11 | 443 |
| `wb_rubber_tsr20` | World Bank Pink Sheet | `wb_rubber_tsr20` | MONTHLY | 天然ゴム TSR20（USD/kg） | ($/kg) | 1999-01 〜 2026-11 | 335 |
| `wb_rubber_rss3` | World Bank Pink Sheet | `wb_rubber_rss3` | MONTHLY | 天然ゴム RSS3（USD/kg） | ($/kg) | 1990-01 〜 2026-11 | 443 |
| `wb_sawnwood_my` | World Bank Pink Sheet | `wb_sawnwood_my` | MONTHLY | 製材・マレーシア（USD/m3） | ($/cubic meter) | 1990-01 〜 2026-11 | 443 |
| `wb_plywood` | World Bank Pink Sheet | `wb_plywood` | MONTHLY | 合板（cents/sheet） | (cents/sheet) | 1990-01 〜 2026-11 | 443 |
| `wb_cotton` | World Bank Pink Sheet | `wb_cotton` | MONTHLY | 綿花（USD/kg） | ($/kg) | 1990-01 〜 2026-11 | 443 |
| `wb_urea` | World Bank Pink Sheet | `wb_urea` | MONTHLY | 尿素・化学肥料（USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `wb_dap` | World Bank Pink Sheet | `wb_dap` | MONTHLY | リン酸二アンモニウム（USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `wb_wheat_hrw` | World Bank Pink Sheet | `wb_wheat_hrw` | MONTHLY | 小麦・米国HRW（USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `wb_maize` | World Bank Pink Sheet | `wb_maize` | MONTHLY | トウモロコシ（USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `wb_soybeans` | World Bank Pink Sheet | `wb_soybeans` | MONTHLY | 大豆（USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `wb_palm_oil` | World Bank Pink Sheet | `wb_palm_oil` | MONTHLY | パーム油（USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `wb_sugar_world` | World Bank Pink Sheet | `wb_sugar_world` | MONTHLY | 砂糖・国際（USD/kg） | ($/kg) | 1990-01 〜 2026-11 | 443 |
| `wb_coffee_arabica` | World Bank Pink Sheet | `wb_coffee_arabica` | MONTHLY | コーヒー・アラビカ（USD/kg） | ($/kg) | 1990-01 〜 2026-11 | 443 |
| `wb_cocoa` | World Bank Pink Sheet | `wb_cocoa` | MONTHLY | カカオ（USD/kg） | ($/kg) | 1990-01 〜 2026-11 | 443 |
| `wb_rice_thai5` | World Bank Pink Sheet | `wb_rice_thai5` | MONTHLY | コメ・タイ5%（USD/mt） | ($/mt) | 1990-01 〜 2026-11 | 443 |
| `fred_wti_daily_mavg` | FRED (public CSV) | `DCOILWTICO` | DAILY->MONTHLY | WTI原油スポット（月平均） | USD/bbl | 1990-01 〜 2026-12 | 444 |
| `fred_brent_daily_mavg` | FRED (public CSV) | `DCOILBRENTEU` | DAILY->MONTHLY | ブレント原油スポット（月平均） | USD/bbl | 1990-01 〜 2026-12 | 444 |
| `fred_henryhub_daily_mavg` | FRED (public CSV) | `DHHNGSP` | DAILY->MONTHLY | ヘンリーハブ天然ガス（月平均） | USD/mmbtu | 1997-01 〜 2026-12 | 359 |
| `fred_usd_broad_idx` | FRED (public CSV) | `DTWEXBGS` | DAILY->MONTHLY | 米ドル実効指数（Broad・月平均） | 2006=100 | 2006-01 〜 2026-12 | 252 |
| `fred_usd_jpy_daily_mavg` | FRED (public CSV) | `DEXJPUS` | DAILY->MONTHLY | ドル円（NY市場・月平均） | JPY/USD | 1990-01 〜 2026-12 | 444 |
| `fred_imf_all_commod` | FRED (public CSV) | `PALLFNFINDEXM` | MONTHLY->MONTHLY | IMF国際商品指数（総合） | 2016=100 | 1992-01 〜 2026-11 | 419 |
| `fred_imf_energy` | FRED (public CSV) | `PNRGINDEXM` | MONTHLY->MONTHLY | IMF国際商品指数（エネルギー） | 2016=100 | 1992-01 〜 2026-11 | 419 |
| `fred_imf_food` | FRED (public CSV) | `PFOODINDEXM` | MONTHLY->MONTHLY | IMF国際商品指数（食料） | 2016=100 | 1992-01 〜 2026-11 | 419 |
| `fred_imf_metals` | FRED (public CSV) | `PMETAINDEXM` | MONTHLY->MONTHLY | IMF国際商品指数（金属） | 2016=100 | 1992-01 〜 2026-11 | 419 |
| `fred_imf_industrial` | FRED (public CSV) | `PINDUINDEXM` | MONTHLY->MONTHLY | IMF国際商品指数（工業原材料） | 2016=100 | 1992-01 〜 2026-11 | 419 |
| `fred_us_ppi_all` | FRED (public CSV) | `PPIACO` | MONTHLY->MONTHLY | 米国PPI（全商品） | 1982=100 | 1990-01 〜 2026-11 | 443 |
| `fred_us_cpi_all` | FRED (public CSV) | `CPIAUCSL` | MONTHLY->MONTHLY | 米国CPI（総合・季調済） | 1982-84=100 | 1990-01 〜 2026-11 | 442 |
| `fred_us_cpi_core` | FRED (public CSV) | `CPILFESL` | MONTHLY->MONTHLY | 米国CPI（コア・季調済） | 1982-84=100 | 1990-01 〜 2026-11 | 442 |
| `fred_us_10y` | FRED (public CSV) | `GS10` | MONTHLY->MONTHLY | 米国10年国債利回り | % | 1990-01 〜 2026-11 | 443 |
| `fred_us_2y` | FRED (public CSV) | `GS2` | MONTHLY->MONTHLY | 米国2年国債利回り | % | 1990-01 〜 2026-11 | 443 |
| `fred_us_fedfunds` | FRED (public CSV) | `FEDFUNDS` | MONTHLY->MONTHLY | 米国FF金利（実効） | % | 1990-01 〜 2026-11 | 443 |
| `fred_us_indpro` | FRED (public CSV) | `INDPRO` | MONTHLY->MONTHLY | 米国鉱工業生産指数 | 2017=100 | 1990-01 〜 2026-11 | 443 |
| `fred_us_mfg_emp` | FRED (public CSV) | `MANEMP` | MONTHLY->MONTHLY | 米国製造業雇用者数 | 千人 | 1990-01 〜 2026-11 | 443 |
| `fred_us_ppi_final_demand` | FRED (public CSV) | `PPIFIS` | MONTHLY->MONTHLY | 米国PPI（最終需要） | Nov 2009=100 | 2009-11 〜 2026-11 | 205 |

## 出典・クレジット表記

- **日本銀行**：このプロジェクトは、日本銀行時系列統計データ検索サイトのAPI機能を使用しています。内容は日本銀行によって保証されたものではありません。
- **統計ダッシュボード（e-Stat）**：このプロジェクトは、統計ダッシュボードのAPI機能を使用していますが、サービスの内容は国によって保証されたものではありません。
- **World Bank**：World Bank Commodity Price Data (The Pink Sheet), CC BY 4.0.
- **FRED**：Federal Reserve Economic Data (FRED), Federal Reserve Bank of St. Louis.
