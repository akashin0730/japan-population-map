# 地図重ね（日本の人口・災害・財政・交通・建物の重ね地図）

公開URL: https://akashin0730.github.io/japan-population-map/

国勢調査（1995〜2020）と国土数値情報の将来推計人口メッシュ（2025〜2070）を、市区町村／メッシュ（約10km・1km・500m）で表示する MapLibre + PMTiles の静的サイト。

## 動かし方
PMTiles は HTTP Range リクエストが必要なので、Range 対応のサーバーで配信する。

```
npx http-server -p 8080 -c-1 .
# → http://localhost:8080/
```

URL のハッシュに状態が入る：`#年/単位/指標/基準年/ズーム/緯度/経度/ハザード`（例 `#2050/mesh/change/2020/9.5/35.68/139.75/flood,dosha`。ハザードは省略可）。
`?og` を付けると SNS 用プレビュー画像の構図になる（og.png はこれを 1200×630 で撮影したもの）。

## ファイル
- `index.html` / `style.css` / `app.js`：画面
- `about.html`：出典・利用条件・注意事項（独自試算・手作業データ・時点）。データを足したらここの一覧にも追記する
- `vendor/`：maplibre-gl 4.7.1, pmtiles 3.2.1
- `tiles/muni.pmtiles`（23MB）：市区町村（2020年境界）
- `tiles/mesh10.pmtiles`（3MB, z3–8）／`mesh1k.pmtiles`（72MB, z7–11）
- 500mメッシュ（`mesh500.pmtiles`, 182MB）は GitHub の1ファイル100MB上限を超えるので、現在は載せていない（`scripts/build_tiles.sh` で再生成できる）
- `img/hazard/`：ハザードの凡例画像（ハザードマップポータルサイトから取得）
- `data/muni.json`：市区町村の値（全国合計の計算に使用）
- `data/rail.geojson`（4.8MB）・`data/station.geojson`・`data/highway.geojson`：鉄道・駅・高速道路（下記）
- 暮らし・産業・地形の重ね（app.js の `PTS`、押したときにはじめて読み込む）
  - `scripts/build_facilities.py` → 病院 `data/hospitals.geojson`（P04-20）、介護施設 `data/care.geojson`（P14-23、利用条件で商用不可の地域を除く）、学校 `data/schools.geojson`・閉校 `data/schools_closed.geojson`（P29-21/23 の比較）、`muni_stats.json` の救急病院までの距離 `er`（1km メッシュの人口で平均）
  - `scripts/build_childcare.py` → `muni_stats.json` の子育てしやすさ `kids`（独自試算、0〜100点）と元の指標 `k_hoiku`（入れなかった子の割合・定員、こども家庭庁 2026年4月）・`k_near`（小学校・小児科までの距離）・`k_iryo`（子どもの医療費助成、2025年4月）・`k_mig`（住基の子どもの増減 2021→2026）・`k_tfr`（合計特殊出生率 2018〜2022）。入力ファイルと計算方法はスクリプトの先頭に書いてある。www.cfa.go.jp・www.mhlw.go.jp に接続できること
  - `scripts/build_misc.py` → 駅の乗降客数 `data/passengers.geojson`（S12-24）
  - `scripts/osm_layers.py` → OpenStreetMap の発電所・送電線・変電所・温泉・廃線跡（`data/*.geojson`）と、お店 `tiles/shops.pmtiles`（`tippecanoe -f -o tiles/shops.pmtiles -l sh -Z8 -z14 -r1 --drop-densest-as-needed shops.geojsonl`）
  - `scripts/semis.py` → 主な半導体工場（手作業、`data/semis.geojson`）
  - `scripts/breweries.py` → ビール工場・酒蔵・蒸溜所・ワイナリー（OpenStreetMap＋大手ビール工場・ウイスキー蒸溜所の手作業の一覧、`data/breweries.geojson`）
  - `scripts/michinoeki.py` → 道の駅（国土交通省「道の駅」一覧の全駅＋OpenStreetMap の位置、`data/michinoeki.geojson`）。入力は国交省の一覧 xlsx・`japan-latest.osm.pbf`（先に `osmium tags-filter japan-latest.osm.pbf 'nwr/name=*道の駅*' 'nwr/name:ja=*道の駅*' 'nwr/official_name=*道の駅*' 'nwr/alt_name=*道の駅*' 'nwr/highway=rest_area,services' -o filtered.osm.pbf` で絞ると速い）・N03 行政区域 geojson
  - `scripts/marriott.py` → マリオット系列ホテル（2026年12月時点の手作業の一覧＋OpenStreetMap の位置、`data/marriott.geojson`）
