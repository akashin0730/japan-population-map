/* 地図重ね */
(() => {
  const YEARS = [];
  for (let y = 1995; y <= 2070; y += 5) YEARS.push(y);
  const FUTURE_FROM = 2025;

  const state = { year: 2020, unit: 'muni', metric: 'blank', base: 2020, hazards: [], transport: [], bldg: false, age: false, labels: false, chome: true, infra: [], lp: false, lpc: 'p', cuse: 'home', cmode: 'v', cvar: 'hot35', cscen: 4, trc: 't' };

  // ---- hazard overlays (ハザードマップポータルサイト オープンデータ, PDL1.0, 商用利用可)
  const HZ = 'https://disaportaldata.gsi.go.jp/raster/';
  const HAZARDS = [
    { id: 'flood', name: '洪水', full: '洪水浸水想定区域（想定最大規模）', tiles: ['01_flood_l2_shinsuishin_data'], legend: ['shinsui_legend3'] },
    { id: 'naisui', name: '内水', full: '内水（雨水出水）浸水想定区域', tiles: ['02_naisui_data'], legend: ['naisui_legend'], note: '公開している市町村のみ' },
    { id: 'takashio', name: '高潮', full: '高潮浸水想定区域', tiles: ['03_hightide_l2_shinsuishin_data'], legend: ['shinsui_legend3'], note: '公開している都道府県のみ' },
    { id: 'tsunami', name: '津波', full: '津波浸水想定', tiles: ['04_tsunami_newlegend_data'], legend: ['shinsui_legend3'], note: '公開している都道府県のみ' },
    { id: 'dosha', name: '土砂災害', full: '土砂災害警戒区域（土石流・急傾斜地・地すべり）',
      tiles: ['05_dosekiryukeikaikuiki', '05_kyukeishakeikaikuiki', '05_jisuberikeikaikuiki'], legend: ['keikai_dosekiryu'] },
    { id: 'kaoku', name: '家屋倒壊', full: '家屋倒壊等氾濫想定区域（左：氾濫流／右：河岸侵食）',
      tiles: ['01_flood_l2_kaokutoukai_hanran_data', '01_flood_l2_kaokutoukai_kagan_data'], legend: ['kaokutoukai_hanran', 'kaokutoukai_kagan'], minzoom: 4 },
  ];
  const HAZ_ATTR = '出典：「ハザードマップポータルサイト」（国土交通省）';

  // ---- 鉄道・高速道路（国土数値情報 N02 鉄道・N06 高速道路時系列 2024年、CC BY 4.0）
  // 鉄道の t: 1 新幹線, 2 JR在来線, 3 公営鉄道（地下鉄など）, 4 民営鉄道（私鉄）, 5 第三セクター
  const TRANSPORT = [
    { id: 'shinkansen', name: '新幹線', kind: 'rail', t: [1], color: '#f472b6', width: 3 },
    { id: 'jr', name: 'JR在来線', kind: 'rail', t: [2], color: '#4ade80', width: 2 },
    { id: 'private', name: '私鉄', kind: 'rail', t: [4], color: '#fb923c', width: 2 },
    { id: 'public', name: '地下鉄など公営', kind: 'rail', t: [3], color: '#38bdf8', width: 2 },
    { id: 'third', name: '第三セクター', kind: 'rail', t: [5], color: '#c084fc', width: 2 },
    { id: 'highway', name: '高速道路', kind: 'road', color: '#facc15', width: 2.5 },
    { id: 'planned', name: '計画・工事中', kind: 'plan', color: '#f8fafc', width: 3 },
    { id: 'traffic', name: '交通量', kind: 'traffic', color: '#f97316' },
    { id: 'logi', name: '重要物流道路', kind: 'logi', color: '#ef4444' },
    { id: 'did', name: '人口集中地区（DID）', kind: 'did', color: '#a78bfa' },
  ];
  // ---- 交通量（道路交通センサス 令和3年度 一般交通量調査）・重要物流道路（2025年4月時点）・人口集中地区（令和2年国勢調査）
  // tiles/roads.pmtiles の c = 調査区間（c 道路種別, t 24時間交通量, h 12時間交通量, k 混雑度, s 混雑時旅行速度, l 車線数）、l = 重要物流道路（k 1 重要物流道路・2 代替・補完路, d 直轄国道）
  const ROAD_CLS = { 10: '高速自動車国道', 20: '都市高速道路', 31: '一般国道（直轄）', 32: '一般国道（補助）', 40: '主要地方道', 60: '一般都道府県道' };
  const TRF_STEPS = [[0, '#38bdf8', '4千台未満'], [4000, '#86efac', '4千〜1万台'], [10000, '#facc15', '1万〜2万台'], [20000, '#f97316', '2万〜4万台'], [40000, '#dc2626', '4万〜8万台'], [80000, '#a21caf', '8万台以上']];
  const KONZ_STEPS = [[0, '#38bdf8', '1.0未満（混まない）'], [1, '#facc15', '1.0〜1.25'], [1.25, '#f97316', '1.25〜1.75'], [1.75, '#dc2626', '1.75以上（ひどく混む）']];
  const ROAD_ATTR = '交通量・重要物流道路：国土交通省「令和3年度 全国道路・街路交通情勢調査 一般交通量調査結果WEBマップ」を加工して作成';
  const DID_ATTR = '人口集中地区：総務省統計局「令和2年国勢調査」境界データ（e-Stat）を加工して作成';
  const stepExpr = (prop, steps, none) => {
    const e = ['step', ['get', prop], steps[0][1]];
    for (let i = 1; i < steps.length; i++) e.push(steps[i][0], steps[i][1]);
    return ['case', ['has', prop], e, none];
  };
  const trafficColor = () => (state.trc === 'k' ? stepExpr('k', KONZ_STEPS, '#64748b') : stepExpr('t', TRF_STEPS, '#64748b'));
  const RAIL_TYPE = { 1: '新幹線', 2: 'JR在来線', 3: '公営鉄道', 4: '私鉄', 5: '第三セクター' };
  const HW_TYPE = { 1: '高速自動車国道', 2: '自動車専用道路', 3: '一般国道の自動車専用道路', 4: '本州四国連絡道路', 5: '都市高速道路', 6: 'その他' };
  const TR_ATTR = '出典：国土交通省「国土数値情報（鉄道・高速道路時系列データ）」を加工して作成';
  // インターチェンジ: 位置と名前は国土数値情報 N06 の接合部（現在のIC・スマートICのみ）、乗れる向きは OpenStreetMap の道路のつながりから判定（scripts/build_ic.py）
  const IC_ATTR = 'インターチェンジの乗れる向き・国土数値情報に無い高速道路の区間：© OpenStreetMap contributors';
  const DATA_V = 57;
  // ---- 建設業DB（akashin0730/construction-db）: 毎日の更新でそちらの GitHub Pages に書き出した地図用ファイルを直接読む（construction-db の scripts/map_export.py）
  const CDB = 'https://akashin0730.github.io/construction-db/map/';
  const CDB_KEYS = ['cdb_k', 'cdb_kn', 'cdb_x', 'cdb_xr'];
  const CDB_HOME = 'https://akashin0730.github.io/construction-db/';
  const HOVER = window.matchMedia('(hover: hover)').matches;
  const CDB_SITE = '<a href="https://akashin0730.github.io/construction-db/" target="_blank" rel="noopener">建設業DB</a>';
  const KIDS_KEYS = ['kids', 'k_hoiku', 'k_near', 'k_iryo', 'k_mig', 'k_tfr'];
  const SHIIRE_KEYS = ['gap', 'hh', 'lpr'];  // 土地仕入れの目安（scripts/build_shiire.py）
  // ---- 建築着工（国土交通省「建築着工統計調査」第7表-2 市区町村別・用途別の着工床面積、scripts/build_construction.py）
  // k: 'u' 用途（第7表-2）, 's' 構造（第6表-2）。stops は人口千人あたりの㎡/年
  const BUILD_USES = [
    { id: 'home', k: 'u', name: '住宅', full: '住宅（居住専用・準住宅・居住産業併用）', stops: [0, 150, 250, 350, 450, 550, 700, 1000] },
    { id: 'all', k: 'u', name: 'すべての建物', full: 'すべての建物', stops: [0, 300, 500, 700, 900, 1300, 2000, 3000] },
    { id: 'factory', k: 'u', name: '工場（製造業）', full: '製造業の建物（工場など）', stops: [0, 5, 20, 50, 100, 200, 400, 1000] },
    { id: 'logi', k: 'u', name: '物流・倉庫（運輸業）', full: '運輸業の建物（物流倉庫など）', stops: [0, 1, 10, 30, 100, 200, 500, 1000] },
    { id: 'shop', k: 'u', name: 'お店（卸売・小売業）', full: '卸売・小売業の建物（お店など）', stops: [0, 5, 15, 30, 50, 80, 150, 300] },
    { id: 'it', k: 'u', name: '情報通信（データセンターなど）', full: '情報通信業の建物（データセンターなど）', stops: [0, 0.5, 2, 5, 10, 30, 100, 300] },
    { id: 'hotel', k: 'u', name: 'ホテル・飲食', full: '宿泊・飲食サービス業の建物', stops: [0, 2, 5, 10, 20, 50, 100, 300] },
    { id: 'care', k: 'u', name: '病院・介護（医療・福祉）', full: '医療・福祉の建物', stops: [0, 5, 10, 20, 30, 50, 80, 150] },
    { id: 'edu', k: 'u', name: '学校・塾（教育）', full: '教育・学習支援業の建物（学校など）', stops: [0, 2, 5, 10, 20, 50, 100, 300] },
    { id: 'svc', k: 'u', name: 'その他のサービス業', full: 'その他のサービス業の建物', stops: [0, 5, 10, 20, 30, 50, 100, 200] },
    { id: 'estate', k: 'u', name: '不動産業', full: '不動産業の建物（貸しビルなど）', stops: [0, 0.5, 1, 2, 5, 10, 20, 50] },
    { id: 'fin', k: 'u', name: '金融・保険業', full: '金融・保険業の建物', stops: [0, 0.5, 1, 2, 5, 10, 20, 50] },
    { id: 'gov', k: 'u', name: '役所など（公務）', full: '公務の建物（役所など）', stops: [0, 2, 5, 10, 20, 50, 100, 300] },
    { id: 'util', k: 'u', name: '電気・ガス・水道', full: '電気・ガス・熱供給・水道業の建物', stops: [0, 0.5, 1, 3, 5, 10, 30, 100] },
    { id: 'agri', k: 'u', name: '農林水産業', full: '農林水産業の建物（畜舎・作業所など）', stops: [0, 1, 5, 10, 20, 50, 100, 300] },
    { id: 'constr', k: 'u', name: '建設業・鉱業', full: '鉱業・採石業・建設業の建物', stops: [0, 1, 3, 5, 10, 20, 50, 100] },
    { id: 'misc', k: 'u', name: 'ほかに分類されない', full: 'ほかに分類されない建物', stops: [0, 2, 5, 10, 20, 30, 50, 100] },
    { id: 'wood', k: 's', name: '木造', full: '木造の建物', stops: [0, 150, 250, 300, 350, 450, 550, 800] },
    { id: 'steel', k: 's', name: '鉄骨造', full: '鉄骨造の建物', stops: [0, 50, 100, 200, 300, 500, 800, 1500] },
    { id: 'rc', k: 's', name: '鉄筋コンクリート造', full: '鉄筋コンクリート造の建物', stops: [0, 5, 20, 50, 100, 200, 400, 800] },
    { id: 'src', k: 's', name: '鉄骨鉄筋コンクリート造', full: '鉄骨鉄筋コンクリート造の建物', stops: [0, 0.5, 2, 5, 10, 30, 60, 150] },
    { id: 'cb', k: 's', name: 'コンクリートブロック造', full: 'コンクリートブロック造の建物', stops: [0, 0.1, 0.5, 1, 2, 5, 10, 30] },
    { id: 'ostr', k: 's', name: 'その他の構造', full: 'その他の構造の建物', stops: [0, 1, 3, 5, 10, 20, 50, 100] },
  ];
  const buildUse = () => BUILD_USES.find((x) => x.id === state.cuse) || BUILD_USES[0];
  let trLoaded = { rail: false, road: false, plan: false, traffic: false, logi: false, did: false };

  function ensureTransport() {
    const before = 'muni-hover';
    const needRail = state.transport.some((id) => TRANSPORT.find((x) => x.id === id).kind === 'rail');
    if (needRail && !trLoaded.rail) {
      map.addSource('rail', { type: 'geojson', data: `data/rail.geojson?v=${DATA_V}`, attribution: TR_ATTR });
      map.addSource('station', { type: 'geojson', data: `data/station.geojson?v=${DATA_V}` });
      for (const tr of TRANSPORT.filter((x) => x.kind === 'rail')) {
        map.addLayer({ id: `tr-${tr.id}`, type: 'line', source: 'rail', filter: ['in', ['get', 't'], ['literal', tr.t]],
          layout: { 'line-cap': 'round', 'line-join': 'round', visibility: 'none' },
          paint: { 'line-color': tr.color, 'line-width': ['interpolate', ['linear'], ['zoom'], 5, tr.width * 0.5, 10, tr.width, 14, tr.width * 2] } }, before);
        map.addLayer({ id: `st-${tr.id}`, type: 'circle', source: 'station', minzoom: 10.5, filter: ['in', ['get', 't'], ['literal', tr.t]],
          layout: { visibility: 'none' },
          paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 11, 2.5, 15, 5], 'circle-color': '#0b1220',
            'circle-stroke-color': tr.color, 'circle-stroke-width': 1.5 } }, before);
      }
      trLoaded.rail = true;
    }
    if (state.transport.includes('highway') && !trLoaded.road) {
      map.addSource('highway', { type: 'geojson', data: `data/highway.geojson?v=${DATA_V}`, attribution: TR_ATTR });
      map.addLayer({ id: 'tr-highway-casing', type: 'line', source: 'highway', layout: { 'line-cap': 'round', 'line-join': 'round', visibility: 'none' },
        paint: { 'line-color': '#0b1220', 'line-width': ['interpolate', ['linear'], ['zoom'], 5, 2.5, 10, 4.5, 14, 8] } }, before);
      map.addLayer({ id: 'tr-highway', type: 'line', source: 'highway', layout: { 'line-cap': 'round', 'line-join': 'round', visibility: 'none' },
        paint: { 'line-color': '#facc15', 'line-width': ['interpolate', ['linear'], ['zoom'], 5, 1.2, 10, 2.5, 14, 5] } }, before);
      // インターチェンジ（ズーム8から）。h: 1 フル（白）, 2 ハーフ（オレンジ）, 0 乗れる向き不明（灰）。ラベルはズーム10から、ハーフは「〇〇方面のみ」も
      map.addSource('ic', { type: 'geojson', data: `data/ic.geojson?v=${DATA_V}`, attribution: IC_ATTR });
      map.addLayer({ id: 'tr-ic', type: 'circle', source: 'ic', minzoom: 8, layout: { visibility: 'none', 'circle-sort-key': ['get', 'h'] },
        paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 8, ['match', ['get', 'h'], 2, 3.5, 2.5], 12, ['match', ['get', 'h'], 2, 7, 5.5], 15, 9],
          'circle-color': ['match', ['get', 'h'], 2, '#f97316', 1, '#ffffff', '#94a3b8'],
          'circle-stroke-color': '#0b1220', 'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 8, 1, 12, 2] } }, before);
      map.addLayer({ id: 'tr-ic-label', type: 'symbol', source: 'ic', minzoom: 10, layout: { visibility: 'none',
        'text-field': ['case', ['==', ['get', 'h'], 2],
          ['format', ['get', 'n'], {}, '\n', {}, ['get', 's'], { 'font-scale': 0.85, 'text-color': '#ea580c' }],
          ['get', 'n']],
        'text-font': ['NotoSansJP-Regular'], 'text-size': ['interpolate', ['linear'], ['zoom'], 10, 10.5, 14, 13],
        'text-offset': [0, 0.9], 'text-anchor': 'top', 'text-padding': 3, 'text-max-width': 12,
        'symbol-sort-key': ['-', 2, ['get', 'h']] },
        paint: { 'text-color': '#0f172a', 'text-halo-color': '#ffffff', 'text-halo-width': 1.4 } });
      trLoaded.road = true;
    }
    if (state.transport.includes('planned') && !trLoaded.plan) {
      // 計画・工事中の路線（手作業でまとめた概略ルート）: 道路は黄、鉄道はピンクの破線。未着工の計画は細く薄く
      map.addSource('planned', { type: 'geojson', data: `data/planned.geojson?v=${DATA_V}`,
        attribution: '計画路線：各事業者・国の発表をもとに作成（概略ルート）' });
      map.addLayer({ id: 'tr-planned-casing', type: 'line', source: 'planned', layout: { 'line-cap': 'round', 'line-join': 'round', visibility: 'none' },
        paint: { 'line-color': '#0b1220', 'line-width': ['interpolate', ['linear'], ['zoom'], 5, 4, 12, 9], 'line-opacity': 0.8 } }, before);
      map.addLayer({ id: 'tr-planned', type: 'line', source: 'planned', layout: { 'line-cap': 'butt', 'line-join': 'round', visibility: 'none' },
        paint: { 'line-color': ['case', ['==', ['get', 'k'], 'road'], '#facc15', '#f472b6'],
          'line-width': ['interpolate', ['linear'], ['zoom'], 5, ['case', ['==', ['get', 's'], 'p'], 1.5, 2.5], 12, ['case', ['==', ['get', 's'], 'p'], 3.5, 5.5]],
          'line-opacity': ['case', ['==', ['get', 's'], 'p'], 0.75, 1],
          'line-dasharray': [1.5, 1.2] } }, before);
      trLoaded.plan = true;
    }
    const roadsSrc = () => {
      if (!map.getSource('roads')) map.addSource('roads', { type: 'vector', url: tiles('roads'), attribution: ROAD_ATTR });
    };
    if (state.transport.includes('traffic') && !trLoaded.traffic) {
      roadsSrc();
      const w = (a) => ['match', ['get', 'c'], [10, 20], a * 1.4, 31, a * 1.2, 32, a, 40, a * 0.8, a * 0.6];
      map.addLayer({ id: 'tr-traffic', type: 'line', source: 'roads', 'source-layer': 'c', layout: { 'line-cap': 'round', 'line-join': 'round', visibility: 'none' },
        paint: { 'line-color': trafficColor(), 'line-width': ['interpolate', ['linear'], ['zoom'], 5, w(0.8), 10, w(2.2), 14, w(5)] } }, before);
      trLoaded.traffic = true;
    }
    if (state.transport.includes('logi') && !trLoaded.logi) {
      roadsSrc();
      map.addLayer({ id: 'tr-logi', type: 'line', source: 'roads', 'source-layer': 'l', layout: { 'line-cap': 'butt', 'line-join': 'round', visibility: 'none' },
        paint: { 'line-color': ['match', ['get', 'k'], 1, '#ef4444', '#3b82f6'],
          'line-width': ['interpolate', ['linear'], ['zoom'], 5, ['case', ['has', 'd'], 1.8, 0.9], 10, ['case', ['has', 'd'], 4, 2], 14, ['case', ['has', 'd'], 8, 4]],
          'line-opacity': 0.85 } }, before);
      trLoaded.logi = true;
    }
    if (state.transport.includes('did') && !trLoaded.did) {
      map.addSource('did', { type: 'vector', url: tiles('did'), attribution: DID_ATTR });
      // 面なので、先に出ている線（鉄道・道路）より下に置く
      const under = ['tr-traffic', 'tr-logi', 'tr-highway-casing', ...TRANSPORT.filter((x) => x.kind === 'rail').map((x) => `tr-${x.id}`)].find((id) => map.getLayer(id)) || before;
      map.addLayer({ id: 'tr-did-fill', type: 'fill', source: 'did', 'source-layer': 'did', layout: { visibility: 'none' },
        paint: { 'fill-color': '#a78bfa', 'fill-opacity': 0.28 } }, under);
      map.addLayer({ id: 'tr-did-line', type: 'line', source: 'did', 'source-layer': 'did', layout: { visibility: 'none' },
        paint: { 'line-color': '#c4b5fd', 'line-width': ['interpolate', ['linear'], ['zoom'], 5, 0.5, 12, 1.8] } }, under);
      trLoaded.did = true;
    }
  }

  function trLayerIds(tr) {
    if (tr.kind === 'plan') return ['tr-planned-casing', 'tr-planned'];
    if (tr.kind === 'traffic') return ['tr-traffic'];
    if (tr.kind === 'logi') return ['tr-logi'];
    if (tr.kind === 'did') return ['tr-did-fill', 'tr-did-line'];
    return tr.kind === 'road' ? ['tr-highway-casing', 'tr-highway', 'tr-ic', 'tr-ic-label'] : [`tr-${tr.id}`, `st-${tr.id}`];
  }
  const shownTrLayers = () => TRANSPORT.filter((tr) => state.transport.includes(tr.id)).flatMap(trLayerIds).filter((id) => map.getLayer(id));

  // ---- 建物の形（国土地理院ベクトルタイル「地理院地図Vector」、地理院コンテンツ利用規約・出典明示で商用可）
  const BLDG_TYPE = { 3101: '普通建物', 3102: '堅ろう建物', 3103: '高層建物', 3111: '普通無壁舎', 3112: '堅ろう無壁舎' };
  const BLDG_MINZOOM = 14;
  let bldgLoaded = false;
  function ensureBuildings() {
    if (bldgLoaded || !state.bldg) {
      if (bldgLoaded) for (const id of ['bldg-fill', 'bldg-line']) map.setLayoutProperty(id, 'visibility', state.bldg ? 'visible' : 'none');
      return;
    }
    if (!map.getSource('gsibv')) map.addSource('gsibv', { type: 'vector', tiles: ['https://cyberjapandata.gsi.go.jp/xyz/experimental_bvmap/{z}/{x}/{y}.pbf'],
      minzoom: 4, maxzoom: 16, attribution: '地名・建物：国土地理院ベクトルタイル（地理院地図Vector）' });
    const before = map.getLayer('tr-shinkansen') ? 'tr-shinkansen' : map.getLayer('tr-highway-casing') ? 'tr-highway-casing' : 'muni-hover';
    map.addLayer({ id: 'bldg-fill', type: 'fill', source: 'gsibv', 'source-layer': 'building', minzoom: BLDG_MINZOOM,
      paint: { 'fill-color': ['match', ['get', 'ftCode'], 3102, '#7dd3fc', 3103, '#c4b5fd', 3112, '#7dd3fc', '#e2e8f0'], 'fill-opacity': 0.8 } }, before);
    map.addLayer({ id: 'bldg-line', type: 'line', source: 'gsibv', 'source-layer': 'building', minzoom: BLDG_MINZOOM,
      paint: { 'line-color': '#0b1220', 'line-width': 0.5, 'line-opacity': 0.6 } }, before);
    bldgLoaded = true;
  }

  // ---- 建物ごとの築年（国土交通省 PLATEAU 3D都市モデル、PDL1.0・CC BY 互換で商用可）
  // 築年が入っている都市だけ、都市ごとの PMTiles（tiles/bldg/<code>.pmtiles、ズーム14〜15）を見えている範囲だけ読み込む
  const AGE_STEPS = [
    { max: 1970, c: '#b91c1c', l: '1970年以前' },
    { max: 1980, c: '#f97316', l: '1971〜80年' },
    { max: 2000, c: '#fde047', l: '1981〜2000年' },
    { max: 2010, c: '#60a5fa', l: '2001〜10年' },
    { max: 9999, c: '#2563eb', l: '2011年以降' },
  ];
  const AGE_NONE = '#64748b';
  const BLDG_USE = { 401: '業務施設', 402: '商業施設', 403: '宿泊施設', 404: '商業系複合施設', 411: '住宅', 412: '共同住宅',
    413: '店舗等併用住宅', 414: '店舗等併用共同住宅', 415: '作業所併用住宅', 421: '官公庁施設', 422: '文教厚生施設',
    431: '運輸倉庫施設', 441: '工場', 451: '農林漁業用施設', 452: '供給処理施設', 453: '防衛施設', 454: 'その他' };
  const ageColor = () => {
    const e = ['step', ['get', 'y'], AGE_STEPS[0].c];
    for (let i = 1; i < AGE_STEPS.length; i++) e.push(AGE_STEPS[i - 1].max + 1, AGE_STEPS[i].c);
    return ['case', ['has', 'y'], e, AGE_NONE];
  };
  let plateau = null;
  const ageLoaded = new Set();
  const ageLayers = () => [...ageLoaded].map((c) => `age-${c}`);
  function ensureAge() {
    const vis = state.age ? 'visible' : 'none';
    for (const id of ageLayers()) map.setLayoutProperty(id, 'visibility', vis);
    if (map.getLayer('age-cities')) map.setLayoutProperty('age-cities', 'visibility', vis);
    if (map.getLayer('age-cities-label')) map.setLayoutProperty('age-cities-label', 'visibility', vis);
    if (!state.age) return;
    if (!plateau) {
      fetch(`data/plateau.json?v=${DATA_V}`).then((r) => r.json()).then((d) => { plateau = d; ensureAge(); syncBldgNote(); });
      return;
    }
    if (!map.getSource('age-cities')) {
      map.addSource('age-cities', { type: 'geojson', data: { type: 'FeatureCollection', features: plateau.cities.map((c) => ({
        type: 'Feature', properties: { n: c.n, c: c.c }, geometry: { type: 'Point', coordinates: [(c.b[0] + c.b[2]) / 2, (c.b[1] + c.b[3]) / 2] } })) } });
      map.addLayer({ id: 'age-cities', type: 'circle', source: 'age-cities', maxzoom: 13,
        paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, 3, 10, 7], 'circle-color': '#f97316', 'circle-stroke-color': '#0b1220', 'circle-stroke-width': 1.5 } }, 'muni-hover');
    }
    if (map.getZoom() < 13) return;
    const v = map.getBounds();
    for (const c of plateau.cities) {
      if (ageLoaded.has(c.c)) continue;
      if (c.b[0] > v.getEast() || c.b[2] < v.getWest() || c.b[1] > v.getNorth() || c.b[3] < v.getSouth()) continue;
      map.addSource(`age-${c.c}`, { type: 'vector', url: tiles(`bldg/${c.c}`), attribution: '築年：国土交通省「PLATEAU」を加工して作成' });
      const before = map.getLayer('tr-shinkansen') ? 'tr-shinkansen' : map.getLayer('tr-highway-casing') ? 'tr-highway-casing' : 'muni-hover';
      map.addLayer({ id: `age-${c.c}`, type: 'fill', source: `age-${c.c}`, 'source-layer': 'b', minzoom: BLDG_MINZOOM,
        paint: { 'fill-color': ageColor(), 'fill-opacity': 0.9, 'fill-outline-color': '#0b1220' } }, before);
      ageLoaded.add(c.c);
    }
  }

  // ---- 地名（国土地理院ベクトルタイルの注記: 110 市区町村名, 210 町字名, 800 町丁目名など）
  let labelsLoaded = false;
  function ensureLabels() {
    if (!state.labels && !labelsLoaded) return;
    if (!labelsLoaded) {
      if (!map.getSource('gsibv')) map.addSource('gsibv', { type: 'vector', tiles: ['https://cyberjapandata.gsi.go.jp/xyz/experimental_bvmap/{z}/{x}/{y}.pbf'],
        minzoom: 4, maxzoom: 16, attribution: '地名・建物：国土地理院ベクトルタイル（地理院地図Vector）' });
      const halo = () => (isBlank() ? '#ffffff' : '#0b1220');
      map.addLayer({ id: 'labels-muni', type: 'symbol', source: 'gsibv', 'source-layer': 'label', minzoom: 8,
        filter: ['in', ['get', 'annoCtg'], ['literal', [110, 120, 130, 140]]],
        layout: { 'text-field': ['get', 'knj'], 'text-font': ['NotoSansJP-Regular'], 'text-size': ['interpolate', ['linear'], ['zoom'], 8, 11, 14, 15], 'text-padding': 4 },
        paint: { 'text-color': '#f8fafc', 'text-halo-color': halo(), 'text-halo-width': 1.3 } });
      // 町字名（210）はズーム14まで、それより拡大したら丁目まで入った町名（800）に切り替える
      map.addLayer({ id: 'labels-town', type: 'symbol', source: 'gsibv', 'source-layer': 'label', minzoom: 12.5,
        filter: ['step', ['zoom'], ['==', ['get', 'annoCtg'], 210], 14.5, ['==', ['get', 'annoCtg'], 800]],
        layout: { 'text-field': ['get', 'knj'], 'text-font': ['NotoSansJP-Regular'], 'text-size': ['interpolate', ['linear'], ['zoom'], 13, 10, 16, 13], 'text-padding': 2 },
        paint: { 'text-color': '#e2e8f0', 'text-halo-color': halo(), 'text-halo-width': 1.1 } });
      labelsLoaded = true;
    }
    for (const id of ['labels-muni', 'labels-town']) {
      // 白地図には市区町村名が描かれているので、白地図のときは町名だけ出す
      // 町丁目を出しているときは、町名は町丁目の名前（国勢調査の小地域、ズーム11から）に任せて重複させない
      map.setLayoutProperty(id, 'visibility', state.labels && !(isBlank() && id === 'labels-muni') && !(state.chome && id === 'labels-town') ? 'visible' : 'none');
      map.setPaintProperty(id, 'text-color', isBlank() ? '#0f172a' : id === 'labels-muni' ? '#f8fafc' : '#e2e8f0');
      map.setPaintProperty(id, 'text-halo-color', isBlank() ? '#ffffff' : '#0b1220');
    }
    for (const id of ['labels-muni', 'labels-town']) map.moveLayer(id);
  }

  // ---- 町丁目（国勢調査2020 小地域）: ズーム13以上に拡大したら境界線と名前を出す。タイルはズーム13の1段だけなので、それより引いているときは読み込まない
  // 名前だけはズーム11から出す（点だけの軽いタイル chome_lbl、z11–12）。重なるところは人口の多い町丁を優先
  const CHOME_MINZOOM = 13;
  const CHOME_LBL_MINZOOM = 11;
  let chomeLoaded = false;
  function ensureChome() {
    if (!state.chome && !chomeLoaded) return;
    if (!chomeLoaded) {
      map.addSource('chome', { type: 'vector', url: tiles('chome'),
        attribution: '町丁目：総務省統計局「令和2年国勢調査 小地域（町丁・字等）境界データ」（e-Stat）を加工して作成' });
      map.addLayer({ id: 'chome-fill', type: 'fill', source: 'chome', 'source-layer': 'c', minzoom: CHOME_MINZOOM,
        paint: { 'fill-color': '#000', 'fill-opacity': 0 } }, 'muni-hover');
      map.addLayer({ id: 'chome-line', type: 'line', source: 'chome', 'source-layer': 'c', minzoom: CHOME_MINZOOM,
        paint: { 'line-color': '#cbd5e1', 'line-width': ['interpolate', ['linear'], ['zoom'], 13, 0.5, 16, 1.2], 'line-dasharray': [3, 2],
          'line-opacity': ['interpolate', ['linear'], ['zoom'], 13, 0.35, 14, 0.6] } }, 'muni-hover');
      map.addLayer({ id: 'chome-hover', type: 'line', source: 'chome', 'source-layer': 'c', minzoom: CHOME_MINZOOM,
        filter: ['==', ['get', 'n'], ''], paint: { 'line-color': '#facc15', 'line-width': 2 } }, 'muni-hover');
      map.addLayer({ id: 'chome-label', type: 'symbol', source: 'chome', 'source-layer': 'cl', minzoom: CHOME_MINZOOM,
        layout: { 'text-field': ['get', 'n'], 'text-font': ['NotoSansJP-Regular'], 'text-size': ['interpolate', ['linear'], ['zoom'], 13, 10, 16, 13],
          'text-padding': 2, 'text-max-width': 6 },
        paint: { 'text-color': '#e2e8f0', 'text-halo-color': '#0b1220', 'text-halo-width': 1.1 } });
      map.addSource('chome-lbl', { type: 'vector', url: tiles('chome_lbl') });
      map.addLayer({ id: 'chome-label-lo', type: 'symbol', source: 'chome-lbl', 'source-layer': 'cl', minzoom: CHOME_LBL_MINZOOM, maxzoom: CHOME_MINZOOM,
        layout: { 'text-field': ['get', 'n'], 'text-font': ['NotoSansJP-Regular'], 'text-size': ['interpolate', ['linear'], ['zoom'], 11, 9, 13, 10],
          'text-padding': 3, 'text-max-width': 6, 'symbol-sort-key': ['-', 0, ['get', 'p']] },
        paint: { 'text-color': '#e2e8f0', 'text-halo-color': '#0b1220', 'text-halo-width': 1.1,
          'text-opacity': ['interpolate', ['linear'], ['zoom'], 11, 0.8, 12, 1] } });
      chomeLoaded = true;
    }
    const vis = state.chome ? 'visible' : 'none';
    for (const id of ['chome-fill', 'chome-line', 'chome-hover', 'chome-label', 'chome-label-lo']) map.setLayoutProperty(id, 'visibility', vis);
    map.setPaintProperty('chome-line', 'line-color', isBlank() ? '#475569' : '#cbd5e1');
    map.setPaintProperty('chome-hover', 'line-color', isBlank() ? '#b45309' : '#facc15');
    for (const id of ['chome-label', 'chome-label-lo']) {
      map.setPaintProperty(id, 'text-color', isBlank() ? '#1e293b' : '#e2e8f0');
      map.setPaintProperty(id, 'text-halo-color', isBlank() ? '#ffffff' : '#0b1220');
      // 名前は他の地図記号より上、市区町村名よりは下
      map.moveLayer(id, map.getLayer('labels-muni') ? 'labels-muni' : undefined);
    }
  }

  // ---- 白地図の地形: 陰影起伏図（地理院タイル）と川・湖（地理院ベクトルタイル）。橋やトンネルの場所を分かりやすくする
  let terrainLoaded = false;
  function ensureTerrain() {
    if (!isBlank() && !terrainLoaded) return;
    if (!terrainLoaded) {
      map.addSource('hillshade', { type: 'raster', tiles: ['https://cyberjapandata.gsi.go.jp/xyz/hillshademap/{z}/{x}/{y}.png'], tileSize: 256, minzoom: 2, maxzoom: 16,
        attribution: '陰影：地理院タイル（陰影起伏図）' });
      if (!map.getSource('gsibv')) map.addSource('gsibv', { type: 'vector', tiles: ['https://cyberjapandata.gsi.go.jp/xyz/experimental_bvmap/{z}/{x}/{y}.pbf'],
        minzoom: 4, maxzoom: 16, attribution: '川・地名・建物など：国土地理院ベクトルタイル（地理院地図Vector）' });
      map.addLayer({ id: 'terrain-shade', type: 'raster', source: 'hillshade', paint: { 'raster-opacity': 0.4 } }, 'land');
      map.addLayer({ id: 'terrain-water', type: 'fill', source: 'gsibv', 'source-layer': 'waterarea', paint: { 'fill-color': '#bfdbfe' } }, 'land');
      map.addLayer({ id: 'terrain-river', type: 'line', source: 'gsibv', 'source-layer': 'river',
        paint: { 'line-color': '#60a5fa', 'line-width': ['interpolate', ['linear'], ['zoom'], 6, 0.6, 12, 1.5, 16, 3] } }, 'land');
      terrainLoaded = true;
    }
    for (const id of ['terrain-shade', 'terrain-water', 'terrain-river']) map.setLayoutProperty(id, 'visibility', isBlank() ? 'visible' : 'none');
  }

  // ---- 地価: 地価公示（1月1日）と都道府県地価調査（7月1日）の地点。国土数値情報 L01・L02（CC BY 4.0）。scripts/build_landprice.py
  const LP_PRICE = [{ v: 10000, c: '#3b0f70', l: '1万円未満' }, { v: 30000, c: '#6a1d84', l: '〜3万' }, { v: 100000, c: '#9c2e7f', l: '〜10万' },
    { v: 300000, c: '#cd4071', l: '〜30万' }, { v: 1000000, c: '#f1605d', l: '〜100万' }, { v: 3000000, c: '#fd9668', l: '〜300万' }, { v: Infinity, c: '#fcfdbf', l: '300万円以上' }];
  const LP_CHG = ['#b91c1c', '#f87171', '#fecaca', '#e5e7eb', '#bfdbfe', '#60a5fa', '#1d4ed8'];  // 下がる＝赤、上がる＝青（サイト全体の色の決まり）
  const LP_STEPS = { r: [-10, -3, -0.5, 0.5, 3, 10], r5: [-20, -5, -1, 1, 5, 20], r10: [-30, -10, -2, 2, 10, 30] };
  const LP_USE = { 0: '住宅地', 3: '宅地見込地', 5: '商業地', 9: '工業地', 13: '林地', 20: '林地' };
  let lpLoaded = false;
  function lpColor() {
    if (state.lpc === 'p') return ['step', ['get', 'p'], LP_PRICE[0].c, ...LP_PRICE.slice(0, -1).flatMap((s, i) => [s.v, LP_PRICE[i + 1].c])];
    const st = LP_STEPS[state.lpc];
    return ['case', ['!', ['has', state.lpc]], '#64748b', ['step', ['get', state.lpc], LP_CHG[0], ...st.flatMap((v, i) => [v, LP_CHG[i + 1]])]];
  }
  function ensureLand() {
    if (!state.lp && !lpLoaded) { $('lpOpts').hidden = true; return; }
    if (!lpLoaded) {
      map.addSource('lp', { type: 'vector', url: tiles('landprice'),
        attribution: '地価：国土交通省「国土数値情報（地価公示・都道府県地価調査）」を加工して作成' });
      map.addLayer({ id: 'lp-pt', type: 'circle', source: 'lp', 'source-layer': 'lp',
        paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, 1.6, 9, 3, 13, 6, 16, 9],
          'circle-stroke-color': '#0b1220', 'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 6, 0, 10, 0.8] } });
      lpLoaded = true;
    }
    map.setLayoutProperty('lp-pt', 'visibility', state.lp ? 'visible' : 'none');
    map.setPaintProperty('lp-pt', 'circle-color', lpColor());
    map.moveLayer('lp-pt');
    for (const id of ['golf-pt', 'golf-label', 'camp-pt', 'camp-label', 'inf-pt', 'inf-pt-label', 'dc-pt', 'dc-label']) if (map.getLayer(id)) map.moveLayer(id);
    $('lpOpts').hidden = !state.lp;
    for (const b of $('lpColor').querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.v === state.lpc));
    const items = state.lpc === 'p' ? LP_PRICE.map((x) => [x.c, x.l]) : LP_CHG.map((c, i) => {
      const st = LP_STEPS[state.lpc];
      return [c, i === 0 ? `${st[0]}%未満` : i === st.length ? `+${st[st.length - 1]}%以上` : `${st[i - 1] > 0 ? '+' : ''}${st[i - 1]}〜${st[i] > 0 ? '+' : ''}${st[i]}%`];
    });
    $('lpLegend').innerHTML = '<div class="age-bar">' + items.map(([c, l]) => `<span><i style="background:${c}"></i>${l}</span>`).join('') +
      (state.lpc === 'r10' || state.lpc === 'r5' ? `<span><i style="background:#64748b"></i>${state.lpc === 'r5' ? 5 : 10}年前の価格なし</span>` : '') + '</div>';
  }
  function lpTip(e) {
    if (!state.lp || !map.getLayer('lp-pt')) return false;
    const f = map.queryRenderedFeatures([[e.point.x - 4, e.point.y - 4], [e.point.x + 4, e.point.y + 4]], { layers: ['lp-pt'] })[0];
    if (!f) return false;
    const p = f.properties;
    const yen = (v) => v >= 10000 ? `${(v / 10000).toLocaleString('ja-JP', { maximumFractionDigits: 1 })}万円` : `${v.toLocaleString('ja-JP')}円`;
    const pct = (v) => v == null ? '—' : `${v > 0 ? '+' : ''}${v}%`;
    const h = String(p.h || '').split(',').map(Number);
    const pts = h.map((v, i) => [2006 + i, v]).filter((x) => x[1] > 0);
    let spark = '';
    if (pts.length > 1) {
      const lo = Math.min(...pts.map((x) => x[1])), hi = Math.max(...pts.map((x) => x[1]));
      const X = (y) => 4 + (y - 2006) / 20 * 192, Y = (v) => 44 - (hi === lo ? 20 : (v - lo) / (hi - lo) * 40);
      spark = `<svg viewBox="0 0 200 50" preserveAspectRatio="none" class="spark"><polyline fill="none" stroke="#f1605d" stroke-width="1.6" points="${pts.map(([y, v]) => `${X(y).toFixed(1)},${Y(v).toFixed(1)}`).join(' ')}"/></svg>` +
        `<div class="d">${pts[0][0]}年 ${yen(pts[0][1])} → ${pts[pts.length - 1][0]}年 ${yen(pts[pts.length - 1][1])}</div>`;
    }
    showTip(e, `<div class="n">${p.k === 1 ? '地価公示' : '地価調査'}「${p.n}」${LP_USE[p.u] || ''}</div>` +
      `<div class="v">${yen(p.p)}/㎡</div><div class="d">1坪 ${yen(Math.round(p.p * 3.30579))}・${p.k === 1 ? '2026年1月1日' : '2026年7月1日'}時点</div>` +
      `<div class="d">前年から ${pct(p.r)}・5年前から ${pct(p.r5)}・10年前から ${pct(p.r10)}</div>` + spark +
      `<div class="d">${p.a}</div>` + (p.s ? `<div class="d">${p.s}${p.z ? `・${p.z}` : ''}</div>` : '') +
      `<div class="d">出典：国土数値情報（${p.k === 1 ? '地価公示' : '都道府県地価調査'}）</div>`);
    return true;
  }

  // ---- 用途地域（国土数値情報 A55 都市計画決定情報 2024年度、CC BY 4.0、scripts/build_zoning.py）。色は都市計画図の標準色に近づけたもの
  const ZONES = [
    { n: '第一種低層住居専用地域', c: '#00995c', d: '低い住宅のための地域。小さなお店や事務所を兼ねた住宅、小中学校などは建てられる' },
    { n: '第二種低層住居専用地域', c: '#6fcf8f', d: '主に低い住宅の地域。150㎡までの小さなお店などは建てられる' },
    { n: '第一種中高層住居専用地域', c: '#a3d65c', d: 'マンションなど中高層住宅の地域。病院・大学、500㎡までのお店などは建てられる' },
    { n: '第二種中高層住居専用地域', c: '#d4e86b', d: '主に中高層住宅の地域。1,500㎡までのお店や事務所などは建てられる' },
    { n: '第一種住居地域', c: '#fff176', d: '住まいの環境を守る地域。3,000㎡までのお店・事務所・ホテルなどは建てられる' },
    { n: '第二種住居地域', c: '#ffd180', d: '主に住まいの環境を守る地域。お店・事務所・ホテル・カラオケなども建てられる' },
    { n: '準住居地域', c: '#ffab40', d: '道路沿いで、車関連の施設などと住まいが調和する地域' },
    { n: '田園住居地域', c: '#c5a46d', d: '農地と調和した低い住宅の地域。農産物の直売所なども建てられる' },
    { n: '近隣商業地域', c: '#f8a5c2', d: '近所の人が日用品を買うお店などの地域。住宅や小さな工場も建てられる' },
    { n: '商業地域', c: '#e53935', d: '銀行・映画館・百貨店などが集まる地域。住宅や小さな工場も建てられる' },
    { n: '準工業地域', c: '#b39ddb', d: '主に環境悪化のおそれのない工場の地域。危険性・環境悪化の大きい工場のほかは、ほとんど建てられる' },
    { n: '工業地域', c: '#4fc3f7', d: 'どんな工場でも建てられる地域。住宅やお店は建てられるが、学校・病院・ホテルは建てられない' },
    { n: '工業専用地域', c: '#1e64c8', d: '工場のための地域。どんな工場でも建てられるが、住宅・お店・学校・病院・ホテルなどは建てられない' },
  ];
  // ---- 点や線の重ね（暮らし・産業・地形）: 押したときにはじめてデータを読む
  // g: 並べる行（life 暮らし・ind 産業とエネルギー・geo 地形）、src: data/ のファイル、paint: circle か line の見た目、tip: ツールチップ
  const ATTR_KSJ = (what) => `${what}：国土交通省「国土数値情報」を加工して作成`;
  const ATTR_OSM = '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>';
  const GENSEN_ATTR = '温泉の源泉：<a href="https://www.gsj.jp/Map/JP/geothermal_resources.html" target="_blank" rel="noopener">産総研 地質調査総合センター「日本温泉・鉱泉分布図及び一覧（第2版）」</a>（金原・長谷川, 2005）を加工して作成';
  const GEOL_ATTR = '地質図：<a href="https://gbank.gsj.jp/seamless/" target="_blank" rel="noopener">産総研 地質調査総合センター「20万分の1日本シームレス地質図V2」</a>';
  const MAR_B = { rc: 'ザ・リッツ・カールトン', bvl: 'ブルガリ', sr: 'セントレジス', ed: 'エディション', jw: 'JWマリオット', lc: 'ラグジュアリーコレクション', w: 'W ホテル', mh: 'マリオット', sh: 'シェラトン', wi: 'ウェスティン', re: 'ルネッサンス', ac: 'オートグラフ コレクション', tp: 'トリビュート ポートフォリオ', dh: 'デザインホテルズ', cy: 'コートヤード・バイ・マリオット', fp: 'フォーポイント', al: 'アロフト', mx: 'モクシー', acx: 'ACホテル・バイ・マリオット', ff: 'フェアフィールド・バイ・マリオット' };
  const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const rz = (a, b) => ['interpolate', ['linear'], ['zoom'], 5, a, 13, b];
  const PTS = {
    hosp: { g: 'life', name: '病院', chip: '#f43f5e', src: 'hospitals', attr: ATTR_KSJ('病院（医療機関 2020年）'), minzoom: 0,
      paint: { 'circle-radius': rz(['case', ['has', 'e'], 2.6, 1.6], ['case', ['has', 'e'], 7, 4.5]),
        'circle-color': ['case', ['has', 'e'], '#f43f5e', '#fda4af'], 'circle-stroke-color': ['case', ['has', 'd'], '#fde047', '#0b1220'],
        'circle-stroke-width': ['case', ['has', 'd'], 2, 0.8] }, label: 12,
      legend: '<span class="k"><i style="background:#f43f5e"></i>救急告示病院</span><span class="k"><i style="background:#fda4af"></i>そのほかの病院</span><span class="k"><i style="background:#f43f5e;box-shadow:0 0 0 2px #fde047"></i>災害拠点病院</span>',
      tip: (p) => `<div class="n">${p.n}</div><div class="d">${p.e ? '救急告示病院' : '病院'}${p.d ? `・災害拠点病院（${p.d === 1 ? '基幹' : '地域'}）` : ''}</div>` +
        (p.b ? `<div class="d">${p.b}床</div>` : '') + `<div class="d">${p.a}</div><div class="d">出典：国土数値情報（医療機関 2020年）</div>` },
    care: { g: 'life', name: '介護施設', chip: '#c084fc', src: 'care', attr: '介護施設：厚生労働省「介護サービス情報の公表システムデータ」（2026年6月末時点）・国土交通省「国土数値情報（福祉施設 2023年）」を加工して作成', minzoom: 9,
      paint: { 'circle-radius': rz(1.5, 4.5), 'circle-color': ['match', ['get', 'k'], 't', '#a855f7', 'r', '#818cf8', 'i', '#6366f1', 's', '#f0abfc', 'y', '#e879f9', '#c4b5fd'],
        'circle-stroke-color': '#0b1220', 'circle-stroke-width': 0.6 }, label: 14,
      legend: '<span class="k"><i style="background:#a855f7"></i>特養</span><span class="k"><i style="background:#818cf8"></i>老健・介護医療院</span><span class="k"><i style="background:#e879f9"></i>有料老人ホーム</span><span class="k"><i style="background:#c4b5fd"></i>養護・軽費</span><div>拡大（ズーム9以上）すると表示します。特養・老健・介護医療院と介護付き有料老人ホームは全国分あります。住宅型の有料老人ホーム・養護・軽費などは、兵庫県・愛知県・鳥取県・福岡県・和歌山県・岩手県などで元のデータがない、または使えない市町村があり、抜けています。</div>',
      tip: (p) => `<div class="n">${p.n}</div><div class="d">${{ t: '特別養護老人ホーム', r: '介護老人保健施設', i: '介護医療院など', y: '有料老人ホーム', s: 'サービス付き高齢者向け住宅（有料老人ホーム）', k: '養護・軽費老人ホーム' }[p.k]}</div><div class="d">出典：${p.g ? '厚生労働省 介護サービス情報の公表システムデータ（2026年6月末）' : '国土数値情報（福祉施設 2023年）'}</div>` },
    school: { g: 'life', name: '学校', chip: '#38bdf8', src: 'schools', attr: ATTR_KSJ('学校（2021・2023年）'), minzoom: 9,
      paint: { 'circle-radius': rz(1.5, 4.5), 'circle-color': ['match', ['get', 'k'], 'e', '#38bdf8', 'j', '#22d3ee', 'g', '#2dd4bf', '#a5b4fc'],
        'circle-stroke-color': ['case', ['has', 'c'], '#f43f5e', '#0b1220'], 'circle-stroke-width': ['case', ['has', 'c'], 1.6, 0.6] }, label: 14,
      legend: '<span class="k"><i style="background:#38bdf8"></i>小学校</span><span class="k"><i style="background:#22d3ee"></i>中学校</span><span class="k"><i style="background:#2dd4bf"></i>義務教育学校</span><span class="k"><i style="background:#a5b4fc"></i>高校など</span><div>拡大（ズーム9以上）すると表示します。2023年時点。</div>',
      tip: (p) => `<div class="n">${p.n}</div><div class="d">${{ e: '小学校', j: '中学校', g: '義務教育学校', h: '高校・中等教育学校' }[p.k]}${p.c ? '・休校中' : ''}</div><div class="d">出典：国土数値情報（学校 2023年）</div>` },
    closed: { g: 'life', name: '閉校', chip: '#f43f5e', src: 'schools_closed', attr: ATTR_KSJ('学校（2021・2023年）'), minzoom: 0,
      paint: { 'circle-radius': rz(2.2, 6), 'circle-color': '#0b1220', 'circle-stroke-color': '#f43f5e', 'circle-stroke-width': 2 }, label: 11,
      legend: '<span class="k"><i style="background:#0b1220;box-shadow:0 0 0 2px #f43f5e"></i>2021〜2023年になくなった学校</span><div>国土数値情報の学校の 2021年と2023年を比べて、2023年に見当たらない小・中・高校（統合・閉校など）。すぐ近くに同じ種類の学校があるもの（名前やコードの付け直し）は除いています。</div>',
      tip: (p) => `<div class="n">${p.n}</div><div class="d">2021〜2023年になくなった${{ e: '小学校', j: '中学校', g: '義務教育学校', h: '高校' }[p.k]}（統合・閉校など）</div><div class="d">${p.a}</div><div class="d">出典：国土数値情報（学校 2021年・2023年の比較）</div>` },
    // 小学校区・中学校区（国土数値情報 A27-23・A32-23、令和5年度。商用不可などの市区町村は除く: scripts/build_gakku.py）
    gakku: { g: 'life', name: '小学校区', chip: '#38bdf8', fill: true, vec: 'gakku', layer: 'e', labelLayer: 'el', minzoom: 11, label: 12.5, outline: '#0284c7',
      attr: '小学校区・中学校区：国土交通省「国土数値情報（小学校区・中学校区データ）」を加工して作成',
      paint: { 'fill-color': ['match', ['get', 'c'], 0, '#38bdf8', 1, '#a78bfa', 2, '#34d399', 3, '#fbbf24', 4, '#f472b6', '#fb923c'], 'fill-opacity': 0.2 },
      legend: '<div>拡大（ズーム11以上）すると表示します。公立小学校の通学区域（2023年度、国土数値情報）。色は隣と区別するためだけのものです。市区町村の利用条件で商用利用ができない所（熊谷市・所沢市・春日部市・草加市・小田原市・甲府市・一宮市・豊川市・宇治市・岸和田市・伊丹市・宮崎市など28市町村）と、データが公開されていない市町村は載せていません。学区は変わることがあり、境界はおおよそです。正確な学区は各市区町村の教育委員会で確認してください。</div>',
      here: (ps) => ps[0] && `小学校区：${ps[0].n}` },
    gakkuj: { g: 'life', name: '中学校区', chip: '#a78bfa', fill: true, vec: 'gakku', layer: 'j', labelLayer: 'jl', minzoom: 11, label: 11.5, outline: '#7c3aed',
      attr: '小学校区・中学校区：国土交通省「国土数値情報（小学校区・中学校区データ）」を加工して作成',
      paint: { 'fill-color': ['match', ['get', 'c'], 0, '#38bdf8', 1, '#a78bfa', 2, '#34d399', 3, '#fbbf24', 4, '#f472b6', '#fb923c'], 'fill-opacity': 0.2 },
      legend: '<div>拡大（ズーム11以上）すると表示します。公立中学校の通学区域（2023年度、国土数値情報）。載せていない市区町村と注意は小学校区と同じです。</div>',
      here: (ps) => ps[0] && `中学校区：${ps[0].n}` },
    pax: { g: 'life', name: '駅の乗降客数', chip: '#facc15', src: 'passengers', attr: ATTR_KSJ('駅別乗降客数（2024年度）'), minzoom: 0,
      paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 5, ['interpolate', ['linear'], ['sqrt', ['get', 'v']], 0, 0.8, 1000, 14], 12, ['interpolate', ['linear'], ['sqrt', ['get', 'v']], 0, 2.5, 1000, 24]],
        'circle-color': ['case', ['!', ['has', 'p2019']], '#facc15', ['<', ['get', 'v'], ['*', 0.85, ['get', 'p2019']]], '#f97316', ['>', ['get', 'v'], ['*', 1.05, ['get', 'p2019']]], '#4ade80', '#facc15'],
        'circle-opacity': 0.75, 'circle-stroke-color': '#0b1220', 'circle-stroke-width': 0.6 }, label: 12,
      legend: '<span class="k"><i style="background:#4ade80"></i>2019年度より5%以上多い</span><span class="k"><i style="background:#facc15"></i>ほぼ同じ</span><span class="k"><i style="background:#f97316"></i>15%以上少ない</span><div>円の大きさは1日の乗降客数（2024年度、ない駅は2023年度）。</div>',
      tip: (p) => `<div class="n">${p.n}駅</div><div class="d">${p.o}　${p.l}</div><div class="v sm">1日 ${p.v.toLocaleString('ja-JP')}人</div><div class="d">${p.y}年度の乗降客数</div>` +
        (p.p2019 ? `<div class="d">2019年度 ${p.p2019.toLocaleString('ja-JP')}人（${p.v >= p.p2019 ? '+' : ''}${(100 * (p.v / p.p2019 - 1)).toFixed(1)}%）</div>` : '') +
        (p.p2014 ? `<div class="d">2014年度 ${p.p2014.toLocaleString('ja-JP')}人</div>` : '') + '<div class="d">出典：国土数値情報（駅別乗降客数）</div>' },
    railx: { g: 'life', name: '廃線跡', chip: '#a8a29e', line: true, src: 'rail_abandoned', attr: '廃線跡：' + ATTR_OSM, minzoom: 0,
      paint: { 'line-color': '#a8a29e', 'line-width': ['interpolate', ['linear'], ['zoom'], 5, 1.6, 10, 2.6, 14, 5], 'line-dasharray': [2, 1.2] }, label: 13,
      // 白地図では灰色の点線が背景に溶けるので、濃いオレンジの実線に白いフチを付けて目立たせる
      blankPaint: { 'line-color': '#c2410c', 'line-dasharray': null },
      casing: { width: ['interpolate', ['linear'], ['zoom'], 5, 3.6, 10, 5, 14, 8], blank: '#ffffff', dark: '#0b1220' },
      legend: '<span class="k"><i class="ln" style="background:#a8a29e"></i>廃線・休止線の跡（白地図では濃いオレンジの線）</span><div>OpenStreetMap に登録された廃線跡・使われていない線路（全国をすべて網羅してはいません）。バス路線の廃止は、全国のデータが見つからないため載せていません。</div>',
      tip: (p) => `<div class="n">${p.n || '廃線跡'}</div><div class="d">${{ abandoned: '廃線跡', disused: '使われていない線路（休止など）', razed: '廃線跡（線路などは撤去済み）' }[p.k] || '廃線跡'}</div><div class="d">出典：© OpenStreetMap contributors</div>` },
    shop: { g: 'life', name: 'お店', chip: '#fb923c', vec: 'shops', layer: 'sh', attr: 'お店：' + ATTR_OSM, minzoom: 11,
      paint: { 'circle-radius': rz(1.5, 4), 'circle-color': ['match', ['get', 'k'], 'c', '#fb923c', 's', '#4ade80', '#e879f9'], 'circle-stroke-color': '#0b1220', 'circle-stroke-width': 0.5 }, label: 15,
      legend: '<span class="k"><i style="background:#fb923c"></i>コンビニ</span><span class="k"><i style="background:#4ade80"></i>スーパー</span><span class="k"><i style="background:#e879f9"></i>ショッピングモール・百貨店</span><div>拡大（ズーム11以上）すると表示します。OpenStreetMap に登録されたお店で、すべてではありません。</div>',
      tip: (p) => `<div class="n">${p.n || p.b || 'お店'}</div><div class="d">${{ c: 'コンビニ', s: 'スーパー', m: 'ショッピングモール・百貨店' }[p.k]}</div><div class="d">出典：© OpenStreetMap contributors</div>` },
    // 道の駅：国交省の登録一覧（全駅）＋位置は OSM（scripts/michinoeki.py）。a=1 は OSM に無く市町村の中心のおおよその位置
    michi: { g: 'life', name: '道の駅', chip: '#84cc16', src: 'michinoeki', attr: '道の駅：国土交通省「道の駅」一覧・位置は' + ATTR_OSM, minzoom: 0,
      paint: { 'circle-radius': rz(2.5, 6), 'circle-color': ['case', ['has', 'a'], '#ffffff', '#84cc16'],
        'circle-stroke-color': ['case', ['has', 'a'], '#65a30d', '#0b1220'], 'circle-stroke-width': ['case', ['has', 'a'], 2, 1] }, label: 10,
      legend: '<span class="k"><i style="background:#84cc16"></i>道の駅</span><span class="k"><i style="background:#ffffff;box-shadow:inset 0 0 0 2px #65a30d"></i>位置がおおよそ（市町村の中心）</span><div>国土交通省の「道の駅」一覧（2026年9月4日時点の登録 1,234駅）をすべて載せています。位置は OpenStreetMap から。OpenStreetMap で見つからなかった72駅は、所在地の市町村の中心に置いたおおよその位置（白抜きの点）です。</div>',
      tip: (p) => `<div class="n">${p.n}</div><div class="d">${p.p}${p.m}${p.y ? '・' + p.y.replace(/^H/, '平成').replace(/^R/, '令和').replace('.', '年') + '月登録' : ''}</div>` +
        `<div class="d">出典：国土交通省「道の駅」一覧・${p.a ? '位置はおおよそ（市町村の中心）' : '位置：© OpenStreetMap contributors'}</div>` },
    onsen: { g: 'life', name: '温泉', chip: '#f472b6', src: 'onsen', attr: '温泉：' + ATTR_OSM, minzoom: 0,
      paint: { 'circle-radius': rz(2, 5.5), 'circle-color': '#f472b6', 'circle-stroke-color': '#0b1220', 'circle-stroke-width': 1 }, label: 11,
      tip: (p) => `<div class="n">${p.n || '温泉'}</div><div class="d">温泉・源泉</div><div class="d">出典：© OpenStreetMap contributors</div>` },
    // 温泉の源泉：産総研 GT-2「日本温泉・鉱泉分布図及び一覧（第2版）」4,536か所（1997年までのデータ: scripts/gensen.py）
    gensen: { g: 'life', name: '温泉の源泉', chip: '#ef4444', src: 'gensen', attr: GENSEN_ATTR, minzoom: 0,
      paint: { 'circle-radius': rz(['interpolate', ['linear'], ['sqrt', ['coalesce', ['get', 'q'], 0]], 0, 1.8, 100, 6.5], ['interpolate', ['linear'], ['sqrt', ['coalesce', ['get', 'q'], 0]], 0, 4, 100, 14]),
        'circle-color': ['case', ['!', ['has', 't']], '#94a3b8', ['step', ['get', 't'], '#60a5fa', 25, '#facc15', 34, '#fb923c', 42, '#ef4444']],
        'circle-opacity': 0.85, 'circle-stroke-color': '#0b1220', 'circle-stroke-width': 0.7 }, label: 10,
      legend: '<span class="k"><i style="background:#ef4444"></i>42℃以上（高温泉）</span><span class="k"><i style="background:#fb923c"></i>34〜42℃（温泉）</span><span class="k"><i style="background:#facc15"></i>25〜34℃（低温泉）</span><span class="k"><i style="background:#60a5fa"></i>25℃未満（冷鉱泉）</span><span class="k"><i style="background:#94a3b8"></i>温度不明</span><div>色は湧き出すお湯の温度（良い・悪いではありません）、円の大きさは湧出量。産業技術総合研究所 地質調査総合センターの「日本温泉・鉱泉分布図及び一覧（第2版）」の 4,536か所で、1997年までに集めたデータです（それ以降の新しい温泉は入っていません。市町村名も当時のもの）。源泉がいくつもある温泉地は代表的な源泉に湧出量の合計を書いています。位置は40万分の1の地図から読み取ったもので、数百m〜1kmほどずれることがあります。</div>',
      tip: (p) => `<div class="n">${p.n}</div><div class="d">温泉・鉱泉の源泉・${p.m}（1997年当時の市町村）</div>` +
        (p.t != null ? `<div class="v sm">${p.t}℃</div><div class="d">${p.t >= 42 ? '高温泉' : p.t >= 34 ? '温泉' : p.t >= 25 ? '低温泉' : '冷鉱泉（25℃未満）'}</div>` : '<div class="d">温度：不明</div>') +
        (p.q != null ? `<div class="d">湧出量 毎分 ${p.q.toLocaleString('ja-JP')}L</div>` : '') +
        (p.ph != null ? `<div class="d">pH ${p.ph}（${p.ph < 3 ? '強い酸性' : p.ph < 6 ? '酸性' : p.ph < 7.5 ? '中性' : p.ph < 8.5 ? '弱アルカリ性' : 'アルカリ性'}）</div>` : '') +
        (p.d != null ? `<div class="d">${p.d === 0 ? '自然に湧き出す源泉' : `掘った深さ ${p.d.toLocaleString('ja-JP')}m`}</div>` : '') +
        (p.s ? `<div class="d">泉質：${p.k ? p.k + '（' + p.s + '）' : p.s}</div>` : '') +
        '<div class="d">出典：産総研 地質調査総合センター「日本温泉・鉱泉分布図及び一覧（第2版）」（1997年までのデータ）</div>' },
    // マリオット系列のホテル（2026年12月時点の手作業の一覧＋OSMの位置: scripts/marriott.py）
    marriott: { g: 'life', name: 'マリオット系列ホテル', chip: '#e11d48', src: 'marriott', attr: 'マリオット系列ホテル：マリオット公式サイトなどの公開情報をもとに作成・位置は' + ATTR_OSM, minzoom: 0,
      layout: { 'circle-sort-key': ['match', ['get', 't'], 'L', 2, 'P', 1, 0] },
      paint: { 'circle-radius': rz(['match', ['get', 't'], 'L', 4.5, 'P', 3.8, 3], ['match', ['get', 't'], 'L', 10, 'P', 8.5, 7]),
        'circle-color': ['match', ['get', 't'], 'L', '#facc15', 'P', '#e11d48', '#60a5fa'],
        'circle-stroke-color': ['case', ['has', 'a'], '#f8fafc', '#0b1220'], 'circle-stroke-width': ['case', ['has', 'a'], 1.6, 1] }, label: 9,
      legend: '<span class="k"><i style="background:#facc15"></i>ラグジュアリー（リッツ・カールトン、JWマリオットなど）</span><span class="k"><i style="background:#e11d48"></i>プレミアム（マリオット、シェラトン、ウェスティンなど）</span><span class="k"><i style="background:#60a5fa"></i>セレクト（コートヤード、フェアフィールドなど）</span><span class="k"><i style="background:#60a5fa;box-shadow:0 0 0 2px #f8fafc"></i>位置がおおよそ</span><div>マリオット公式サイト（国内134軒と表示）や公開されているホテル一覧から、2026年12月時点の国内113軒を手作業でまとめた目安です（すべてではありません）。位置は OpenStreetMap から。OpenStreetMap に無い24軒は、隣の道の駅の位置か、所在地から決めたおおよその位置（白い輪）です。開業・ブランド変更で変わることがあります。</div>',
      tip: (p) => `<div class="n">${p.n}</div><div class="d">${MAR_B[p.b] || ''}・${{ L: 'ラグジュアリー', P: 'プレミアム', S: 'セレクト' }[p.t]}</div><div class="d">${p.ad}</div>` +
        `<div class="d">${p.a === 2 ? '位置は隣の道の駅・' : p.a ? '位置はおおよそ・' : '位置：© OpenStreetMap contributors・'}2026年12月時点、マリオット公式サイトなどの公開情報から</div>` },
    plant: { g: 'ind', name: '発電所', chip: '#fde047', src: 'power_plants', attr: '発電所：' + ATTR_OSM, minzoom: 0,
      paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 5, ['case', ['==', ['get', 's'], 'turbine'], 1.2, ['interpolate', ['linear'], ['coalesce', ['get', 'mw'], 2], 0, 1.8, 100, 4, 3000, 10]],
        12, ['case', ['==', ['get', 's'], 'turbine'], 3.5, ['interpolate', ['linear'], ['coalesce', ['get', 'mw'], 2], 0, 4, 100, 9, 3000, 22]]],
        'circle-color': ['match', ['get', 's'], 'solar', '#fde047', 'wind', '#67e8f9', 'turbine', '#67e8f9', 'hydro', '#3b82f6', 'nuclear', '#f43f5e', 'thermal', '#a8a29e', 'geo', '#fb923c', '#86efac'],
        'circle-stroke-color': '#0b1220', 'circle-stroke-width': 0.7 }, label: 12,
      legend: '<span class="k"><i style="background:#fde047"></i>太陽光（メガソーラー）</span><span class="k"><i style="background:#67e8f9"></i>風力（風車）</span><span class="k"><i style="background:#3b82f6"></i>水力</span><span class="k"><i style="background:#a8a29e"></i>火力</span><span class="k"><i style="background:#f43f5e"></i>原子力</span><span class="k"><i style="background:#fb923c"></i>地熱</span><span class="k"><i style="background:#86efac"></i>バイオマス</span><div>OpenStreetMap に登録された発電所（太陽光は1MW以上か1.5ha以上の目安）。円の大きさは出力。すべてではありません。</div>',
      tip: (p) => `<div class="n">${p.n || { turbine: '風車', solar: '太陽光発電所' }[p.s] || '発電所'}</div><div class="d">${{ solar: '太陽光', wind: '風力発電所', turbine: '風力（風車1基）', hydro: '水力', nuclear: '原子力', thermal: '火力', geo: '地熱', bio: 'バイオマス・廃棄物' }[p.s]}${p.mw ? `・${p.mw.toLocaleString('ja-JP')}MW` : p.ha ? `・約${p.ha}ha` : ''}</div>` +
        (p.o ? `<div class="d">${p.o}</div>` : '') + '<div class="d">出典：© OpenStreetMap contributors</div>' },
    grid: { g: 'ind', name: '送電線・変電所', chip: '#f59e0b', line: true, src: 'power_lines', attr: '送電線・変電所：' + ATTR_OSM, minzoom: 0,
      paint: { 'line-color': ['step', ['get', 'v'], '#fcd34d', 270, '#f59e0b', 500, '#ef4444'], 'line-width': ['interpolate', ['linear'], ['zoom'], 5, ['step', ['get', 'v'], 0.5, 270, 0.9, 500, 1.4], 12, ['step', ['get', 'v'], 1.5, 270, 2.5, 500, 3.5]] },
      legend: '<span class="k"><i class="ln" style="background:#ef4444"></i>500kV</span><span class="k"><i class="ln" style="background:#f59e0b"></i>275kV</span><span class="k"><i class="ln" style="background:#fcd34d"></i>154〜220kV</span><span class="k"><i style="background:#0b1220;box-shadow:0 0 0 2px #f59e0b"></i>変電所</span><div>OpenStreetMap に登録された 154kV 以上の送電線と変電所（すべてではありません）。</div>',
      tip: (p) => `<div class="n">${p.n || '送電線'}</div><div class="d">送電線 ${p.v}kV</div><div class="d">出典：© OpenStreetMap contributors</div>` },
    subst: { g: 'none', name: '変電所', src: 'substations', attr: '', minzoom: 6, with: 'grid',
      paint: { 'circle-radius': rz(1.8, 5), 'circle-color': '#0b1220', 'circle-stroke-color': '#f59e0b', 'circle-stroke-width': 1.6 }, label: 12,
      tip: (p) => `<div class="n">${p.n || '変電所'}</div><div class="d">変電所${p.v ? `（${p.v}kV）` : ''}</div>` + (p.o ? `<div class="d">${p.o}</div>` : '') + '<div class="d">出典：© OpenStreetMap contributors</div>' },
    parea: { g: 'ind', name: '電力の余裕', chip: '#4ade80', custom: true, legend: () => pareaLegend() },
    npp: { g: 'ind', name: '原発', chip: '#f43f5e', src: 'nuclear', attr: '原発の状態：資源エネルギー庁・原子力規制委員会・日本原子力産業協会・各社の公開情報をもとに作成', minzoom: 0,
      paint: { 'circle-radius': rz(['interpolate', ['linear'], ['get', 'mw'], 500, 3.2, 1400, 5.5], ['interpolate', ['linear'], ['get', 'mw'], 500, 9, 1400, 15]),
        'circle-color': ['case', ['has', 'c'], 'rgba(0,0,0,0)', ['==', ['get', 's'], 'run'], '#f43f5e', ['==', ['get', 's'], 'ok'], '#fb923c', ['==', ['get', 's'], 'rv'], '#facc15', '#64748b'],
        'circle-stroke-color': ['case', ['has', 'c'], ['match', ['get', 's'], 'rv', '#facc15', '#64748b'], '#0b1220'], 'circle-stroke-width': ['case', ['has', 'c'], 2.2, 1] }, label: 7,
      legend: () => nppLegend(),
      tip: (p) => `<div class="n">${p.n}</div><div class="d">${p.o}・${p.t}</div><div class="v sm">${(p.mw / 1000).toFixed(2)}GW（${p.mw.toLocaleString('ja-JP')}MW）</div>` +
        `<div class="d">${NPP_S[p.s]}${p.c ? '・建設中' : ''}</div>` + (p.m ? `<div class="d">${p.m}</div>` : '') +
        `<div class="d">${p.ad}・${p.a}エリア</div><div class="d">2026年11月時点の目安。資源エネルギー庁・原子力規制委員会・日本原子力産業協会などの公開情報から</div>` },
    semi: { g: 'ind', name: '半導体工場', chip: '#22d3ee', src: 'semis', attr: '半導体工場：各社の公開情報・報道をもとに作成', minzoom: 0,
      paint: { 'circle-radius': rz(4, 9),
        'circle-color': ['case', ['==', ['get', 's'], 'pl'], 'rgba(34,211,238,0.08)', ['==', ['get', 's'], 'x'], 'rgba(100,116,139,0.3)', ['==', ['get', 's'], 'uc'], '#fde047', ['==', ['get', 'k'], 'w'], '#a78bfa', '#22d3ee'],
        'circle-stroke-color': ['match', ['get', 's'], 'pl', '#22d3ee', 'x', '#64748b', '#0b1220'], 'circle-stroke-width': ['match', ['get', 's'], 'pl', 2, 'x', 1.5, 1.2] }, label: 8,
      legend: '<span class="k"><i style="background:#22d3ee"></i>半導体工場</span><span class="k"><i style="background:#a78bfa"></i>ウエハ・材料</span><span class="k"><i style="background:#fde047"></i>新設・増設の建設中</span><span class="k"><i style="background:transparent;box-shadow:0 0 0 2px #22d3ee"></i>計画</span><span class="k"><i style="background:#64748b"></i>中止・撤退</span><div>主な半導体工場（前工程）とウエハ工場、新設・増設中の工場、約60件を各社の公開情報・報道から手作業でまとめた2026年時点の目安。後工程や小さな工場、製造装置・材料の工場の多くは含みません。位置は市町村くらいの目安。物流倉庫やほかの工場の新設は、商用で使える全国のデータが見つからないため載せていません。</div>',
      tip: (p) => `<div class="n">${p.n}</div><div class="d">${p.o}</div><div class="d">${p.a}（位置は市町村くらいの目安）</div><div class="d">${{ op: '稼働中', uc: '建設・立ち上げ中', pl: '計画', x: '中止・撤退' }[p.s]}${p.x ? `・${p.x}` : ''}</div><div class="d">各社の公開情報・報道から</div>` },
    brew: { g: 'ind', name: 'ビール・酒の工場', chip: '#f59e0b', src: 'breweries', attr: 'ビール・酒の工場：' + ATTR_OSM + '・大手ビール工場は各社の公開情報をもとに作成', minzoom: 0,
      layout: { 'circle-sort-key': ['case', ['has', 'big'], 1, 0] },
      paint: { 'circle-radius': rz(['case', ['has', 'big'], 4.5, 2], ['case', ['has', 'big'], 11, 6]),
        'circle-color': ['match', ['get', 'k'], 'b', '#f59e0b', 's', '#e0f2fe', 'c', '#a3e635', 'w', '#b45309', 'v', '#c026d3', '#a8a29e'],
        'circle-stroke-color': ['case', ['has', 'big'], '#fde047', '#0b1220'], 'circle-stroke-width': ['case', ['has', 'big'], 2.5, 0.8] }, label: 6,
      labelText: ['step', ['zoom'], ['case', ['has', 'big'], ['get', 'n'], ''], 10, ['coalesce', ['get', 'n'], '']],
      legend: '<span class="k"><i style="background:#f59e0b;box-shadow:0 0 0 2px #fde047"></i>大手のビール工場</span><span class="k"><i style="background:#f59e0b"></i>クラフトビール</span><span class="k"><i style="background:#e0f2fe"></i>日本酒の酒蔵</span><span class="k"><i style="background:#a3e635"></i>焼酎・泡盛</span><span class="k"><i style="background:#b45309"></i>ウイスキー・ジンの蒸溜所</span><span class="k"><i style="background:#b45309;box-shadow:0 0 0 2px #fde047"></i>大手のウイスキー蒸溜所</span><span class="k"><i style="background:#c026d3"></i>ワイナリー・シードル</span><div>大手5社（アサヒ・キリン・サッポロ・サントリー・オリオン）のビール工場27か所と、大手のウイスキー蒸溜所6か所（山崎・白州・知多・余市・宮城峡・富士御殿場）は各社の公開情報から手作業でまとめた2026年12月時点の目安で、黄色い輪で示します（一部は位置が市町村くらいの目安）。ほかの酒蔵・醸造所・蒸溜所・ワイナリー約650件は OpenStreetMap に登録されたもので、全国の蔵のすべてではありません（日本酒の蔵だけでも全国に約1,100〜1,400あります）。種類は名前などから自動で分けた目安で、九州南部・沖縄の「〜酒造」は焼酎・泡盛としています。</div>',
      tip: (p) => `<div class="n">${p.n || ({ b: 'ビールの醸造所', s: '酒蔵', c: '焼酎・泡盛の蔵', w: '蒸溜所', v: 'ワイナリー' }[p.k])}</div>` +
        `<div class="d">${p.big ? (p.k === 'w' ? '大手のウイスキー蒸溜所' : '大手のビール工場') : { b: 'ビール・クラフトビール', s: '日本酒の酒蔵', c: '焼酎・泡盛', w: 'ウイスキー・ジンなどの蒸溜所', v: 'ワイナリー・シードル' }[p.k]}</div>` +
        (p.o ? `<div class="d">${p.o}</div>` : '') +
        (p.big ? `<div class="d">${p.a ? '位置は市町村くらいの目安・' : '位置：© OpenStreetMap contributors・'}2026年12月時点、各社の公開情報から</div>` : '<div class="d">出典：© OpenStreetMap contributors（種類は名前などからの目安）</div>') },
    stad: { g: 'sport', name: 'スタジアム', chip: '#fde047', src: 'stadiums', attr: 'スタジアム：' + ATTR_OSM + '・プロ野球・Jリーグの本拠地は各リーグの公開情報をもとに作成', minzoom: 0,
      layout: { 'circle-sort-key': ['case', ['has', 'pro'], 1, 0] },
      paint: { 'circle-radius': rz(['case', ['has', 'pro'], 4.5, 1.8], ['case', ['has', 'pro'], 11, 6]),
        'circle-color': ['match', ['get', 'k'], 'b', '#fb923c', 's', '#22c55e', 'a', '#38bdf8', '#a8a29e'],
        'circle-stroke-color': ['case', ['has', 'pro'], '#e11d48', '#0b1220'], 'circle-stroke-width': ['case', ['has', 'pro'], 2.5, 0.8] }, label: 6,
      labelText: ['step', ['zoom'], ['coalesce', ['get', 't'], ''], 10, ['coalesce', ['get', 'n'], '']],
      legend: '<span class="k"><i style="background:#fb923c;box-shadow:0 0 0 2px #e11d48"></i>プロ野球の本拠地</span><span class="k"><i style="background:#22c55e;box-shadow:0 0 0 2px #e11d48"></i>Jリーグの本拠地</span><span class="k"><i style="background:#fb923c"></i>野球場</span><span class="k"><i style="background:#22c55e"></i>サッカー・ラグビー場</span><span class="k"><i style="background:#38bdf8"></i>陸上競技場</span><span class="k"><i style="background:#a8a29e"></i>アリーナ・ドーム・競輪場など</span><div>観客席のあるスタジアムは OpenStreetMap から。プロ野球12球団（一軍）と Jリーグ 2026/27シーズンの60クラブの本拠地は、各リーグの公開情報から手作業でまとめた2026年12月時点の目安で、赤い輪で示します。名前は命名権の呼び名。</div>',
      tip: (p) => p.pro ? `<div class="n">${p.n}</div><div class="d">${p.t}</div><div class="d">${p.pro === 'NPB' ? 'プロ野球の本拠地' : `Jリーグ（${p.pro}）の本拠地`}・2026年12月時点</div><div class="d">位置：© OpenStreetMap contributors</div>`
        : `<div class="n">${p.n || 'スタジアム'}</div><div class="d">${{ b: '野球場', s: 'サッカー・ラグビー場', a: '陸上競技場', o: 'アリーナ・ドーム・競技場など' }[p.k]}</div><div class="d">出典：© OpenStreetMap contributors</div>` },
    field: { g: 'sport', name: '野球場・サッカー場', chip: '#fdba74', src: 'fields', attr: '野球場・サッカー場：' + ATTR_OSM, minzoom: 10,
      paint: { 'circle-radius': rz(1.5, 4.5), 'circle-color': ['match', ['get', 'k'], 'b', '#fdba74', '#86efac'], 'circle-stroke-color': '#0b1220', 'circle-stroke-width': 0.5 }, label: 14,
      legend: '<span class="k"><i style="background:#fdba74"></i>野球・ソフトボールのグラウンド</span><span class="k"><i style="background:#86efac"></i>サッカー・ラグビーのグラウンド</span><div>拡大（ズーム10以上）すると表示します。OpenStreetMap に登録された公園・学校・河川敷などのグラウンドで、すべてではありません。</div>',
      tip: (p) => `<div class="n">${p.n || (p.k === 'b' ? '野球場' : 'サッカー場')}</div><div class="d">${p.k === 'b' ? '野球・ソフトボールのグラウンド' : 'サッカー・ラグビーのグラウンド'}</div><div class="d">出典：© OpenStreetMap contributors</div>` },
    zone: { g: 'land', name: '用途地域', chip: '#fff176', fill: true, vec: 'zoning', layer: 'zoning', minzoom: 8, legendEl: 'zoneLegend',
      attr: '用途地域：国土交通省「国土数値情報（都市計画決定情報）」を加工して作成',
      paint: { 'fill-color': ['match', ['get', 'c'], ...ZONES.flatMap((z, i) => [i + 1, z.c]), '#94a3b8'],
        'fill-opacity': ['interpolate', ['linear'], ['zoom'], 8, 0.6, 13, 0.7, 16, 0.55], 'fill-outline-color': 'rgba(15,23,42,0.35)' },
      legend: () => ZONES.map((z) => `<span class="k"><i style="background:${z.c}"></i>${z.n}</span>`).join('') +
        '<div>拡大（ズーム8以上）すると表示します。都市計画で決められた13種類の用途地域（2022〜2024年時点、1,214市区町村）。色のないところは用途地域の指定がない場所（市街化調整区域・都市計画区域の外など）か、データのない市町村です。範囲はおおよそで、建築や不動産の手続きには使えません。正確な情報は各市区町村の都市計画の窓口で確認してください。指標を「白地図」にすると見やすくなります。</div>',
      tip: (p) => { const z = ZONES[p.c - 1] || { n: '用途地域', d: '' };
        return `<div class="n">${z.n}</div><div class="d">${z.d}</div>` + (p.f || p.b ? `<div class="d">容積率 ${p.f || '—'}%・建ぺい率 ${p.b || '—'}%</div>` : '') +
          '<div class="d">範囲はおおよそです（2022〜2024年時点）</div><div class="d">出典：国土数値情報（都市計画決定情報 2024年度）</div>'; },
      here: (ps) => { const p = ps[0], z = p && ZONES[p.c - 1]; return z && `用途地域：${z.n}${p.f || p.b ? `（容積率 ${p.f || '—'}%・建ぺい率 ${p.b || '—'}%）` : ''}`; } },
    // 立地適正化計画（国土数値情報 A55-24 都市計画決定情報の ritteki。データのある市町村だけ: scripts/build_yudo.py）
    yudo: { g: 'land', name: '居住誘導区域', chip: '#22c55e', fill: true, vec: 'yudo', layer: 'y', minzoom: 3, legendEl: 'zoneLegend', outline: ['match', ['get', 'k'], 1, '#15803d', '#c2410c'],
      attr: '立地適正化計画：国土交通省「国土数値情報（都市計画決定情報）」を加工して作成',
      paint: { 'fill-color': ['match', ['get', 'k'], 1, '#22c55e', '#f97316'], 'fill-opacity': ['interpolate', ['linear'], ['zoom'], 5, 0.6, 12, ['match', ['get', 'k'], 1, 0.28, 0.4]] },
      legend: () => '<span class="k"><i style="background:#22c55e"></i>居住誘導区域（人口を集めて住む場所として保つ区域）</span><span class="k"><i style="background:#f97316"></i>都市機能誘導区域（病院・お店・役所などを集める区域）</span>' +
        `<div>市町村の「立地適正化計画」で決めた区域（国土数値情報 2024年度、データのある${yudoCities ? yudoCities.size.toLocaleString('ja-JP') + '市町村' : '市町村'}だけ。計画を作った市町村のすべてではありません）。居住誘導区域の外では、将来、住宅の開発に届け出が要り、公共サービスも区域の中に集められていく方向です。区域はおおよそで、変更されることがあります。正確な区域は各市町村の都市計画の窓口で確認してください。</div>`,
      here: (ps, code) => {
        const ks = new Set(ps.map((p) => p.k));
        if (ks.has(1) && ks.has(2)) return '立地適正化：居住誘導区域・都市機能誘導区域の中';
        if (ks.size) return `立地適正化：${ks.has(1) ? '居住' : '都市機能'}誘導区域の中`;
        return yudoCities && code && [code, code.slice(0, 4) + '0', code.slice(0, 3) + '00'].some((c) => yudoCities.has(c)) ? '立地適正化：居住誘導区域の外' : null;
      } },
    // 開発計画（建設業DB: akashin0730/construction-db の物件データ。scripts/build_projects.py）: 誰が・どこで・何を建てるか
    kaihatsu: { g: 'land', name: '開発計画（建設業DB）', chip: '#e879f9', src: 'projects', minzoom: 0, legendEl: 'zoneLegend',
      attr: '開発計画：東京都・都内の区市（CC BY 4.0）、横浜市・千葉市の標識設置届、建設業の新聞の見出し・各社のプレスリリース（建設業DBで集めたもの）',
      layout: { 'circle-sort-key': ['case', ['has', 'g'], 0, 1] },
      paint: { 'circle-radius': rz(['case', ['has', 'g'], 2.5, 3.2], ['case', ['has', 'g'], 6, ['interpolate', ['linear'], ['coalesce', ['get', 'f'], 3], 3, 6, 30, 11]]),
        'circle-color': ['case', ['has', 'g'], 'rgba(0,0,0,0)', ['match', ['get', 'k'], 'r', '#e879f9', 'o', '#fbbf24', 'l', '#38bdf8', 'p', '#a3e635', '#cbd5e1']],
        'circle-stroke-color': ['case', ['has', 'g'], ['match', ['get', 'k'], 'r', '#e879f9', 'o', '#fbbf24', 'l', '#38bdf8', 'p', '#a3e635', '#cbd5e1'], '#0b1220'],
        'circle-stroke-width': ['case', ['has', 'g'], 2, 1] }, label: 13,
      labelText: ['coalesce', ['get', 'o'], ['get', 'c'], ''],
      legend: () => KH_KIND.map(([k, c, l]) => `<span class="k"><i style="background:${c}"></i>${l}</span>`).join('') +
        '<span class="k"><i style="background:transparent;box-shadow:inset 0 0 0 2px #e879f9"></i>位置は市区町村の中心（記事から）</span>' +
        '<div>建設業DBが毎日集めている建設物件のうち、位置の分かる約700件（2026年12月20日時点）。塗った点は東京都・都内の区市・横浜市・千葉市の「標識設置届」（中高層の建物の計画の届出）で、建物の場所です。円が大きいほど階数が多い。輪の点は建設業の新聞の見出しや各社のプレスリリースから読んだもので、位置は市区町村の中心のおおよそです。ズーム13以上で建築主（なければ施工）の名前が出ます。届出のない地域や記事にならない計画は入っていないので、競合のすべてではありません。</div>',
      tip: (p) => `<div class="n">${esc(p.n)}</div><div class="d">${esc(p.s || '')}${p.d ? `・${p.d.replace(/-/g, '/')}` : ''}${p.u ? `・${esc(p.u)}` : ''}</div>` +
        (p.f || p.a || p.h ? `<div class="d">${[p.f ? `${p.f}階` : '', p.a ? `延べ${Math.round(p.a).toLocaleString('ja-JP')}㎡` : '', p.h ? `${p.h}戸` : ''].filter(Boolean).join('・')}</div>` : '') +
        (p.o ? `<div class="d">建築主：${esc(p.o)}</div>` : '') + (p.ds ? `<div class="d">設計：${esc(p.ds)}</div>` : '') + (p.c ? `<div class="d">施工：${esc(p.c)}</div>` : '') +
        `<div class="d">${p.g ? '位置は市区町村の中心（おおよそ）・' : ''}出典：${esc(p.sn || '')}${p.url && /^https:\/\//.test(p.url) ? `（<a href="${esc(p.url)}" target="_blank" rel="noopener">元の記事・資料</a>）` : ''}</div>` },
    // 再開発の手がかり: 都市再生特別地区・高度利用地区・土地区画整理事業（同じく A55-24）
    saikai: { g: 'land', name: '再開発・区画整理', chip: '#f43f5e', fill: true, vec: 'toshikei', layer: 'a', minzoom: 3, legendEl: 'zoneLegend',
      attr: '再開発・区画整理：国土交通省「国土数値情報（都市計画決定情報）」を加工して作成',
      outline: ['match', ['get', 'k'], 1, '#be123c', 2, '#c2410c', '#7c3aed'],
      paint: { 'fill-color': ['match', ['get', 'k'], 1, '#f43f5e', 2, '#fb923c', '#a78bfa'], 'fill-opacity': ['interpolate', ['linear'], ['zoom'], 5, 0.7, 12, ['match', ['get', 'k'], 3, 0.2, 0.45]] },
      legend: '<span class="k"><i style="background:#f43f5e"></i>都市再生特別地区（大規模な再開発で、容積率などを特別に緩めた地区）</span><span class="k"><i style="background:#fb923c"></i>高度利用地区（市街地再開発事業などで高く使うと決めた地区）</span><span class="k"><i style="background:#a78bfa"></i>土地区画整理事業（道路・区画を作り直す事業。終わったものも含む）</span>' +
        '<div>都市計画で決めた地区（国土数値情報 2024年度、データのある市町村だけ。東京23区は中央区など一部の区だけ）。都市再生特別地区・高度利用地区は駅前の再開発ビルなど、これから・最近の大きな開発の手がかりです。土地区画整理事業は昔に終わったものも多く含みます。工事の時期や進み具合はデータにないので、各市町村の都市計画の窓口や事業の公表資料で確認してください。</div>',
      tip: (p) => `<div class="n">${p.n || ''}</div><div class="d">${{ 1: '都市再生特別地区', 2: '高度利用地区', 3: '土地区画整理事業' }[p.k]}・${p.c || ''}</div><div class="d">出典：国土数値情報（都市計画決定情報 2024年度）</div>`,
      here: (ps) => ps.length ? ps.map((p) => `${{ 1: '都市再生特別地区', 2: '高度利用地区', 3: '土地区画整理事業' }[p.k]}の中${p.n ? `（${p.n}）` : ''}`) : null },
    // 標高（地理院タイル「標高タイル」dem_png をブラウザで色分け: gsidem:// プロトコル）
    relief: { g: 'geo', name: '標高', chip: '#38bdf8', raster: 'gsidem://{z}/{x}/{y}', rmin: 5, rmax: 14, legendEl: 'geoLegend', opacity: 0.7,
      attr: '標高：国土地理院「地理院タイル（標高タイル）」を加工して作成',
      legend: () => ELEV_STEPS.map(([, c, l]) => `<span class="k"><i style="background:${c}"></i>${l}</span>`).join('') +
        '<div>国土地理院の標高タイル（5m・10m の数値標高モデル）を色分けしたもの。マウスを乗せると、その場所の標高（海面からの高さ）が出ます。川の近くの低い土地や海抜ゼロメートル地帯は、洪水・高潮の水がたまりやすい場所です。</div>' },
    // 地形分類（自然地形）: 国土地理院の GeoJSON タイルを、見えている範囲だけ読む（ensureLandform）
    lf: { g: 'geo', name: '地形分類', chip: '#ffaa00', custom: true, ensure: (on) => ensureLandform(on), legendEl: 'geoLegend', layerFill: true,
      legend: () => lfLegend(),
      here: (ps) => { const t = ps[0] && lfTable && lfTable[ps[0].i]; return t && [`地形：${t[0]}`, ...(t[3] ? [`<span class="sm">${t[3]}</span>`] : [])]; } },
    // 地質図：産総研「20万分の1日本シームレス地質図V2」の Web API タイル（政府標準利用規約2.0）。マウスの位置の地質は凡例 API（geolAt）
    geol: { g: 'geo', name: '地質図', chip: '#eab308', raster: 'https://gbank.gsj.jp/seamless/v2/api/1.2/tiles/{z}/{y}/{x}.png', rmin: 0, rmax: 13, legendEl: 'geoLegend', opacity: 0.6,
      attr: GEOL_ATTR,
      legend: '<div>岩石の種類と、できた時代で色分けした地質図（産総研「20万分の1日本シームレス地質図V2」）。マウスを乗せると、その場所の岩石とできた時代が出ます。ズーム10以上で地層の境界と断層の線も出ます。色の意味の一覧は <a href="https://gbank.gsj.jp/seamless/v2/legend/legend_level3.pdf" target="_blank" rel="noopener">凡例（PDF）</a>。</div>' },
    // フォッサマグナ：糸魚川−静岡構造線（西の境界）と、東の境界の2説（手作業の目安: scripts/fossa_magna.py）
    fossa: { g: 'geo', name: 'フォッサマグナ', chip: '#e11d48', line: true, src: 'fossa_w', minzoom: 0, legendEl: 'geoLegend', label: 6,
      attr: 'フォッサマグナの境界：一般に示される経路をもとに作成した目安',
      paint: { 'line-color': '#e11d48', 'line-width': ['interpolate', ['linear'], ['zoom'], 5, 2.5, 10, 4, 14, 6], 'line-opacity': 0.9 },
      casing: { width: ['interpolate', ['linear'], ['zoom'], 5, 4.5, 10, 6.5, 14, 9], blank: '#ffffff', dark: '#0b1220' },
      legend: '<span class="k"><i class="ln" style="background:#e11d48"></i>糸魚川−静岡構造線（西の境界）</span><span class="k"><i class="ln" style="background:repeating-linear-gradient(90deg,#e11d48 0 5px,transparent 5px 8px)"></i>東の境界の説（新発田−小出構造線・柏崎−千葉構造線）</span>' +
        '<div>フォッサマグナ（中央地溝帯）は、本州の真ん中を南北に横切る、新しい地層で埋まった大きな溝です。西の境界は糸魚川−静岡構造線ではっきりしていますが、東の境界は新しい地層や火山に覆われていて、はっきりしません（よく挙げられる2つの説を点線で示します）。線は一般に示される経路をなぞった数kmくらいの目安で、断層の正確な位置ではありません。実際の岩石は「地質図」を一緒に重ねると見られます。</div>',
      tip: (p) => `<div class="n">${p.n}</div><div class="d">位置は数kmくらいの目安</div>` },
    fossae: { g: 'none', with: 'fossa', name: 'フォッサマグナ（東）', line: true, src: 'fossa_e', minzoom: 0, label: 6,
      paint: { 'line-color': '#e11d48', 'line-width': ['interpolate', ['linear'], ['zoom'], 5, 2, 10, 3, 14, 5], 'line-opacity': 0.85, 'line-dasharray': [2, 1.5] },
      tip: (p) => `<div class="n">${p.n}</div><div class="d">東の境界ははっきりせず、説が分かれます。位置は数kmくらいの目安</div>` },
    // バス路線・バス停（国土数値情報 N07-22・P11-22、令和4年度、CC BY 4.0: scripts/build_bus.py）
    bus: { g: 'tr', name: 'バス', chip: '#22c55e', line: true, vec: 'bus', layer: 'r', minzoom: 10, legendEl: 'busLegend',
      attr: 'バス：国土交通省「国土数値情報（バスルート・バス停留所データ 2022年度）」を加工して作成',
      paint: { 'line-color': '#16a34a', 'line-width': ['interpolate', ['linear'], ['zoom'], 10, 1, 13, 2.2, 16, 3.5], 'line-opacity': 0.9 },
      legend: '<span class="k"><i class="ln" style="background:#22c55e"></i>バス路線</span><span class="k"><i style="background:#22c55e"></i>民間の路線バス</span><span class="k"><i style="background:#38bdf8"></i>公営バス</span><span class="k"><i style="background:#facc15"></i>コミュニティバス</span><span class="k"><i style="background:#f472b6"></i>デマンド・そのほか</span>' +
        '<div>路線はズーム10以上、バス停はズーム12以上で表示します。2022年度の国土数値情報で、その後の廃止・新設は入っていません。バス停の円が大きいほど、通る系統が多い停留所です（1日の本数はデータにありません）。</div>',
      tip: (p) => `<div class="n">バス路線</div><div class="d">${p.o || ''}</div><div class="d">出典：国土数値情報（バスルート 2022年度）</div>` },
    busstop: { g: 'none', with: 'bus', name: 'バス停', vec: 'bus', layer: 's', minzoom: 12, label: 15,
      paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 12, ['interpolate', ['linear'], ['get', 'c'], 1, 1.5, 10, 3.5], 16, ['interpolate', ['linear'], ['get', 'c'], 1, 4, 10, 9]],
        'circle-color': ['match', ['get', 't'], 1, '#22c55e', 2, '#38bdf8', 3, '#facc15', '#f472b6'], 'circle-stroke-color': '#0b1220', 'circle-stroke-width': 1 },
      tip: (p) => `<div class="n">${p.n}（バス停）</div><div class="d">${{ 1: '民間の路線バス', 2: '公営バス', 3: 'コミュニティバス', 4: 'デマンドバス' }[p.t] || 'バス'}・${p.o}</div>` +
        (p.r ? `<div class="d">系統 ${p.c}：${p.r}${p.c > 6 ? ' など' : ''}</div>` : '') + '<div class="d">出典：国土数値情報（バス停留所 2022年度）</div>' },
  };
  // 開発計画の分類（scripts/build_projects.py の k）
  const KH_KIND = [['r', '#e879f9', '住宅・マンション'], ['o', '#fbbf24', '事務所・お店・ホテル'], ['l', '#38bdf8', '物流・工場・データセンター'], ['p', '#a3e635', '学校・役所など公共'], ['x', '#cbd5e1', 'そのほか・不明']];
  // ---- 立地適正化: データのある市町村（区域の外にいることを言えるのはこの市町村だけ）
  let yudoCities = null;
  PTS.yudo.onload = () => fetch(`data/yudo_cities.json?v=${DATA_V}`).then((r) => r.json()).then((a) => { yudoCities = new Set(a); ensurePts(); });

  // ---- 標高: 地理院タイル「標高タイル」(dem_png, z0–14) を読んで、自分の色で塗る。マウスの位置の標高も同じタイルから読む
  // dem_png の値: x = R·2^16 + G·2^8 + B、x < 2^23 なら x·0.01m、x = 2^23 はデータなし（海など）、x > 2^23 なら (x − 2^24)·0.01m
  const ELEV_STEPS = [[-1e9, '#1e3a8a', '0m未満'], [0, '#2563eb', '0〜2m'], [2, '#38bdf8', '2〜5m'], [5, '#5eead4', '5〜10m'], [10, '#86efac', '10〜20m'],
    [20, '#d9f99d', '20〜50m'], [50, '#fde68a', '50〜100m'], [100, '#fbbf24', '100〜200m'], [200, '#f97316', '200〜500m'], [500, '#c2410c', '500〜1000m'], [1000, '#7c2d12', '1000m以上']];
  const ELEV_RGB = ELEV_STEPS.map(([v, c]) => [v, [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16))]);
  const demCache = new Map(), demDone = new Map();
  function demTile(z, x, y) {
    const key = `${z}/${x}/${y}`;
    if (!demCache.has(key)) {
      if (demCache.size > 400) { const old = demCache.keys().next().value; demCache.delete(old); demDone.delete(old); }
      demCache.set(key, fetch(`https://cyberjapandata.gsi.go.jp/xyz/dem_png/${key}.png`).then((r) => (r.ok ? r.blob() : null)).then((b) => (b ? createImageBitmap(b) : null)).then((img) => {
        if (!img) return null;
        const ctx = new OffscreenCanvas(256, 256).getContext('2d', { willReadFrequently: true });
        ctx.drawImage(img, 0, 0);
        const d = ctx.getImageData(0, 0, 256, 256).data, h = new Float32Array(65536);
        for (let i = 0; i < 65536; i++) {
          const v = d[i * 4] * 65536 + d[i * 4 + 1] * 256 + d[i * 4 + 2];
          h[i] = v === 8388608 ? NaN : (v < 8388608 ? v : v - 16777216) * 0.01;
        }
        return h;
      }).catch(() => null).then((h) => { demDone.set(key, h); return h; }));
    }
    return demCache.get(key);
  }
  maplibregl.addProtocol('gsidem', async (params) => {
    const [z, x, y] = params.url.slice('gsidem://'.length).split('/').map(Number);
    const h = await demTile(z, x, y);
    const c = new OffscreenCanvas(256, 256), ctx = c.getContext('2d'), im = ctx.createImageData(256, 256);
    if (h) for (let i = 0; i < 65536; i++) {
      const v = h[i];
      if (Number.isNaN(v)) continue;
      let col = ELEV_RGB[0][1];
      for (const [s, rgb] of ELEV_RGB) { if (v >= s) col = rgb; else break; }
      im.data[i * 4] = col[0]; im.data[i * 4 + 1] = col[1]; im.data[i * 4 + 2] = col[2]; im.data[i * 4 + 3] = 255;
    }
    ctx.putImageData(im, 0, 0);
    return { data: await (await c.convertToBlob({ type: 'image/png' })).arrayBuffer() };
  });
  // マウスの位置の標高（z14 のタイル。まだ読んでいなければ読み始めて undefined を返す）
  function elevAt(ll) {
    const z = 14, n = 2 ** z, x = (ll.lng + 180) / 360 * n;
    const s = Math.sin(ll.lat * Math.PI / 180), y = (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n;
    const key = `${z}/${Math.floor(x)}/${Math.floor(y)}`;
    if (!demDone.has(key)) {
      demTile(z, Math.floor(x), Math.floor(y)).then(() => { const el = document.getElementById('elevLine'); if (el && el.dataset.k === key) el.textContent = elevText(elevAt(ll)); });
      return { key };
    }
    const h = demDone.get(key);
    return { key, v: h ? h[Math.floor((y % 1) * 256) * 256 + Math.floor((x % 1) * 256)] : NaN };
  }
  const elevText = (r) => r.v === undefined ? '標高：読み込み中…' : Number.isNaN(r.v) ? '標高：データなし（海・湖など）' : `標高：約${r.v < 10 ? r.v.toFixed(1) : Math.round(r.v)}m`;

  // ---- 地質図: マウスの位置の地質（シームレス地質図V2 凡例 API、緯度経度を約100mに丸めてキャッシュ・少し待ってから問い合わせ）
  const geolCache = new Map();
  let geolTimer = null;
  function geolAt(ll) {
    const key = `${ll.lat.toFixed(3)},${ll.lng.toFixed(3)}`;
    if (geolCache.has(key)) return { key, v: geolCache.get(key) };
    clearTimeout(geolTimer);
    geolTimer = setTimeout(() => {
      fetch(`https://gbank.gsj.jp/seamless/v2/api/1.2/legend.json?point=${key}`).then((r) => r.json()).then((j) => {
        geolCache.set(key, j && j.symbol ? j : null);
        const el = document.getElementById('geolLine');
        if (el && el.dataset.k === key) el.innerHTML = geolText({ v: geolCache.get(key) });
      }).catch(() => {});
    }, 250);
    return { key };
  }
  const geolText = (r) => r.v === undefined ? '地質：読み込み中…' : !r.v ? '地質：データなし（海など）' :
    `地質：${r.v.lithology_ja}（${r.v.group_ja}）<br><span class="sm">できた時代：${r.v.formationAge_ja}</span>`;

  // ---- 地形分類（自然地形）: 国土地理院「地形分類」ベクトルタイル提供実験の GeoJSON タイル（z5–16、地理院コンテンツ利用規約）
  // 見えている範囲のタイルだけを読み、1つの GeoJSON ソースにまとめる。z14 の「詳細版」がない場所は z13 の「地域版」を使う
  // 名前・色・成り立ち・災害リスクの説明は data/landform.json（国土地理院の style.js から作成）
  let lfTable = null, lfCode = null, lfSeq = 0;
  const lfTiles = new Map();
  const LF_MINZOOM = 8;
  function lfTile(z, x, y) {
    const key = `${z}/${x}/${y}`;
    if (!lfTiles.has(key)) {
      if (lfTiles.size > 200) lfTiles.delete(lfTiles.keys().next().value);
      lfTiles.set(key, fetch(`https://cyberjapandata.gsi.go.jp/xyz/experimental_landformclassification1/${key}.geojson`)
        .then((r) => (r.ok ? r.json() : null)).catch(() => null).then((j) => {
          const fs = j ? j.features.filter((f) => f.geometry && lfCode.has(+f.properties.code)) : [];
          if (!fs.length && z >= 14) return lfTile(13, x >> 1, y >> 1).then((p) => ({ ...p, parent: `13/${x >> 1}/${y >> 1}` }));
          for (const f of fs) { const i = lfCode.get(+f.properties.code); f.properties = { i, col: lfTable[i][1] }; }
          return { fs };
        }));
    }
    return lfTiles.get(key);
  }
  function updLandform() {
    if (!lfTable || !state.infra.includes('lf') || !map.getSource('lf')) return;
    const zoom = map.getZoom();
    if (zoom < LF_MINZOOM) { map.getSource('lf').setData({ type: 'FeatureCollection', features: [] }); return; }
    const z = Math.min(14, Math.floor(zoom)), n = 2 ** z, b = map.getBounds();
    const tx = (lng) => Math.floor((lng + 180) / 360 * n);
    const ty = (lat) => { const s = Math.sin(lat * Math.PI / 180); return Math.floor((0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n); };
    const keys = [];
    for (let x = tx(b.getWest()); x <= tx(b.getEast()); x++) for (let y = ty(b.getNorth()); y <= ty(b.getSouth()); y++) keys.push([x, y]);
    if (keys.length > 40) return;
    const seq = ++lfSeq;
    Promise.all(keys.map(([x, y]) => lfTile(z, x, y))).then((rs) => {
      if (seq !== lfSeq) return;
      const seen = new Set(), feats = [];
      for (const r of rs) { if (r.parent) { if (seen.has(r.parent)) continue; seen.add(r.parent); } feats.push(...r.fs); }
      map.getSource('lf').setData({ type: 'FeatureCollection', features: feats });
    });
  }
  function ensureLandform(on) {
    if (on && !map.getSource('lf')) {
      map.addSource('lf', { type: 'geojson', data: { type: 'FeatureCollection', features: [] }, attribution: '地形分類：国土地理院「地形分類（自然地形）」ベクトルタイル' });
      map.addLayer({ id: 'lf-pt', type: 'fill', source: 'lf', paint: { 'fill-color': ['get', 'col'], 'fill-opacity': 0.6 } }, map.getLayer('relief-pt') ? 'relief-pt' : 'muni-hover');
      fetch(`data/landform.json?v=${DATA_V}`).then((r) => r.json()).then((j) => {
        lfTable = j.t; lfCode = new Map();
        j.t.forEach((t, i) => t[4].forEach((c) => lfCode.set(c, i)));
        updLandform(); ensurePts();
      });
      map.on('moveend', updLandform);
    }
    if (map.getLayer('lf-pt')) map.setLayoutProperty('lf-pt', 'visibility', on ? 'visible' : 'none');
    if (on) updLandform();
  }
  // 凡例は、住まい選びでよく見るものだけ（ほかはマウスを乗せると名前が出る）
  const LF_LEGEND = ['台地･段丘', '山地斜面等', '扇状地', '自然堤防', '氾濫平野・海岸平野', '後背低地･湿地', '旧河道', '凹地・浅い谷', '砂州・砂丘', '盛土地･埋立地', '切土地', '干拓地', '崖･段丘崖', '地すべり地形', '低地'];
  function lfLegend() {
    const items = lfTable ? LF_LEGEND.map((n) => lfTable.find((t) => t[0] === n)).filter(Boolean).map((t) => `<span class="k"><i style="background:${t[1]}"></i>${t[0]}</span>`).join('') : '';
    return items + `<div>ズーム${LF_MINZOOM}以上で表示します。国土地理院の地形分類（自然地形）で、拡大すると主な平野では細かい分類（詳細版）になります。マウスを乗せると、その地形の災害のリスクの説明が出ます。台地・段丘は地盤が良く水害に強い一方、旧河道・後背低地・盛土地・埋立地などは浸水や地震の揺れ・液状化に注意が必要な土地です。調べた時点の地形で、細かな造成は反映されていないことがあります。</div>`;
  }

  // ---- 原発: 状態ごとの合計と「再稼働したら」（止まっている既設の炉をすべて動かした場合の独自試算、稼働率80%）
  const NPP_S = { run: '再稼働済み（稼働中）', ok: '審査に合格・まだ動いていない', rv: '審査中', na: '審査の申請をしていない' };
  const NPP_AREAS = ['北海道', '東北', '東京', '中部', '北陸', '関西', '中国', '四国', '九州'];
  let nppData = null, nppRestart = false;
  let nppLoading = false;
  function loadNpp() {
    if (nppData || nppLoading) return;
    nppLoading = true;
    fetch(`data/nuclear.geojson?v=${DATA_V}`).then((r) => r.json()).then((j) => { nppData = j.features.map((f) => f.properties); ensurePts(); });
  }
  function nppLegend() {
    const sw = (c, ring) => `<i style="background:${ring ? 'transparent' : c};${ring ? `box-shadow:0 0 0 2px ${c}` : ''}"></i>`;
    let h = `<span class="k">${sw('#f43f5e')}稼働中</span><span class="k">${sw('#fb923c')}合格・未稼働</span><span class="k">${sw('#facc15')}審査中</span><span class="k">${sw('#64748b')}未申請</span><span class="k">${sw('#facc15', 1)}建設中</span>`;
    if (!nppData) {
      loadNpp();
      return h;
    }
    const gw = (a) => (a.reduce((t, p) => t + p.mw, 0) / 1000);
    const f1 = (x) => x.toFixed(1);
    const run = nppData.filter((p) => p.s === 'run'), stop = nppData.filter((p) => p.s !== 'run' && !p.c), cons = nppData.filter((p) => p.c);
    const twh = (g) => Math.round(g * 8760 * 0.8 / 100); // 億kWh
    h += `<div>円の大きさは出力。廃炉が決まった24基は含みません。国・各社の発表と報道をもとに手作業でまとめた2026年11月時点の目安で、正確性は保証しません。最新の状況は各電力会社・原子力規制委員会の発表を確認してください。</div>` +
      `<div>稼働中 <b>${run.length}基 ${f1(gw(run))}GW</b>・止まっている既設 <b>${stop.length}基 ${f1(gw(stop))}GW</b>・建設中 ${cons.length}基 ${f1(gw(cons))}GW</div>` +
      `<button type="button" class="npp-btn" aria-pressed="${nppRestart}">再稼働したら</button>`;
    if (nppRestart) {
      const rows = NPP_AREAS.map((a) => {
        const r = gw(run.filter((p) => p.a === a)), x = gw(stop.filter((p) => p.a === a));
        return r || x ? `<tr><td>${a}</td><td>${f1(r)}</td><td>+${f1(x)}</td><td>${f1(r + x)}</td></tr>` : '';
      }).join('');
      const g0 = gw(run), g1 = gw(stop);
      h += `<div>止まっている既設の${stop.length}基がすべて動くと、原発は <b>${f1(g0)}GW → ${f1(g0 + g1)}GW</b>。` +
        `年間の発電量は稼働率80%で 約${twh(g0).toLocaleString('ja-JP')}億kWh → 約${twh(g0 + g1).toLocaleString('ja-JP')}億kWh（日本の年間発電量 約1兆kWh の ${Math.round(twh(g0) / 100)}% → ${Math.round(twh(g0 + g1) / 100)}%）。仮定を置いた独自試算で、国や電力会社の見通しではありません。</div>` +
        `<table class="npp-t"><tr><th>エリア</th><th>稼働中GW</th><th>再稼働</th><th>合計</th></tr>${rows}</table>`;
    }
    return h;
  }
  document.addEventListener('click', (e) => {
    if (!e.target.closest || !e.target.closest('.npp-btn')) return;
    nppRestart = !nppRestart;
    if (map.getLayer('npp-pt')) map.setPaintProperty('npp-pt', 'circle-color', nppRestart
      ? ['case', ['has', 'c'], 'rgba(0,0,0,0)', ['==', ['get', 's'], 'run'], '#f43f5e', 'rgba(244,63,94,0.55)']
      : PTS.npp.paint['circle-color']);
    if (map.getLayer('npp-pt')) map.setPaintProperty('npp-pt', 'circle-stroke-color', nppRestart
      ? ['case', ['has', 'c'], ['match', ['get', 's'], 'rv', '#facc15', '#64748b'], ['==', ['get', 's'], 'run'], '#0b1220', '#ffffff']
      : PTS.npp.paint['circle-stroke-color']);
    ensurePts();
  });
  // ---- 電力の余裕: 電力広域的運営推進機関（OCCTO）「電力需給検証報告書」(2026年5月) の 2026年度夏季見通し、8月前半・最小予備率時（夕方）
  // 供給力・需要は送電端の万kW、予備率は連系線で均平化したあとの値。市区町村をエリアに割り当てて塗る（県境と違うところは主なものだけ）
  const PAREA = {
    北海道: { s: 506, d: 470, r: 7.7, c: [142.8, 43.4] }, 東北: { s: 1477, d: 1372, r: 7.7, c: [140.9, 39.3] }, 東京: { s: 6012, d: 5809, r: 3.5, c: [139.6, 35.9] },
    中部: { s: 2616, d: 2415, r: 8.3, c: [137.4, 35.4] }, 北陸: { s: 527, d: 487, r: 8.3, c: [136.75, 36.75] }, 関西: { s: 3013, d: 2782, r: 8.3, c: [135.55, 34.75] },
    中国: { s: 1149, d: 1039, r: 10.6, c: [132.6, 34.85] }, 四国: { s: 550, d: 480, r: 14.6, c: [133.4, 33.65] }, 九州: { s: 1827, d: 1652, r: 10.6, c: [130.9, 32.6] }, 沖縄: { s: 203, d: 182, r: 12.0, c: [127.95, 26.4] },
  };
  const PREF_AREA = ['', '北海道', '東北', '東北', '東北', '東北', '東北', '東北', '東京', '東京', '東京', '東京', '東京', '東京', '東京', '東北', '北陸', '北陸', '北陸', '東京', '中部',
    '中部', '中部', '中部', '中部', '関西', '関西', '関西', '関西', '関西', '関西', '中国', '中国', '中国', '中国', '中国', '四国', '四国', '四国', '四国', '九州', '九州', '九州', '九州', '九州', '九州', '九州', '沖縄'];
  // 県と違うエリアの市町村: 静岡の富士川より東は東京、福井の嶺南（敦賀を除く）と三重の南牟婁・熊野は関西
  const AREA_EXC = { 東京: ['22203', '22205', '22206', '22207', '22208', '22210', '22215', '22219', '22220', '22222', '22225', '22301', '22302', '22304', '22305', '22306', '22325', '22341', '22342', '22344'],
    関西: ['18204', '18442', '18481', '18483', '18501', '24212', '24561', '24562'] };
  const NPP_NET = 0.96 * 0.974; // 発電端→送電端（所内率4%の目安）と計画外停止率2.6%（OCCTOと同じ）
  function pareaRows() {
    const add = {};
    if (nppRestart && nppData) for (const p of nppData) if (p.s !== 'run' && !p.c) add[p.a] = (add[p.a] || 0) + p.mw / 10 * NPP_NET;
    return Object.entries(PAREA).map(([a, v]) => { const x = add[a] || 0; return { a, ...v, x, r0: v.r, r: v.r + 100 * x / v.d }; });
  }
  const rColor = (r) => r < 3 ? '#ef4444' : r < 5 ? '#f97316' : r < 8 ? '#facc15' : r < 12 ? '#86efac' : '#22c55e';
  let pareaLoaded = false;
  function ensurePArea(on) {
    if (on) loadNpp();
    if (on && !pareaLoaded) {
      map.addSource('parea-lb', { type: 'geojson', data: { type: 'FeatureCollection', features: [] },
        attribution: '電力の余裕：電力広域的運営推進機関「電力需給検証報告書」（2026年5月）をもとに作成・再稼働の場合は独自試算' });
      map.addLayer({ id: 'parea-fill', type: 'fill', source: 'muni', 'source-layer': 'muni', paint: { 'fill-color': '#000', 'fill-opacity': 0.5 } }, 'muni-hover');
      map.addLayer({ id: 'parea-label', type: 'symbol', source: 'parea-lb',
        layout: { 'text-field': ['get', 't'], 'text-font': ['NotoSansJP-Regular'], 'text-size': ['interpolate', ['linear'], ['zoom'], 4, 11, 8, 15], 'text-allow-overlap': true },
        paint: { 'text-color': '#f8fafc', 'text-halo-color': '#0b1220', 'text-halo-width': 1.6 } });
      pareaLoaded = true;
    }
    if (!pareaLoaded) return;
    const rows = pareaRows();
    const byArea = Object.fromEntries(rows.map((r) => [r.a, rColor(r.r)]));
    const exc = [];
    for (const [a, codes] of Object.entries(AREA_EXC)) exc.push(['in', ['get', 'code'], ['literal', codes]], byArea[a]);
    const pref = ['match', ['to-number', ['slice', ['to-string', ['get', 'code']], 0, 2]]];
    PREF_AREA.forEach((a, i) => { if (a) pref.push(i, byArea[a]); });
    pref.push('rgba(0,0,0,0)');
    map.setPaintProperty('parea-fill', 'fill-color', ['case', ...exc, pref]);
    map.getSource('parea-lb').setData({ type: 'FeatureCollection', features: rows.map((r) => ({ type: 'Feature', geometry: { type: 'Point', coordinates: r.c },
      properties: { t: `${r.a}\n予備率 ${r.r0.toFixed(1)}%${r.x ? ` → ${r.r.toFixed(1)}%` : ''}` } })) });
    for (const id of ['parea-fill', 'parea-label']) map.setLayoutProperty(id, 'visibility', on ? 'visible' : 'none');
    if (on) map.moveLayer('parea-label');
  }
  function pareaLegend() {
    const sw = (c) => `<i style="background:${c};border-radius:2px"></i>`;
    const rows = pareaRows();
    const f0 = (x) => Math.round(x).toLocaleString('ja-JP');
    return `<span class="k">${sw('#ef4444')}3%未満</span><span class="k">${sw('#f97316')}3〜5%</span><span class="k">${sw('#facc15')}5〜8%</span><span class="k">${sw('#86efac')}8〜12%</span><span class="k">${sw('#22c55e')}12%以上</span>` +
      '<div>2026年夏（8月前半）の夕方、太陽光が減って一番きつい時間の「供給予備率」（需要に対する供給力の余裕）。3%を下回ると需給ひっ迫のおそれ。近くのエリアどうしは連系線で融通するので同じ値になります（電力広域的運営推進機関の見通し）。市区町村をエリアに割り当てた塗り分けは目安です。</div>' +
      `<button type="button" class="npp-btn" aria-pressed="${nppRestart}">止まっている原発が再稼働したら</button>` +
      (nppRestart ? '<div>止まっている既設の原発（建設中を除く）がすべて動いた場合、その出力を各エリアの供給力に足した独自試算です。エリア間の融通はし直していません。</div>' : '') +
      `<table class="npp-t"><tr><th>エリア</th><th>供給力</th><th>需要</th><th>予備率</th>${nppRestart ? '<th>再稼働</th>' : ''}</tr>` +
      rows.map((r) => `<tr><td>${r.a}</td><td>${f0(r.s)}${r.x ? `+${f0(r.x)}` : ""}</td><td>${f0(r.d)}</td><td>${r.r0.toFixed(1)}%</td>${nppRestart ? `<td>${r.x ? r.r.toFixed(1) + '%' : '—'}</td>` : ''}</tr>`).join('') +
      '</table><div>単位は万kW（送電端）。</div>';
  }
  const ptsLoaded = new Set();
  function ensurePts() {
    for (const [k, o] of Object.entries(PTS)) {
      if (o.custom) { (o.ensure || ensurePArea)(state.infra.includes(k)); continue; }
      const on = state.infra.includes(k);
      const on2 = o.with ? state.infra.includes(o.with) : on;
      if (on2 && !ptsLoaded.has(k)) {
        if (o.onload) o.onload();
        if (o.raster) {
          map.addSource(k, { type: 'raster', tiles: [o.raster], tileSize: 256, minzoom: o.rmin, maxzoom: o.rmax, attribution: o.attr });
          // ほかの面・線の重ね（用途地域・学区など）より下に置く
          const below = map.getStyle().layers.map((l) => l.id).find((id) => id === 'lf-pt' || /-(pt|ol)$/.test(id) && PTS[id.slice(0, -3)] && (PTS[id.slice(0, -3)].fill || PTS[id.slice(0, -3)].line)) || 'muni-hover';
          map.addLayer({ id: k + '-pt', type: 'raster', source: k, paint: { 'raster-opacity': o.opacity || 0.75 } }, below);
          ptsLoaded.add(k);
          continue;
        }
        if (o.vec) map.addSource(k, { type: 'vector', url: tiles(o.vec), ...(o.attr ? { attribution: o.attr } : {}) });
        else map.addSource(k, { type: 'geojson', data: o.url || `data/${o.src}.geojson?v=${DATA_V}`, ...(o.attr ? { attribution: o.attr } : {}) });
        const sl = o.vec ? { 'source-layer': o.layer } : {};
        if (o.outline) map.addLayer({ id: k + '-ol', type: 'line', source: k, ...sl, minzoom: o.minzoom || 0,
          paint: { 'line-color': o.outline, 'line-width': ['interpolate', ['linear'], ['zoom'], 9, 0.6, 14, 1.8], 'line-opacity': 0.9 } }, 'muni-hover');
        if (o.fill) map.addLayer({ id: k + '-pt', type: 'fill', source: k, ...sl, minzoom: o.minzoom || 0, paint: o.paint }, o.outline ? k + '-ol' : 'muni-hover');
        else if (o.line) {
          // casing: 線の下に背景色のフチを敷いて、地図の線と見分けやすくする
          if (o.casing) map.addLayer({ id: k + '-cs', type: 'line', source: k, ...sl, minzoom: o.minzoom || 0, layout: { 'line-cap': 'round', 'line-join': 'round' },
            paint: { 'line-color': o.casing.dark, 'line-width': o.casing.width, 'line-opacity': 0.9 } }, 'muni-hover');
          map.addLayer({ id: k + '-pt', type: 'line', source: k, ...sl, minzoom: o.minzoom || 0, paint: o.paint, ...(o.layout ? { layout: o.layout } : {}) }, 'muni-hover');
        }
        else map.addLayer({ id: k + '-pt', type: 'circle', source: k, ...sl, minzoom: o.minzoom || 0, paint: o.paint, ...(o.layout ? { layout: o.layout } : {}) });
        if (o.label != null) map.addLayer({ id: k + '-label', type: 'symbol', source: k, ...(o.labelLayer ? { 'source-layer': o.labelLayer } : sl), minzoom: o.label,
          layout: { 'text-field': o.labelText || ['get', 'n'], 'text-font': ['NotoSansJP-Regular'], 'text-size': 11, 'text-offset': [0, 1.1], 'text-anchor': 'top', 'text-optional': true, ...(o.line ? { 'symbol-placement': 'line' } : {}) },
          paint: { 'text-color': '#f8fafc', 'text-halo-color': '#0b1220', 'text-halo-width': 1.2 } });
        ptsLoaded.add(k);
      }
      if (!ptsLoaded.has(k)) continue;
      for (const id of [k + '-cs', k + '-pt', k + '-ol', k + '-label']) {
        if (!map.getLayer(id)) continue;
        map.setLayoutProperty(id, 'visibility', on2 ? 'visible' : 'none');
        if (on2 && !o.line && !o.fill && !o.raster) map.moveLayer(id);
      }
      if (o.blankPaint && map.getLayer(k + '-pt')) {
        for (const [prop, v] of Object.entries(o.blankPaint)) map.setPaintProperty(k + '-pt', prop, isBlank() ? v : o.paint[prop]);
      }
      if (o.casing && map.getLayer(k + '-cs')) map.setPaintProperty(k + '-cs', 'line-color', isBlank() ? o.casing.blank : o.casing.dark);
      if (map.getLayer(k + '-label')) {
        map.setPaintProperty(k + '-label', 'text-color', isBlank() ? '#0f172a' : '#f8fafc');
        map.setPaintProperty(k + '-label', 'text-halo-color', isBlank() ? '#ffffff' : '#0b1220');
      }
    }
    // 凡例: legendEl があるもの（用途地域）はそのボタンの行の下に、ほかは ptsLegend にまとめる
    const byEl = {};
    for (const [k, o] of Object.entries(PTS)) if (o.legendEl) {
      byEl[o.legendEl] = byEl[o.legendEl] || [];
      if (state.infra.includes(k)) byEl[o.legendEl].push(`<div class="pl"><b>${o.name}</b> ${typeof o.legend === 'function' ? o.legend() : o.legend}</div>`);
    }
    for (const [id, hs] of Object.entries(byEl)) { $(id).hidden = !hs.length; $(id).innerHTML = hs.join(''); }
    const leg = Object.entries(PTS).filter(([k, o]) => state.infra.includes(k) && o.legend && !o.legendEl);
    $('ptsLegend').hidden = !leg.length;
    $('ptsLegend').innerHTML = leg.map(([k, o]) => `<div class="pl"><b>${o.name}</b> ${typeof o.legend === 'function' ? o.legend() : o.legend}</div>`).join('');
  }

  // ---- インフラ: 橋・トンネル（国土地理院ベクトルタイルの道路・鉄道）、ダム・港（同 注記）、空港（国土数値情報 C28、商用可）
  // 道路 ftCode: 2703/2713/2723 橋・高架、2704/2714/2724 トンネル。鉄道 railState: 1 橋・高架、2/'トンネル' トンネル
  const INFRA = [
    { id: 'bridge', name: '橋', color: '#fb923c', line: true },
    { id: 'tunnel', name: 'トンネル', color: '#a78bfa', line: true },
    { id: 'dam', name: 'ダム', color: '#38bdf8' },
    { id: 'port', name: '港', color: '#2dd4bf' },
    { id: 'airport', name: '空港', color: '#f8fafc' },
    { id: 'dc', name: 'データセンター', color: '#ec4899' },
    { id: 'golf', name: 'ゴルフ場', color: '#84cc16' },
    { id: 'camp', name: 'キャンプ場', color: '#f59e0b' },
    ...Object.entries(PTS).filter(([, o]) => o.g !== 'none').map(([id, o]) => ({ id, name: o.name, color: o.chip, line: o.line, fill: o.fill, area: o.raster || o.layerFill, g: o.g })),
  ];
  const INFRA_LINE_MIN = 11;
  const BRIDGE_ROAD = [2703, 2713, 2723], TUNNEL_ROAD = [2704, 2714, 2724];
  let infraLoaded = false;
  const infraLayers = () => ['inf-bridge-road', 'inf-bridge-rail', 'inf-tunnel-road', 'inf-tunnel-rail', 'inf-pt', 'inf-pt-label', 'dc-pt', 'dc-label', 'golf-pt', 'camp-pt', ...Object.keys(PTS).filter((k) => !PTS[k].raster && !PTS[k].fill && !PTS[k].custom).map((k) => k + '-pt')].filter((id) => map.getLayer(id));
  function ensureInfra() {
    if (!state.infra.length && !infraLoaded) return;
    if (!infraLoaded) {
      if (!map.getSource('gsibv')) map.addSource('gsibv', { type: 'vector', tiles: ['https://cyberjapandata.gsi.go.jp/xyz/experimental_bvmap/{z}/{x}/{y}.pbf'],
        minzoom: 4, maxzoom: 16, attribution: '地名・建物・橋・トンネル・ダム・港：国土地理院ベクトルタイル（地理院地図Vector）' });
      map.addSource('infra', { type: 'geojson', data: `data/infra.geojson?v=${DATA_V}`, attribution: '空港：国土交通省「国土数値情報（空港データ）」を加工して作成' });
      const w = (a, b) => ['interpolate', ['linear'], ['zoom'], 11, a, 16, b];
      const before = 'muni-hover';
      map.addLayer({ id: 'inf-bridge-road', type: 'line', source: 'gsibv', 'source-layer': 'road', minzoom: INFRA_LINE_MIN,
        filter: ['in', ['get', 'ftCode'], ['literal', BRIDGE_ROAD]], layout: { 'line-cap': 'butt' },
        paint: { 'line-color': '#fb923c', 'line-width': w(2.5, 8) } }, before);
      map.addLayer({ id: 'inf-bridge-rail', type: 'line', source: 'gsibv', 'source-layer': 'railway', minzoom: INFRA_LINE_MIN,
        filter: ['in', ['to-string', ['get', 'railState']], ['literal', ['1', '橋・高架']]],
        paint: { 'line-color': '#fb923c', 'line-width': w(2, 6) } }, before);
      map.addLayer({ id: 'inf-tunnel-road', type: 'line', source: 'gsibv', 'source-layer': 'road', minzoom: INFRA_LINE_MIN,
        filter: ['in', ['get', 'ftCode'], ['literal', TUNNEL_ROAD]],
        paint: { 'line-color': '#a78bfa', 'line-width': w(2.5, 7), 'line-dasharray': [2, 1] } }, before);
      map.addLayer({ id: 'inf-tunnel-rail', type: 'line', source: 'gsibv', 'source-layer': 'railway', minzoom: INFRA_LINE_MIN,
        filter: ['in', ['to-string', ['get', 'railState']], ['literal', ['2', 'トンネル']]],
        paint: { 'line-color': '#a78bfa', 'line-width': w(2, 6), 'line-dasharray': [2, 1] } }, before);
      const ptColor = ['match', ['get', 'k'], 'dam', '#38bdf8', 'port', '#2dd4bf', '#f8fafc'];
      map.addLayer({ id: 'inf-pt', type: 'circle', source: 'infra',
        paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, ['match', ['get', 'k'], 'airport', 4, 2.5], 10, ['match', ['get', 'k'], 'airport', 8, 6]],
          'circle-color': ptColor, 'circle-stroke-color': '#0b1220', 'circle-stroke-width': 1.2 } });
      map.addLayer({ id: 'inf-pt-label', type: 'symbol', source: 'infra', minzoom: 8,
        layout: { 'text-field': ['get', 'n'], 'text-font': ['NotoSansJP-Regular'], 'text-size': 11, 'text-offset': [0, 1.1], 'text-anchor': 'top', 'text-optional': true },
        paint: { 'text-color': '#f8fafc', 'text-halo-color': '#0b1220', 'text-halo-width': 1.2 } });
      // データセンター: 手作業でまとめた一覧（scripts/datacenters.py）。稼働中は塗りつぶし、建設中は薄く、計画は輪だけ
      map.addSource('dc', { type: 'geojson', data: `data/datacenters.geojson?v=${DATA_V}`,
        attribution: 'データセンター：<a href="https://japandatacenter.org" target="_blank" rel="noopener">Japan Data Center Watch</a>・<a href="https://www.jdcc.or.jp/dclist/" target="_blank" rel="noopener">日本データセンター協会</a>・各社の発表や報道' });
      const mwR = (k) => ['interpolate', ['linear'], ['coalesce', ['get', 'mw'], 3], 0, 3 * k, 50, 6 * k, 500, 13 * k];
      map.addLayer({ id: 'dc-pt', type: 'circle', source: 'dc',
        paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, mwR(0.7), 10, mwR(1.3)],
          'circle-color': ['match', ['get', 's'], 'op', '#ec4899', 'uc', '#f9a8d4', 'rgba(236,72,153,0.08)'],
          'circle-stroke-color': ['match', ['get', 's'], 'pl', '#ec4899', '#0b1220'],
          'circle-stroke-width': ['match', ['get', 's'], 'pl', 2, 1.2] } });
      map.addLayer({ id: 'dc-label', type: 'symbol', source: 'dc', minzoom: 11,
        layout: { 'text-field': ['get', 'n'], 'text-font': ['NotoSansJP-Regular'], 'text-size': 11, 'text-offset': [0, 1.2], 'text-anchor': 'top', 'text-optional': true },
        paint: { 'text-color': '#f9a8d4', 'text-halo-color': '#0b1220', 'text-halo-width': 1.2 } });
      // ゴルフ場: 国土数値情報 土地利用細分メッシュ（ゴルフ場のマスをまとめた点、scripts/golf.py）＋地理院の注記の名前
      map.addSource('golf', { type: 'geojson', data: `data/golf.geojson?v=${DATA_V}`,
        attribution: 'ゴルフ場：国土交通省「国土数値情報（土地利用細分メッシュ）」を加工して作成・名前は国土地理院ベクトルタイル・河川敷などの補完は ' + ATTR_OSM });
      map.addLayer({ id: 'golf-pt', type: 'circle', source: 'golf',
        paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, ['interpolate', ['linear'], ['get', 'ha'], 15, 1.8, 200, 3.5], 12, ['interpolate', ['linear'], ['get', 'ha'], 15, 5, 200, 10]],
          'circle-color': '#84cc16', 'circle-stroke-color': '#0b1220', 'circle-stroke-width': 1 } });
      map.addLayer({ id: 'golf-label', type: 'symbol', source: 'golf', minzoom: 10,
        layout: { 'text-field': ['get', 'n'], 'text-font': ['NotoSansJP-Regular'], 'text-size': 11, 'text-offset': [0, 1.1], 'text-anchor': 'top', 'text-optional': true },
        paint: { 'text-color': '#d9f99d', 'text-halo-color': '#0b1220', 'text-halo-width': 1.2 } });
      // キャンプ場: OpenStreetMap（ODbL）の tourism=camp_site / caravan_site（scripts/camps.py）
      map.addSource('camp', { type: 'geojson', data: `data/camps.geojson?v=${DATA_V}`,
        attribution: 'キャンプ場：© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>' });
      map.addLayer({ id: 'camp-pt', type: 'circle', source: 'camp',
        paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, 2, 12, 6],
          'circle-color': '#f59e0b', 'circle-stroke-color': '#0b1220', 'circle-stroke-width': 1 } });
      map.addLayer({ id: 'camp-label', type: 'symbol', source: 'camp', minzoom: 10,
        layout: { 'text-field': ['get', 'n'], 'text-font': ['NotoSansJP-Regular'], 'text-size': 11, 'text-offset': [0, 1.1], 'text-anchor': 'top', 'text-optional': true },
        paint: { 'text-color': '#fde68a', 'text-halo-color': '#0b1220', 'text-halo-width': 1.2 } });
      infraLoaded = true;
    }
    ensurePts();
    for (const id of ['camp-pt', 'camp-label']) map.setLayoutProperty(id, 'visibility', state.infra.includes('camp') ? 'visible' : 'none');
    map.setPaintProperty('camp-label', 'text-color', isBlank() ? '#92400e' : '#fde68a');
    map.setPaintProperty('camp-label', 'text-halo-color', isBlank() ? '#ffffff' : '#0b1220');
    for (const id of ['golf-pt', 'golf-label']) map.setLayoutProperty(id, 'visibility', state.infra.includes('golf') ? 'visible' : 'none');
    map.setPaintProperty('golf-label', 'text-color', isBlank() ? '#3f6212' : '#d9f99d');
    map.setPaintProperty('golf-label', 'text-halo-color', isBlank() ? '#ffffff' : '#0b1220');
    const on = (id) => state.infra.includes(id);
    for (const id of ['dc-pt', 'dc-label']) map.setLayoutProperty(id, 'visibility', on('dc') ? 'visible' : 'none');
    map.setPaintProperty('dc-label', 'text-color', isBlank() ? '#9d174d' : '#f9a8d4');
    map.setPaintProperty('dc-label', 'text-halo-color', isBlank() ? '#ffffff' : '#0b1220');
    $('dcLegend').hidden = !on('dc');
    map.setLayoutProperty('inf-bridge-road', 'visibility', on('bridge') ? 'visible' : 'none');
    map.setLayoutProperty('inf-bridge-rail', 'visibility', on('bridge') ? 'visible' : 'none');
    map.setLayoutProperty('inf-tunnel-road', 'visibility', on('tunnel') ? 'visible' : 'none');
    map.setLayoutProperty('inf-tunnel-rail', 'visibility', on('tunnel') ? 'visible' : 'none');
    const kinds = ['dam', 'port', 'airport'].filter(on);
    for (const id of ['inf-pt', 'inf-pt-label']) {
      map.setLayoutProperty(id, 'visibility', kinds.length ? 'visible' : 'none');
      map.setFilter(id, ['in', ['get', 'k'], ['literal', kinds]]);
    }
    map.setPaintProperty('inf-pt-label', 'text-color', isBlank() ? '#0f172a' : '#f8fafc');
    map.setPaintProperty('inf-pt-label', 'text-halo-color', isBlank() ? '#ffffff' : '#0b1220');
    for (const id of ['golf-pt', 'golf-label', 'camp-pt', 'camp-label', 'inf-pt', 'inf-pt-label', 'dc-pt', 'dc-label']) map.moveLayer(id);
  }

  // ---- URL hash: #year/unit/metric/base/zoom/lat/lng/hazards/transport/buildings
  function readHash() {
    const p = location.hash.replace(/^#/, '').split('/');
    if (p.length < 4) return null;
    const y = +p[0], b = +p[3];
    if (YEARS.includes(y)) state.year = y;
    if (['muni', 'mesh'].includes(p[1])) state.unit = p[1];
    if (['density', 'change', 'aging', 'fiscal', 'risk', 'oldhouse', 'vacant', 'shometsu', 'work', 'solo', 'foreign', 'migr', 'er', 'sm', 'crime', 'blank', ...KIDS_KEYS, ...SHIIRE_KEYS, ...CDB_KEYS].includes(p[2])) state.metric = p[2];
    if (p[2] && p[2].startsWith('clim')) {
      const [, v, sc] = p[2].split('.');
      state.metric = 'clim';
      if (['hot35', 'hot30', 'trop', 'frost', 'temp', 'rain'].includes(v)) state.cvar = v;
      if (['2', '4'].includes(sc)) state.cscen = +sc;
      if (y > 2070 && y <= 2090 && y % 5 === 0) state.year = y;
    }
    if (p[2] && p[2].startsWith('build')) {
      const [, u, m] = p[2].split('.');
      state.metric = 'build';
      if (BUILD_USES.some((x) => x.id === u)) state.cuse = u;
      if (['v', 't', 'a', 'c'].includes(m)) state.cmode = m;
    }
    if (p[9] && p[9].includes('w')) state.metric = 'blank';
    if (YEARS.includes(b)) state.base = b;
    if (p[7]) state.hazards = p[7].split(',').filter((h) => HAZARDS.some((z) => z.id === h));
    if (p[8] && p[8] !== '-') state.transport = p[8].split(',').filter((h) => TRANSPORT.some((z) => z.id === h));
    if (p[10] && p[10] !== '-') state.infra = p[10].split(',').filter((h) => INFRA.some((z) => z.id === h));
    if (p[9]) { state.bldg = p[9].includes('b'); state.age = p[9].includes('a'); state.labels = p[9].includes('l'); state.chome = !p[9].includes('k'); state.lp = p[9].includes('p'); state.lpc = p[9].includes('Q') ? 'r10' : p[9].includes('v') ? 'r5' : p[9].includes('q') ? 'r' : 'p'; }
    if (p.length >= 7) return { zoom: +p[4], center: [+p[6], +p[5]] };
    return null;
  }
  const view = readHash();
  // 財政の指標は2025年から、高齢化率は2020年から
  if (['fiscal', 'risk'].includes(state.metric) && state.year < 2025) state.year = 2025;
  if (state.metric === 'aging' && state.year < 2020) state.year = 2020;

  // ---- map
  const protocol = new pmtiles.Protocol();
  maplibregl.addProtocol('pmtiles', protocol.tile);
  const tiles = (n) => 'pmtiles://' + new URL('tiles/' + n + '.pmtiles', location.href).href;

  const ATTR = '出典：総務省「国勢調査」「主要財政指標一覧」「住宅・土地統計調査」「住民基本台帳に基づく人口、人口動態及び世帯数」、こども家庭庁「保育所等関連状況取りまとめ」「こどもに係る医療費の助成についての調査」、厚生労働省「人口動態保健所・市区町村別統計」、国土交通省「建築着工統計調査」「国土数値情報（行政区域・将来推計人口メッシュ・学校・医療機関）」、気象庁「平年値」「〇〇県の気候変動」、各都道府県警察「犯罪オープンデータ」を加工して作成・スーパーまでの距離は © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>';
  const map = new maplibregl.Map({
    container: 'map',
    center: view ? view.center : (window.innerWidth <= 640 ? [137.0, 35.2] : [134.5, 37.2]),
    zoom: view ? view.zoom : (window.innerWidth <= 640 ? 3.7 : 4.6),
    minZoom: 3.5,
    maxZoom: 16,
    maxBounds: [[115, 17], [160, 50]],
    attributionControl: false,
    preserveDrawingBuffer: true,
    localIdeographFontFamily: '"Hiragino Sans", "Noto Sans JP", "Yu Gothic", sans-serif',
    style: {
      version: 8,
      glyphs: location.origin + location.pathname.replace(/[^/]*$/, '') + 'fonts/{fontstack}/{range}.pbf',
      sources: {
        muni: { type: 'vector', url: tiles('muni'), attribution: ATTR },
        m10: { type: 'vector', url: tiles('mesh10') },
        m1k: { type: 'vector', url: tiles('mesh1k') },
        blank: { type: 'raster', tiles: ['https://cyberjapandata.gsi.go.jp/xyz/blank/{z}/{x}/{y}.png'], tileSize: 256, minzoom: 5, maxzoom: 14,
          attribution: '背景：地理院タイル（白地図）' },
      },
      layers: [
        { id: 'bg', type: 'background', paint: { 'background-color': '#0b1220' } },
        { id: 'blank', type: 'raster', source: 'blank', layout: { visibility: 'none' }, paint: { 'raster-opacity': 1 } },
        { id: 'land', type: 'fill', source: 'muni', 'source-layer': 'muni', paint: { 'fill-color': '#1e293b' } },
        { id: 'muni-fill', type: 'fill', source: 'muni', 'source-layer': 'muni', paint: { 'fill-color': '#000', 'fill-opacity': 0.92 } },
        { id: 'm10-fill', type: 'fill', source: 'm10', 'source-layer': 'm10', maxzoom: 7.5, paint: { 'fill-color': '#000' } },
        { id: 'm1k-fill', type: 'fill', source: 'm1k', 'source-layer': 'm1k', minzoom: 7.5, paint: { 'fill-color': '#000' } },
        { id: 'muni-line', type: 'line', source: 'muni', 'source-layer': 'muni',
          paint: { 'line-color': '#0b1220', 'line-width': ['interpolate', ['linear'], ['zoom'], 4, 0.2, 9, 0.8, 12, 1.4], 'line-opacity': 0.8 } },
        { id: 'muni-hover', type: 'line', source: 'muni', 'source-layer': 'muni',
          paint: { 'line-color': '#ffffff', 'line-width': 2, 'line-opacity': ['case', ['boolean', ['feature-state', 'hover'], false], 1, 0] } },
      ],
    },
  });
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
  map.addControl(new maplibregl.AttributionControl({ compact: true, customAttribution: [ATTR, '<a href="about.html">出典・利用条件の一覧</a>'] }), 'bottom-right');

  function addHazards() {
    for (const h of HAZARDS) {
      h.tiles.forEach((t, i) => {
        const id = `hz-${h.id}-${i}`;
        map.addSource(id, {
          type: 'raster', tiles: [HZ + t + '/{z}/{x}/{y}.png'], tileSize: 256,
          minzoom: h.minzoom || 2, maxzoom: 17, attribution: HAZ_ATTR,
        });
        map.addLayer({
          id, type: 'raster', source: id, minzoom: h.minzoom || 2,
          layout: { visibility: state.hazards.includes(h.id) ? 'visible' : 'none' },
          paint: { 'raster-opacity': 0.9, 'raster-fade-duration': 0 },
        }, 'muni-hover');
      });
    }
  }
  map.addControl(new maplibregl.ScaleControl({ unit: 'metric' }), 'bottom-right');

  // ---- color scales
  // 子育てしやすさ（scripts/build_childcare.py）: 総合点と、その元になる5つの指標（KIDS_KEYS は先頭で定義）
  const isKids = () => KIDS_KEYS.includes(state.metric);
  const KIDS_GROUPS = ['保育', '近さ', '医療費', '選ばれている'];
  // 「財政リスク」の表示名（ボタン・凡例・ツールチップ）
  const RISK_NAME = '財政ピンチ度';
  const SCALES = {
    density: {
      title: '人口密度（人/km²）',
      stops: [0, 10, 50, 100, 300, 1000, 3000, 10000],
      colors: ['#2d1b4e', '#4a2a7b', '#76398f', '#a8478c', '#d65f72', '#f3874f', '#fbbd4a', '#fcf3a3'],
      fmt: (v) => v >= 10000 ? (v / 10000) + '万' : v >= 1000 ? (v / 1000) + '千' : String(v),
    },
    change: {
      title: '',
      stops: [-60, -40, -30, -20, -10, -5, 0, 5, 10, 20, 40],
      colors: ['#7f1d1d', '#b91c1c', '#dc2626', '#f97316', '#fb923c', '#fdba74', '#e5e7eb', '#93c5fd', '#60a5fa', '#2563eb', '#1e3a8a'],
      fmt: (v) => (v > 0 ? '+' : '') + v + '%',
    },
    aging: {
      title: '高齢化率（65歳以上の割合）',
      stops: [0, 20, 25, 30, 35, 40, 45, 50],
      colors: ['#134e4a', '#0f766e', '#14b8a6', '#a3e635', '#facc15', '#f97316', '#dc2626', '#7f1d1d'],
      fmt: (v) => v + '%',
    },
    fiscal: {
      title: '財政力指数',
      stops: [0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0],
      colors: ['#7f1d1d', '#b91c1c', '#ea580c', '#f59e0b', '#fde68a', '#93c5fd', '#3b82f6', '#1e3a8a'],
      fmt: (v) => v.toFixed(1),
    },
    risk: {
      title: `${RISK_NAME}（財政の余裕と人口の減り方から見た、財政の苦しくなりやすさ）`,
      stops: [0, 1, 2, 3, 4, 5, 6, 7],
      colors: ['#1e40af', '#3b82f6', '#93c5fd', '#fde68a', '#f59e0b', '#ea580c', '#dc2626', '#7f1d1d'],
      fmt: (v) => v + '点',
    },
    vacant: {
      title: '空き家率（住宅のうち空き家の割合）',
      stops: [0, 8, 10, 12, 14, 17, 20, 25, 30, 40],
      colors: ['#1e3a8a', '#3b82f6', '#93c5fd', '#e5e7eb', '#fde68a', '#f59e0b', '#ea580c', '#b91c1c', '#7f1d1d', '#3b0a0a'],
      fmt: (v) => v + '%',
    },
    shometsu: {
      title: '20〜39歳の女性の減り方（2020年から）',
      stops: [-99, 0, 10, 20, 30, 40, 50, 60, 70],
      colors: ['#1e3a8a', '#93c5fd', '#e5e7eb', '#fde68a', '#f59e0b', '#ea580c', '#b91c1c', '#7f1d1d', '#3b0a0a'],
      fmt: (v) => v + '%減',
    },
    work: {
      title: '働き手（15〜64歳）の人数の増減（2025年から）',
      stops: [-99, -60, -50, -40, -30, -20, -10, 0, 10],
      colors: ['#3b0a0a', '#7f1d1d', '#b91c1c', '#ea580c', '#f59e0b', '#fde68a', '#e5e7eb', '#93c5fd', '#1e3a8a'],
      fmt: (v) => (v > 0 ? '+' : '') + v + '%',
    },
    solo: {
      title: 'ひとり暮らしの高齢者（65歳以上の単独世帯）が世帯に占める割合',
      stops: [0, 8, 10, 12, 14, 16, 18, 20, 25, 30],
      colors: ['#1e3a8a', '#3b82f6', '#93c5fd', '#e5e7eb', '#fde68a', '#f59e0b', '#ea580c', '#b91c1c', '#7f1d1d', '#3b0a0a'],
      fmt: (v) => v + '%',
    },
    hh: {
      title: '世帯数の増減（2025年から）',
      stops: [-99, -30, -20, -10, -5, 0, 5, 10, 20],
      colors: ['#7f1d1d', '#b91c1c', '#ea580c', '#f59e0b', '#fde68a', '#e5e7eb', '#93c5fd', '#3b82f6', '#1e3a8a'],
      fmt: (v) => (v > 0 ? '+' : '') + v + '%',
    },
    lpr: {
      title: '住宅地の地価の上がり方（2021→2026年の5年間、地点の中央値）',
      stops: [-99, -20, -10, -5, 0, 5, 10, 20, 40],
      colors: ['#7f1d1d', '#b91c1c', '#f97316', '#fdba74', '#e5e7eb', '#93c5fd', '#60a5fa', '#2563eb', '#1e3a8a'],
      fmt: (v) => (v > 0 ? '+' : '') + v + '%',
    },
    gap: {
      title: '人口の増減 × 地価の上がり方',
      stops: [0, 1.5, 2.5, 3.5, 4.5, 5.5],
      colors: ['#1d4ed8', '#38bdf8', '#2dd4bf', '#f59e0b', '#a8a29e', '#b91c1c'],
      fmt: (v) => String(v),
    },
    foreign: {
      title: '外国人住民の割合',
      stops: [0, 0.5, 1, 2, 3, 5, 8, 12],
      colors: ['#1f2937', '#134e4a', '#0f766e', '#14b8a6', '#5eead4', '#a3e635', '#facc15', '#f97316'],
      fmt: (v) => v + '%',
    },
    migr: {
      title: '転入超過率（日本人の国内の引っ越し、1年間・人口千人あたり）',
      stops: [-99, -10, -5, -2, 0, 2, 5, 10],
      colors: ['#7f1d1d', '#dc2626', '#fb923c', '#fde68a', '#e5e7eb', '#93c5fd', '#3b82f6', '#1e3a8a'],
      fmt: (v) => (v > 0 ? '+' : '') + v + '‰',
    },
    cdb_k: {
      title: '建設業の許可のある会社（人口千人あたり）',
      stops: [0, 2, 2.5, 3, 3.5, 4, 5, 6.5],
      colors: ['#1e1b4b', '#312e81', '#4338ca', '#6366f1', '#a5b4fc', '#fde68a', '#f59e0b', '#ea580c'],
      fmt: (v) => v + '社',
    },
    cdb_kn: {
      title: '建設業の許可のある会社の数',
      stops: [0, 10, 25, 50, 100, 250, 500, 1000],
      colors: ['#1e1b4b', '#312e81', '#4338ca', '#6366f1', '#a5b4fc', '#fde68a', '#f59e0b', '#ea580c'],
      fmt: (v) => v.toLocaleString('ja-JP') + '社',
    },
    cdb_x: {
      title: '建設会社の廃業・解散（直近12か月の件数、合併を除く）',
      stops: [0, 1, 3, 5, 10, 20, 40],
      colors: ['#1e3a8a', '#e5e7eb', '#fde68a', '#f59e0b', '#ea580c', '#b91c1c', '#7f1d1d'],
      fmt: (v) => v + '件',
    },
    cdb_xr: {
      title: '建設会社の廃業率（直近12か月の廃業・解散 ÷ 会社の数）',
      stops: [0, 0.5, 1, 1.5, 2, 3, 4, 6],
      colors: ['#1e3a8a', '#93c5fd', '#e5e7eb', '#fde68a', '#f59e0b', '#ea580c', '#b91c1c', '#7f1d1d'],
      fmt: (v) => v + '%',
    },
    crime: {
      title: '街頭犯罪（ひったくり・車上ねらい・自転車盗など）人口千人あたり・1年間',
      stops: [0, 0.3, 0.6, 1, 1.5, 2.5, 4, 7],
      colors: ['#1e3a8a', '#3b82f6', '#93c5fd', '#e5e7eb', '#fde68a', '#f59e0b', '#ea580c', '#b91c1c'],
      fmt: (v) => v + '件',
    },
    sm: {
      title: 'スーパーまでの距離（人口で重みづけした平均）',
      stops: [0, 0.5, 0.8, 1.2, 1.8, 2.5, 4, 6],
      colors: ['#1e3a8a', '#3b82f6', '#93c5fd', '#e5e7eb', '#fde68a', '#f59e0b', '#ea580c', '#b91c1c'],
      fmt: (v) => v + 'km',
    },
    er: {
      title: '救急病院までの距離（人口で重みづけした平均）',
      stops: [0, 2, 3, 5, 7, 10, 15, 25],
      colors: ['#1e3a8a', '#3b82f6', '#93c5fd', '#e5e7eb', '#fde68a', '#f59e0b', '#ea580c', '#b91c1c'],
      fmt: (v) => v + 'km',
    },
    kids: {
      title: '子育てしやすさ（独自試算・0〜100点）',
      stops: [0, 45, 50, 55, 60, 65, 70, 75],
      colors: ['#7f1d1d', '#dc2626', '#fb923c', '#fde68a', '#e5e7eb', '#93c5fd', '#3b82f6', '#1e3a8a'],
      fmt: (v) => v + '点',
    },
    k_hoiku: {
      title: '保育園に入れなかった子の割合（隠れ待機児童を含む・申込者のうち）',
      stops: [-1, 0.1, 1, 2, 3, 5, 7, 10],
      colors: ['#1e3a8a', '#93c5fd', '#e5e7eb', '#fde68a', '#f59e0b', '#ea580c', '#b91c1c', '#7f1d1d'],
      fmt: (v) => v + '%',
    },
    k_near: {
      title: '小学校・小児科までの距離（子どもの数で重みづけした平均）',
      stops: [0, 0.5, 1, 1.5, 2, 3, 5, 10],
      colors: ['#1e3a8a', '#3b82f6', '#93c5fd', '#e5e7eb', '#fde68a', '#f59e0b', '#ea580c', '#b91c1c'],
      fmt: (v) => v + 'km',
    },
    k_iryo: {
      title: '子どもの医療費助成（通院）の対象年齢',
      stops: [0, 9, 13, 16, 18, 19],
      colors: ['#7f1d1d', '#dc2626', '#fb923c', '#fde68a', '#3b82f6', '#1e3a8a'],
      fmt: (v) => v + '歳',
    },
    k_mig: {
      title: '子どもの増減（2021年の0〜9歳→2026年の5〜14歳）',
      stops: [-99, -15, -8, -3, 0, 3, 8, 15],
      colors: ['#7f1d1d', '#dc2626', '#fb923c', '#fde68a', '#e5e7eb', '#93c5fd', '#3b82f6', '#1e3a8a'],
      fmt: (v) => (v > 0 ? '+' : '') + v + '%',
    },
    k_tfr: {
      title: '合計特殊出生率（2018〜2022年）',
      stops: [0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8],
      colors: ['#7f1d1d', '#dc2626', '#fb923c', '#fde68a', '#e5e7eb', '#93c5fd', '#3b82f6', '#1e3a8a'],
      fmt: (v) => v.toFixed(1),
    },
    oldhouse: {
      title: '1980年以前に建てられた住宅の割合',
      stops: [0, 10, 15, 20, 25, 30, 40, 50],
      colors: ['#1e3a8a', '#3b82f6', '#93c5fd', '#e5e7eb', '#fde68a', '#f59e0b', '#ea580c', '#b91c1c'],
      fmt: (v) => v + '%',
    },
  };

  const BUILD_COLORS = ['#1f2937', '#312e81', '#4338ca', '#6d28d9', '#a21caf', '#db2777', '#f97316', '#fde047'];
  const BUILD_CHANGE = {
    stops: [-99, -60, -30, -10, 10, 30, 60, 100],
    colors: ['#7f1d1d', '#dc2626', '#fb923c', '#e5e7eb', '#93c5fd', '#3b82f6', '#1d4ed8', '#1e3a8a'],
    fmt: (v) => (v > 0 ? '+' : '') + v + '%',
  };
  const fmtM2 = (v) => v >= 10000 ? (v / 10000).toLocaleString('ja-JP', { maximumFractionDigits: 1 }) + '万㎡' : Math.round(v).toLocaleString('ja-JP') + '㎡';
  const fmtNum = (x) => x >= 10000 ? (x / 10000).toLocaleString('ja-JP', { maximumFractionDigits: 1 }) + '万' : x.toLocaleString('ja-JP', { maximumFractionDigits: x < 10 ? 1 : 0 });
  // 見方ごとの値の書き方: v 人口千人あたり, t 合計, a 面積あたり, c 10年の増減
  const BUILD_MODES = {
    v: (x) => `${fmtNum(Math.round(x * 1000))}㎡／千人・年`,
    t: (x) => `${fmtM2(x)}／年`,
    a: (x) => `${fmtNum(x)}㎡／km²・年`,
    c: (x) => `${x > 0 ? '+' : ''}${x}%`,
  };
  function scale() {
    if (isClim()) return climScale();
    if (!isBuild()) return SCALES[state.metric];
    if (state.cmode === 'c') return BUILD_CHANGE;
    if (state.cmode === 'v') return { stops: buildUse().stops, colors: BUILD_COLORS, fmt: (v) => v.toLocaleString('ja-JP') + '㎡' };
    const cons = consNow(), stops = cons && cons.stops ? cons.stops[state.cmode] : [0, 1, 2, 3, 4, 5, 6, 7];
    return { stops, colors: BUILD_COLORS, fmt: (v) => fmtNum(v) + (state.cmode === 'a' ? '㎡/km²' : '㎡') };
  }
  function buildTitle() {
    const u = buildUse(), cons = consNow(), avg = cons ? cons.avg : '2023〜2025年';
    return {
      c: `${u.full}の着工床面積の増減（${cons ? cons.base : '2015〜2017年'} → ${avg}）`,
      v: `${u.full}の着工床面積（人口千人あたり・1年、${avg}の平均）`,
      t: `${u.full}の着工床面積の合計（1年、${avg}の平均）`,
      a: `${u.full}の着工床面積（面積1km²あたり・1年、${avg}の平均）`,
    }[state.cmode];
  }

  // ---- 住宅の建築時期（総務省「令和5年住宅・土地統計調査」）: 市・区と人口1万5千人以上の町村のみ
  const HOUSE_PERIODS = ['〜1970', '71〜80', '81〜90', '91〜2000', '01〜10', '11〜20', '21〜'];
  let housing = null, housingMatch = null;
  fetch('data/housing.json?v=8').then((r) => r.json()).then((d) => {
    housing = d;
    const e = ['match', ['get', 'code']];
    for (const [k, v] of Object.entries(d.muni)) e.push(k, v.o);
    e.push(-9999);
    housingMatch = e;
    render();
  });
  const isOld = () => state.metric === 'oldhouse';
  // ---- 暮らしの指標（scripts/build_stats.py）: 空き家率（住宅・土地統計調査 2023）、外国人住民の割合・転入超過率（住民基本台帳）
  let stats = null;
  const statMatch = {};
  fetch(`data/muni_stats.json?v=${DATA_V}`).then((r) => r.json()).then((d) => {
    stats = d;
    setTimeout(mergeCdb);
    for (const k of Object.keys(d)) {
      const e = ['match', ['get', 'code']];
      for (const [c, v] of Object.entries(d[k].muni)) e.push(c, v.v);
      e.push(-9999);
      statMatch[k] = e;
    }
    render();
  });
  const STAT_KEYS = ['vacant', 'foreign', 'migr', 'er', 'sm', 'crime', ...KIDS_KEYS, ...CDB_KEYS];
  // ---- 建設会社の数と廃業（建設業DB の map/muni.json）: 選んだときにはじめて読み、ほかの暮らしの指標と同じ形（stats[k]）にしてそろえる
  const isCdb = () => CDB_KEYS.includes(state.metric);
  let cdbRaw = null, cdbLoading = false, cdbFailed = false;
  function loadCdb() {
    if (cdbRaw || cdbLoading) return;
    cdbLoading = true;
    fetch(CDB + 'muni.json', { cache: 'no-cache' }).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then((d) => { cdbRaw = d; mergeCdb(); })
      .catch(() => { cdbFailed = true; cdbLoading = false; drawLegend(); });
  }
  const CDB_VAL = {
    cdb_k: (o) => (o.pop ? Math.round(o.k / o.pop * 10000) / 10 : null),
    cdb_kn: (o) => o.k,
    cdb_x: (o) => o.x,
    cdb_xr: (o) => (o.a + o.x ? Math.round(o.x / (o.a + o.x) * 1000) / 10 : null),
  };
  function mergeCdb() {
    if (!cdbRaw || !stats || stats.cdb_k) return;
    // 都道府県（コードの先頭2桁）と全国の合計
    const sum = (a, o) => { for (const f of ['a', 'k', 't', 'x', 'xa', 'pop']) a[f] = (a[f] || 0) + (o[f] || 0); return a; };
    const pref = {}, nation = {};
    for (const [c, o] of Object.entries(cdbRaw.muni)) { sum(pref[c.slice(0, 2)] ||= {}, o); sum(nation, o); }
    for (const k of CDB_KEYS) {
      const muni = {}, e = ['match', ['get', 'code']];
      for (const [c, o] of Object.entries(cdbRaw.muni)) {
        const v = CDB_VAL[k](o);
        if (v == null) continue;
        muni[c] = { ...o, v };
        e.push(c, v);
      }
      e.push(-9999);
      stats[k] = { muni, prefSum: pref, nationSum: nation };
      statMatch[k] = e;
    }
    render();
  }
  // ---- 街頭犯罪（窃盗7手口）: 町丁目ごとの件数（scripts/build_crime.py）。「犯罪」を選んだときだけ読む
  const CRIME_KINDS = ['ひったくり', '車上ねらい', '部品ねらい', '自販機ねらい', '自動車盗', 'オートバイ盗', '自転車盗'];
  let crimeChome = null, crimeChomeLoading = false;
  function loadCrimeChome() {
    if (crimeChome || crimeChomeLoading) return;
    crimeChomeLoading = true;
    fetch(`data/crime_chome.json?v=${DATA_V}`).then((r) => r.json()).then((d) => { crimeChome = d; });
  }
  // 町丁目名をそろえる（build_crime.py の norm と同じ: 全角→半角、漢数字の丁目→数字、空白・先頭の「大字」「字」を除く）
  const KANJI_N = '〇一二三四五六七八九';
  const kan2num = (t) => { if (t === '十') return 10; if (t.includes('十')) { const [a, b] = t.split('十'); return (a ? KANJI_N.indexOf(a) : 1) * 10 + (b ? KANJI_N.indexOf(b) : 0); } return +[...t].map((c) => KANJI_N.indexOf(c)).join(''); };
  const normChome = (n) => (n || '').normalize('NFKC').replace(/[ 　]/g, '').replace(/([〇一二三四五六七八九十]+)丁目/g, (m, t) => kan2num(t) + '丁目').replace(/^(大字|字)/, '');
  const isStat = () => STAT_KEYS.includes(state.metric);
  // ---- 空き家率の将来（独自試算、scripts/build_vacant_future.py）: 2030〜2050年。2025年以前は2023年の調査結果
  const isVac = () => state.metric === 'vacant';
  let vfut = null, vfutLoading = false;
  const vfutCache = {};
  const vacEst = () => isVac() && state.year >= 2030;
  const vfutIdx = () => (vfut ? vfut.years.indexOf(Math.min(state.year, 2050)) : -1);
  function vfutExpr() {
    if (!vfut) {
      if (!vfutLoading) {
        vfutLoading = true;
        fetch(`data/vacant_future.json?v=${DATA_V}`).then((r) => r.json()).then((d) => { vfut = d; render(); });
      }
      return -9999;
    }
    const i = vfutIdx();
    if (!vfutCache[i]) {
      const e = ['match', ['get', 'code']];
      for (const [c, o] of Object.entries(vfut.muni)) e.push(c, o.y[i]);
      e.push(-9999);
      vfutCache[i] = e;
    }
    return vfutCache[i];
  }
  const consData = {}, consLoading = {}, consCache = {};
  const consNow = () => consData[state.cuse];
  const isBuild = () => state.metric === 'build';
  function consExpr() {
    const cons = consNow(), g = state.cuse;
    if (!cons) {
      if (!consLoading[g]) {
        consLoading[g] = true;
        fetch(`data/construction/${g}.json?v=${DATA_V}`).then((r) => r.json()).then((d) => { consData[g] = d; render(); });
      }
      return -9999;
    }
    const k = state.cuse + state.cmode;
    if (!consCache[k]) {
      const e = ['match', ['get', 'code']];
      for (const [c, o] of Object.entries(cons.muni)) {
        const v = o[state.cmode];
        if (v != null) e.push(c, state.cmode === 'v' ? v * 1000 : v);
        else if (state.cmode !== 'c') e.push(c, 0);
      }
      e.push(-9999);
      consCache[k] = e;
    }
    return consCache[k];
  }
  // ---- 若い女性（20〜39歳）の減り方（独自試算、scripts/build_shometsu.py）: 2020年からの減少率、2030〜2070年
  const isSho = () => state.metric === 'shometsu';
  let sho = null, shoLoading = false;
  const shoCache = {};
  const shoIdx = () => (sho ? sho.years.indexOf(Math.max(state.year, 2030)) : -1);
  function shoExpr() {
    if (!sho) {
      if (!shoLoading) {
        shoLoading = true;
        fetch(`data/shometsu.json?v=${DATA_V}`).then((r) => r.json()).then((d) => { sho = d; syncUI(); render(); });
      }
      return -9999;
    }
    const i = shoIdx();
    if (!shoCache[i]) {
      const e = ['match', ['get', 'code']];
      for (const [c, o] of Object.entries(sho.muni)) e.push(c, o.y[i]);
      e.push(-9999);
      shoCache[i] = e;
    }
    return shoCache[i];
  }
  // ---- 働き手（15〜64歳）の将来（scripts/build_workers.py）: 将来推計人口メッシュの集計、2025年からの増減
  const isWork = () => state.metric === 'work';
  let work = null, workLoading = false;
  const workCache = {};
  const workIdx = () => (work ? work.years.indexOf(Math.max(state.year, 2030)) : -1);
  function workExpr() {
    if (!work) {
      if (!workLoading) {
        workLoading = true;
        fetch(`data/workers.json?v=${DATA_V}`).then((r) => r.json()).then((d) => { work = d; syncUI(); render(); });
      }
      return -9999;
    }
    const i = workIdx();
    if (!workCache[i]) {
      const e = ['match', ['get', 'code']];
      for (const [c, o] of Object.entries(work.muni)) e.push(c, o.c[i]);
      e.push(-9999);
      workCache[i] = e;
    }
    return workCache[i];
  }
  // ---- 世帯数とひとり暮らし高齢者（2020年は国勢調査、2025〜2050年は独自試算。scripts/build_solo.py）
  const isSolo = () => state.metric === 'solo';
  let solo = null, soloLoading = false;
  const soloCache = {};
  const soloYear = () => Math.min(2050, Math.max(2020, state.year));
  const soloIdx = () => (solo ? solo.years.indexOf(soloYear()) : -1);
  function soloExpr() {
    if (!solo) {
      if (!soloLoading) {
        soloLoading = true;
        fetch(`data/solo.json?v=${DATA_V}`).then((r) => r.json()).then((d) => { solo = d; syncUI(); render(); });
      }
      return -9999;
    }
    const i = soloIdx();
    if (!soloCache[i]) {
      const e = ['match', ['get', 'code']];
      for (const [c, o] of Object.entries(solo.muni)) e.push(c, o.v[i]);
      e.push(-9999);
      soloCache[i] = e;
    }
    return soloCache[i];
  }
  // ---- 土地仕入れの目安（scripts/build_shiire.py）: 世帯の増減（2025年から）、地価の5年間の上昇率（住宅地の中央値）、
  //      人口の増減と地価の組み合わせ（6区分）。地価は地価公示・都道府県地価調査（国土数値情報 L01・L02、CC BY 4.0）
  const isShiire = () => SHIIRE_KEYS.includes(state.metric);
  const isGap = () => state.metric === 'gap';
  const GAP_CLASSES = [
    // 色の決まり（サイト全体）: 青＝良い・増える、赤＝悪い・減る。ここでは 青系＝候補、オレンジ＝注意、灰・赤＝慎重に
    { c: '#1d4ed8', n: '人口↑・地価↑', d: '候補：伸びている（競争も多い）' },
    { c: '#38bdf8', n: '人口↑・地価→', d: '候補：伸びしろ（地価がまだ追いついていない）' },
    { c: '#2dd4bf', n: '人口↑・地価↓', d: '候補：割安かも（下がる理由を確かめる）' },
    { c: '#f59e0b', n: '人口↓・地価↑', d: '注意：ズレ（人口より先に地価が上がっている）' },
    { c: '#a8a29e', n: '人口↓・地価→', d: '慎重に：横ばい' },
    { c: '#b91c1c', n: '人口↓・地価↓', d: '慎重に：縮んでいる' },
  ];
  let shiire = null, shiireLoading = false;
  const shiireCache = {};
  const shiireYear = () => Math.min(2050, Math.max(2030, state.year));
  const shiireIdx = () => (shiire ? shiire.years.indexOf(shiireYear()) : -1);
  function shiireExpr() {
    if (!shiire) {
      if (!shiireLoading) {
        shiireLoading = true;
        fetch(`data/shiire.json?v=${DATA_V}`).then((r) => r.json()).then((d) => { shiire = d; syncUI(); render(); });
      }
      return -9999;
    }
    const k = state.metric, i = shiireIdx(), ck = k === 'lpr' ? k : k + i;
    if (!shiireCache[ck]) {
      const e = ['match', ['get', 'code']];
      for (const [c, o] of Object.entries(shiire.muni)) {
        const v = k === 'hh' ? o.c[i] : k === 'lpr' ? o.r : o.g[i] || null;
        if (v != null) e.push(c, v);
      }
      e.push(-9999);
      shiireCache[ck] = e;
    }
    return shiireCache[ck];
  }
  // 「判断材料をまとめて表示」: 人口×地価の色分けに、地価の点（5年の変動）・居住誘導区域・再開発・開発計画・洪水・土砂災害をまとめて重ねる
  const PRESET_INFRA = ['yudo', 'saikai', 'kaihatsu'], PRESET_HZ = ['flood', 'dosha'];
  // 重ねたものが全部出ているか（出ていれば、ボタンをもう一度押すと外す）
  const presetOn = () => state.lp && state.lpc === 'r5' && PRESET_INFRA.every((id) => state.infra.includes(id)) && PRESET_HZ.every((id) => state.hazards.includes(id));
  function shiirePreset() {
    if (presetOn()) {
      state.lp = false; state.lpc = 'p';
      state.infra = state.infra.filter((id) => !PRESET_INFRA.includes(id));
      state.hazards = state.hazards.filter((id) => !PRESET_HZ.includes(id));
      return;
    }
    state.metric = 'gap';
    state.unit = 'muni';
    if (state.year < 2030 || state.year > 2050) state.year = 2040;
    state.lp = true; state.lpc = 'r5';
    for (const id of PRESET_INFRA) if (!state.infra.includes(id)) state.infra = [...state.infra, id];
    for (const id of PRESET_HZ) if (!state.hazards.includes(id)) state.hazards = [...state.hazards, id];
  }
  // ---- 気候の将来（独自試算、scripts/build_climate.py）: アメダス平年値（1991〜2020年）を、気象庁リーフレットの
  //      21世紀末の気温上昇（2℃上昇・4℃上昇シナリオ）だけずらして数え直したもの。2025年以前は平年値、2075〜2090年まで選べる
  const isClim = () => state.metric === 'clim';
  let clim = null, climLoading = false;
  const climCache = {};
  const climYear = () => (state.year <= 2025 ? 0 : Math.min(state.year, 2090));
  const climYearLabel = (y) => (y ? (y >= 2090 ? '21世紀末（2076〜2095年頃）' : `${y}年ごろ`) : '平年値（1991〜2020年）');
  const CLIM_SCEN = { 2: '2℃上昇', 4: '4℃上昇' };
  // 年 y・シナリオ sc の値。データは平年値と 2030/2040/2050/2060/2070/2090 年なので、その間は直線でつなぐ
  function climVal(o, k, y, sc) {
    if (k === 'rain') {
      const r = clim.regions[o.r], f = climFrac(y, sc);
      return Math.round((1 + (r.rain[sc === 2 ? 0 : 1] - 1) * f) * 10) / 10;
    }
    const a = o[k];
    if (!y) return a[0];
    const ys = clim.years, off = sc === 2 ? 1 : 1 + ys.length;
    let i = ys.findIndex((x) => x >= y);
    if (i <= 0) return a[off];
    const t = (y - ys[i - 1]) / (ys[i] - ys[i - 1]), v = a[off + i - 1] + (a[off + i] - a[off + i - 1]) * t;
    return k === 'temp' ? Math.round(v * 10) / 10 : Math.round(v);
  }
  function climFrac(y, sc) {
    if (!y) return clim.rainf.now;
    const ys = clim.years, f = clim.rainf[sc];
    let i = ys.findIndex((x) => x >= y);
    if (i <= 0) return f[0];
    return f[i - 1] + (f[i] - f[i - 1]) * (y - ys[i - 1]) / (ys[i] - ys[i - 1]);
  }
  const CLIM_VARS = {
    hot35: { name: '猛暑日', full: '猛暑日（最高気温35℃以上）の日数', unit: '日', fmt: (v) => v + '日',
      stops: [0, 1, 3, 5, 10, 15, 20, 30, 40, 50], colors: ['#1e293b', '#fef3c7', '#fde68a', '#fcd34d', '#f59e0b', '#ea580c', '#dc2626', '#b91c1c', '#7f1d1d', '#3b0a0a'] },
    hot30: { name: '真夏日', full: '真夏日（最高気温30℃以上）の日数', unit: '日', fmt: (v) => v + '日',
      stops: [0, 10, 20, 30, 40, 50, 60, 80, 100, 130], colors: ['#1e3a8a', '#3b82f6', '#93c5fd', '#fef3c7', '#fde68a', '#f59e0b', '#ea580c', '#dc2626', '#991b1b', '#450a0a'] },
    trop: { name: '熱帯夜', full: '熱帯夜（最低気温25℃以上）の日数', unit: '日', fmt: (v) => v + '日',
      stops: [0, 1, 5, 10, 20, 30, 50, 70, 100, 140], colors: ['#1e293b', '#e0e7ff', '#c4b5fd', '#a78bfa', '#8b5cf6', '#c026d3', '#db2777', '#be123c', '#881337', '#4c0519'] },
    frost: { name: '冬日', full: '冬日（最低気温0℃未満）の日数', unit: '日', fmt: (v) => v + '日',
      stops: [0, 1, 10, 30, 60, 90, 120, 150], colors: ['#7f1d1d', '#f59e0b', '#fef3c7', '#bae6fd', '#38bdf8', '#0284c7', '#1d4ed8', '#1e1b4b'] },
    temp: { name: '年平均気温', full: '年平均気温', unit: '℃', fmt: (v) => v + '℃',
      stops: [-99, 6, 8, 10, 12, 14, 16, 18, 20, 22], colors: ['#1e1b4b', '#1d4ed8', '#3b82f6', '#7dd3fc', '#e0f2fe', '#fef3c7', '#fcd34d', '#f59e0b', '#dc2626', '#7f1d1d'] },
    rain: { name: '大雨', full: '激しい雨の回数（20世紀末と比べた倍率）', unit: '倍', fmt: (v) => v + '倍',
      stops: [-99, 1.2, 1.4, 1.6, 1.8, 2, 2.5, 3, 4], colors: ['#e0f2fe', '#bae6fd', '#7dd3fc', '#38bdf8', '#0ea5e9', '#0284c7', '#1d4ed8', '#1e3a8a', '#172554'] },
  };
  const climScale = () => {
    const v = CLIM_VARS[state.cvar];
    return { title: v.full, stops: v.stops, colors: v.colors, fmt: v.fmt };
  };
  function climExpr() {
    if (!clim) {
      if (!climLoading) {
        climLoading = true;
        fetch(`data/climate.json?v=${DATA_V}`).then((r) => r.json()).then((d) => { clim = d; syncUI(); render(); });
      }
      return -9999;
    }
    const y = climYear(), key = `${state.cvar}.${state.cscen}.${y}`;
    if (!climCache[key]) {
      const e = ['match', ['get', 'code']];
      for (const [c, o] of Object.entries(clim.muni)) e.push(c, climVal(o, state.cvar, y, state.cscen));
      e.push(-9999);
      climCache[key] = e;
    }
    return climCache[key];
  }
  const fixedYear = () => isOld() || (isStat() && !isVac()) || isBuild() || state.metric === 'lpr';
  // 指標「白地図」: 色分けを出さず、国土地理院の白地図だけにする
  const isBlank = () => state.metric === 'blank';

  // ---- 財政力指数（総務省「主要財政指標一覧」）: 市区町村単位、年に関係なく最新年度の値
  let fiscal = null, fiscalMatch = null;
  fetch('data/fiscal.json?v=5').then((r) => r.json()).then((d) => {
    fiscal = d;
    const e = ['match', ['get', 'code']];
    for (const [k, v] of Object.entries(d.muni)) if (v.f != null) e.push(k, v.f);
    e.push(-9999);
    fiscalMatch = e;
    render();
  });
  const isFiscal = () => state.metric === 'fiscal';
  // ---- 財政リスクの目安: 財政力指数・経常収支比率・実質公債費比率・将来負担比率・人口の減り方を 0〜2点ずつ（scripts/build_fiscal_risk.py）
  let risk = null, riskMatch = null;
  fetch(`data/fiscal_risk.json?v=${DATA_V}`).then((r) => r.json()).then((d) => {
    risk = d;
    const e = ['match', ['get', 'code']];
    for (const [k, v] of Object.entries(d.muni)) e.push(k, v.sc);
    e.push(-9999);
    riskMatch = e;
    render();
  });
  const riskIdx = () => (risk ? Math.max(0, risk.years.indexOf(state.year)) : 0);
  const riskCache = {};
  function riskExpr() {
    if (!risk) return -9999;
    const i = riskIdx();
    if (!riskCache[i]) {
      const e = ['match', ['get', 'code']];
      for (const [k, v] of Object.entries(risk.muni)) e.push(k, v.y[i]);
      e.push(-9999);
      riskCache[i] = e;
    }
    return riskCache[i];
  }
  const isRisk = () => state.metric === 'risk';
  // 年ごと: 財政力指数は2030年以降が独自試算、人口はその年までの30年間の増減、ほかの3つは令和6年度の値のまま
  const RISK_ITEMS = [
    { n: (i) => i ? '財政力指数（試算）' : '財政力指数', v: (o, i) => o.fy[i]?.toFixed(2) },
    { n: () => '経常収支比率', v: (o) => o.k != null ? o.k + '%' : null },
    { n: () => '実質公債費比率', v: (o) => o.j != null ? o.j + '%' : null },
    { n: () => '将来負担比率', v: (o) => o.s != null ? o.s + '%' : 'なし' },
    { n: (i, y) => `人口 ${y - 30}→${y}年`, v: (o, i) => o.py[i] != null ? (o.py[i] > 0 ? '+' : '') + o.py[i] + '%' : null },
  ];
  const riskLevel = (sc) => sc >= 7 ? '高い' : sc >= 5 ? 'やや高い' : sc >= 3 ? '中くらい' : '低い';
  // 2030年以降を選ぶと、人口推計から計算した独自試算の目安を表示する
  const fiscalEstIdx = () => (fiscal && state.year >= 2030 ? fiscal.estYears.indexOf(state.year) : -1);
  const estCache = {};
  function fiscalExpr() {
    const i = fiscalEstIdx();
    if (i < 0) return fiscalMatch || -9999;
    if (!estCache[i]) {
      const e = ['match', ['get', 'code']];
      for (const [k, v] of Object.entries(fiscal.muni)) if (v.e && v.e[i] != null) e.push(k, v.e[i]);
      e.push(-9999);
      estCache[i] = e;
    }
    return estCache[i];
  }
  const muniOnly = () => isShiire() || isClim() || isSolo() || isWork() || isSho() || isFiscal() || isRisk() || isOld() || isStat() || isBuild() || isBlank();
  const showMesh = () => state.unit === 'mesh' && !muniOnly();

  const areaKey = (layer) => (layer === 'muni' ? 'area' : 'a');

  function valueExpr(layer) {
    if (isFiscal()) return fiscalExpr();
    if (isOld()) return housingMatch || -9999;
    if (vacEst()) return vfutExpr();
    if (isSho()) return shoExpr();
    if (isWork()) return workExpr();
    if (isSolo()) return soloExpr();
    if (isShiire()) return shiireExpr();
    if (isClim()) return climExpr();
    if (isStat()) return statMatch[state.metric] || -9999;
    if (isBuild()) return consExpr();
    if (isRisk()) return riskExpr();
    if (isBlank()) return -9999;
    const y = state.year, p = ['coalesce', ['get', 'p' + y], -1];
    if (state.metric === 'density') return ['case', ['<', p, 0], -9999, ['/', p, ['max', ['coalesce', ['get', areaKey(layer)], 1], 0.01]]];
    if (state.metric === 'change') {
      const b = ['coalesce', ['get', 'p' + state.base], 0];
      return ['case', ['>', b, 0], ['*', 100, ['-', ['/', p, b], 1]], -9999];
    }
    return ['coalesce', ['get', 'r' + Math.max(y, 2020)], -9999];
  }

  function colorExpr(layer) {
    if (isBlank()) return '#000000';
    const s = scale();
    const e = ['step', valueExpr(layer), s.colors[0]];
    for (let i = 1; i < s.stops.length; i++) e.push(s.stops[i], s.colors[i]);
    return ['case', ['<=', valueExpr(layer), -9999], '#334155', e];
  }

  function opacityExpr(layer, base) {
    const p = ['to-number', ['get', 'p' + Math.min(state.year, 2070)], 0];
    if (state.metric === 'change') {
      const b = ['to-number', ['get', 'p' + state.base], 0];
      return ['case', ['all', ['<=', p, 0], ['<=', b, 0]], 0, base];
    }
    return ['case', ['>', p, 0], base, 0];
  }

  const MESH_LAYERS = ['m10-fill', 'm1k-fill'];

  let ready = false;
  function render() {
    if (!ready) return;
    if (state.metric === 'crime') loadCrimeChome();
    if (isCdb()) loadCdb();
    const isMesh = showMesh();
    map.setPaintProperty('muni-fill', 'fill-color', colorExpr('muni'));
    // ハザード表示中は人口の色を薄くして、ハザードの色を読みやすくする
    // 土地仕入れの色分けは、ハザードを重ねても区分の色が分かるように薄くしすぎない
    const dim = state.hazards.length ? (isShiire() ? 0.7 : 0.35) : 1;
    const bk = isBlank() ? 0 : 1; // 白地図のときは色分けを出さない
    const muniOp = (k) => ['case', ['has', 'p2020'], 0.92 * dim * k * bk, 0.35 * dim * k * bk];
    // 建物の形を出しているときは、拡大したら色分けを薄くして建物を見やすくする
    map.setPaintProperty('muni-fill', 'fill-opacity', isMesh ? 0 : state.bldg || state.age
      ? ['interpolate', ['linear'], ['zoom'], BLDG_MINZOOM - 1, muniOp(1), BLDG_MINZOOM + 0.5, muniOp(0.35)] : muniOp(1));
    for (const id of MESH_LAYERS) {
      map.setLayoutProperty(id, 'visibility', isMesh ? 'visible' : 'none');
      if (isMesh) {
        map.setPaintProperty(id, 'fill-color', colorExpr('mesh'));
        map.setPaintProperty(id, 'fill-opacity', opacityExpr('mesh', 0.95 * dim));
      }
    }
    for (const h of HAZARDS) {
      h.tiles.forEach((_, i) => {
        map.setLayoutProperty(`hz-${h.id}-${i}`, 'visibility', state.hazards.includes(h.id) ? 'visible' : 'none');
        map.setPaintProperty(`hz-${h.id}-${i}`, 'raster-opacity', isShiire() ? 0.6 : 0.9);
      });
    }
    ensureTransport();
    ensureBuildings();
    ensureAge();
    ensureLabels();
    ensureChome();
    ensureInfra();
    ensureLand();
    ensureDev();
    map.setLayoutProperty('blank', 'visibility', isBlank() ? 'visible' : 'none');
    ensureTerrain();
    // 白地図のタイルはズーム5から。それより引いたときは陸地を薄い灰色で塗る
    map.setPaintProperty('land', 'fill-color', isBlank() ? '#e2e8f0' : '#1e293b');
    map.setPaintProperty('land', 'fill-opacity', isBlank() ? ['interpolate', ['linear'], ['zoom'], 4.8, 1, 5.5, 0] : 1);
    map.setPaintProperty('muni-hover', 'line-color', isBlank() ? '#0f172a' : '#ffffff');
    map.setPaintProperty('bg', 'background-color', isBlank() ? '#f8fafc' : '#0b1220');
    for (const tr of TRANSPORT) {
      for (const id of trLayerIds(tr)) if (map.getLayer(id)) map.setLayoutProperty(id, 'visibility', state.transport.includes(tr.id) ? 'visible' : 'none');
    }
    if (map.getLayer('tr-ic-label')) {
      map.setPaintProperty('tr-ic-label', 'text-color', isBlank() ? '#0f172a' : '#f8fafc');
      map.setPaintProperty('tr-ic-label', 'text-halo-color', isBlank() ? '#ffffff' : '#0b1220');
    }
    map.setPaintProperty('muni-line', 'line-opacity', isMesh ? 0.35 : 0.8);
    map.setPaintProperty('muni-line', 'line-color', isBlank() ? '#94a3b8' : isMesh ? '#64748b' : '#0b1220');
    drawLegend();
    drawHazardLegend();
    drawTrLegend();
    drawNation();
    writeHash();
  }

  // ---- UI
  const $ = (id) => document.getElementById(id);
  const yearIn = $('year'), yearOut = $('yearOut'), kind = $('kind'), baseSel = $('base');
  YEARS.forEach((y) => baseSel.add(new Option(y + '年', y)));
  const hzBox = $('hazards');
  for (const h of HAZARDS) {
    const b = document.createElement('button');
    b.dataset.v = h.id; b.textContent = h.name; b.title = h.full;
    hzBox.appendChild(b);
  }
  hzBox.addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    const v = b.dataset.v;
    state.hazards = state.hazards.includes(v) ? state.hazards.filter((x) => x !== v) : [...state.hazards, v];
    syncUI(); render();
  });

  const trBox = $('transport');
  for (const tr of TRANSPORT) {
    const b = document.createElement('button');
    b.dataset.v = tr.id;
    b.innerHTML = `<i style="background:${tr.color}"></i>${tr.name}`;
    trBox.appendChild(b);
  }
  trBox.addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b || b.dataset.pts) return;
    const v = b.dataset.v;
    state.transport = state.transport.includes(v) ? state.transport.filter((x) => x !== v) : [...state.transport, v];
    syncUI(); render();
  });

  const infBox = $('infra');
  const chipBoxes = { life: $('lifeChips'), ind: $('indChips'), sport: $('sportChips'), geo: $('geoChips') };
  for (const it of INFRA) {
    const b = document.createElement('button');
    b.dataset.v = it.id;
    b.innerHTML = `<i class="${it.line ? 'ln' : it.fill || it.area ? 'fl' : 'pt'}" style="background:${it.id === 'zone' ? 'linear-gradient(90deg,#00995c 0 33%,#fff176 33% 66%,#e53935 66%)' : it.id === 'relief' ? 'linear-gradient(90deg,#2563eb,#86efac,#fbbf24,#c2410c)' : it.id === 'yudo' ? 'linear-gradient(90deg,#22c55e 0 60%,#f97316 60%)' : it.color}"></i>${it.name}`;
    // 用途地域は「土地」の行（地価と同じ行）に置く。地価ボタンがあるので行ごとのクリックは使わない
    // バスは「交通」の行に置く（交通の行のクリックは data-pts のボタンを無視する）
    if (it.g === 'land' || it.g === 'tr') { b.dataset.pts = '1'; $(it.g === 'land' ? 'land' : 'transport').appendChild(b); b.addEventListener('click', () => infBox.dispatchEvent(new CustomEvent('chip', { detail: b }))); continue; }
    (chipBoxes[it.g] || infBox).appendChild(b);
  }
  for (const box of Object.values(chipBoxes)) box.parentElement.hidden = !box.children.length;
  for (const box of Object.values(chipBoxes)) box.addEventListener('click', (ev) => infBox.dispatchEvent(new CustomEvent('chip', { detail: ev.target.closest('button') })));
  infBox.addEventListener('chip', (ev) => {
    const b = ev.detail;
    if (!b) return;
    const v = b.dataset.v;
    state.infra = state.infra.includes(v) ? state.infra.filter((x) => x !== v) : [...state.infra, v];
    syncUI(); render();
  });
  infBox.addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    const v = b.dataset.v;
    state.infra = state.infra.includes(v) ? state.infra.filter((x) => x !== v) : [...state.infra, v];
    syncUI(); render();
  });
  $('bldg').addEventListener('click', () => { state.bldg = !state.bldg; syncUI(); render(); });
  // 旧耐震の割合は市区町村の色分けを切り替える（もう一度押すと人口密度に戻る）
  $('oldhouse').addEventListener('click', () => {
    state.metric = isOld() ? 'density' : 'oldhouse';
    setYear(state.year);
    hideTip();
  });
  $('labels').addEventListener('click', () => { state.labels = !state.labels; syncUI(); render(); });
  $('chome').addEventListener('click', () => { state.chome = !state.chome; syncUI(); render(); });
  $('age').addEventListener('click', () => { state.age = !state.age; syncUI(); render(); });
  $('lp').addEventListener('click', () => { state.lp = !state.lp; syncUI(); render(); });
  $('lpColor').addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    state.lpc = b.dataset.v; render(); writeHash();
  });
  map.on('zoomend', () => { syncBldgNote(); $('infraNote').hidden = !state.infra.some((x) => x === 'bridge' || x === 'tunnel') || map.getZoom() >= INFRA_LINE_MIN; });
  map.on('moveend', () => { if (state.age && ready) ensureAge(); });
  function syncBldgNote() {
    const z = map.getZoom(), on = state.bldg || state.age;
    $('bldgNote').hidden = !on || z >= BLDG_MINZOOM;
    $('bldgNote').textContent = state.age ? `築年はオレンジの点の都市（${plateau ? plateau.cities.length : ''}都市）だけです。拡大すると建物ごとに色が付きます。` : '建物の形は、もっと拡大すると表示されます。';
    $('ageLegend').innerHTML = state.age ? '<div class="age-bar">' + AGE_STEPS.map((a) => `<span><i style="background:${a.c}"></i>${a.l}</span>`).join('') +
      `<span><i style="background:${AGE_NONE}"></i>不明</span></div><div class="note">1980年以前（赤・オレンジ）は旧耐震基準の目安。PLATEAU の建築年は都市計画基礎調査などによるもので、年が入っていない建物もあります。</div>` : '';
  }

  function drawHazardLegend() {
    const on = HAZARDS.filter((h) => state.hazards.includes(h.id));
    // 同じ凡例（浸水深）を使うものは1つにまとめる
    const groups = [];
    for (const h of on) {
      const key = h.legend.join();
      const g = groups.find((x) => x.key === key);
      if (g) g.items.push(h); else groups.push({ key, legend: h.legend, items: [h] });
    }
    $('hzLegend').innerHTML = groups.map((g) => `<div class="hz-item">` +
      g.items.map((h) => `<div class="title">${h.full}${h.note ? `<span class="note">${h.note}</span>` : ''}</div>`).join('') +
      `<div class="imgs">${g.legend.map((l) => `<img src="img/hazard/${l}.png" alt="凡例">`).join('')}</div></div>`).join('') +
      (on.length ? `<p class="hz-src">${HAZ_ATTR}。各市町村のハザードマップとは表示が違う場合があります。</p>` : '');
  }

  function syncUI() {
    yearIn.min = isClim() ? 2015 : 1995;
    yearIn.max = isClim() ? 2090 : 2070;
    const tk = document.querySelector('#yearBox .ticks');
    if (tk) tk.innerHTML = (isClim() ? ['平年値', '2040', '2065', '21世紀末'] : ['1995', '2020', '2045', '2070']).map((t) => `<span>${t}</span>`).join('');
    yearIn.value = state.year;
    yearOut.textContent = isClim() ? (climYear() || '平年値') : isSolo() ? soloYear() : isShiire() ? shiireYear() : isSho() || isWork() ? Math.max(state.year, 2030) : isVac() ? (state.year < 2030 ? 2023 : Math.min(state.year, 2050)) : state.year;
    const fut = state.year >= FUTURE_FROM;
    kind.textContent = fut ? '推計' : '実績';
    kind.classList.toggle('future', fut);
    baseSel.value = state.base;
    $('baseRow').hidden = state.metric !== 'change';
    $('kidsRow').hidden = !isKids();
    for (const b of $('devMetric').querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.v === 'gap' ? isShiire() : isCdb()));
    $('cdbRow').hidden = !isCdb();
    for (const b of $('cdbSub').querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.v === state.metric));
    $('shiireRow').hidden = !isShiire();
    for (const b of $('shiireSub').querySelectorAll('button[data-v]')) b.setAttribute('aria-pressed', String(b.dataset.v === state.metric));
    $('shiirePreset').textContent = presetOn() ? 'まとめて表示をやめる' : '判断材料をまとめて表示';
    $('shiireHelp').hidden = !isShiire();
    $('shiireHelp').innerHTML = presetOn()
      ? '<b>まとめて表示中：</b>町の色（人口×地価）の上に、①<b>地価の点</b>（5年でどれだけ上がったか）、②<b>居住誘導区域</b>（市が人を集めたい場所・緑の面）、③<b>再開発・区画整理</b>、④<b>競合の開発計画</b>（建設業DBの物件の点。拡大すると建築主の名前）、⑤<b>洪水</b>で浸かる範囲と⑥<b>土砂災害</b>の警戒区域を重ねています。色の見方は下の凡例にあります。' +
        '<br><b>探し方の目安：</b>青い町（人口も地価も伸びる）や水色の町（伸びしろ）の中で、緑の居住誘導区域の内側にあり、洪水・土砂災害の色がかからず、競合の点がまだ少ない場所が候補です。オレンジの町（人口が減るのに地価が上がっている）は理由を確かめてから、赤い町（人口も地価も下がる）は慎重に。点や面にマウスを乗せると中身が出ます。'
      : '「判断材料をまとめて表示」を押すと、土地を仕入れるか考えるときに見たいもの（地価の点・居住誘導区域・再開発・競合の開発計画・洪水・土砂災害）を、この色分けの上に一度に出します。もう一度押すと消えます。';
    $('shiirePreset').setAttribute('aria-pressed', String(presetOn()));
    placeYearLegend();
    for (const b of $('kidsSub').querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.v === state.metric));
    $('buildRow').hidden = !isBuild();
    $('climRow').hidden = !isClim();
    for (const b of $('cvar').querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.v === state.cvar));
    for (const b of $('cscen').querySelectorAll('button')) b.setAttribute('aria-pressed', String(+b.dataset.v === state.cscen));
    $('cuse').value = state.cuse;
    for (const b of $('cmode').querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.v === state.cmode));
    $('yearBox').hidden = fixedYear() || isBlank();
    $('bldg').setAttribute('aria-pressed', String(state.bldg));
    $('age').setAttribute('aria-pressed', String(state.age));
    $('lp').setAttribute('aria-pressed', String(state.lp));
    $('labels').setAttribute('aria-pressed', String(state.labels));
    $('chome').setAttribute('aria-pressed', String(state.chome));
    for (const b of document.querySelectorAll('#infra button, #lifeChips button, #indChips button, #sportChips button, #geoChips button, #land button[data-v], #transport button[data-pts]')) b.setAttribute('aria-pressed', String(state.infra.includes(b.dataset.v)));
    const lineOn = state.infra.some((x) => x === 'bridge' || x === 'tunnel');
    $('infraNote').hidden = !lineOn || map.getZoom() >= INFRA_LINE_MIN;
    $('oldhouse').setAttribute('aria-pressed', String(isOld()));
    syncBldgNote();
    if (isSho()) {
      kind.textContent = '独自試算';
      kind.classList.toggle('future', true);
    }
    if (isWork()) {
      kind.textContent = '推計';
      kind.classList.toggle('future', true);
    }
    if (isShiire()) {
      kind.textContent = '推計';
      kind.classList.toggle('future', true);
    }
    if (isSolo()) {
      kind.textContent = state.year > 2020 ? '独自試算' : '実績';
      kind.classList.toggle('future', state.year > 2020);
    }
    if (isClim()) {
      kind.textContent = climYear() ? `${climYear() >= 2090 ? '21世紀末' : '試算'}・${CLIM_SCEN[state.cscen]}` : '1991〜2020年';
      kind.classList.toggle('future', !!climYear());
    }
    if (isVac()) {
      kind.textContent = state.year >= 2030 ? '独自試算' : '実績';
      kind.classList.toggle('future', state.year >= 2030);
    }
    if (isFiscal() || isRisk()) {
      kind.textContent = state.year >= 2030 ? '独自試算' : '実績';
      kind.classList.toggle('future', state.year >= 2030);
    }
    for (const g of ['unit', 'metric']) {
      for (const b of $(g).querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.v === state[g] || (g === 'metric' && b.dataset.v === 'kids' && isKids())));
    }
    for (const b of $('hazards').querySelectorAll('button')) b.setAttribute('aria-pressed', String(state.hazards.includes(b.dataset.v)));
    for (const b of $('transport').querySelectorAll('button:not([data-pts])')) b.setAttribute('aria-pressed', String(state.transport.includes(b.dataset.v)));
  }

  function setYear(y) {
    state.year = y;
    if (state.metric === 'aging' && y < 2020) state.year = 2020;
    if ((isFiscal() || isRisk()) && y < 2025) state.year = 2025;
    if (isVac()) state.year = Math.min(2050, Math.max(2025, state.year));
    if ((isSho() || isWork()) && state.year < 2030) state.year = 2050;
    if (isSolo()) state.year = soloYear();
    if (isShiire()) state.year = shiireYear();
    if (!isClim() && state.year > 2070) state.year = 2070;
    if (isClim() && state.year < 2015) state.year = 2015;
    if (fixedYear()) stop();
    syncUI();
    render();
  }
  yearIn.addEventListener('input', () => setYear(+yearIn.value));
  baseSel.addEventListener('change', () => { state.base = +baseSel.value; render(); });
  for (const [k, label] of [['u', '用途'], ['s', '構造']]) {
    const og = document.createElement('optgroup');
    og.label = label;
    BUILD_USES.filter((u) => u.k === k).forEach((u) => og.appendChild(new Option(u.name, u.id)));
    $('cuse').appendChild(og);
  }
  $('cuse').addEventListener('change', () => { state.cuse = $('cuse').value; hideTip(); render(); });
  $('cmode').addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    state.cmode = b.dataset.v;
    syncUI(); hideTip(); render();
  });
  for (const g of ['unit', 'metric']) {
    $(g).addEventListener('click', (ev) => {
      const b = ev.target.closest('button');
      if (!b) return;
      state[g] = b.dataset.v;
      if (g === 'metric' && state.metric === 'change' && state.year === state.base) state.year = 2050;
      if (g === 'metric' && isClim() && state.year <= 2025) state.year = 2050;
      setYear(state.year);
      hideTip();
    });
  }

  for (const [id, key] of [['cvar', 'cvar'], ['cscen', 'cscen']]) {
    $(id).addEventListener('click', (ev) => {
      const b = ev.target.closest('button');
      if (!b) return;
      state[key] = key === 'cscen' ? +b.dataset.v : b.dataset.v;
      syncUI(); hideTip(); render();
    });
  }

  $('kidsSub').addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    state.metric = b.dataset.v;
    setYear(state.year);
    hideTip();
  });

  $('cdbSub').addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    state.metric = b.dataset.v;
    setYear(state.year);
    hideTip();
  });

  // 開発欄の「土地仕入れ」「建設業」を選んでいるときは、年のスライダーと凡例を開発欄の中（切り替え行のすぐ下）に移す。
  // スマホで押したボタンから離れた上のほうに出ないようにするため。ほかの指標では元の場所（指標の下）に戻す
  function placeYearLegend() {
    const inDev = isShiire() || isCdb();
    const before = !inDev ? $('devSection') : isShiire() ? $('shiireHelp') : $('devBox');
    if ($('legend').nextElementSibling === before && $('yearBox').nextElementSibling === $('legend')) return;
    before.parentNode.insertBefore($('yearBox'), before);
    before.parentNode.insertBefore($('legend'), before);
  }

  // 開発欄の「土地仕入れ」「建設業」は市区町村の色分け（指標）を切り替える。もう一度押すと白地図に戻す
  $('devMetric').addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    const on = b.dataset.v === 'gap' ? isShiire() : isCdb();
    state.metric = on ? 'blank' : b.dataset.v;
    if (!on && b.dataset.v === 'gap' && (state.year < 2030 || state.year > 2050)) state.year = 2040;
    setYear(state.year);
    hideTip();
  });

  $('shiireSub').addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    if (b.id === 'shiirePreset') shiirePreset();
    else state.metric = b.dataset.v;
    setYear(state.year);
    hideTip();
  });

  let timer = null;
  $('play').addEventListener('click', () => {
    if (timer) { stop(); return; }
    $('play').textContent = '❚❚';
    $('play').setAttribute('aria-label', '停止');
    const last = isClim() ? 2090 : 2070;
    if (state.year >= last) setYear(state.metric === 'aging' ? 2020 : isFiscal() || isRisk() ? 2025 : isClim() ? 2020 : 1995);
    timer = setInterval(() => {
      if (state.year >= (isClim() ? 2090 : 2070)) { stop(); return; }
      setYear(state.year + 5);
    }, 800);
  });
  function stop() {
    clearInterval(timer); timer = null;
    $('play').textContent = '▶';
    $('play').setAttribute('aria-label', '再生');
  }

  function drawLegend() {
    if (isBlank()) { $('legend').innerHTML = '<div class="note">色分けなし（背景：国土地理院の白地図・陰影起伏図・川）。災害・交通・建物などを重ねて見るときに使えます。</div>'; return; }
    if (isGap()) { $('legend').innerHTML = gapLegend(); return; }
    const s = scale();
    const title = state.metric === 'change' ? `増減率（${state.base}年比）`
      : isFiscal() ? (fiscalEstIdx() >= 0 ? `財政力指数の目安（${state.year}年・独自試算）` : `財政力指数（${fiscal ? fyLabel(fiscal.latest) : ''}・市区町村）`) : isBuild() ? buildTitle() : s.title;
    const bar = s.colors.map((c) => `<span style="background:${c}"></span>`).join('');
    const labs = [s.stops[1], s.stops[Math.floor(s.stops.length / 2)], s.stops[s.stops.length - 1]].map(s.fmt);
    if (s === BUILD_CHANGE) labs[1] = '±10%';
    $('legend').innerHTML = `<div class="title">${title}</div><div class="bar">${bar}</div>` +
      (isWork() ? '<div class="lab"><span>60%減以上</span><span>30%減</span><span>増える</span></div>' :
      isSho() ? '<div class="lab"><span>増える</span><span>半分以下→</span><span>70%減以上</span></div>' :
      isRisk() ? '<div class="lab"><span>0点（低い）</span><span>4点</span><span>7点以上（高い）</span></div>'
        : `<div class="lab"><span>${labs[0]}未満</span><span>${labs[1]}</span><span>${labs[2]}以上</span></div>`) +
      (isFiscal() ? '<div class="note">1に近いほど自前の税収でまかなえている（1以上は普通交付税なし）。政令市の区は市全体の値。' +
        (fiscalEstIdx() >= 0 ? '<br>目安は将来推計人口から計算した独自試算で、公式の予測ではありません（「データについて」参照）。' : '2030年以降は将来の目安（独自試算）になります。') + '</div>' : '') +
      (isRisk() ? '<div class="note">「財政の余裕」（財政力指数・経常収支比率・実質公債費比率・将来負担比率の4つ）と「人口の減り方」（その年までの30年間）を、それぞれ 0〜2点で数えた合計（0〜10点）。' +
        '点が高いほど、将来お金のやりくりが苦しくなりやすい町の目安で、「破綻」を判定するものではありません。政令市の区は市全体の財政の値です。' +
        (state.year >= 2030 ? '<br>2030年以降は独自試算です。財政力指数は人口推計から伸ばした目安、ほかの3つの財政指標は令和6年度の値のままで計算しています。' : '<br>2025年は令和6年度の実績。2030年以降は独自試算になります。') + '</div>' : '') +
      (isVac() && !vacEst() ? `<div class="note">2023年10月時点。全国 ${stats ? stats.vacant.nation : ''}%。別荘（二次的住宅）や賃貸・売却用の空き室も含みます。` +
        '使い道の決まっていない空き家の割合はマウスを乗せると出ます。人口1万5千人未満の町村は調査の対象外で灰色です。<br>年を2030年以降にすると、将来の目安（独自試算）になります。</div>' : '') +
      (vacEst() ? `<div class="note">独自試算の目安で、公式の予測ではありません。全国 ${vfut ? vfut.nation[vfutIdx()] : ''}%（2023年は${stats ? stats.vacant.nation : ''}%）。` +
        '将来の人口と1世帯あたりの人数から人が住む家の数を出し、住宅は2018→2023年のペースで増え続けるとして計算しました。取り壊しや建て控えが進めば、これより低くなります。' +
        '人口1万5千人未満の町村は元の調査がないため灰色です。</div>' : '') +
      (isSho() ? `<div class="note">${Math.max(state.year, 2030)}年までに、20〜39歳の女性が2020年からどれだけ減るか（独自試算）。全国 ${sho ? sho.nation[shoIdx()] : ''}%減。` +
        '人口戦略会議（2024年）は、2050年までに半分以下になる町を「消滅可能性自治体」と呼びました（赤から黒に近い色）。' +
        `${sho && state.year === 2050 ? `この計算では ${Object.values(sho.muni).filter((o) => o.y[shoIdx()] >= 50).length} 市区町村が当てはまります。` : ''}` +
        '同会議の公式の分類ではなく、公開データで計算し直した目安です。2025年以降は男女別の推計がないため、女性も20〜39歳全体と同じ割合で増減するとしています。</div>' : '') +
      (isSolo() ? `<div class="note">${soloYear() > 2020 ? '独自試算の目安です。' : '2020年の国勢調査。'}全国 ${solo ? solo.nation.v[soloIdx()] : ''}%（${solo ? Math.round(solo.nation.e[soloIdx()] / 10000) : ''}万世帯）。` +
        '2025年以降は、65歳以上の人口の推計に、社人研「日本の世帯数の将来推計（2024年推計）」の全国の独居の増え方をかけて計算しました。世帯数の見通しはマウスを乗せると出ます。2050年までです。</div>' : '') +
      (isWork() ? `<div class="note">2025年から${Math.max(state.year, 2030)}年までに、15〜64歳の人数がどれだけ増減するか。全国 ${work ? work.nation.c[workIdx()] : ''}%（15〜64歳の割合は ${work ? work.nation.s[0] + '%→' + work.nation.s[workIdx()] : ''}%）。` +
        '国土数値情報の将来推計人口メッシュ（社人研の推計がもと）を市区町村ごとに合計したもので、働いているかどうかではなく年齢で数えています。割合はマウスを乗せると出ます。</div>' : '') +
      (state.metric === 'foreign' ? `<div class="note">2026年1月1日時点の住民基本台帳。全国 ${stats ? stats.foreign.nation : ''}%。</div>` : '') +
      (state.metric === 'crime' ? crimeNote() : '') +
      (isCdb() ? cdbNote() : '') +
      (state.metric === 'sm' ? '<div class="note">住んでいる場所（1kmメッシュ、2020年の人口）から一番近いスーパー・ショッピングモール（OpenStreetMap に登録されたもの、2026年11月時点）までの直線距離を、人口で平均したもの。道のりや所要時間ではありません。OpenStreetMap に載っていないお店は数えていないので、実際より遠く出ることがあります。お店の場所は「暮らし」の「お店」で見られます。</div>' : '') +
      (state.metric === 'er' ? '<div class="note">住んでいる場所（1kmメッシュ、2020年の人口）から一番近い救急告示病院（2020年）までの直線距離を、人口で平均したもの。道のりや所要時間ではありません。離島は海をまたいだ直線距離です。</div>' : '') +
      (state.metric === 'kids' ? '<div class="note">独自試算の目安で、国や自治体の公式の評価ではありません。保育（入れなかった子の割合・定員）、近さ（小学校・小児科）、医療費助成、選ばれているか（子どもの増減・出生率）の4つを、全国の順位（医療費は対象年齢などの点数）で0〜100点にして平均しました。マウスを乗せると内訳が出ます。家賃・治安・教育の質などは入っていません。</div>' : '') +
      (state.metric === 'k_hoiku' ? '<div class="note">2026年4月1日時点。待機児童に、育児休業中・特定の園だけ希望・求職活動を休んでいる人（いわゆる隠れ待機児童）を足して、申込者数で割ったもの。濃い青は0人の町です。政令市の区は市全体の値。</div>' : '') +
      (state.metric === 'k_near' ? '<div class="note">子ども（1kmメッシュ、2025年の推計）が住んでいる場所から一番近い小学校（2023年）と、小児科のある病院・診療所（2020年）までの直線距離の平均。道のりではありません。</div>' : '') +
      (state.metric === 'k_iryo' ? '<div class="note">2025年4月1日時点。「○歳」はその年齢の年度末まで（就学前は6歳）。所得制限や自己負担があるかはマウスを乗せると出ます。政令市の区は市全体の値。</div>' : '') +
      (state.metric === 'k_mig' ? '<div class="note">住民基本台帳。2021年1月の0〜9歳の人数と、5年後の2026年1月の5〜14歳の人数を比べたもの。亡くなる子はごく少ないので、ほぼ子どもの引っ越しの差で、青いほど子育て世帯が移り住んでいます。外国人を含みます。</div>' : '') +
      (state.metric === 'k_tfr' ? '<div class="note">厚生労働省「人口動態保健所・市区町村別統計」の2018〜2022年の値（ベイズ推定値）。全国 1.33。</div>' : '') +
      (state.metric === 'migr' ? '<div class="note">2025年の1年間に、国内のほかの市区町村から引っ越してきた日本人から、出ていった日本人を引いた数を人口千人あたりにしたもの（‰）。青いほど人が移り住んでいる町です。人口の少ない町は数人の差で大きく振れます。</div>' : '') +
      (isBuild() ? buildNote() : '') +
      (state.metric === 'hh' ? `<div class="note">2025年から${shiireYear()}年までの世帯数の増減（独自試算）。全国 ${shiire ? fmtPct(shiire.nation.c[shiireIdx()]) : ''}。` +
        '人口が減っても1世帯の人数が減るので、世帯数はしばらく増える町が多くなります。将来推計人口を、社人研「日本の世帯数の将来推計（2024年推計）」の1世帯あたり人数の見通しで割って出しました。分譲・賃貸の需要のおおよその目安です。</div>' : '') +
      (state.metric === 'lpr' ? `<div class="note">市区町村の中の住宅地の地点（地価公示 2026年1月・都道府県地価調査 2026年7月）で、5年前からの変動率の真ん中の値。全国の地点の中央値 ${shiire ? fmtPct(shiire.nation.r) : ''}。` +
        '地点が少ない町は1〜2地点で決まるので振れやすく、地点のない町は灰色です。商業地の値と一番上がった地点はマウスを乗せると出ます。地点ごとの値は「土地」の「地価」で見られます。</div>' : '') +
      (isClim() ? climNote() : '') +
      (isOld() ? `<div class="note">2023年10月時点。1981年6月より前の旧耐震基準の目安です（1981年築は含みません）。全国 ${housing ? housing.nation : ''}%。` +
        '人口1万5千人未満の町村は調査の対象外で灰色です。</div>' : '');
  }

  const fmtPct = (v) => (v == null ? '—' : `${v > 0 ? '+' : ''}${v}%`);
  function gapLegend() {
    const i = shiireIdx(), n = [0, 0, 0, 0, 0, 0];
    if (shiire) for (const o of Object.values(shiire.muni)) if (o.g[i]) n[o.g[i] - 1]++;
    const th = shiire ? shiire.th : [-5, 5];
    return `<div class="title">人口の増減（2025→${shiireYear()}年）× 住宅地の地価（2021→2026年）</div>` +
      '<div class="note" style="margin-top:2px">青に近いほど仕入れの候補、オレンジは注意、赤は慎重に。</div>' +
      '<div class="gap-grid">' + GAP_CLASSES.map((g, k) => `<span><i style="background:${g.c}"></i><b>${g.n}</b> ${g.d}${shiire ? `<em>${n[k]}</em>` : ''}</span>`).join('') + '</div>' +
      `<div class="note">地価↑は5年で+${th[1]}%以上、↓は${th[0]}%未満、→はその間（住宅地の地点の中央値）。人口は将来推計人口。暗い灰色は地価の地点がない町。` +
      'オレンジの「ズレ」の町は、人口が減る見通しなのに地価が上がっている町で、工場の進出・観光・別荘・都心への通勤など、人口以外の理由で土地が買われていることが多い所です。' +
      '「判断材料をまとめて表示」を押すと、地価の点・居住誘導区域・再開発・開発計画（建設業DB）・洪水・土砂災害もまとめて重ねます。目安であり、投資の判断を保証するものではありません。</div>';
  }
  function cdbNote() {
    if (cdbFailed) return '<div class="note">建設業DBのデータを読み込めませんでした。時間をおいて開き直してください。</div>';
    const ns = stats && stats.cdb_k && stats.cdb_k.nationSum, n = (x) => Math.round(x).toLocaleString('ja-JP');
    const tot = ns ? `全国 許可のある会社 ${n(ns.k)}社・直近12か月の廃業・解散 ${n(ns.x)}件。` : '読み込み中…';
    return `<div class="note">${tot}${CDB_SITE}が毎日集めているデータから。会社の数は国税庁の法人番号（存続している法人）と国土交通省の建設業許可を名寄せしたもので、本店の所在地で数えています（支店・営業所は数えていません）。` +
      '個人事業主（一人親方）は含みません。廃業・解散は法人番号の閉鎖（清算結了・休眠会社の整理）で、合併で消えた会社は数えていません。2025年は休眠会社の一斉整理で多くなっています。' +
      '「建設関連の会社」には社名から建設業と推定した会社も含みます。マウスを乗せると内訳が出ます。</div>';
  }
  function crimeNote() {
    const ys = stats && stats.crime ? Object.values(stats.crime.years) : [];
    const n = ys.length, yr = [...new Set(ys)].sort().join('・');
    return `<div class="note">都道府県警察が公開している「犯罪オープンデータ」の、ひったくり・車上ねらい・部品ねらい・自動販売機ねらい・自動車盗・オートバイ盗・自転車盗の7つの件数（${yr}年の1年間）を、住んでいる人の数（2025年の推計）千人あたりにしたもの。空き巣・強盗・詐欺などは入っていません。` +
      `いまは${n}都道府県で、茨城・富山・山口の3県はまだなので灰色です。駅前や繁華街は住む人が少なく通う人が多いので、高く出ます。拡大して町丁目にマウスを乗せると、その町丁目の件数が出ます。</div>`;
  }

  function climNote() {
    const y = climYear();
    const head = y ? `${climYearLabel(y)}・${CLIM_SCEN[state.cscen]}シナリオ（${state.cscen === 2 ? 'パリ協定の目標が達成された世界。SSP1-2.6 に近い' : '温暖化対策をこれ以上とらなかった世界。SSP5-8.5 に近い'}）の目安です。`
      : '今の気候（アメダスの1991〜2020年の平年値）です。年を2030年以降にすると将来の目安になります。';
    const body = state.cvar === 'rain'
      ? '気象庁の地方ごとのリーフレットにある「激しい雨（多くの地方は1時間50mm以上。北海道・東北・北陸は30mm以上、沖縄は3時間100mm以上）の回数が20世紀末の何倍になるか」を、世界の気温の上がり方に合わせて途中の年に割り振ったものです。地方単位の値なので、同じ地方の中では同じ色になります。'
      : '独自試算です。近くのアメダス（全国914地点）の平年の気温に、気象庁「〇〇県の気候変動」（2025年3月）の21世紀末の気温上昇を足して日数を数え直し、人が住んでいる場所（1kmメッシュ）で平均しました。途中の年はIPCCの世界の気温の上がり方に合わせて割り振っています。標高の差は補正していません。' +
        (state.cvar === 'temp' ? '<br>データセンターの冷却（外気冷房）は、年平均気温が低い地域ほど電気が少なくて済みます。' : '');
    return `<div class="note">${head}${body}</div>`;
  }

  function buildNote() {
    const u = buildUse(), cons = consNow(), n = cons && cons.nation;
    const nat = n && n[state.cmode] != null ? `全国 ${BUILD_MODES[state.cmode](n[state.cmode])}` : '';
    return `<div class="note">${nat ? nat + '。' : ''}建築工事の届け出から集計した、その年に工事を始めた建物の床面積（新築・増築・改築）です。` +
      ({
        c: '10年前の3年平均と比べた増減です。着工の少ない町は1件で大きく振れます。10年前に着工がなかった町は灰色です。',
        v: '年ごとのばらつきをならすため3年の平均を、2025年の人口千人あたりにしています。町の大きさをならして比べる見方で、人口の少ない町は大きな工場や倉庫が1つ建つだけで大きく振れます。',
        t: '年ごとのばらつきをならした3年の平均です。大きな施設がどこに建っているかを見る見方で、大きな市ほど濃くなりやすくなります。',
        a: '年ごとのばらつきをならした3年の平均を、市区町村の面積1km²あたりにしています。開発がどれだけ密集しているかを見る見方で、山林の多い町は薄くなります。',
      })[state.cmode] +
      (u.k === 's' ? '構造は建物の骨組みの種類です。鉄筋コンクリート造・鉄骨鉄筋コンクリート造の住宅が多い町はマンションが多い目安になります。' : '') +
      (u.id === 'it' ? 'データセンターは主に「情報通信業」に入りますが、不動産業など別の用途で届け出られたものは入りません。' : '') + '</div>';
  }

  // ---- national totals and sparkline
  let muniTable = null, nation = null;
  fetch('data/muni.json').then((r) => r.json()).then((t) => {
    muniTable = t;
    nation = YEARS.map((y) => Object.values(t).reduce((a, m) => a + (m['p' + y] || 0), 0));
    drawNation();
  });

  function sparkPath(vals, w, h, pad) {
    const max = Math.max(...vals), min = Math.min(...vals);
    const sx = (i) => pad + (i / (vals.length - 1)) * (w - pad * 2);
    const sy = (v) => h - pad - ((v - min) / ((max - min) || 1)) * (h - pad * 2);
    const pts = vals.map((v, i) => [sx(i), sy(v)]);
    return { pts, sx, sy };
  }

  function sparkSVG(vals, w, h) {
    const { pts } = sparkPath(vals, w, h, 4);
    const split = YEARS.indexOf(FUTURE_FROM) - 1;
    const line = (a) => a.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ',' + p[1].toFixed(1)).join('');
    const i = YEARS.indexOf(Math.min(state.year, 2070));
    return `<path d="${line(pts.slice(0, split + 1))}" fill="none" stroke="#e2e8f0" stroke-width="2"/>` +
      `<path d="${line(pts.slice(split))}" fill="none" stroke="#a78bfa" stroke-width="2" stroke-dasharray="4 3"/>` +
      `<line x1="${pts[i][0]}" x2="${pts[i][0]}" y1="0" y2="${h}" stroke="#f59e0b" stroke-width="1"/>` +
      `<circle cx="${pts[i][0]}" cy="${pts[i][1]}" r="3.5" fill="#f59e0b"/>`;
  }

  // 西暦年度 → 和暦の年度表示
  function fyLabel(y) {
    if (y >= 2019) return y === 2019 ? '令和元年度' : `令和${y - 2018}年度`;
    return `平成${y - 1988}年度`;
  }

  // 財政力指数の推移（年度ごと、欠けている年は飛ばす）
  // 横軸は西暦。実績（年度）は実線、2030年以降の独自試算は点線
  function fiscalSpark(h, est) {
    const pts = h.map((v, i) => [fiscal.years[i], v]).filter((p) => p[1] != null);
    if (pts.length < 2) return '';
    const ept = (est || []).map((v, i) => [fiscal.estYears[i], v]).filter((p) => p[1] != null);
    const W = 180, H = 40, pad = 4;
    const x0 = fiscal.years[0], x1 = ept.length ? 2070 : fiscal.latest;
    const vs = pts.concat(ept).map((p) => p[1]), mn = Math.min(...vs), mx = Math.max(...vs);
    const lo = Math.min(mn, mx - 0.1), hi = Math.max(mx, mn + 0.1);
    const sx = (x) => pad + ((x - x0) / (x1 - x0)) * (W - pad * 2);
    const sy = (v) => H - pad - ((v - lo) / (hi - lo)) * (H - pad * 2);
    const path = (a) => a.map((p, k) => (k ? 'L' : 'M') + sx(p[0]).toFixed(1) + ',' + sy(p[1]).toFixed(1)).join('');
    const last = pts[pts.length - 1];
    let svg = `<path d="${path(pts)}" fill="none" stroke="#e2e8f0" stroke-width="2"/>`;
    if (ept.length) svg += `<path d="${path([last].concat(ept))}" fill="none" stroke="#a78bfa" stroke-width="2" stroke-dasharray="4 3"/>`;
    const cur = fiscalEstIdx() >= 0 ? ept.find((p) => p[0] === state.year) : last;
    if (cur) svg += `<circle cx="${sx(cur[0])}" cy="${sy(cur[1])}" r="3" fill="#f59e0b"/>`;
    return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${svg}</svg>` +
      `<div class="d sp-lab"><span>${x0}</span><span>${ept.length ? '実績｜目安' : ''}</span><span>${x1}</span></div>`;
  }

  // 建築時期ごとの住宅の割合（1980年以前は赤系）
  // 財政リスクの点数の移り変わり（2025〜2070年）
  function riskBars(h) {
    const w = 180 / h.length;
    return `<svg viewBox="0 0 180 40" preserveAspectRatio="none">` + h.map((v, i) => {
      const c = SCALES.risk.colors[Math.min(v, 7)], ht = 4 + v * 3.6, on = risk.years[i] === state.year;
      return `<rect x="${(i * w + 1).toFixed(1)}" y="${(40 - ht).toFixed(1)}" width="${(w - 2).toFixed(1)}" height="${ht.toFixed(1)}" fill="${c}" ${on ? 'stroke="#fff" stroke-width="1.5"' : ''}/>`;
    }).join('') + '</svg><div class="d">2025〜2070年の点数</div>';
  }
  function periodBars(d) {
    const W = 180, H = 40, n = d.length, bw = W / n, mx = Math.max(...d, 1);
    const bars = d.map((v, i) => {
      const h = (v / mx) * (H - 2);
      return `<rect x="${(i * bw + 1).toFixed(1)}" y="${(H - h).toFixed(1)}" width="${(bw - 2).toFixed(1)}" height="${h.toFixed(1)}" fill="${i < 2 ? '#ea580c' : '#93c5fd'}"/>`;
    }).join('');
    return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${bars}</svg>` +
      `<div class="d sp-lab"><span>${HOUSE_PERIODS[0]}</span><span>${HOUSE_PERIODS[3]}</span><span>${HOUSE_PERIODS[n - 1]}</span></div>`;
  }

  function buildBars(d) {
    const W = 180, H = 40, n = d.length, bw = W / n, mx = Math.max(...d.map((v) => v || 0), 1);
    const bars = d.map((v, i) => {
      const h = ((v || 0) / mx) * (H - 2);
      return `<rect x="${(i * bw + 1).toFixed(1)}" y="${(H - h).toFixed(1)}" width="${(bw - 2).toFixed(1)}" height="${h.toFixed(1)}" fill="${i >= n - 3 ? '#f472b6' : '#a78bfa'}"/>`;
    }).join('');
    const ys = consNow().years;
    return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${bars}</svg>` +
      `<div class="d sp-lab"><span>${ys[0]}</span><span>着工床面積の推移</span><span>${ys[ys.length - 1]}</span></div>`;
  }

  function fmtPop(v) {
    if (v >= 1e8) return (v / 1e8).toFixed(2) + '億人';
    if (v >= 1e4) return (v / 1e4).toFixed(v >= 1e6 ? 0 : 1) + '万人';
    return Math.round(v).toLocaleString('ja-JP') + '人';
  }

  function drawNation() {
    if (!nation) return;
    const i = YEARS.indexOf(Math.min(state.year, 2070));
    $('nationVal').textContent = fmtPop(nation[i]);
    $('spark').innerHTML = sparkSVG(nation, 300, 70);
  }

  // ---- tooltip
  const tip = $('tip');
  let hoverId = null;
  let chomeHover = null;
  function setChomeHover(q) {
    const k = q ? q.m + '|' + q.n : null;
    if (k === chomeHover || !map.getLayer('chome-hover')) return;
    chomeHover = k;
    map.setFilter('chome-hover', q ? ['all', ['==', ['get', 'n'], q.n], ['==', ['get', 'm'], q.m]] : ['==', ['get', 'n'], '']);
  }
  // マウスの下の町丁目: 名前と2020年の人口・世帯数（国勢調査の小地域集計）
  function chomeAt(pt, fm) {
    const f = state.chome && map.getZoom() >= CHOME_MINZOOM && map.getLayer('chome-fill') ? map.queryRenderedFeatures(pt, { layers: ['chome-fill'] })[0] : null;
    setChomeHover(f ? f.properties : null);
    if (!f) return '';
    const q = f.properties;
    let cr = '';
    if (state.metric === 'crime' && crimeChome && fm) {
      const c = fm.properties.code, d = crimeChome[c];
      if (d) { const yr = stats && stats.crime.muni[c] ? stats.crime.muni[c].y + '年' : ''; cr = `<br>街頭犯罪 ${yr} ${(d[normChome(q.n)] || 0).toLocaleString('ja-JP')}件（この町丁目）`; }
    }
    return `${q.n}　人口 ${(q.p || 0).toLocaleString('ja-JP')}人・${(q.h || 0).toLocaleString('ja-JP')}世帯（2020年）${cr}`;
  }
  // この場所の情報（用途地域・立地適正化・学区・地形・標高）。オンにしている面の重ねだけ、吹き出しの下にまとめる
  function hereHtml(e, fm) {
    const lines = [];
    const code = fm && fm.properties.code;
    for (const [k, o] of Object.entries(PTS)) {
      if (!o.here || !state.infra.includes(k) || !map.getLayer(k + '-pt') || map.getZoom() < (o.minzoom || 0)) continue;
      const l = o.here(map.queryRenderedFeatures(e.point, { layers: [k + '-pt'] }).map((f) => f.properties), code);
      if (l) lines.push(...[].concat(l));
    }
    if (state.infra.includes('geol')) { const r = geolAt(e.lngLat); lines.push(`<span id="geolLine" data-k="${r.key}">${geolText(r)}</span>`); }
    if (state.infra.includes('relief')) { const r = elevAt(e.lngLat); lines.push(`<span id="elevLine" data-k="${r.key}">${elevText(r)}</span>`); }
    return lines.length ? `<div class="here">${lines.map((l) => `<div class="d">${l}</div>`).join('')}</div>` : '';
  }
  function hideTip() {
    setChomeHover(null);
    tip.hidden = true;
    if (hoverId !== null) map.setFeatureState({ source: 'muni', sourceLayer: 'muni', id: hoverId }, { hover: false });
    hoverId = null;
  }

  function describe(p, isMuni) {
    if (isBlank()) return { main: fmtPop(p.p2020 || 0), lines: ['人口（2020年）'] };
    if (isOld()) {
      const h = housing && housing.muni[p.code];
      if (!h) return { main: 'データなし', lines: ['人口1万5千人未満の町村は調査の対象外'] };
      const lines = [`1981年以降 ${(100 - h.o).toFixed(1)}%`];
      if (h.n) lines.push(`住宅 ${h.n.toLocaleString('ja-JP')}戸`);
      const pf = housing.pref[p.pref];
      if (pf != null) lines.push(`${p.pref} ${pf}%／全国 ${housing.nation}%`);
      return { main: `1980年以前 ${h.o}%`, lines, periods: h.d };
    }
    if (isClim()) {
      const o = clim && clim.muni[p.code];
      if (!o) return { main: 'データなし', lines: [] };
      const v = CLIM_VARS[state.cvar], y = climYear(), f = (sc, yy) => v.fmt(climVal(o, state.cvar, yy, sc));
      const lines = [];
      if (state.cvar === 'rain') {
        const r = clim.regions[o.r];
        lines.push(`${r.ra}の「${r.rule}」の雨の回数`);
      } else lines.push(`平年値（1991〜2020年） ${f(4, 0)}`);
      if (y && y < 2090) lines.push(`${y}年ごろ 2℃上昇 ${f(2, y)}／4℃上昇 ${f(4, y)}`);
      lines.push(`21世紀末 2℃上昇 ${f(2, 2090)}／4℃上昇 ${f(4, 2090)}`);
      if (state.cvar !== 'rain') lines.push(`気温の上がり方は気象庁の${/[都道府県]$/.test(o.r) ? o.r : o.r + '地方'}の予測`);
      if (y) lines.push('独自試算の目安');
      return { main: `${v.name} ${f(state.cscen, y)}`, lines };
    }
    if (isSolo()) {
      const o = solo && solo.muni[p.code], i = soloIdx();
      if (!o) return { main: 'データなし', lines: [] };
      const y = solo.years[i], f = (n) => n.toLocaleString('ja-JP');
      const ch = Math.round(100 * (o.h[i] / o.h[0] - 1));
      const lines = [`ひとり暮らしの高齢者 ${f(o.e[i])}世帯（2020年 ${f(o.e[0])}）`, `世帯数 ${f(o.h[i])}${i ? `（2020年から${ch > 0 ? '+' : ''}${ch}%）` : ''}`];
      const pv = solo.pref[p.pref];
      if (pv) lines.push(`${p.pref} ${pv.v[i]}%／全国 ${solo.nation.v[i]}%`);
      if (i) lines.push('独自試算の目安');
      return { main: `${o.v[i]}%（${y}年）`, lines };
    }
    if (isShiire()) {
      const o = shiire && shiire.muni[p.code], i = shiireIdx();
      if (!o) return { main: 'データなし', lines: [] };
      const y = shiire.years[i], f = (n) => n.toLocaleString('ja-JP');
      const lines = [];
      if (isGap()) {
        lines.push(`人口 2025→${y}年 ${fmtPct(o.p[i])}`);
      } else if (state.metric !== 'hh') lines.push(`人口 2025→2050年 ${fmtPct(o.p[o.p.length - 1])}・世帯数 ${fmtPct(o.c[o.c.length - 1])}`);
      lines.push(`世帯数 2025年 ${f(o.h[1])} → ${y}年 約${f(o.h[i + 2])}（${fmtPct(o.c[i])}）`);
      if (o.r != null) {
        lines.push(`住宅地の地価 5年 ${fmtPct(o.r)}・1年 ${fmtPct(o.r1)}（${o.n}地点の中央値）`);
        if (o.rc != null) lines.push(`商業地の地価 5年 ${fmtPct(o.rc)}（${o.nc}地点）`);
        if (o.t && o.n > 1) lines.push(`<span class="sm">一番上がった住宅地：${o.t[0]}（${fmtPct(o.t[1])}、${f(o.t[2])}円/㎡）</span>`);
      } else lines.push('地価公示・地価調査の住宅地の地点なし');
      const pv = shiire.pref[p.pref];
      if (pv) lines.push(`${p.pref} 世帯 ${fmtPct(pv.c[i])}・地価 ${fmtPct(pv.r)}／全国 世帯 ${fmtPct(shiire.nation.c[i])}・地価 ${fmtPct(shiire.nation.r)}`);
      if (isGap()) {
        const g = GAP_CLASSES[o.g[i] - 1];
        return { main: g ? `${g.n}：${g.d.replace(/（.*/, '')}` : '地価の地点なし', lines };
      }
      if (state.metric === 'hh') return { main: `世帯数 ${fmtPct(o.c[i])}（${y}年）`, lines };
      return { main: o.r != null ? `住宅地の地価 5年で ${fmtPct(o.r)}` : '地価の地点なし', lines };
    }
    if (isWork()) {
      const o = work && work.muni[p.code], i = workIdx();
      if (!o) return { main: 'データなし', lines: [] };
      const y = work.years[i], v = o.c[i], f = (n) => n.toLocaleString('ja-JP');
      const lines = [`15〜64歳 2025年 ${f(o.b[0])}人 → ${y}年 約${f(o.b[i])}人`, `人口に占める割合 ${o.s[0]}% → ${o.s[i]}%`];
      if (o.g) lines.push('双葉郡など13町村のまとまりで計算');
      const pv = work.pref[p.pref];
      if (pv) lines.push(`${p.pref} ${pv.c[i]}%／全国 ${work.nation.c[i]}%`);
      return { main: `働き手 ${v > 0 ? '+' : ''}${v}%（${y}年）`, lines };
    }
    if (isSho()) {
      const o = sho && sho.muni[p.code], i = shoIdx();
      if (!o) return { main: 'データなし', lines: [] };
      const y = sho.years[i], v = o.y[i];
      const lines = [`20〜39歳の女性 2020年 ${o.f.toLocaleString('ja-JP')}人 → ${y}年 約${Math.round(o.f * (1 - v / 100)).toLocaleString('ja-JP')}人`];
      if (o.w) lines.push('区割りが変わったため市全体の値');
      if (o.g) lines.push('双葉郡など13町村のまとまりで計算');
      const i50 = sho.years.indexOf(2050);
      lines.push(o.y[i50] >= 50 ? '2050年までに半分以下（消滅可能性自治体の目安）' : `2050年までの減り方 ${o.y[i50]}%`);
      const pv = sho.pref[p.pref];
      if (pv) lines.push(`${p.pref} ${pv[i]}%減／全国 ${sho.nation[i]}%減`);
      return { main: v < 0 ? `${-v}%増（${y}年）` : `${v}%減（${y}年）`, lines };
    }
    if (isStat()) {
      const k = state.metric, o = stats && stats[k] && stats[k].muni[p.code];
      if (isCdb() && !(stats && stats[k])) return { main: cdbFailed ? '建設業DBのデータを読み込めませんでした' : '読み込み中…', lines: [] };
      if (isCdb()) {
        if (!o) return { main: 'データなし', lines: [] };
        const n = (x) => Math.round(x).toLocaleString('ja-JP'), ps = stats[k].prefSum[p.code.slice(0, 2)], ns = stats[k].nationSum;
        const per = (q) => (q.pop ? (q.k / q.pop * 1000).toFixed(1) : '—'), rate = (q) => (q.a + q.x ? (q.x / (q.a + q.x) * 100).toFixed(1) : '—');
        const lines = [`建設業の許可のある会社 ${n(o.k)}社（うち特定建設業 ${n(o.t)}社）`, `建設関連の会社（社名からの推定を含む） ${n(o.a)}社`,
          `廃業・解散 直近12か月 ${n(o.x)}件（うち許可のあった会社 ${n(o.xa)}件）`,
          `年ごとの廃業・解散 ${cdbRaw.years.map((y, i) => `${String(y).slice(2)}年 ${n(o.y[i])}`).join('・')}`];
        if (o.w) lines.push('区割りが変わった政令市のため、一部は市全体の数を人口で区に割り振った目安');
        if (k === 'cdb_k' || k === 'cdb_kn') lines.push(`人口千人あたり ${p.pref} ${per(ps)}社／全国 ${per(ns)}社`);
        else lines.push(`廃業率 ${p.pref} ${rate(ps)}%／全国 ${rate(ns)}%`);
        lines.push('出典：建設業DB（法人番号・建設業許可などから）');
        const lw = k === 'cdb_x' || k === 'cdb_xr' ? '廃業' : '会社';
        // スマホは説明の中のリンクを押して開く（説明はマウスに付いて動かないので、押せるようにしてある）
        lines.push(HOVER ? `<b>クリックで建設業DBの${lw}の一覧を開く</b>`
          : `<a class="cdb-link" href="${cdbUrl(p, o)}" target="_blank" rel="noopener">建設業DBで${lw}の一覧を開く ›</a>`);
        const main = { cdb_k: `人口千人あたり ${o.v}社`, cdb_kn: `許可のある会社 ${n(o.v)}社`, cdb_x: `廃業・解散 ${n(o.v)}件（12か月）`, cdb_xr: `廃業率 ${o.v}%` }[k];
        return { main, lines };
      }
      if (!o) return { main: 'データなし', lines: k === 'vacant' ? ['人口1万5千人未満の町村は調査の対象外'] : k === 'crime' ? ['この都道府県の警察のデータはまだ取り込んでいません'] : [] };
      const lines = [];
      if (o.w) lines.push('区割りが変わったため市全体の値');
      const pf = stats[k].pref[p.pref];
      if (k === 'vacant' && vacEst()) {
        const f = vfut && vfut.muni[p.code], i = vfutIdx();
        if (!f) return { main: 'データなし', lines: [] };
        lines.push(`使い道の決まっていない空き家 ${f.o[i]}%`, `2023年の実績 ${o.v}%`);
        const pv = vfut.pref[p.pref];
        if (pv) lines.push(`${p.pref} ${pv[i]}%／全国 ${vfut.nation[i]}%`);
        lines.push('独自試算の目安');
        return { main: `空き家率 ${f.y[i]}%（${vfut.years[i]}年）`, lines };
      }
      if (k === 'vacant') {
        lines.push(`使い道の決まっていない空き家 ${o.o}%`, `空き家 ${o.n.toLocaleString('ja-JP')}戸`);
        if (pf != null) lines.push(`${p.pref} ${pf}%／全国 ${stats.vacant.nation}%`);
        return { main: `空き家率 ${o.v}%`, lines };
      }
      if (k === 'kids') {
        KIDS_GROUPS.forEach((n, i) => lines.push(o.g[i] == null ? `${n} —` : `${n} ${o.g[i]}点`));
        lines.push('全国の順位から出した独自の目安');
        return { main: `子育てしやすさ ${o.v}点`, lines };
      }
      if (k === 'k_hoiku') {
        if (o.w) lines.splice(0, lines.length, '市全体の値');
        lines.push(`申込者 ${o.a.toLocaleString('ja-JP')}人のうち待機児童 ${o.t}人・隠れ待機 ${o.h}人`);
        if (o.r != null) lines.push(`保育の定員は0〜5歳の ${o.r}%`);
        return { main: `入れなかった子 ${o.v}%`, lines };
      }
      if (k === 'k_near') {
        lines.push(`小学校まで ${o.s ?? '—'}km`, `小児科まで ${o.p ?? '—'}km`);
        return { main: `平均 ${o.v}km`, lines };
      }
      if (k === 'k_iryo') {
        if (o.w) lines.splice(0, lines.length, '市全体の値');
        lines.push(`入院は ${o.i}歳まで`, `所得制限 ${o.L ? 'あり' : 'なし'}・一部自己負担 ${o.S ? 'あり' : 'なし'}`);
        return { main: `通院 ${o.v === 6 ? '就学前' : o.v + '歳年度末'}まで`, lines };
      }
      if (k === 'k_mig') {
        lines.push(`${o.b.toLocaleString('ja-JP')}人 → ${o.a.toLocaleString('ja-JP')}人`, `0〜14歳 ${o.k.toLocaleString('ja-JP')}人（2026年）`);
        return { main: `子ども ${o.v > 0 ? '+' : ''}${o.v}%`, lines };
      }
      if (k === 'k_tfr') {
        if (pf != null) lines.push(`${p.pref} ${pf}／全国 1.33`);
        return { main: `出生率 ${o.v.toFixed(2)}`, lines };
      }
      if (k === 'crime') {
        if (o.w) lines.push('区の再編で地図の区と合わないため、市全体の値');
        lines.push(`${o.y}年の件数 ${o.n.toLocaleString('ja-JP')}件`);
        const top = o.k.map((n, i) => [n, CRIME_KINDS[i]]).filter(([n]) => n).sort((a, b) => b[0] - a[0]).slice(0, 3);
        if (top.length) lines.push(top.map(([n, t]) => `${t} ${n.toLocaleString('ja-JP')}`).join('・'));
        if (pf != null) lines.push(`${p.pref} ${pf}件`);
        return { main: `人口千人あたり ${o.v}件`, lines };
      }
      if (k === 'sm') {
        lines.push(`1km 以内に住む人 ${o.f}%`, `一番近いスーパー・モールまでの直線距離（全国平均 ${stats.sm.nation}km）`);
        return { main: `平均 ${o.v}km`, lines };
      }
      if (k === 'er') {
        lines.push(`10km より遠くに住む人 ${o.f}%`, '一番近い救急告示病院までの直線距離');
        return { main: `平均 ${o.v}km`, lines };
      }
      if (k === 'foreign') {
        lines.push(`外国人住民 ${o.n.toLocaleString('ja-JP')}人`);
        if (o.c != null) lines.push(`1年間で ${o.c > 0 ? '+' : ''}${o.c}%`);
        if (pf != null) lines.push(`${p.pref} ${pf}%／全国 ${stats.foreign.nation}%`);
        return { main: `外国人 ${o.v}%`, lines };
      }
      lines.push(`転入 ${o.i.toLocaleString('ja-JP')}人・転出 ${o.x.toLocaleString('ja-JP')}人（差 ${o.n > 0 ? '+' : ''}${o.n.toLocaleString('ja-JP')}人）`);
      if (pf != null) lines.push(`${p.pref} ${pf > 0 ? '+' : ''}${pf}‰`);
      return { main: `転入超過 ${o.v > 0 ? '+' : ''}${o.v}‰`, lines };
    }
    if (isBuild()) {
      const cons = consNow(), o = cons && cons.muni[p.code];
      if (!o) return { main: cons ? 'データなし' : '読み込み中…', lines: [] };
      const u = buildUse(), ser = o.s, last = ser[ser.length - 1], ly = cons.years[cons.years.length - 1];
      const lines = [];
      if (o.w) lines.push('区割りが変わったため、市全体の値を人口で割り振った目安');
      lines.push(`${ly}年 ${fmtM2(last || 0)}（${(o.n || 0).toLocaleString('ja-JP')}棟）`);
      const m = state.cmode, LBL = { v: '人口あたり', t: '合計', a: '面積あたり', c: '10年の増減' };
      const val = (k) => (o[k] != null ? o[k] : k === 'c' ? null : 0);
      lines.push(`${cons.avg}平均：` + ['t', 'v', 'a'].filter((k) => k !== m).map((k) => `${LBL[k]} ${BUILD_MODES[k](val(k))}`).join('、'));
      if (m !== 'c' && o.c != null) lines.push(`${cons.base}平均から ${BUILD_MODES.c(o.c)}`);
      const pf = cons.pref[p.pref], nt = cons.nation;
      if (pf && m !== 't') lines.push(`${p.pref} ${pf[m] == null ? '—' : BUILD_MODES[m](pf[m])}／全国 ${BUILD_MODES[m](nt[m])}`);
      const main = m === 'c' && o.c == null ? '増減なし（10年前の着工なし）' : BUILD_MODES[m](val(m));
      return { main, lines, series: ser };
    }
    if (isRisk()) {
      const o = risk && risk.muni[p.code];
      if (!o) return { main: 'データなし', lines: [] };
      const lines = [];
      if (o.x) lines.push('<b>法律の早期健全化基準を超えています</b>');
      if (o.w) lines.push(`財政は${p.name.slice(0, p.name.indexOf('市') + 1)}全体の値`);
      const i = riskIdx(), y = risk.years[i], pp = o.pp[i];
      RISK_ITEMS.forEach((it, k) => lines.push(`${'●'.repeat(+pp[k])}${'○'.repeat(2 - pp[k])} ${it.n(i, y)} ${it.v(o, i) ?? '—'}`));
      if (i) lines.push('経常収支・実質公債費・将来負担は令和6年度の値のまま');
      lines.push(`人口 ${fmtPop(p['p' + y] || 0)}（${y}年${y > 2020 ? '・推計' : ''}）`);
      return { main: `${o.y[i]}点（${riskLevel(o.y[i])}）`, lines, rhist: o.y };
    }
    if (isFiscal()) {
      const f = fiscal && fiscal.muni[p.code];
      const lines = [];
      if (!f) return { main: 'データなし', lines };
      if (f.w) lines.push(`${p.name.slice(0, p.name.indexOf('市') + 1)}全体の値`);
      const i0 = f.h.findIndex((v) => v != null);
      if (i0 >= 0 && i0 < f.h.length - 1) {
        const dlt = f.f - f.h[i0];
        lines.push(`${fyLabel(fiscal.years[i0])}から ${dlt >= 0 ? '+' : ''}${dlt.toFixed(2)}`);
      }
      if (f.k != null) lines.push(`経常収支比率 ${f.k}%`);
      if (f.s != null) lines.push(`将来負担比率 ${f.s}%`);
      const pf = fiscal.pref[p.pref];
      if (pf != null) lines.push(`${p.pref}の財政力指数 ${pf.toFixed(2)}`);
      lines.push(`人口 ${fmtPop(p.p2020 || 0)}（2020年）`);
      const ei = fiscalEstIdx();
      if (ei >= 0 && f.e && f.e[ei] != null) {
        lines.unshift(`${fyLabel(fiscal.latest)}の実績 ${f.f.toFixed(2)}`);
        return { main: `目安 ${f.e[ei].toFixed(2)}`, lines, hist: f.h, est: f.e };
      }
      return { main: `財政力指数 ${f.f.toFixed(2)}`, lines, hist: f.h, est: f.e };
    }
    const y = state.year;
    const pop = p['p' + y] || 0;
    const area = isMuni ? p.area : p.a;
    let main = fmtPop(pop);
    const lines = [];
    if (state.metric === 'density') lines.push(`人口密度 ${Math.round(pop / area).toLocaleString('ja-JP')}人/km²`);
    if (state.metric === 'change') {
      const b = p['p' + state.base] || 0;
      lines.push(b > 0 ? `${state.base}年比 ${((pop / b - 1) * 100 >= 0 ? '+' : '')}${((pop / b - 1) * 100).toFixed(1)}%` : `${state.base}年は0人`);
    }
    if (state.metric === 'aging') {
      const r = p['r' + Math.max(y, 2020)];
      lines.push(r != null ? `高齢化率 ${r}%` : '高齢化率 データなし');
    }
    const p20 = p.p2020 || 0;
    if (y !== 2020 && state.metric !== 'change' && p20 > 0) lines.push(`2020年比 ${((pop / p20 - 1) * 100 >= 0 ? '+' : '')}${((pop / p20 - 1) * 100).toFixed(1)}%`);
    return { main, lines };
  }

  function drawTrLegend() {
    const box = $('trLegend');
    const on = (id) => state.transport.includes(id);
    const sw = (c) => `<i class="ln" style="background:${c}"></i>`;
    let h = '';
    if (on('traffic')) {
      const steps = state.trc === 'k' ? KONZ_STEPS : TRF_STEPS;
      h += `<div class="hz-item"><b>交通量</b> <span class="seg small" id="trcSeg"><button data-v="t" aria-pressed="${state.trc !== 'k'}">1日の台数</button><button data-v="k" aria-pressed="${state.trc === 'k'}">混雑度</button></span><div>` +
        steps.map(([, c, l]) => `<span class="k">${sw(c)}${l}</span>`).join('') + `<span class="k">${sw('#64748b')}値なし</span></div>` +
        '<div>道路交通センサス（令和3年度・2021年秋の平日）で調べた高速道路・国道・都道府県道の区間ごとの値。' +
        (state.trc === 'k' ? '混雑度は交通量を道路が無理なく流せる量で割った値で、1.0を超えると混む時間帯があります。' : '色は24時間の自動車の台数（上下線の合計）。') +
        '線が太いほど上位の道路です。拡大すると県道まで表示します。市町村道は調査の対象外です。</div></div>';
    }
    if (on('logi')) {
      h += `<div class="hz-item"><b>重要物流道路</b><div><span class="k">${sw('#ef4444')}重要物流道路</span><span class="k">${sw('#3b82f6')}代替・補完路</span>` +
        '</div><div>平常時・災害時の物流を支える道として国が指定した道路（2025年4月時点）。太い線は国が管理する区間。代替・補完路は、災害時に重要物流道路の代わりになる道や、拠点（空港・港・物流施設）へのアクセス道路です。' +
        '緊急輸送道路は、全国の線データ（国土数値情報）が非商用に限られるため載せていません。</div></div>';
    }
    if (on('highway')) {
      const dot = (c) => `<i class="ln" style="background:${c};width:10px;height:10px;border-radius:50%;border:1.5px solid #0b1220"></i>`;
      h += `<div class="hz-item"><b>インターチェンジ</b><div><span class="k">${dot('#ffffff')}フルIC</span><span class="k">${dot('#f97316')}ハーフIC（一部の向きだけ）</span><span class="k">${dot('#94a3b8')}向き不明</span></div>` +
        '<div>ズーム8から表示。ハーフICは、名前の下に「〇〇方面のみ」（その方面へ乗れて、その方面から来たときだけ降りられる）などと出ます。点にマウスを乗せると、方面ごとに乗れる・降りられるが ○× で出ます。' +
        '乗れる向きは OpenStreetMap の道路のつながりから自動で判定したもので、実際と違うことがあります。</div></div>';
    }
    if (on('did')) {
      h += '<div class="hz-item"><b>人口集中地区（DID）</b><div>人口密度4,000人/km²以上の地区が集まって人口5,000人以上になる「市街地」の範囲（令和2年国勢調査）。全国の人口の70%（8,829万人）が、国土の3.5%（13,250km²）に住んでいます。マウスを乗せると市区町村の吹き出しに、DIDの中か外かが出ます。</div></div>';
    }
    box.innerHTML = h;
    box.hidden = !h;
  }
  document.addEventListener('click', (e) => {
    const b = e.target.closest && e.target.closest('#trcSeg button');
    if (!b) return;
    state.trc = b.dataset.v;
    if (map.getLayer('tr-traffic')) map.setPaintProperty('tr-traffic', 'line-color', trafficColor());
    drawTrLegend();
  });

  function icTip(p) {
    const kind = p.k === 2 ? 'スマートIC（ETC車専用）' : 'インターチェンジ';
    let h = `<div class="n">${p.n}</div><div class="d">${kind}</div>`;
    const rs = typeof p.r === 'string' ? JSON.parse(p.r) : p.r;
    if (!p.h || !rs) return h + '<div class="d">乗れる向きは自動では判定できませんでした</div>';
    h += `<div class="v sm">${p.h === 2 ? 'ハーフIC（一部の向きだけ）' : 'フルIC（どちら向きにも乗り降りできる）'}</div>`;
    const ok = (f) => (f ? '<b style="color:#16a34a">○</b>' : '<b style="color:#dc2626">×</b>');
    for (const [road, A, B, inA, inB, offA, offB] of rs) {
      const dirs = [[A, inA, offA], [B, inB, offB]].filter((d) => d[0]);
      h += `<div class="d" style="margin-top:4px"><b>${road}</b></div>` +
        `<div class="d">乗る：${dirs.map(([d, i]) => `${ok(i)} ${d}`).join('　')}</div>` +
        `<div class="d">降りる：${dirs.map(([d, , o]) => `${ok(o)} ${d}から`).join('　')}</div>`;
    }
    return h + '<div class="d" style="margin-top:4px">OpenStreetMapの道のつながりから自動で判定（工事や時間帯の規制は反映していません）</div>';
  }

  function trTip(e) {
    const layers = shownTrLayers().filter((id) => !id.startsWith('tr-did') && id !== 'tr-ic-label');
    if (!layers.length) return false;
    const box = [[e.point.x - 4, e.point.y - 4], [e.point.x + 4, e.point.y + 4]];
    const fs = map.queryRenderedFeatures(box, { layers });
    if (!fs.length) return false;
    const icf = fs.find((f) => f.layer.id === 'tr-ic');
    const st = !icf && fs.find((f) => f.layer.type === 'circle');
    const pl = fs.find((f) => f.source === 'planned');
    const rd = fs.find((f) => f.layer.id === 'tr-traffic');
    const lg = fs.find((f) => f.layer.id === 'tr-logi');
    const f = st || pl || rd || lg || fs[0];
    const p = f.properties;
    let html;
    if (icf) html = icTip(icf.properties);
    else if (!st && !pl && rd) {
      const q = rd.properties;
      const n = (v) => Number(v).toLocaleString('ja-JP');
      html = `<div class="n">${ROAD_CLS[q.c] || '道路'}</div>` +
        (q.t != null ? `<div class="v sm">1日 ${n(q.t)}台</div>` : '<div class="d">交通量の値なし</div>') +
        (q.h != null ? `<div class="d">昼間12時間 ${n(q.h)}台</div>` : '') +
        (q.k != null ? `<div class="d">混雑度 ${Number(q.k).toFixed(2)}${q.k >= 1.75 ? '（ひどく混む）' : q.k >= 1.25 ? '（混む時間が長い）' : q.k >= 1 ? '（ピークに混む）' : ''}</div>` : '') +
        (q.s != null ? `<div class="d">混雑時の平均速度 ${q.s}km/h</div>` : '') + (q.l ? `<div class="d">${q.l}車線</div>` : '') +
        (lg ? `<div class="d">${lg.properties.k === 1 ? '重要物流道路' : '重要物流道路の代替・補完路'}</div>` : '') +
        `<div class="d">区間 ${q.id}・2021年秋の平日</div><div class="d">出典：道路交通センサス（令和3年度）</div>`;
    } else if (!st && !pl && lg) {
      html = `<div class="n">${lg.properties.k === 1 ? '重要物流道路' : '代替・補完路'}</div>` +
        `<div class="d">${lg.properties.k === 1 ? (lg.properties.d ? '国が管理する区間（直轄国道など）' : '') : '災害時に重要物流道路の代わりとなる道'}</div>` +
        '<div class="d">2025年4月時点・国土交通省</div>';
    } else if (!st && pl) html = `<div class="n">${p.n}</div><div class="d">${p.sec}</div>` +
      `<div class="d">${p.s === 'p' ? '計画（未着工）' : '事業中（工事中を含む）'}</div><div class="v sm">${p.open}</div>` +
      '<div class="d">線は概略ルートです</div>';
    else if (st) html = `<div class="n">${p.n}駅</div><div class="d">${p.o}　${p.l}</div><div class="d">${RAIL_TYPE[p.t]}</div>`;
    else if (f.source === 'highway') html = `<div class="n">${p.n}</div>` +
      (p.o ? '<div class="d">自動車専用道路（国土数値情報に無い区間を OpenStreetMap で補ったもの）</div>' : `<div class="d">${HW_TYPE[p.c] || '高速道路'}</div>`);
    else {
      const names = [...new Set(fs.filter((x) => x.source === 'rail').map((x) => `${x.properties.o}　${x.properties.n}`))].slice(0, 4);
      html = `<div class="n">${names[0]}</div>` + names.slice(1).map((n) => `<div class="d">${n}</div>`).join('') + `<div class="d">${RAIL_TYPE[p.t]}</div>`;
    }
    if (hoverId !== null) { map.setFeatureState({ source: 'muni', sourceLayer: 'muni', id: hoverId }, { hover: false }); hoverId = null; }
    tip.innerHTML = html;
    tip.hidden = false;
    const r = map.getContainer().getBoundingClientRect();
    tip.style.left = Math.min(e.point.x + 14, r.width - tip.offsetWidth - 8) + 'px';
    tip.style.top = Math.min(e.point.y + 14, r.height - tip.offsetHeight - 8) + 'px';
    return true;
  }

  function infraTip(e) {
    const layers = infraLayers().filter((id) => map.getLayoutProperty(id, 'visibility') !== 'none' && id !== 'inf-pt-label');
    if (!layers.length) return false;
    const f = map.queryRenderedFeatures([[e.point.x - 4, e.point.y - 4], [e.point.x + 4, e.point.y + 4]], { layers })[0];
    if (!f) return false;
    const p = f.properties, id = f.layer.id;
    let html;
    const pk = id.endsWith('-pt') && PTS[id.slice(0, -3)];
    if (pk) {
      if (!pk.tip) return false;
      html = pk.tip(p, f);
    } else if (id === 'camp-pt') {
      html = `<div class="n">${p.n || 'キャンプ場（名前不明）'}</div><div class="d">${p.k === 'car' ? 'オートキャンプ場・RVパーク' : 'キャンプ場'}${p.fee === 'no' ? '・無料' : p.fee === 'yes' ? '・有料' : ''}</div>` +
        (p.w ? '<div class="d">クリックでウェブサイトを開く</div>' : '') + '<div class="d">出典：© OpenStreetMap contributors</div>';
    } else if (id === 'golf-pt') {
      html = `<div class="n">${p.n || 'ゴルフ場（名前不明）'}</div><div class="d">ゴルフ場・約${p.ha}ha</div>` +
        (p.o ? '<div class="d">出典：© OpenStreetMap contributors</div>' : '<div class="d">出典：国土数値情報（土地利用細分メッシュ 2021年）・国土地理院ベクトルタイル</div>');
    } else if (id === 'dc-pt') {
      const st = { op: '稼働中', uc: '建設中', pl: '計画・構想' }[p.s];
      html = `<div class="n">${p.n}</div><div class="d">${p.o}</div><div class="d">${p.a}</div>` +
        `<div class="d">${st}${p.mw ? `・${p.mw.toLocaleString('ja-JP')}MW${p.mt ? `（${p.mt}）` : ''}` : ''}${p.w ? `・${p.w}` : ''}</div>` + (p.x ? `<div class="d">${p.x}</div>` : '') +
        `<div class="d">出典：${{ jdcw: 'Japan Data Center Watch', jdcc: '日本データセンター協会の一覧' }[p.ref] || new URL(p.src).hostname}（クリックで開く）</div>` +
        `<div class="d">${p.pp === 'block' ? '位置は街区くらいの目安です' : '位置は市区町村くらいの目安です'}</div>`;
    } else if (id === 'inf-pt') {
      const kind = { dam: 'ダム', port: '港', airport: '空港' }[p.k];
      html = `<div class="n">${p.n}</div><div class="d">${kind}${p.t ? `（${p.t}）` : ''}</div>` + (p.r ? `<div class="d">滑走路 ${p.r.toLocaleString('ja-JP')}m</div>` : '') +
        `<div class="d">出典：${p.k === 'airport' ? '国土数値情報（空港）' : '国土地理院ベクトルタイル'}</div>`;
    } else {
      const what = id.startsWith('inf-bridge') ? '橋・高架' : 'トンネル';
      html = `<div class="n">${what}（${id.endsWith('rail') ? '鉄道' : '道路'}）</div><div class="d">出典：国土地理院ベクトルタイル</div>`;
    }
    showTip(e, html);
    return true;
  }

  function ageTip(e) {
    if (!state.age) return false;
    if (map.getZoom() < 13 && map.getLayer('age-cities')) {
      const c = map.queryRenderedFeatures([[e.point.x - 5, e.point.y - 5], [e.point.x + 5, e.point.y + 5]], { layers: ['age-cities'] })[0];
      if (!c) return false;
      const ci = plateau.cities.find((x) => x.c === c.properties.c);
      showTip(e, `<div class="n">${ci.n}</div><div class="d">建物ごとの築年あり（PLATEAU ${ci.y}年度）</div>` +
        `<div class="d">${ci.k.toLocaleString('ja-JP')}棟のうち ${ci.p}% に築年</div><div class="d">拡大すると建物ごとに色が付きます</div>`);
      return true;
    }
    if (map.getZoom() < BLDG_MINZOOM || !ageLoaded.size) return false;
    const f = map.queryRenderedFeatures(e.point, { layers: ageLayers() })[0];
    if (!f) return false;
    const p = f.properties, now = new Date().getFullYear();
    const main = p.y ? `${p.y}年築（築${now - p.y}年）` : '築年不明';
    const lines = [];
    if (p.y) lines.push(p.y <= 1980 ? '旧耐震基準の目安（1980年以前）' : p.y <= 2000 ? '新耐震基準（1981年以降）' : '新耐震基準・2000年の改正後');
    if (p.u && BLDG_USE[p.u]) lines.push(BLDG_USE[p.u]);
    if (p.s) lines.push(`地上${p.s}階`);
    showTip(e, `<div class="v">${main}</div>` + lines.map((l) => `<div class="d">${l}</div>`).join('') + '<div class="d">出典：PLATEAU</div>');
    return true;
  }
  function showTip(e, html) {
    if (hoverId !== null) { map.setFeatureState({ source: 'muni', sourceLayer: 'muni', id: hoverId }, { hover: false }); hoverId = null; }
    tip.innerHTML = html;
    tip.hidden = false;
    const r = map.getContainer().getBoundingClientRect();
    tip.style.left = Math.min(e.point.x + 14, r.width - tip.offsetWidth - 8) + 'px';
    tip.style.top = Math.min(e.point.y + 14, r.height - tip.offsetHeight - 8) + 'px';
  }

  function bldgTip(e) {
    if (!bldgLoaded || !state.bldg || map.getZoom() < BLDG_MINZOOM) return false;
    const f = map.queryRenderedFeatures(e.point, { layers: ['bldg-fill'] })[0];
    if (!f) return false;
    const fm = map.queryRenderedFeatures(e.point, { layers: ['muni-fill'] })[0];
    let extra = '';
    if (isOld() && fm && housing && housing.muni[fm.properties.code]) extra = `<div class="d">この市区町村の1980年以前の住宅 ${housing.muni[fm.properties.code].o}%</div>`;
    if (hoverId !== null) { map.setFeatureState({ source: 'muni', sourceLayer: 'muni', id: hoverId }, { hover: false }); hoverId = null; }
    tip.innerHTML = `<div class="n">${BLDG_TYPE[f.properties.ftCode] || '建物'}</div>` +
      (fm ? `<div class="d">${fm.properties.pref} ${fm.properties.name}</div>` : '') + extra +
      '<div class="d">建物ごとの築年はこのデータにはありません</div>';
    tip.hidden = false;
    const r = map.getContainer().getBoundingClientRect();
    tip.style.left = Math.min(e.point.x + 14, r.width - tip.offsetWidth - 8) + 'px';
    tip.style.top = Math.min(e.point.y + 14, r.height - tip.offsetHeight - 8) + 'px';
    return true;
  }

  // 「建設会社」の色分けのとき、市区町村を押すと建設業DBでその市区町村の会社（廃業は廃業）の一覧を開く。
  // スマホは1回目のタップで説明が出るので、同じ市区町村をもう一度タップしたら開く
  let cdbTap = null;
  function cdbUrl(p, o) {
    // 区割りが変わった政令市（浜松市）は区ではなく市全体の一覧
    const name = o && o.w ? p.name.replace(/^(.+?市).+区$/, '$1') : p.name;
    const what = state.metric === 'cdb_x' || state.metric === 'cdb_xr' ? '廃業' : '建設業許可業者';
    return CDB_HOME + '?q=' + encodeURIComponent(`${p.pref}${name}の${what}`);
  }
  map.on('click', (e) => {
    if (!isCdb()) return;
    const hit = map.queryRenderedFeatures(e.point).find((f) => /-pt$/.test(f.layer.id) && f.layer.id !== 'muni-fill');
    if (hit) return;
    const fm = map.queryRenderedFeatures(e.point, { layers: ['muni-fill'] })[0];
    if (!fm || !fm.properties.code) return;
    const p = fm.properties, o = stats && stats[state.metric] && stats[state.metric].muni[p.code];
    if (!HOVER && cdbTap !== p.code) { cdbTap = p.code; return; }
    cdbTap = null;
    const url = cdbUrl(p, o);
    // ブラウザがポップアップを止めたときは、同じタブで開く
    if (!window.open(url, '_blank', 'noopener') && !HOVER) location.href = url;
  });
  map.on('click', 'dc-pt', (e) => {
    const src = e.features[0] && e.features[0].properties.src;
    if (src && /^https:\/\//.test(src)) window.open(src, '_blank', 'noopener');
  });
  map.on('click', 'camp-pt', (e) => {
    const w = e.features[0] && e.features[0].properties.w;
    if (w && /^https?:\/\//.test(w)) window.open(w, '_blank', 'noopener');
  });
  map.on('mouseenter', 'dc-pt', () => { map.getCanvas().style.cursor = 'pointer'; });
  map.on('mouseleave', 'dc-pt', () => { map.getCanvas().style.cursor = ''; });
  map.on('mousemove', (e) => {
    if (devTip(e)) return;
    if (trTip(e)) return;
    if (infraTip(e)) return;
    if (lpTip(e)) return;
    if (ageTip(e)) return;
    if (bldgTip(e)) return;
    const isMesh = showMesh();
    const layers = isMesh ? MESH_LAYERS.filter((id) => map.getLayer(id)) : ['muni-fill'];
    const f = map.queryRenderedFeatures(e.point, { layers })[0];
    const fm = map.queryRenderedFeatures(e.point, { layers: ['muni-fill'] })[0];
    if (!f) { hideTip(); return; }
    const p = f.properties;
    const isMuni = !isMesh;
    if (isMuni && p.p2020 == null) { hideTip(); return; }
    if (fm && hoverId !== fm.id) {
      if (hoverId !== null) map.setFeatureState({ source: 'muni', sourceLayer: 'muni', id: hoverId }, { hover: false });
      hoverId = fm.id;
      map.setFeatureState({ source: 'muni', sourceLayer: 'muni', id: hoverId }, { hover: true });
    }
    const muniName = fm ? `${fm.properties.pref} ${fm.properties.name}` : '';
    const sizeName = { 'm10-fill': '約10kmメッシュ', 'm1k-fill': '1kmメッシュ', 'm500-fill': '500mメッシュ' }[f.layer.id];
    const title = isMuni ? muniName : muniName ? `${sizeName}（${muniName}付近）` : sizeName;
    const d = describe(p, isMuni);
    if (state.transport.includes('did') && map.getLayer('tr-did-fill')) {
      const df = map.queryRenderedFeatures(e.point, { layers: ['tr-did-fill'] })[0];
      d.lines = d.lines.concat(df ? [`人口集中地区（DID）の中：${df.properties.n}のDID 人口 ${df.properties.p.toLocaleString('ja-JP')}人・${df.properties.d.toLocaleString('ja-JP')}人/km²（2020年）`] : ['人口集中地区（DID）の外']);
    }
    const vals = YEARS.map((y) => p['p' + y] || 0);
    const when = isBlank() ? '' : isClim() ? `${CLIM_VARS[state.cvar].full}・${climYearLabel(climYear())}${climYear() ? `（${CLIM_SCEN[state.cscen]}・独自試算）` : ''}` : isShiire() ? { gap: `人口（2025→${shiireYear()}年・推計）× 地価（2021→2026年）`, hh: `世帯数 2025→${shiireYear()}年（独自試算）`, lpr: '地価公示・都道府県地価調査（2021→2026年）' }[state.metric] : isSolo() ? `ひとり暮らしの高齢者 ${soloYear()}年${soloYear() > 2020 ? '（独自試算）' : '（国勢調査）'}` : isWork() ? `働き手（15〜64歳） 2025→${Math.max(state.year, 2030)}年（推計）` : isSho() ? `若い女性の減り方 2020→${Math.max(state.year, 2030)}年（独自試算）` : isBuild() ? `建築着工統計・${buildUse().name}` : isStat() ? { sm: 'スーパー・モールまで（OpenStreetMap 2026年11月）', crime: '街頭犯罪（窃盗7手口）・都道府県警察の犯罪オープンデータ', er: '救急告示病院まで（2020年）', kids: '子育てしやすさ（独自試算）', k_hoiku: '保育の申込と待機（2026年4月1日）', k_near: '小学校・小児科まで', k_iryo: '子どもの医療費助成（2025年4月1日）', k_mig: '住民基本台帳（2021→2026年）', k_tfr: '合計特殊出生率（2018〜2022年）', vacant: vacEst() ? `空き家率 ${Math.min(state.year, 2050)}年（独自試算）` : '住宅・土地統計調査（2023年10月）', foreign: '住民基本台帳（2026年1月1日）', migr: '住民基本台帳（2025年の転入・転出）', ...Object.fromEntries(CDB_KEYS.map((x) => [x, `建設業DB（${cdbRaw ? cdbRaw.since.replace(/-/g, '/') + '〜の12か月・' : ''}毎日更新）`])) }[state.metric] : isRisk() ? `${RISK_NAME}（${risk ? risk.years[riskIdx()] : state.year}年${state.year >= 2030 ? '・独自試算' : ''}）` : isOld() ? '住宅の建築時期（2023年）' : isFiscal() ? (fiscal ? (fiscalEstIdx() >= 0 ? `${state.year}年（独自試算）` : fyLabel(fiscal.latest)) : '') : `${state.year}年${state.year >= FUTURE_FROM ? '（推計）' : ''}`;
    const ch = chomeAt(e.point, fm);
    tip.innerHTML = `<div class="n">${title}</div>` + (ch ? `<div class="ch">${ch}</div>` : '') + `<div class="d">${when}</div>` +
      `<div class="v">${d.main}</div>` + d.lines.map((l) => `<div class="d">${l}</div>`).join('') +
      (isBuild() ? (d.series ? buildBars(d.series) : '') : isBlank() || isStat() || isClim() ? '' : isRisk() ? (d.rhist ? riskBars(d.rhist) : '') : isOld() ? (d.periods ? periodBars(d.periods) : '') : isFiscal() ? (d.hist ? fiscalSpark(d.hist, d.est) : '') : `<svg viewBox="0 0 180 40" preserveAspectRatio="none">${sparkSVG(vals, 180, 40)}</svg>`) +
      hereHtml(e, fm);
    tip.hidden = false;
    const r = map.getContainer().getBoundingClientRect();
    const x = Math.min(e.point.x + 14, r.width - tip.offsetWidth - 8);
    const yy = Math.min(e.point.y + 14, r.height - tip.offsetHeight - 8);
    tip.style.left = x + 'px';
    tip.style.top = yy + 'px';
  });
  // スマホで説明の中のリンク（建設業DBの一覧）を押すとき、地図から指が出たとみなされて説明が消えないようにする
  map.on('mouseout', (e) => { const to = e.originalEvent && e.originalEvent.relatedTarget; if (to && tip.contains(to)) return; hideTip(); });

  // ---- 開発候補（scripts/build_kaihatsu.py）: 道の駅ごと（ホテル）・1kmメッシュごと（住宅・街）に材料の値を持ち、
  //      材料ごとに全国の中の順位（0〜100）にして、重みをつけて平均したものを点数にする。重みは画面で変えられる
  const DEV_COLORS = [[5, '#1d4ed8', 'とても高い'], [20, '#3b82f6', '高い'], [50, '#93c5fd', 'ふつう'], [101, '#64748b', '低い']];  // 青いほど良い（サイト全体の色の決まり）
  const DEV_FF = '#c084fc';  // フェアフィールド（道の駅）がすでにある道の駅の色
  const fk = (v) => v.toLocaleString('ja-JP');
  const DEV = {
    hotel: {
      name: 'ホテル（道の駅）', unit: '道の駅', zoom: 11,
      factors: [
        { k: 'sight', n: '観光の見どころ', w: 2, v: (o) => o.sight + 3 * o.ski,
          d: (o) => `15km以内の名所・展望・博物館・砂浜など ${o.sight}件、30km以内のスキー場 ${o.ski}か所` },
        { k: 'leis', n: '温泉・ゴルフ', w: 1, v: (o) => o.onsen + o.on42 + 0.5 * o.golf, d: (o) => `15km以内の温泉の源泉（25℃以上） ${o.onsen}か所（うち42℃以上 ${o.on42}か所、2倍に数える）、20km以内のゴルフ場 ${o.golf}か所` },
        { k: 'gap', n: '宿の足りなさ', w: 2, v: (o) => (o.sight + 3 * o.ski + 2 * (o.onsen + o.on42) + o.golf) / (o.hotel + 5),
          d: (o) => `10km以内の宿（ホテル・旅館・民宿など） ${o.hotel}軒。見どころ・温泉・ゴルフの多さに比べて宿が少ないほど高い` },
        { k: 'ic', n: '高速ICの近さ', w: 2, v: (o) => -o.ic, d: (o) => `一番近い高速道路のICまで ${o.ic}km（直線）` },
        { k: 'gate', n: '空港・新幹線の近さ', w: 1, v: (o) => -o.gate, d: (o) => `一番近い空港か新幹線の駅まで ${o.gate}km（直線）` },
        { k: 'pop', n: '周りの人口', w: 1, v: (o) => o.pop, d: (o) => `30km以内に ${fk(Math.round(o.pop * 1000))}人（2020年）。日帰り客や働き手の集めやすさ` },
        { k: 'rural', n: '地方らしさ', w: 1, v: (o) => -o.pop10, d: (o) => `10km以内の人口 ${fk(Math.round(o.pop10 * 1000))}人（2020年）。少ないほど高い（街なかのホテルと競わない）` },
      ],
    },
    town: {
      name: '住宅・街', unit: '1kmメッシュ', zoom: 13,
      factors: [
        { k: 'g40', n: '人口の伸び', w: 3, v: (o) => o.g40, d: (o) => `2020→2040年の人口 ${o.g40 > 0 ? '+' : ''}${o.g40}%（将来推計）` },
        { k: 'w40', n: '働き手の伸び', w: 1, v: (o) => o.w40, d: (o) => o.w40 == null ? '—' : `2025→2040年の15〜64歳 ${o.w40 > 0 ? '+' : ''}${o.w40}%（将来推計）` },
        { k: 'st', n: '駅の近さ', w: 2, v: (o) => -o.st, d: (o) => `一番近い駅まで ${o.st}km（直線）` },
        { k: 'stv', n: '大きな駅', w: 1, v: (o) => o.stv[0], d: (o) => (o.stv[0] ? `3km以内で一番大きい駅：${o.stv[1]}駅 1日 ${fk(o.stv[0])}人` : o.stv[0] === 0 ? '3km以内に駅なし' : '3km以内の駅の乗降客数が公表されていない（点数に入れていません）') },
        { k: 'lpr', n: '地価の勢い', w: 1, v: (o) => o.lpr, d: (o) => (o.lpr == null ? '近くに地価の地点なし（点数に入れていません）' : `近くの住宅地の地価 5年で ${o.lpr > 0 ? '+' : ''}${o.lpr}%（2021→2026年、中央値）`) },
        { k: 'lpp', n: '地価の安さ', w: 1, v: (o) => (o.lpp == null ? null : -o.lpp), d: (o) => (o.lpp == null ? '—' : `近くの住宅地の地価 ${fk(o.lpp)}円/㎡（中央値）`) },
        { k: 'pop', n: '今の人の多さ', w: 0, v: (o) => o.pop, d: (o) => `2020年の人口 ${fk(o.pop)}人（このメッシュ）` },
      ],
    },
    logi: {
      name: '物流倉庫', file: 'ind', zoom: 12,
      factors: [
        { k: 'ic', n: '高速ICの近さ', w: 3, v: (o) => -o.ic, d: (o) => `一番近い高速道路のICまで ${o.ic}km（直線）` },
        { k: 'logi', n: '重要物流道路の近さ', w: 2, v: (o) => -o.logi, d: (o) => `国が指定した重要物流道路（代替・補完路を含む）まで ${o.logi}km（直線）` },
        { k: 'pop30', n: '周りの人口（届け先）', w: 2, v: (o) => o.pop30, d: (o) => `30km以内に ${fk(o.pop30 * 1000)}人（2020年）` },
        { k: 'w10', n: '働き手の集めやすさ', w: 1, v: (o) => o.w10, d: (o) => `10km以内の15〜64歳 ${fk(Math.round(o.w10 * 1000))}人（2025年、推計）` },
        { k: 'lp', n: '地価の安さ', w: 2, v: (o) => (o.lp == null ? null : -o.lp), d: (o) => (o.lp == null ? '近くに地価の地点なし（点数に入れていません）' : `${o.lpk ? '5km以内の住宅地' : '15km以内の工業地'}の地価 ${fk(o.lp)}円/㎡（中央値）`) },
        { k: 'port', n: '港・空港の近さ', w: 1, v: (o) => -o.port, d: (o) => `一番近い港か空港まで ${o.port}km（直線）` },
      ],
    },
    dc: {
      name: 'データセンター', file: 'ind', zoom: 12,
      factors: [
        { k: 'sub', n: '変電所の近さ', w: 3, v: (o) => -o.sub, d: (o) => `一番近い154kV以上の変電所まで ${o.sub}km（直線、${o.subv}kV）` },
        { k: 'subv', n: '変電所の大きさ', w: 1, v: (o) => o.subv, d: (o) => `その変電所の電圧 ${o.subv}kV（高いほど大きな電力を受けやすい）` },
        { k: 'pw', n: '近くの発電所', w: 1, v: (o) => o.pw, d: (o) => `30km以内の発電所の出力の合計 ${fk(o.pw)}MW（出力のわかるものだけ）` },
        { k: 'metro', n: '東京・大阪への近さ', w: 2, v: (o) => -o.metro, d: (o) => `東京駅か大阪駅まで ${fk(o.metro)}km（直線）。通信の遅れ・保守の行きやすさ` },
        { k: 'lp', n: '地価の安さ', w: 1, v: (o) => (o.lp == null ? null : -o.lp), d: (o) => (o.lp == null ? '近くに地価の地点なし（点数に入れていません）' : `${o.lpk ? '5km以内の住宅地' : '15km以内の工業地'}の地価 ${fk(o.lp)}円/㎡（中央値）`) },
        { k: 'temp', n: '涼しさ', w: 1, v: (o) => (o.temp == null ? null : -o.temp), d: (o) => (o.temp == null ? '—' : `年平均気温 ${o.temp}℃（平年値、冷やしやすさ）`) },
        { k: 'dc', n: 'データセンターの集まり', w: 1, v: (o) => o.dc, d: (o) => `20km以内の既存・計画中のデータセンター ${o.dc}か所（回線・人材が集まりやすい）` },
      ],
    },
    care: {
      name: '高齢者施設', file: 'town', zoom: 13,
      factors: [
        { k: 'e75', n: '2040年の75歳以上', w: 2, v: (o) => o.e75, d: (o) => `このメッシュの75歳以上 ${fk(o.e75)}人（2040年、推計）` },
        { k: 'e65', n: '高齢者の伸び', w: 2, v: (o) => o.e65, d: (o) => (o.e65 == null ? '—' : `65歳以上 2025→2040年 ${o.e65 > 0 ? '+' : ''}${o.e65}%（推計）`) },
        { k: 'gapc', n: '施設の足りなさ', w: 2, v: (o) => -o.care / (o.e75 + 100), d: (o) => `3km以内の入所できる介護施設（特養・老健・介護医療院・介護付き有料老人ホームなど） ${o.care}か所。75歳以上の多さに比べて少ないほど高い` },
        { k: 'hosp', n: '病院の近さ', w: 1, v: (o) => -o.hosp, d: (o) => `一番近い病院まで ${o.hosp}km（直線）` },
        { k: 'shop', n: 'スーパーの近さ', w: 1, v: (o) => -o.shop, d: (o) => `一番近いスーパー・モールまで ${o.shop}km（直線、OSM）` },
        { k: 'lpp', n: '地価の安さ', w: 1, v: (o) => (o.lpp == null ? null : -o.lpp), d: (o) => (o.lpp == null ? '—' : `近くの住宅地の地価 ${fk(o.lpp)}円/㎡（中央値）`) },
      ],
    },
    retail: {
      name: '商業施設', file: 'town', zoom: 13,
      factors: [
        { k: 'pop5', n: '商圏の人口', w: 2, v: (o) => o.pop5, d: (o) => `5km以内に ${fk(Math.round(o.pop5 * 1000))}人（2020年）` },
        { k: 'g5', n: '商圏の人口の伸び', w: 2, v: (o) => o.g5, d: (o) => (o.g5 == null ? '—' : `5km以内の人口 2020→2040年 ${o.g5 > 0 ? '+' : ''}${o.g5}%（推計）`) },
        { k: 'trf', n: '前の道の交通量', w: 2, v: (o) => o.trf, d: (o) => (o.trf ? `1km以内で一番多い道路の交通量 1日 ${fk(o.trf)}台（道路交通センサス 2021年度）` : '1km以内に交通量のわかる道路なし（点数に入れていません）') },
        { k: 'comp', n: '競合の少なさ', w: 2, v: (o) => -o.comp / (o.pop5 + 10), d: (o) => `2km以内のスーパー・モール・百貨店 ${o.comp}軒（OSM）。商圏の人口に比べて少ないほど高い` },
        { k: 'st', n: '駅の近さ', w: 0, v: (o) => -o.st, d: (o) => `一番近い駅まで ${o.st}km（直線）` },
        { k: 'lpp', n: '地価の安さ', w: 1, v: (o) => (o.lpp == null ? null : -o.lpp), d: (o) => (o.lpp == null ? '—' : `近くの住宅地の地価 ${fk(o.lpp)}円/㎡（中央値）`) },
      ],
    },
    solo: {
      name: '単身向け賃貸', file: 'town', zoom: 13,
      factors: [
        { k: 'y20', n: '20〜39歳の伸び', w: 2, v: (o) => o.y20, d: (o) => (o.y20 == null ? '—' : `20〜39歳 2025→2040年 ${o.y20 > 0 ? '+' : ''}${o.y20}%（推計）`) },
        { k: 'y20n', n: '20〜39歳の多さ', w: 1, v: (o) => o.y20n, d: (o) => `このメッシュの20〜39歳 ${fk(o.y20n)}人（2025年、推計）` },
        { k: 'st', n: '駅の近さ', w: 3, v: (o) => -o.st, d: (o) => `一番近い駅まで ${o.st}km（直線）` },
        { k: 'stv', n: '大きな駅', w: 1, v: (o) => o.stv[0], d: (o) => (o.stv[0] ? `3km以内で一番大きい駅：${o.stv[1]}駅 1日 ${fk(o.stv[0])}人` : o.stv[0] === 0 ? '3km以内に駅なし' : '3km以内の駅の乗降客数が公表されていない（点数に入れていません）') },
        { k: 'univ', n: '大学・専門学校', w: 1, v: (o) => o.univ, d: (o) => `5km以内の大学・短大・専門学校（OSM の名前の数） ${o.univ}` },
        { k: 'lpr', n: '地価の勢い', w: 1, v: (o) => o.lpr, d: (o) => (o.lpr == null ? '近くに地価の地点なし（点数に入れていません）' : `近くの住宅地の地価 5年で ${o.lpr > 0 ? '+' : ''}${o.lpr}%（2021→2026年、中央値）`) },
        { k: 'lpp', n: '地価の安さ', w: 0, v: (o) => (o.lpp == null ? null : -o.lpp), d: (o) => (o.lpp == null ? '—' : `近くの住宅地の地価 ${fk(o.lpp)}円/㎡（中央値）`) },
      ],
    },
  };
  const DEV_NOTE = {
    logi: '高速ICから4km以内か154kV以上の変電所から3km以内で、2020年の人口が3,000人以下の1kmメッシュ（約5.4万）が対象です。重要物流道路・交通量は国土交通省の道路交通センサス（2021年度）と指定（2025年4月）、地価は地価公示・都道府県地価調査の工業地（なければ住宅地）、港・空港は国土地理院・国土数値情報、人口は将来推計人口メッシュ。土地のまとまった広さ、用途地域（工業系か）、浸水は入っていないので「災害も重ねる」や「用途地域」で確かめてください。',
    dc: '対象は物流倉庫と同じ約5.4万の1kmメッシュです。変電所・発電所は OpenStreetMap の登録（154kV以上の変電所）で、空いている容量（系統に新しくつなげるか）はわかりません。気温は気象庁の平年値（市区町村）。地震の揺れやすさ、光ファイバーの経路、水は入っていません。',
    care: '2020年に1,000人以上が住む1kmメッシュ（約2.5万）が対象です。高齢者の人数は国土数値情報の将来推計人口メッシュ、介護施設は厚生労働省の介護サービス情報の公表システムデータ（2026年6月末、全国。特養・老健・介護医療院と、介護保険の指定を受けた有料老人ホームなど。住宅型の有料老人ホームや指定のないサ高住は、全国そろったデータがないため数えていません）、病院は国土数値情報（医療機関 2020年）、スーパーは OpenStreetMap。介護保険の計画（施設の新設枠）や人手は入っていません。',
    retail: '2020年に1,000人以上が住む1kmメッシュ（約2.5万）が対象です。交通量は道路交通センサス（2021年度）で調べた道路だけ、競合のお店は OpenStreetMap に登録されたスーパー・モール・百貨店だけです（コンビニ・ドラッグストアは入っていません）。',
    solo: '2020年に1,000人以上が住む1kmメッシュ（約2.5万）が対象です。年齢別の人口は国土数値情報の将来推計人口メッシュ、駅・乗降客数は国土数値情報、大学・専門学校は OpenStreetMap、地価は地価公示・都道府県地価調査。家賃の相場や空室率は入っていません。',
  };
  state.dev = '';
  state.dpref = '';
  for (const [k, D] of Object.entries(DEV)) D.w = D.factors.map((f) => f.w);
  {
    const p = location.hash.replace(/^#/, '').split('/')[11];
    const m = p && p.match(/^([a-z]+)(?:\.([0-3]+))?$/);
    if (m && DEV[m[1]]) {
      state.dev = m[1];
      if (m[2] && m[2].length === DEV[m[1]].factors.length) DEV[m[1]].w = [...m[2]].map(Number);
    }
  }
  // 同じファイルを使う種類（住宅・街／高齢者施設／商業施設／単身向け賃貸、物流倉庫／データセンター）は読み込みを1回にする
  // フェアフィールド（道の駅）型ホテルの収益のざっくり試算: 部屋数 × 365日 × 稼働率 × 客室単価。
  // 稼働率は点数（0〜100）に合わせて下限〜上限の間で決める（点数が高いほど需要が強いとみなす独自の仮定）
  const REV = { rooms: 80, adr: 13000, lo: 50, hi: 80, gop: 35 };
  const devRev = (o) => {
    const occ = (REV.lo + (REV.hi - REV.lo) * o.s / 100) / 100, sales = REV.rooms * 365 * occ * REV.adr;
    return { occ, sales, gop: sales * REV.gop / 100 };
  };
  const oku = (v) => (v / 1e8).toFixed(v >= 1e9 ? 1 : 2) + '億円';
  const devData = {}, devFiles = {};
  function devLoad(kind) {
    if (devData[kind]) return;
    const file = DEV[kind].file || kind;
    if (!devFiles[file]) devFiles[file] = fetch(`data/dev_${file}.json?v=${DATA_V}`).then((r) => r.json()).then((j) => {
      const items = j.d.map((r, i) => { const o = { i }; j.f.forEach((f, k) => { o[f] = r[k]; }); return o; });
      if (file !== 'hotel') for (const o of items) {
        // 1kmメッシュ（3次メッシュ）コードから四隅を出す
        const m = o.m, lat = +m.slice(0, 2) / 1.5 + +m[4] / 12 + +m[6] / 120, lon = +m.slice(2, 4) + 100 + +m[5] / 8 + +m[7] / 80;
        o.bb = [lon, lat, lon + 1 / 80, lat + 1 / 120];
        o.x = lon + 1 / 160; o.y = lat + 1 / 240;
      }
      return items;
    });
    if (devFiles[file].pending) return;
    devFiles[file].pending = true;
    devFiles[file].then((items) => {
      // 材料ごとの全国の中の順位（0〜100、同じ値は平均の順位）。値のないものは null（点数に入れない）
      for (const [k2, D2] of Object.entries(DEV)) if ((D2.file || k2) === file && !devData[k2]) devPct(k2, items);
      devDirty = true;
      ensureDev();
    });
  }
  function devPct(kind, items) {
    {
      const D = DEV[kind];
      D.pct = D.factors.map((f) => {
        const vals = items.map(f.v), s = vals.filter((v) => v != null).sort((a, b) => a - b), n = s.length;
        const lb = (v, up) => { let lo = 0, hi = n; while (lo < hi) { const md = (lo + hi) >> 1; if (up ? s[md] <= v : s[md] < v) lo = md + 1; else hi = md; } return lo; };
        return vals.map((v) => (v == null ? null : n > 1 ? ((lb(v, false) + lb(v, true) - 1) / 2) / (n - 1) * 100 : 50));
      });
      devData[kind] = items;
    }
  }
  let devDirty = true, devRanked = [];
  function devScore() {
    const kind = state.dev, D = DEV[kind], items = devData[kind];
    // データがなくてわからない材料（null）は 0 や真ん中とみなさず、その材料を除いた残りで平均する。使える材料が1つもない所は順位から外す
    const all0 = !D.w.some((w) => w);
    for (const o of items) {
      let s = 0, ws = 0;
      D.factors.forEach((f, k) => { const p = D.pct[k][o.i]; if (p != null) { s += D.w[k] * p; ws += D.w[k]; } });
      o.s = ws ? s / ws : all0 ? 0 : null;
    }
    devRanked = items.filter((o) => o.s != null).sort((a, b) => b.s - a.s);
    devRanked.forEach((o, r) => { o.r = r + 1; o.q = 100 * r / devRanked.length; });
  }
  const devColor = (q) => DEV_COLORS.find(([t]) => q < t)[1];
  function devGeo() {
    const kind = state.dev, items = devData[kind].filter((o) => o.s != null);
    return { type: 'FeatureCollection', features: items.map((o) => ({ type: 'Feature', id: o.i,
      properties: { i: o.i, q: o.q, r: o.r, ff: o.ff || 0, c: devColor(o.q), n: kind === 'hotel' ? o.n : '' },
      geometry: kind === 'hotel' ? { type: 'Point', coordinates: [o.x, o.y] }
        : { type: 'Polygon', coordinates: [[[o.bb[0], o.bb[1]], [o.bb[2], o.bb[1]], [o.bb[2], o.bb[3]], [o.bb[0], o.bb[3]], [o.bb[0], o.bb[1]]]] } })) };
  }
  let devShown = '';
  function ensureDev() {
    if (!ready) return;
    const kind = state.dev;
    const ids = ['dev-fill', 'dev-line', 'dev-pt', 'dev-ff', 'dev-rank'];
    if (!kind) { for (const id of ids) if (map.getLayer(id)) map.setLayoutProperty(id, 'visibility', 'none'); devShown = ''; drawDevBox(); return; }
    if (!devData[kind]) { devLoad(kind); drawDevBox(); return; }
    if (devDirty || devShown !== kind) {
      devScore();
      const geo = devGeo();
      if (!map.getSource('dev')) {
        map.addSource('dev', { type: 'geojson', data: geo, attribution: '開発候補：独自の目安（国土数値情報・© OpenStreetMap contributors などをもとに作成）' });
        map.addLayer({ id: 'dev-fill', type: 'fill', source: 'dev', filter: ['==', ['geometry-type'], 'Polygon'],
          paint: { 'fill-color': ['get', 'c'], 'fill-opacity': ['interpolate', ['linear'], ['zoom'], 11, ['case', ['<', ['get', 'q'], 50], 0.72, 0.12], 14, ['case', ['<', ['get', 'q'], 50], 0.38, 0.06]] } });
        map.addLayer({ id: 'dev-line', type: 'line', source: 'dev', filter: ['all', ['==', ['geometry-type'], 'Polygon'], ['<', ['get', 'q'], 20]], minzoom: 9,
          paint: { 'line-color': '#0b1220', 'line-width': 0.6 } });
        map.addLayer({ id: 'dev-pt', type: 'circle', source: 'dev', filter: ['==', ['geometry-type'], 'Point'],
          layout: { 'circle-sort-key': ['-', 100, ['get', 'q']] },
          paint: { 'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, ['case', ['==', ['get', 'ff'], 1], 5, ['<', ['get', 'q'], 20], 4, 2.2], 10, ['case', ['==', ['get', 'ff'], 1], 11, ['<', ['get', 'q'], 20], 9, 5.5]],
            'circle-color': ['case', ['==', ['get', 'ff'], 1], DEV_FF, ['get', 'c']], 'circle-stroke-color': ['case', ['==', ['get', 'ff'], 1], '#ffffff', '#0b1220'],
            'circle-stroke-width': ['case', ['==', ['get', 'ff'], 1], 2.5, 0.8] } });
        // フェアフィールドがすでにある道の駅には「開業済み」の札を付ける
        map.addLayer({ id: 'dev-ff', type: 'symbol', source: 'dev', filter: ['==', ['get', 'ff'], 1], minzoom: 5.5,
          layout: { 'text-field': ['step', ['zoom'], 'FF開業済み', 9, ['concat', 'フェアフィールド開業済み\n', ['get', 'n']]], 'text-font': ['NotoSansJP-Regular'], 'text-size': 11,
            'text-offset': [0, 1.2], 'text-anchor': 'top', 'text-max-width': 20, 'text-allow-overlap': false },
          paint: { 'text-color': '#ffffff', 'text-halo-color': '#7e22ce', 'text-halo-width': 2 } });
        map.addLayer({ id: 'dev-rank', type: 'symbol', source: 'dev', filter: ['all', ['<=', ['get', 'r'], 30], ['!=', ['get', 'ff'], 1]],
          layout: { 'text-field': ['to-string', ['get', 'r']], 'text-font': ['NotoSansJP-Regular'], 'text-size': 11, 'text-allow-overlap': true },
          paint: { 'text-color': '#0b1220', 'text-halo-color': '#ffffff', 'text-halo-width': 1.6 } });
      } else map.getSource('dev').setData(geo);
      devDirty = false; devShown = kind;
    }
    for (const id of ids) { map.setLayoutProperty(id, 'visibility', 'visible'); map.moveLayer(id); }
    drawDevBox();
  }
  const devIsInd = () => DEV[state.dev].file === 'ind';
  const devName = (o) => (state.dev === 'hotel' ? o.n : devIsInd() ? (muniTable && muniTable[o.c] ? muniTable[o.c].name : '') + (state.dev === 'dc' ? `（変電所まで${o.sub}km）` : `（ICまで${o.ic}km）`)
    : o.stv[1] ? `${o.stv[1]}駅の近く` : o.stv[0] === 0 ? '駅から3km以上' : '駅の近く（乗降客数は不明）');
  function devPlace(o) {
    if (o.pl) return o.pl;
    const m = muniTable && muniTable[o.c];
    return m ? `${m.pref} ${m.name}` : '';
  }
  function devPrefs() {
    const kind = state.dev, s = new Set();
    if (muniTable && devData[kind]) for (const o of devData[kind]) { const m = muniTable[o.c]; if (m) s.add(m.pref); }
    return [...s];
  }
  let devBoxKey = '';
  function drawDevBox() {
    const box = $('devBox'), kind = state.dev;
    for (const b of $('devChips').querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.dataset.v === kind));
    box.hidden = !kind;
    if (!kind) { box.innerHTML = ''; devBoxKey = ''; return; }
    const D = DEV[kind];
    if (!devData[kind]) { box.innerHTML = '<div class="hint">読み込み中…</div>'; devBoxKey = ''; return; }
    // スライダーを動かしている途中に作り直すとつまみが外れるので、重みの部分は種類が変わったときだけ作る
    if (devBoxKey !== kind) {
      devBoxKey = kind;
      const n = devData[kind].length, unit = kind === 'hotel' ? '駅' : 'マス';
      let lo = 1;
      const rows = DEV_COLORS.map(([t, c, lab]) => {
        const hi = Math.min(n, Math.round(n * t / 100));
        const r = `<span class="k"><i style="background:${c}"></i><b>${lab}</b>　${lo.toLocaleString('ja-JP')}〜${hi.toLocaleString('ja-JP')}位${t <= 100 ? `（上位${t}%まで）` : ''}</span>`;
        lo = hi + 1;
        return r;
      });
      box.innerHTML = `<div class="dev-legend"><div class="dev-lh">色は、点数で全国${n.toLocaleString('ja-JP')}${unit}を並べたときの順位です</div>` + rows.join('') +
        (kind === 'hotel' ? `<span class="k dev-ffk"><i style="background:${DEV_FF};box-shadow:0 0 0 2px #fff"></i><b>フェアフィールド・バイ・マリオットがすでにある道の駅</b>（${devData[kind].filter((o) => o.ff).length}駅、紫の大きい点と「開業済み」の札。一覧からは外しています）</span>` : '') +
        `<div class="dev-lh">点数（0〜100）は、下の材料それぞれで全国の中で何番目か（一番よい所が100、一番悪い所が0）を出し、右の重みで平均したものです。データがなくてわからない材料は除いて、残りで平均します。100に近いほど、選んだ条件がそろっています。</div></div>` +
        '<div class="dev-w">' + D.factors.map((f, k) =>
        `<label title="0にするとこの材料を使いません"><span>${f.n}</span><input type="range" min="0" max="3" step="1" value="${D.w[k]}" data-k="${k}"><b>${D.w[k]}</b></label>`).join('') + '</div>' +
        `<div class="dev-ctl"><select id="devPref" aria-label="都道府県でしぼる"><option value="">全国</option>${devPrefs().map((p) => `<option${p === state.dpref ? ' selected' : ''}>${p}</option>`).join('')}</select>` +
        '<button type="button" id="devReset">重みを戻す</button><button type="button" id="devHz" title="洪水・土砂災害のハザードを重ねます">災害も重ねる</button></div>' +
        (kind === 'hotel' ? '<details class="dev-rev"><summary>収益のざっくり試算（フェアフィールド型）</summary>' +
          `<div class="dev-rev-in"><label>部屋数<input type="number" data-r="rooms" min="10" max="300" step="5" value="${REV.rooms}">室</label>` +
          `<label>客室単価<input type="number" data-r="adr" min="3000" max="60000" step="500" value="${REV.adr}">円</label>` +
          `<label>稼働率<input type="number" data-r="lo" min="10" max="100" step="5" value="${REV.lo}">〜<input type="number" data-r="hi" min="10" max="100" step="5" value="${REV.hi}">%</label>` +
          `<label>営業利益率<input type="number" data-r="gop" min="0" max="80" step="5" value="${REV.gop}">%</label></div>` +
          '<div class="hint dev-note">年間の売上 ＝ 部屋数 × 365日 × 稼働率 × 客室単価（素泊まり1室1泊）。稼働率は点数0点で下限、100点で上限になるようにした独自の仮定です。初めの値は、道の駅プロジェクトの平均（29軒2,336室＝約80室）と、開業時に報じられた料金（1室1泊1万〜1万5千円）から。飲食や駐車場の収入、建設費・土地代・税は入っていません。一覧の右の数字と、点にマウスを乗せたときに出ます。</div></details>' : '') +
        '<ol class="dev-list" id="devList"></ol>' +
        `<div class="hint dev-note">${DEV_NOTE[kind] ? DEV_NOTE[kind] + '上位50%だけを濃く塗っています。材料ごとの順位を重みをつけて平均した独自の目安で、投資の判断を保証するものではありません。' : kind === 'hotel'
          ? '全国の道の駅（国土交通省に登録された1,234駅）を、材料ごとに全国の中の順位（0〜100）にして、重みをつけて平均した独自の目安です。宿・名所・温泉は OpenStreetMap の登録の数なので、載っていないものは数えていません。土地の空き、用途地域、自治体の意向、実際の宿泊需要（宿泊統計）は入っていません。'
          : '2020年に1,000人以上が住む1kmメッシュ（約2.5万）を、材料ごとに全国の中の順位（0〜100）にして、重みをつけて平均した独自の目安です。人口は国土数値情報の将来推計人口メッシュ、駅は国土数値情報、地価は地価公示・都道府県地価調査（住宅地、3km以内の地点の中央値）。上位50%だけを濃く塗っています。災害・用途地域・空き地の有無は入っていないので「災害も重ねる」や「土地」の重ねで確かめてください。'}</div>`;
    }
    // 住宅・街は隣どうしのメッシュが並ぶので、同じ駅・同じ市区町村の2つ目からは一覧に出さない
    const list = [], used = new Set();
    for (const o of devRanked) {
      if (state.dpref && !(muniTable && muniTable[o.c] && muniTable[o.c].pref === state.dpref)) continue;
      if (o.ff) continue;  // すでにフェアフィールドがある道の駅は「次の候補」ではないので一覧から外す
      const key = kind === 'hotel' ? o.i : DEV[kind].file === 'ind' ? o.c : o.c + devName(o);
      if (used.has(key)) continue;
      used.add(key); list.push(o);
      if (list.length >= 20) break;
    }
    $('devList').innerHTML = list.map((o) => `<li><button type="button" data-i="${o.i}"><em style="background:${devColor(o.q)};color:${o.q < 20 ? '#fff' : '#0b1220'}">${o.r.toLocaleString('ja-JP')}</em>` +
      `<span>${devName(o)}<small>${devPlace(o)}${kind === 'hotel' ? `・売上 約${oku(devRev(o).sales)}/年` : ''}</small></span><b>${o.s.toFixed(0)}</b></button></li>`).join('');
  }
  function devTipHtml(o) {
    const D = DEV[state.dev];
    return `<div class="n">${state.dev === 'hotel' ? o.n : `${devName(o)}（1kmメッシュ ${o.m}）`}</div><div class="d">${devPlace(o)}</div>` +
      `<div class="d">${D.name}の候補としての点数（0〜100、独自の目安）</div>` +
      `<div class="v">${o.s.toFixed(0)}点 <span class="sm">全国 ${o.r.toLocaleString('ja-JP')}位 / ${devRanked.length.toLocaleString('ja-JP')}（${DEV_COLORS.find(([t]) => o.q < t)[2]}）</span></div>` +
      (o.ff ? `<div class="dev-ffb">フェアフィールド・バイ・マリオットがすでにあります（開業済み）</div>` : '') +
      (state.dev === 'hotel' ? (() => { const r = devRev(o); return `<div class="d dev-revt">ホテルを建てたら（${REV.rooms}室・単価${fk(REV.adr)}円・稼働率${Math.round(r.occ * 100)}%の仮定）：売上 約${oku(r.sales)}/年、営業利益 約${oku(r.gop)}/年（ざっくり試算）</div>`; })() : '') +
      '<div class="dev-bars">' + D.factors.map((f, k) => `<div class="${D.w[k] ? '' : 'off'}"><span>${f.n}${D.w[k] ? ` ×${D.w[k]}` : ''}</span><i><s style="width:${(D.pct[k][o.i] || 0).toFixed(0)}%"></s></i><b>${D.pct[k][o.i] == null ? '—' : D.pct[k][o.i].toFixed(0)}</b></div><div class="d">${f.d(o)}</div>`).join('') + '</div>';
  }
  function devTip(e) {
    if (!state.dev || !map.getLayer('dev-pt') || !devData[state.dev]) return false;
    const f = map.queryRenderedFeatures(e.point, { layers: ['dev-pt', 'dev-fill'] })[0];
    if (!f) return false;
    const o = devData[state.dev][f.properties.i];
    if (!o || o.s == null) return false;
    showTip(e, devTipHtml(o));
    return true;
  }
  $('devChips').addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    state.dev = state.dev === b.dataset.v ? '' : b.dataset.v;
    state.dpref = '';
    devBoxKey = '';
    ensureDev(); writeHash();
  });
  $('devBox').addEventListener('input', (ev) => {
    const t = ev.target;
    if (t.dataset.r) {
      const v = +t.value;
      if (Number.isFinite(v) && v >= 0) { REV[t.dataset.r] = v; drawDevBox(); }
      return;
    }
    if (t.type === 'range') {
      DEV[state.dev].w[+t.dataset.k] = +t.value;
      t.nextElementSibling.textContent = t.value;
      devDirty = true; ensureDev(); writeHash();
    }
  });
  $('devBox').addEventListener('change', (ev) => {
    if (ev.target.id === 'devPref') {
      state.dpref = ev.target.value;
      drawDevBox();
      const its = devData[state.dev].filter((o) => muniTable[o.c] && muniTable[o.c].pref === state.dpref);
      if (its.length) {
        const xs = its.map((o) => o.x), ys = its.map((o) => o.y);
        map.fitBounds([[Math.min(...xs), Math.min(...ys)], [Math.max(...xs), Math.max(...ys)]], { padding: 40, maxZoom: 10 });
      }
    }
  });
  $('devBox').addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    if (b.id === 'devReset') {
      const D = DEV[state.dev];
      D.w = D.factors.map((f) => f.w);
      devBoxKey = ''; devDirty = true; ensureDev(); writeHash();
    } else if (b.id === 'devHz') {
      for (const id of ['flood', 'dosha']) if (!state.hazards.includes(id)) state.hazards = [...state.hazards, id];
      setYear(state.year);
    } else if (b.dataset.i != null) {
      const o = devData[state.dev][+b.dataset.i];
      map.flyTo({ center: [o.x, o.y], zoom: Math.max(map.getZoom(), DEV[state.dev].zoom) });
    }
  });

  function writeHash() {
    const c = map.getCenter();
    const extra = [state.hazards.join(',') || '-', state.transport.join(',') || '-', (state.bldg ? 'b' : '') + (state.age ? 'a' : '') + (state.labels ? 'l' : '') + (state.chome ? '' : 'k') + (state.lp ? 'p' + ({ r: 'q', r5: 'v', r10: 'Q' }[state.lpc] || '') : '') || '-', state.infra.join(',') || '-'];
    if (state.dev) extra.push(state.dev + '.' + DEV[state.dev].w.join(''));
    while (extra.length && extra[extra.length - 1] === '-') extra.pop();
    const mt = isBuild() ? `build.${state.cuse}.${state.cmode}` : isClim() ? `clim.${state.cvar}.${state.cscen}` : state.metric;
    const h = `#${state.year}/${state.unit}/${mt}/${state.base}/${map.getZoom().toFixed(2)}/${c.lat.toFixed(4)}/${c.lng.toFixed(4)}` +
      extra.map((x) => '/' + x).join('');
    history.replaceState(null, '', h);
  }
  map.on('moveend', writeHash);

  map.on('load', () => {
    addHazards();
    ready = true;
    syncUI(); render();
    if (window.innerWidth <= 640) {
      document.querySelectorAll('.maplibregl-ctrl-attrib').forEach((el) => el.classList.remove('maplibregl-compact-show'));
    }
  });
  syncUI();
})();
