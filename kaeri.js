/* 「行って、帰れる？」 データは scripts/build_kaeri.py（区分 0〜8 の意味もそちら） */
(() => {
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const num = (n) => n.toLocaleString('ja-JP');
  const COLOR = ['#1e40af', '#5b9cf5', '#f5b83d', '#8fb8a8', '#d42020', '#ee7d6b', '#a58be0', '#c5ccd5', '#8c2f2f'];
  const LABEL = ['歩いて行ける（500m以内）', 'バスで行って帰れる（平日毎日）', 'バスで帰れる曜日が限られる', '鉄道の駅が近い（時刻は未計算）', '行けるが、帰りの便がない',
    '乗り換えなしの便が合わない', '予約制の交通の乗り場がある', 'バス停はあるが、時刻表データなし', '500m以内に停留所がない'];
  const ORDER = [0, 1, 2, 6, 4, 5, 8, 3, 7];
  const PLACE = { h: '病院', s: 'スーパー' };
  const DAYS = '月火水木金';
  let p = 'h', sel = null, view = null; // view: 市区町村コード
  let muni = {}, stat = {};
  const cache = {};
  const hm = (t) => `${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`;
  const dayList = (m) => [...DAYS].filter((_, i) => m >> i & 1).join('・');
  const dur = (t) => (t >= 60 ? `${Math.floor(t / 60)}時間${t % 60 ? `${t % 60}分` : ''}` : `${t}分`);

  const proto = new pmtiles.Protocol();
  maplibregl.addProtocol('pmtiles', proto.tile);
  const base = location.origin + location.pathname.replace(/[^/]*$/, '');
  const map = new maplibregl.Map({
    container: 'map', hash: 'map', center: [137.5, 37.2], zoom: innerWidth < 760 ? 3.9 : 4.9, minZoom: 3.5, maxZoom: 15.5, attributionControl: false,
    style: {
      version: 8,
      sources: {
        pale: { type: 'raster', tiles: ['https://cyberjapandata.gsi.go.jp/xyz/pale/{z}/{x}/{y}.png'], tileSize: 256, minzoom: 5, maxzoom: 17, attribution: '<a href="https://maps.gsi.go.jp/development/ichiran.html">地理院タイル</a>' },
        muni: { type: 'vector', url: `pmtiles://${base}tiles/muni.pmtiles` },
        k: { type: 'vector', url: `pmtiles://${base}tiles/kaeri.pmtiles` },
        sel: { type: 'geojson', data: { type: 'FeatureCollection', features: [] } },
      },
      layers: [
        { id: 'bg', type: 'background', paint: { 'background-color': '#dfe7ee' } },
        { id: 'pale', type: 'raster', source: 'pale', minzoom: 8 },
        { id: 'muni', type: 'fill', source: 'muni', 'source-layer': 'muni', maxzoom: 9, paint: { 'fill-color': '#c5ccd5' } },
        { id: 'k', type: 'fill', source: 'k', 'source-layer': 'k', minzoom: 9, paint: { 'fill-color': '#c5ccd5', 'fill-opacity': ['interpolate', ['linear'], ['zoom'], 11, 0.72, 14, 0.42] } },
        { id: 'line', type: 'line', source: 'muni', 'source-layer': 'muni', paint: { 'line-color': '#ffffff', 'line-width': ['interpolate', ['linear'], ['zoom'], 4, 0.2, 9, 1.2] } },
        { id: 'line2', type: 'line', source: 'muni', 'source-layer': 'muni', filter: ['==', ['get', 'code'], ''], paint: { 'line-color': '#16202e', 'line-width': 2.5 } },
        { id: 'sel', type: 'line', source: 'sel', paint: { 'line-color': '#16202e', 'line-width': 4 } },
      ],
    },
  });
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right');
  map.addControl(new maplibregl.AttributionControl({ compact: true }), 'bottom-right');
  if (location.search.includes('debug')) window.kmap = map;

  // 市区町村の色: 歩きかバスで往復できる 75歳以上の割合。半分以上が「わからない」（駅が近い・時刻表データなし）なら灰色
  const share = (r) => {
    const v = r[p], all = v.reduce((a, b) => a + b, 0), unk = v[3] + v[7];
    return all ? { ok: (v[0] + v[1] + v[2]) / all, unk: unk / all, all } : null;
  };
  const RAMP = [[0.75, '#1e40af'], [0.6, '#5b9cf5'], [0.45, '#a9c8f7'], [0.3, '#f3c1a8'], [0, '#d9644f']];
  function paint() {
    const m = ['match', ['get', 'code']];
    for (const c in stat) { const s = share(stat[c]); m.push(c, !s || s.unk > 0.5 ? '#c5ccd5' : RAMP.find(([t]) => s.ok >= t)[1]); }
    map.setPaintProperty('muni', 'fill-color', [...m, '#c5ccd5']);
    map.setPaintProperty('k', 'fill-color', ['match', ['get', p], ...COLOR.flatMap((c, i) => [i, c]), '#c5ccd5']);
  }

  // メッシュ番号 → 範囲・中心
  function box(m) {
    const d = [...m].map(Number), k = d[8];
    const la = (d[0] * 10 + d[1]) / 1.5 + d[4] / 12 + d[6] / 120 + (k > 2 ? 1 / 240 : 0), lo = 100 + d[2] * 10 + d[3] + d[5] / 8 + d[7] / 80 + (k % 2 ? 0 : 1 / 160);
    return [lo, la, lo + 1 / 160, la + 1 / 240];
  }
  function meshAt(lon, lat) {
    const a = lat * 1.5, b = lon - 100, p1 = Math.floor(a), u = Math.floor(b), y = (a - p1) * 80, x = (b - u) * 80;
    const i = Math.floor(y), j = Math.floor(x);
    return `${p1}${String(u).padStart(2, '0')}${Math.floor(i / 10)}${Math.floor(j / 10)}${i % 10}${j % 10}${(y - i >= 0.5 ? 2 : 0) + (x - j >= 0.5 ? 1 : 0) + 1}`;
  }
  const shard = (k) => (cache[k] ||= fetch(`data/kaeri/${k}.json`).then((r) => (r.ok ? r.json() : {})));

  const legend = (v, fmt = (x) => `${num(x)}人`) => `<ul class="legend">${ORDER.filter((i) => !v || v[i]).map((i) => `<li><b style="background:${COLOR[i]}"></b><span>${LABEL[i]}</span><span>${v ? fmt(v[i]) : ''}</span></li>`).join('')}</ul>`;
  const how = `<details><summary>調べ方と、わからないこと</summary><ul>
    <li>平日（月〜金）に、500m四方の中心から500m以内の停留所で乗り、施設から300m以内の停留所で降ります。距離は直線です。</li>
    <li>8時から12時に着き、病院は90分、スーパーは45分いて、18時までに戻れるかを見ています。乗り換えは入れていません。</li>
    <li>時刻表は2027年1月18日の週です。その週のデータがない一部の路線は、2026年11〜12月の週を使っています。</li>
    <li>灰色は「不便」ではなく「わからない」です。登録なしで使える公開データに、その路線の時刻表がありませんでした。</li>
    <li>JRや私鉄の時刻、診療科や休診日、坂道は入っていません。病院は入院ベッドが20以上ある施設で、診療所は含みません。</li>
    <li>お出かけの前に、必ずバス会社の時刻表で確かめてください。</li></ul></details>
    <details><summary>使ったデータ</summary><ul>
    <li>時刻表：<a href="https://gtfs-data.jp/">GTFSデータリポジトリ</a>、<a href="https://www.odpt.org/">公共交通オープンデータセンター</a>（<button type="button" class="plain" data-src>路線ごとの出典</button>）を加工。営利利用もできる公開データだけを使っています。</li>
    <li>人口：国土数値情報「500mメッシュ別将来推計人口（令和6年）」。病院：同「医療機関（2020年）」。バス停：同「バス停留所（2022年）」。</li>
    <li>スーパー：© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors（ODbL）。背景：地理院タイル。</li></ul>
    <p>公共交通の事業者やデータセンターが内容を保証するものではありません。この地図への問い合わせは、事業者ではなく<a href="https://github.com/akashin0730/japan-population-map/issues">こちら</a>へお願いします。</p></details>`;

  function legs(v, k, c) {
    const [name, , pair, go, back] = v, li = (t, cls, a, b) => `<li class="${cls}"><time>${t}</time><i></i><div>${a}<small>${b}</small></div></li>`;
    let h = li(hm(go[2]), '', esc(go[1]), `${esc(go[0] || 'バス')}に${go[4] - go[2]}分乗る`);
    if (back) {
      h += li(hm(go[4]), 'stay', esc(go[3]), `${esc(name)}で${dur(back[2] - go[4])}すごせる`);
      h += li(hm(back[2]), '', esc(back[1]), `${esc(back[0] || 'バス')}に${back[4] - back[2]}分乗る`) + li(hm(back[4]), 'end', esc(back[3]), `家を空けるのは約${dur(back[4] - go[2])}`);
    } else h += li(hm(go[4]), 'none', esc(go[3]), `${esc(name)}に着く。${k === 'h' ? '90分' : '45分'}いたあと、18時までに戻れる直通の便がない`);
    return `<ol class="trip">${h}</ol>${back && c === 2 && pair !== v[1] ? `<p class="note">この時刻で往復できるのは${dayList(pair)}曜日です。ほかの曜日は時刻が違います。</p>` : ''}`;
  }
  const dots = (m) => `<ul class="days" aria-label="往復できる曜日：${dayList(m) || 'なし'}">${[...DAYS].map((d, i) => `<li class="${m >> i & 1 ? 'on' : ''}">${d}</li>`).join('')}</ul>`;
  function answer(c, v) {
    const n = PLACE[p];
    if (c === 0) return `<h2 class="ok">歩いて行ける${n}があります</h2><p>${esc(v[0])}まで、直線で約${num(v[1])}mです。</p>`;
    if (c === 1) return `<h2 class="ok">${n}へ行って、その日に帰れます</h2>${dots(v[1])}${legs(v, p, c)}`;
    if (c === 2) return `<h2>帰れるのは、${dayList(v[1])}曜日だけです</h2>${dots(v[1])}${legs(v, p, c)}`;
    if (c === 3) return `<h2>駅が近くにあります</h2><p>800m以内に鉄道の駅があります。鉄道の時刻はまだ計算に入れていないので、${n}へ行って帰れるかはわかりません。</p>`;
    if (c === 4) return `<h2 class="ng">行けますが、帰りの直通便が見つかりません</h2>${legs(v, p, c)}<p>行ける曜日：${dayList(v[1])}</p>`;
    if (c === 5) return `<h2 class="ng">乗り換えなしでは、${n}へ行けません</h2><p>近くに停留所はありますが、8時から12時に${n}の近くへ着く直通の便が見つかりません。乗り換えれば行けることはあります。</p>`;
    if (c === 6) return `<h2>予約制の交通の乗り場があります</h2><p>300m以内に、予約して乗るバスやタクシーの乗り場があります。行き先と時間は市町村に確かめてください。</p>`;
    if (c === 7) return `<h2>わかりません</h2><p>近くに停留所はありますが、使える時刻表データが見つかりませんでした。便がないという意味ではありません。</p>`;
    return `<h2 class="ng">500m以内に停留所がありません</h2><p>公開されているデータでは、歩いて行ける停留所が見つかりません。</p>`;
  }
  const name = (c) => (muni[c] ? `${muni[c].pref}${muni[c].name}` : '');

  async function showMesh() {
    const { m, c, o, f } = sel, id = m, k = p, d = (await shard(m.slice(0, 4)))[m.slice(4)] || {};
    if (!sel || sel.m !== id || p !== k) return;
    $('#out').innerHTML = `<p class="place">${esc(name(c))}の、選んだ500m四方</p>${answer(sel[p], d[p])}
      <p class="note">この四方の75歳以上：2025年 ${num(o)}人、2040年 ${num(f)}人（推計）</p>
      <button type="button" class="plain" data-m="${c}">${esc(muni[c]?.name || '')}全体を見る</button>${how}`;
    $('#panel').scrollTop = 0;
  }
  function showMuni(c) {
    const r = stat[c]; if (!r) return showTop();
    const v = r[p], s = share(r), back = r[`${p}n`], can = v[0] + v[1] + v[2], n = PLACE[p];
    $('#out').innerHTML = `<p class="place">${esc(name(c))}</p>
      <h2>75歳以上の${Math.round(s.ok * 100)}%が、歩きかバスで${n}へ行って帰れます</h2>
      <p>${num(s.all)}人のうち${num(can)}人です。${s.unk >= 0.05 ? `${Math.round(s.unk * 100)}%は、駅が近いか時刻表データがなく、わかりません。` : ''}</p>
      <div class="bar" role="img" aria-label="区分ごとの人数の割合">${ORDER.map((i) => (v[i] ? `<div style="flex:${v[i]};background:${COLOR[i]}"></div>` : '')).join('')}</div>
      ${legend(v)}
      ${back.length ? `<h3>行けるのに、帰りの便がない場所</h3><p class="note">75歳以上が多い順です。帰りの便が1本あれば変わる場所です。</p><div class="links">${back.map(([m, o], i) => `<button type="button" data-go="${m}">${i + 1}. 75歳以上 ${num(o)}人が住む500m四方</button>`).join('')}</div>` : ''}
      <p class="note" style="margin-top:14px">地図の四角を選ぶと、実際の便が出ます。</p>${how}`;
    $('#panel').scrollTop = 0;
  }
  function showTop() {
    const t = Array(9).fill(0); for (const c in stat) stat[c][p].forEach((x, i) => { t[i] += x; });
    $('#out').innerHTML = `<p>車がなくても、${PLACE[p]}へ行って、その日のうちに帰ってこられるか。全国の時刻表の公開データから、500mごとに調べました。</p>
      <p><strong>市区町村を選ぶか、地図を拡大して四角を選んでください。</strong>実際に乗る便が出ます。</p>
      <h3>全国の75歳以上</h3>
      <div class="bar" role="img" aria-label="区分ごとの人数の割合">${ORDER.map((i) => `<div style="flex:${t[i]};background:${COLOR[i]}"></div>`).join('')}</div>
      ${legend(t, (x) => `${num(Math.round(x / 1e4))}万人`)}
      <p class="note">広い範囲では、市区町村を「歩きかバスで往復できる75歳以上の割合」で塗っています。青いほど高く、赤いほど低く、灰色は半分以上がわからない所です。</p>${how}`;
  }
  const render = () => { if (sel) showMesh(); else if (view) showMuni(view); else showTop(); };

  function mark() {
    const b = sel && box(sel.m);
    map.getSource('sel').setData({ type: 'FeatureCollection', features: b ? [{ type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [[[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]], [b[0], b[1]]]] } }] : [] });
    map.setFilter('line2', ['==', ['get', 'code'], view || '']);
    const q = new URLSearchParams(location.hash.slice(1)); q.set('p', p); if (sel) q.set('m', sel.m); else q.delete('m'); if (view) q.set('c', view); else q.delete('c');
    history.replaceState(null, '', `#${q.toString().replace(/%2F/g, '/')}`);
  }
  function setView(c) {
    view = c; const o = muni[c];
    $('#pref').value = o ? o.pref : ''; fillMuni(); $('#muni').value = c || '';
  }
  function fillMuni() {
    const f = $('#pref').value, m = $('#muni');
    m.disabled = !f; m.innerHTML = `<option value="">市区町村</option>${Object.values(muni).filter((o) => o.pref === f && stat[o.code]).map((o) => `<option value="${o.code}">${esc(o.name)}</option>`).join('')}`;
  }
  // 四角を選ぶ。地図のタイルから属性を読む（まだ読めていなければ、読み終わるまで待つ）
  function pick(m, fly) {
    const b = box(m), c = [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2];
    const read = () => {
      const f = map.querySourceFeatures('k', { sourceLayer: 'k', filter: ['==', ['get', 'm'], m] })[0];
      if (!f) return false;
      sel = f.properties; setView(sel.c); mark(); showMesh(); return true;
    };
    if (fly) map.jumpTo({ center: c, zoom: Math.max(map.getZoom(), 13) });
    if (!fly && read()) return;
    map.once('idle', () => { if (!read()) { sel = null; mark(); $('#out').innerHTML = `<h2>人が住んでいない場所です</h2><p>2025年の推計人口がある四角を選んでください。</p>${how}`; } });
  }

  map.on('click', (e) => {
    if (map.getZoom() >= 9) return pick(meshAt(e.lngLat.lng, e.lngLat.lat));
    const f = map.queryRenderedFeatures(e.point, { layers: ['muni'] })[0];
    if (f && stat[f.properties.code]) { sel = null; setView(f.properties.code); mark(); render(); map.flyTo({ center: e.lngLat, zoom: 10 }); }
  });
  map.on('mousemove', (e) => { map.getCanvas().style.cursor = map.queryRenderedFeatures(e.point, { layers: ['k', 'muni'] }).length ? 'pointer' : ''; });
  document.querySelectorAll('.seg button').forEach((b) => b.addEventListener('click', () => {
    p = b.dataset.p; document.querySelectorAll('.seg button').forEach((x) => x.setAttribute('aria-pressed', String(x === b))); paint(); mark(); render();
  }));
  $('#pref').addEventListener('change', fillMuni);
  $('#muni').addEventListener('change', async (e) => {
    const c = e.target.value; if (!c) return;
    sel = null; view = c; mark(); render();
    const b = stat[c].b; map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 30, duration: 0 }); if (map.getZoom() < 9.2) map.setZoom(9.2);
  });
  $('#here').addEventListener('click', () => navigator.geolocation?.getCurrentPosition(
    (g) => pick(meshAt(g.coords.longitude, g.coords.latitude), true),
    () => { $('#out').insertAdjacentHTML('afterbegin', '<p class="ng">現在地を取得できませんでした。市区町村から選んでください。</p>'); }));
  $('#out').addEventListener('click', async (e) => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.m) { sel = null; view = b.dataset.m; mark(); render(); }
    if (b.dataset.go) pick(b.dataset.go, true);
    if ('src' in b.dataset) {
      const s = await fetch('data/kaeri/sources.json').then((r) => r.json());
      b.closest('li').insertAdjacentHTML('beforeend', `<ul>${s.map((x) => `<li><a href="${esc(x.u)}">${esc(x.n)}</a>（${esc(x.l.replace(/ \/.*|Creative Commons Attribution 4.0 International \(|\)$/g, ''))}）</li>`).join('')}</ul>`); b.replaceWith('路線ごとの出典は下の一覧');
    }
  });

  const q0 = new URLSearchParams(location.hash.slice(1));
  Promise.all([fetch('data/muni.json').then((r) => r.json()), fetch('data/kaeri/muni.json').then((r) => r.json()), new Promise((r) => map.on('load', r))]).then(([a, b]) => {
    muni = a; stat = b;
    $('#pref').insertAdjacentHTML('beforeend', [...new Set(Object.values(muni).map((o) => o.pref))].map((x) => `<option>${x}</option>`).join(''));
    if (q0.get('p') === 's') { p = 's'; document.querySelectorAll('.seg button').forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.p === p))); }
    paint();
    if (/^\d{9}$/.test(q0.get('m') || '')) pick(q0.get('m'), true);
    else { if (stat[q0.get('c')]) setView(q0.get('c')); mark(); render(); }
    document.body.dataset.ready = '1';
  });
})();