- 住まい選びの重ね（2026-12-09 追加）
  - `scripts/build_yudo.py` → 立地適正化計画の居住誘導区域・都市機能誘導区域 `tiles/yudo.pmtiles`（6MB）と、データのある市町村 `data/yudo_cities.json`（国土数値情報 A55-24 の `*_ritteki.geojson`）
  - `scripts/build_gakku.py` → 小学校区・中学校区 `tiles/gakku.pmtiles`（24MB、z10–12。A27-23・A32-23、市区町村ごとの利用条件で商用不可などを除く）
  - `scripts/build_bus.py` → バス路線・バス停 `tiles/bus.pmtiles`（29MB、z9–12。N07-22・P11-22）
  - `scripts/build_shopdist.py` → `muni_stats.json` のスーパーまでの距離 `sm`（`tiles/shops.pmtiles` の z14 の点と 1km メッシュの人口から）
  - 標高（地理院の標高タイル dem_png をブラウザで色分けする `gsidem://` プロトコル）と地形分類（地理院の地形分類 GeoJSON タイルを見えている範囲だけ読む）は外部タイルを直接使う。地形分類の名前・色・説明は `data/landform.json`
- `data/muni_stats.json`：空き家率（令和5年住宅・土地統計調査 第1-2表）、外国人住民の割合・転入超過率（住民基本台帳 令和8年1月1日・令和7年人口動態）。`python3 scripts/build_stats.py <第1-2表.xlsx> <総計.xlsx> <外国人住民.xlsx> <日本人住民.xlsx>`（入手先は scripts/build_stats.py の先頭）
- `data/construction/<種類>.json`：建築着工（国土交通省「建築着工統計調査」建築物着工統計 年次 第7表-2 用途別・第6表-2 構造別、市区町村別、2015〜2025年）。e-Stat の xls を `b72_<年>.xls`・`b62_<年>.xls` の名前で1つのフォルダに置いて `python3 scripts/build_construction.py <フォルダ>`（statInfId は PR の説明か scripts/build_construction.py の先頭）
- `data/fiscal.json`：財政力指数など（総務省「主要財政指標一覧」平成22〜令和6年度、`scripts/build_fiscal.py` で作成）
- `scripts/`：生データからタイルを作るスクリプト（下記）

## 属性
- `p1995`〜`p2070`：人口（5年毎。2020まで国勢調査、2025以降は推計）
- `r2020`〜`r2070`：高齢化率（%）
- 市区町村：`code`, `name`, `pref`, `area`（km²）／メッシュ：`a`（km²）

## 作り方（再生成）
1. `build_mesh.py RAW WORK OUT`：e-Stat メッシュCSVと国土数値情報SHPから `mesh_1km/500m.geojsonl` と市区町村集計
2. `fix_07999.py`：福島県浜通り13市町村の合算コード 07999 を市町村に分割
3. `build_muni.py`：N03(2020) と結合。2020年は国勢調査の公表値に合わせ、他の年はメッシュの増減率を適用
4. `build_mesh10.py` / `add_area.py`：10kmメッシュ集計と面積付与
5. tippecanoe で PMTiles 化（コマンドは `scripts/build_tiles.sh`）

## 既知の制約
- 双葉町は2020年人口0のため値なし。北方領土も値なし。
- 1995〜2015年の一部（人口がその後0になったメッシュの一部、1995年で全国の約0.2%）は市区町村集計から漏れる。
- 500mメッシュを載せるには Cloudflare R2 など別の置き場所が必要。

## ハザード
「ハザードマップポータルサイト」（国土交通省）の重ねるハザードマップ オープンデータ（`https://disaportaldata.gsi.go.jp/raster/...`）をブラウザから直接読み込んで重ねている。リポジトリにタイルは置かない。
利用条件は公共データ利用規約（PDL1.0）で商用・非商用を問わず利用可。出典「ハザードマップポータルサイト」を表示する。
https://disaportal.gsi.go.jp/hazardmapportal/hazardmap/copyright/opendata.html

表示しているもの：洪水浸水想定区域（想定最大規模）、内水、高潮、津波、土砂災害警戒区域（土石流・急傾斜地・地すべり）、家屋倒壊等氾濫想定区域（氾濫流・河岸侵食）。
液状化・大規模盛土造成地・ため池は規約上「第三者が権利を有するもの」とされているので入れていない。

## 財政力指数
総務省「主要財政指標一覧」の全市町村（平成22〜令和6年度。`2010.xls`〜`2024.xlsx` の名前で1フォルダに置く）と全都道府県の Excel から `scripts/build_fiscal.py` で `data/fiscal.json` を作る（.xls の読み込みに xlrd が必要）。
https://www.soumu.go.jp/iken/shihyo_ichiran.html （政府標準利用規約、出典を書けば商用可）
政令市の区は市全体の値。2030年以降は独自試算の目安（税収∝65歳未満人口、需要は3割固定＋7割が総人口に比例、起点は最新年度の指数と2025年推計人口。`FIXED` で調整）。年度を更新するときは新しい Excel で作り直し、`index.html` の `?v=` の番号を上げる。

## 鉄道・高速道路
国土数値情報「鉄道データ（N02-24）」「高速道路時系列データ（N06-24）」（CC BY 4.0）の GeoJSON から `scripts/build_transport.py` で `data/rail.geojson`・`data/station.geojson`・`data/highway.geojson` を作る（線は約15mの誤差で間引き）。
高速道路は現在供用中の区間だけを使う（N06 は時系列データとして使うと非商用になるため、開通年などは載せない）。
鉄道は事業者種別で 新幹線／JR在来線／私鉄（民営）／公営（地下鉄など）／第三セクター に分けて表示する。データはボタンを押したときに初めて読み込む。

## 交通量・重要物流道路・人口集中地区（DID）

- 交通量（`tiles/roads.pmtiles` のレイヤー `c`）・重要物流道路（同 `l`）：国土交通省「令和3年度 全国道路・街路交通情勢調査 一般交通量調査結果WEBマップ」（https://www.mlit.go.jp/road/ir/ir-data/census_visualizationR3/ ）が配信している GeoJSON タイル（ズーム12）を、人の住む1kmメッシュの周りだけ取って（`scripts/roads_tiles.py` → `scripts/roads_crawl.py`、約6.7万リクエスト・16並列で約25分）、タイルの境目で切れた線をつなぎ直す（`scripts/build_roads.py`）。国土交通省ウェブサイトのコンテンツは公共データ利用規約（PDL1.0）で、出典と加工の旨を書けば商用可。重要物流道路は2025年4月時点。
- 人口集中地区：e-Stat 統計GIS の境界データ（令和2年国勢調査・人口集中地区、都道府県別 Shapefile）→ `scripts/build_did.py` → `tiles/did.pmtiles`。政府標準利用規約（第2.0版）。
- 緊急輸送道路は、全国の線データ（国土数値情報 N10）が非商用のみなので載せていない。

## 計画・工事中の路線
`scripts/planned_routes.py` で `data/planned.geojson` を作る。主な高速道路・鉄道の計画（19件）を、各事業者・国の発表や報道（2026年11月時点）をもとに手作業でまとめたもの。
線は駅・インターチェンジを結んだ概略ルートで、実際の位置とは異なる。属性は `k`（road/rail）、`n`（名称）、`sec`（区間）、`s`（b=事業中、p=未着工の計画）、`open`（開業・開通時期の説明）、`src`（出典URL）。
OpenStreetMap の計画線（ODbL）は、この環境から Overpass API に接続できなかったため使っていない。追加・修正はスクリプトの一覧を直して再実行する。

## 築年（住宅の建築時期）と建物の形
- 「築年」：総務省「令和5年住宅・土地統計調査」第5-3表（住宅の所有の関係、建築の時期別住宅数－全国、都道府県、市区町村。e-Stat statInfId=000040209851）から `scripts/build_housing.py` で `data/housing.json` を作る。値は「1980年以前に建てられた住宅 ÷ 建築時期のわかる住宅」（旧耐震基準の目安）。対象は市・区と人口1万5千人以上の町村のみ（2020年の区域1,902のうち1,214）。e-Stat のデータは政府標準利用規約で、出典を書けば商用利用できる。
- 「建物の形」：国土地理院のベクトルタイル（地理院地図Vector、`experimental_bvmap` の `building` レイヤー、ズーム14以上）をブラウザで直接読み込む。地理院コンテンツ利用規約で、出典を書けば商用利用できる。種類（ftCode: 3101 普通建物、3102 堅ろう建物、3103 高層建物）で色分けする。建物ごとの築年はない。

## 建物ごとの築年（PLATEAU）
国土交通省 PLATEAU の3D都市モデル（CityGML、PDL1.0・CC BY 互換で商用可）から、建物の足元の形と建築年（`bldg:yearOfConstruction`）、地上階数、用途を取り出し、都市ごとに `tiles/bldg/<市区町村コード>.pmtiles`（レイヤー `b`、ズーム14〜15、属性 y/s/u）を作る。
- `scripts/plateau/survey.py`：データカタログ（api.plateau.reearth.io/datacatalog/plateau-datasets）の全都市について、CityGML の zip から建物ファイルを2つだけ読み、建築年の入り具合を調べる。zip は HTTP の Range で中身の一覧と必要なファイルだけ取る（`rzip.py`）。
- `scripts/plateau/runall.sh` → `extract.py`（1行1建物の GeoJSON）→ tippecanoe（`-Z14 -z15`）。
- `scripts/plateau/index.py`：建築年が2割以上入っている都市だけを `data/plateau.json`（都市名・範囲・棟数・建築年の割合）にまとめる。2026年11月時点で105都市・約900万棟、タイルは合計約310MB。
東京23区・横浜・大阪・名古屋などは PLATEAU のデータに建築年が入っていないため対象外。

## 地名・白地図
- 地名：国土地理院ベクトルタイルの `label` レイヤー（annoCtg 110〜140 市区町村、210 町字、800 町丁目）。漢字・かなはブラウザのフォント（`localIdeographFontFamily`）、英数字・全角記号だけ `fonts/` のグリフを使う。
- 白地図：地理院タイル `blank`。白地図には市区町村名が描かれているので、白地図のときは町名だけ重ねる。
- 白地図のときは、地理院タイル「陰影起伏図」（`hillshademap`、不透明度0.4）と、地理院地図Vector の `waterarea`（湖・海・広い川）と `river`（川の線）も重ねる。橋やトンネルの場所を分かりやすくするため。

## 財政ピンチ度（画面の表示名。内部の名前は risk）
- `scripts/build_fiscal_risk.py`：総務省「令和6年度 全市町村の主要財政指標」（財政力指数・経常収支比率・実質公債費比率・将来負担比率）と、data/muni.json の 2020→2050年の人口推計から、5項目を 0〜2点ずつ数えた独自の点数（0〜10点）→ `data/fiscal_risk.json`。
- 年ごと（2025〜2070年）にも点数を出す：財政力指数は 2030年以降 `data/fiscal.json` の独自試算、人口は「その年までの30年間の増減」、ほかの3指標は令和6年度の値のまま。2025年の点数は人口項目が1995→2025年になるので、令和6年度の決算と同じ時点の目安。
- 「破綻」の判定ではなく目安。早期健全化基準（実質公債費比率25%、将来負担比率350%）を超える団体（令和6年度は夕張市のみ）には印を付ける。

## 地価
- 国土数値情報「地価公示データ（L01-26、2026年1月1日時点）」と「都道府県地価調査データ（L02-26、2026年7月1日時点）」（どちらも CC BY 4.0）。
- `scripts/build_landprice.py` で地点ごとに価格・前年比・5年前比・10年前比・2006年からの価格の推移を取り出し、tippecanoe で `tiles/landprice.pmtiles`（約25MB）にする。引いた地図（ズーム10未満）では点を間引く。
- 実際の取引価格（不動産情報ライブラリ）は API キーの申請が必要なため未対応。

## 土地仕入れ（世帯の増減・地価の上がり方・人口×地価）
- `python3 scripts/build_shiire.py L01-26.geojson L02-26.geojson N03-20_200101.geojson` → `data/shiire.json`。L01/L02 は上の地価と同じ国土数値情報、N03 は2024年に区割りが変わった浜松市の新しい区の地点を2020年の区に振り分けるためだけに使う。
- 世帯数は `data/solo.json` の `h`（2025年からの増減）、人口は `data/muni.json` の将来推計人口（2025年からの増減）。
- 地価は住宅地（用途 000）の地点の5年前（2021年）からの変動率の、市区町村ごとの中央値。商業地（005）の中央値と、一番上がった住宅地の地点も入れる。
- 「人口×地価」の6区分：人口が2025年から増える／減る × 地価が5年で+5%以上／-5%〜+5%／-5%未満。年（2030〜2050年）ごとに区分を持つ。
- 路線価（国税庁）は機械で読めるデータの公開がないため使っていない。

## 開発計画（建設業DB）
- `python3 scripts/build_projects.py <construction-db>/public/data/project_construction.parquet` → `data/projects.geojson`（`pip install duckdb` が要る）。元は [construction-db](https://github.com/akashin0730/construction-db) の `scripts/projects.py` が毎日集める物件データ。
- 位置のある物件だけを使う。標識設置届（東京都・都内の区市・横浜市・千葉市）は建物の住所の位置、新聞の見出し・プレスリリースは市区町村の中心（同じ場所の点は渦巻き状に少しずらす）。
- 用途と名前から 住宅／事務所・お店・ホテル／物流・工場／公共／そのほか に分ける。新しい物件を反映するには、construction-db を取り直してこのスクリプトを実行し直す。

## 施設（橋・トンネル・ダム・港・空港）
- 橋・トンネル：国土地理院ベクトルタイル（地理院地図Vector）の `road`（ftCode 2703/2713/2723 橋・高架、2704/2714/2724 トンネル）と `railway`（railState）をブラウザで直接表示（ズーム11以上）。高架道路も「橋・高架」に含まれる。名前や建設年はない。
- ダム・港：同じベクトルタイルの注記（annoCtg 521 ダム、431 港）を `scripts/gsi_labels.py` で全国のズーム11タイルから取り出した点（名前の付いた主なもの）。国土数値情報のダム・港湾データは「非商用」のため使っていない。
- 空港：国土数値情報「空港データ（C28、2021年）」（商用可）の供用中の空港。
- `scripts/build_infra.py` で `data/infra.geojson` にまとめる。
- データセンター：`scripts/datacenters.py` → `data/datacenters.geojson`（約300件）。(1) Japan Data Center Watch の公開施設台帳 API（CSV・GeoJSON。利用条件は出典表示とリンク）、(2) 日本データセンター協会（JDCC）の会員のデータセンター一覧（既存の拠点。市区町村名から `scripts/muni_label_points.json`＝地理院地図Vector の市区町村名の注記の位置で目安の位置を付ける。都道府県までのものは除く）、(3) この2つにない建設中・計画を手作業で補った `MANUAL`。重なる施設は (1) を残す。同じ場所に重なる点は少しずらす。作り直すときは `python3 scripts/datacenters.py`（japandatacenter.org と www.jdcc.or.jp に接続できること）。
- キャンプ場：`scripts/camps.py` → `data/camps.geojson`（約2,900か所）。OpenStreetMap（ODbL、出典表示「© OpenStreetMap contributors」が必要）の tourism=camp_site / caravan_site。download.openstreetmap.fr の日本8地方の抽出から osmium で取り出す（手順は scripts/camps.py の先頭）。避難所など臨時のもの・私有のものは除く。download.geofabrik.de と overpass-api.de はこの環境からは接続が切られる。
- ゴルフ場：`scripts/golf.py` → `data/golf.geojson`（約2,000か所）。国土数値情報 土地利用細分メッシュ L03-b-21（2021年、100m メッシュ、CC BY 4.0）の区分 1600「ゴルフ場」のマスを、2マス以内のすき間を許してつなげ、15マス（15ha）以上を1か所とする。名前は範囲にかかる国土地理院ベクトルタイル z14 の注記（annoCtg 531）からゴルフ場らしい名前を取る。隣り合うゴルフ場はマスがつながって 1 か所になるため、マスから約300m 以内に別々のゴルフ場名の注記が 2 つ以上あれば、いちばん近い注記ごとにマスを分けて別々の点にする（各 15ha 以上のときだけ）。注記が古い名前のものは `RENAME` で直す（例：紫ＣＣ紫あやめ３６ → 紫ＣＣあやめコース）。入力は各 1次メッシュの zip の dbf から `L03b_002 == "1600"` の `L03b_001` を抜き出した一覧（176ファイル、各 約22MB）。

## 町丁目（拡大時の境界・名前）

`tiles/chome.pmtiles`（約56MB）: e-Stat 統計GIS「国勢調査 2020年 小地域（町丁・字等別）」境界データ（政府標準利用規約 2.0）。
都道府県ごとの Shapefile を `https://www.e-stat.go.jp/gis/statmap-search/data?dlserveyId=A002005212020&code={01..47}&coordSys=1&format=shape&downloadType=5&datum=2011` から取得し、

```
python3 scripts/build_chome.py <zipのディレクトリ> <出力>
tippecanoe -f -o tiles/chome.pmtiles -Z13 -z13 --no-tile-size-limit -S 2 --detect-shared-borders -r1 --no-feature-limit \
  -L'{"file":"<出力>/chome.geojsonl","layer":"c"}' -L'{"file":"<出力>/chome_pt.geojsonl","layer":"cl"}'
```

ズーム13の1段だけにして容量を抑えている（ズーム12〜14にすると163MBで GitHub Pages の1ファイル上限を超える）。
ズーム13未満ではタイルを読み込まない。境界ポリゴン（layer `c`: 名前 n・人口 p・世帯 h・市区町村 m）と名前の位置（layer `cl`）。水面調査区は除外。

引いた縮尺（ズーム11〜13）の名前は、点だけの軽いタイル `tiles/chome_lbl.pmtiles`（約9MB、z11–12、layer `cl`: 名前 n・人口 p）で出す。重なるところは人口の多い町丁を優先（`symbol-sort-key`）。

```
tippecanoe -f -o tiles/chome_lbl.pmtiles -l cl -Z11 -z12 -r1 -y n -y p --no-tile-size-limit <出力>/chome_pt.geojsonl
```

## 行って、帰れる？（kaeri.html）

車がなくても、病院・スーパーへバスで行って、その日のうちに帰ってこられるかを、全国の時刻表オープンデータから 500m メッシュごとに調べたページ。公共交通オープンデータチャレンジ2026 への応募作品。

- データの取得: `python3 scripts/fetch_gtfs.py <保存先>`（GTFSデータリポジトリと、公共交通オープンデータセンターのうち登録なしで使え営利利用もできるもの）
- 計算: `python3 scripts/build_kaeri.py <保存先> <500m_mesh_2024_SHP.zip> <P11-22 のフォルダ>` → `tiles/kaeri.pmtiles`, `data/kaeri/`
- 調べ方の条件（歩く距離・滞在時間・時間帯）と区分 0〜8 の意味は `scripts/build_kaeri.py` の先頭にある
- 時刻表は 2027年1月18日の週（ない路線は 2026年11〜12月の週）。更新するときは `WEEKS` を変えて作り直す
