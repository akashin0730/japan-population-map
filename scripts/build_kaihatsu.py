"""開発候補の分析用データ → data/dev_hotel.json（道の駅ホテル）と data/dev_town.json（住宅・街）

点数（0〜100）は地図の上で重みを変えて計算し直すので、ここでは「材料の値」だけを出す。

入力:
  <osm jsonl>   scripts/kaihatsu_osm.py の出力（OpenStreetMap の宿・観光の見どころ・スキー場・砂浜、ODbL）
  <meshフォルダ> 国土数値情報「将来推計人口メッシュ（R6国政局推計）」1kmメッシュの都道府県別 SHP を展開したフォルダ（CC BY 4.0）
  <L01 geojson> <L02 geojson>  国土数値情報 地価公示 L01-26・都道府県地価調査 L02-26（CC BY 4.0）
  data/ の michinoeki・golf・ic・station・passengers・infra（空港）・marriott・muni
usage: python3 scripts/build_kaihatsu.py osm_tour.jsonl <meshフォルダ> L01-26.geojson L02-26.geojson [道の駅 geojson（省略時 data/michinoeki.geojson）]
       python3 scripts/build_kaihatsu.py town    … data/dev_town.json・dev_ind.json の「わからない値」と福島の市町村コードだけを直す（作り直さずに済ませるとき）
       python3 scripts/build_kaihatsu.py onsen   … data/dev_hotel.json の onsen・on42 だけを data/gensen.geojson から作り直す

dev_hotel.json: {"f": [列名], "d": [[名前, 経度, 緯度, 市区町村コード, 値...], ...]}
  sight  15km 以内の観光の見どころ（OSM の名所・展望・テーマパーク・博物館・動物園・水族館＋砂浜）の数
  ski    30km 以内のスキー場の数
  onsen  15km 以内の温泉の源泉（25℃以上）の数（data/gensen.geojson = 産総研「日本温泉・鉱泉分布図及び一覧（第2版）」、政府標準利用規約2.0）
  on42   そのうち 42℃以上（高温泉）の数
  golf   20km 以内のゴルフ場の数（data/golf.geojson）
  hotel  10km 以内の宿（ホテル・旅館・民宿・ゲストハウスなど、OSM）の数
  ic     一番近い高速道路の IC までの直線距離（km）
  gate   一番近い空港か新幹線の駅までの直線距離（km）
  pop    30km 以内の人口（2020年、1kmメッシュの合計、千人）
  pop10  10km 以内の人口（同じ、千人）
  ff     2km 以内にフェアフィールド・バイ・マリオット（道の駅プロジェクト）があれば 1
  pl     所在地（都道府県＋市町村、道の駅の一覧にあれば）
dev_town.json: {"f": [...], "d": [[メッシュコード, 市区町村コード, 値...], ...]}（2020年の人口が1,000人以上の1kmメッシュ）
  pop    2020年の人口
  g40    2020→2040年の人口の増減（%）
  w40    2025→2040年の15〜64歳人口の増減（%）（2020年の年齢別がないため）
  st     メッシュの中心から一番近い駅までの直線距離（km）
  stv    3km 以内で一番乗降客数の多い駅の1日の乗降客数（なければ 0）と駅名
         3km 以内に駅はあるが乗降客数がどれも公表されていないときは null（0 と区別する）
  care   3km 以内の入所できる介護施設（data/care.geojson のうち厚生労働省の一覧の分 g=1。scripts/build_care.py）の数
  trf    1km 以内で一番多い道路の交通量。交通量のわかる道路がなければ null
  （null は「わからない」。点数では その材料を使わず、残りの材料だけで平均する）
  lpr    3km 以内（なければ 5km）の住宅地の地価の地点の、5年間（2021→2026年）の変動率の中央値（%）。地点がなければ null
  lpp    同じ地点の価格の中央値（円/㎡）
"""
import glob, json, math, statistics as st, sys

import gzip
import numpy as np
import shapefile
from scipy.spatial import cKDTree

from fukushima import fix

R = 6371.0


def xyz(lon, lat):
    lon, lat = np.radians(np.asarray(lon, float)), np.radians(np.asarray(lat, float))
    return np.c_[R * np.cos(lat) * np.cos(lon), R * np.cos(lat) * np.sin(lon), R * np.sin(lat)]


def tree(pts):
    return cKDTree(xyz([p[0] for p in pts], [p[1] for p in pts]))


def gj(name):
    return [f for f in json.load(open(f'data/{name}.geojson'))['features']]


def coords(fs):
    return [f['geometry']['coordinates'][:2] for f in fs]


def count(t, q, km):
    return np.array([len(v) for v in t.query_ball_point(q, km)])


def nearest(t, q):
    d, i = t.query(q)
    return d, i


def mesh_center(code):
    c = code
    lat = int(c[0:2]) / 1.5 + int(c[4]) / 12 + int(c[6]) / 120 + 1 / 240
    lon = int(c[2:4]) + 100 + int(c[5]) / 8 + int(c[7]) / 80 + 1 / 160
    return lon, lat


def read_mesh(folder):
    rows = []
    for f in sorted(glob.glob(f'{folder}/**/*.dbf', recursive=True)):
        r = shapefile.Reader(f, encoding='utf-8')
        names = [x[0] for x in r.fields[1:]]
        ix = {n: i for i, n in enumerate(names)}
        for rec in r.iterRecords():
            p20 = rec[ix['PTN_2020']] or 0
            if p20 <= 0:
                continue
            # 市区町村の境にかかるメッシュは "20207_20541" のようにつながっているので、最初の市区町村にする
            g = lambda k: rec[ix[k]] or 0
            rows.append((rec[ix['MESH_ID']], fix(rec[ix['SHICODE']].split('_')[0], *mesh_center(rec[ix['MESH_ID']])), p20, g('PTN_2040'),
                         g('PTB_2025'), g('PTB_2040'), g('PTN_2025'),
                         # 65歳以上・75歳以上、20〜39歳（5歳階級 PT04〜PT07）
                         g('PTC_2025'), g('PTC_2040'), g('PTD_2040'),
                         sum(g(f'PT{i:02d}_2025') for i in range(4, 8)), sum(g(f'PT{i:02d}_2040') for i in range(4, 8))))
    return rows


def land_points(l01, l02, want='000'):
    """用途 want（000 住宅地、009 工業地）の [経度, 緯度, 5年の変動率, 価格]"""
    out = []
    for path, pre, hi, cols in ((l01, 'L01', 62, (2, 8, 7)), (l02, 'L02', 56, (1, 6, 5))):
        for f in json.load(open(path, encoding='utf-8'))['features']:
            q = f['properties']
            use, price, year = (q[f'{pre}_{c:03d}'] for c in cols)
            if use != want or not price:
                continue
            hist = [q[f'{pre}_{i:03d}'] for i in range(hi, hi + 44)]
            i = year - 5 - 1983
            old = hist[i] if 0 <= i < len(hist) else 0
            if not old:
                continue
            x, y = f['geometry']['coordinates'][:2]
            out.append((x, y, 100 * (price / old - 1), price))
    return out


def road_points(path='tiles/roads.pmtiles', z=11):
    """道路交通センサス（交通量）と重要物流道路の線を、ズーム11のタイルから点に分けて取り出す。
    戻り値: 交通量 [(経度, 緯度, 24時間交通量)], 重要物流道路 [(経度, 緯度)]"""
    import mapbox_vector_tile
    from pmtiles.reader import Reader, MmapSource, all_tiles
    trf, logi = [], []
    with open(path, 'rb') as fh:
        for (tz, tx, ty), data in all_tiles(MmapSource(fh)):
            if tz != z:
                continue
            try:
                data = gzip.decompress(data)
            except OSError:
                pass
            t = mapbox_vector_tile.decode(data)
            for name, out in (('c', trf), ('l', logi)):
                lay = t.get(name)
                if not lay:
                    continue
                ext = lay.get('extent', 4096)
                for f in lay['features']:
                    g = f['geometry']
                    lines = [g['coordinates']] if g['type'] == 'LineString' else g['coordinates'] if g['type'] == 'MultiLineString' else []
                    v = f['properties'].get('t') if name == 'c' else None
                    if name == 'c' and not v:
                        continue
                    for ln in lines:
                        for px, py in ln[::2]:
                            n = 2 ** z
                            lon = (tx + px / ext) / n * 360 - 180
                            yy = (ty + 1 - py / ext) / n  # MVT の y は下から（mapbox_vector_tile の既定）
                            lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * yy))))
                            out.append((lon, lat, v) if name == 'c' else (lon, lat))
    return trf, logi


def onsen_counts(q, km=15):
    """温泉の源泉（産総研 GT-2、data/gensen.geojson）のうち 25℃以上の数と、42℃以上の数。温度不明・冷鉱泉は数えない"""
    fs = [f for f in gj('gensen') if f['properties'].get('t') is not None and f['properties']['t'] >= 25]
    warm = count(tree(coords(fs)), q, km)
    hot = count(tree(coords([f for f in fs if f['properties']['t'] >= 42])), q, km)
    return warm, hot


def care_counts(pts, km=3):
    """3km 以内の入所できる介護施設の数。国土数値情報の分（g なし）は自治体によって欠けているので数えない"""
    return count(tree(coords([f for f in gj('care') if f['properties'].get('g')])), xyz([p[0] for p in pts], [p[1] for p in pts]), km)


def update_unknown():
    for name in ('town', 'ind'):
        d = json.load(open(f'data/dev_{name}.json', encoding='utf-8')); f = d['f']; c = f.index('c'); n = [0, 0, 0]
        for r in d['d']:
            if r[c] == '07999': r[c] = fix(r[c], *mesh_center(r[0])); n[0] += 1
            if name == 'town':
                if r[f.index('stv')][0] == 0 and r[f.index('st')] <= 3: r[f.index('stv')] = [None, '']; n[1] += 1
                if r[f.index('trf')] == 0: r[f.index('trf')] = None; n[2] += 1
        json.dump(d, open(f'data/dev_{name}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
        print(name, '07999', n[0], '乗降客数不明', n[1], '交通量不明', n[2])


def update_onsen():
    d = json.load(open('data/dev_hotel.json', encoding='utf-8'))
    f = d['f']
    if 'on42' not in f:
        f.insert(f.index('onsen') + 1, 'on42')
        for r in d['d']: r.insert(f.index('on42'), 0)
    q = xyz([r[f.index('x')] for r in d['d']], [r[f.index('y')] for r in d['d']])
    warm, hot = onsen_counts(q)
    for k, r in enumerate(d['d']):
        r[f.index('onsen')], r[f.index('on42')] = int(warm[k]), int(hot[k])
    json.dump(d, open('data/dev_hotel.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(len(d['d']), 'michi; onsen/on42 updated')


def main(osm, meshdir, l01, l02, michi_path='data/michinoeki.geojson'):
    tour = [json.loads(l) for l in open(osm, encoding='utf-8')]
    by = {k: [(o['x'], o['y']) for o in tour if o['k'] == k] for k in ('hotel', 'sight', 'ski', 'beach')}
    print({k: len(v) for k, v in by.items()})

    mesh = read_mesh(meshdir)
    print(len(mesh), 'meshes')
    mc = np.array([mesh_center(m[0]) for m in mesh])
    mxyz = xyz(mc[:, 0], mc[:, 1])
    mt = cKDTree(mxyz)
    mpop = np.array([m[2] for m in mesh])
    mp40 = np.array([m[3] for m in mesh])
    mw25 = np.array([m[4] for m in mesh])
    tour_names = {}

    # ---- 道の駅ホテル
    # OSM では同じ道の駅が点と面で2回出てくることがあるので、同じ名前で1km以内のものは1つにする
    michi, seen = [], []
    for f in json.load(open(michi_path, encoding='utf-8'))['features']:
        n = f['properties']['n'].replace('\u3000', ' ').strip()
        f['properties']['n'] = n
        x, y = f['geometry']['coordinates'][:2]
        key = n.replace('道の駅', '').replace(' ', '')
        # 名前の書き方が違うだけのもの（「」や「:」の有無）もあるので、400m以内は名前を問わず同じとみなす
        # 国交省の登録一覧（p=都道府県 がある）は重複がないのでそのまま
        if 'p' not in f['properties'] and any((k == key and abs(x - a) < 0.012 and abs(y - b) < 0.01) or (abs(x - a) < 0.005 and abs(y - b) < 0.0036) for k, a, b in seen):
            continue
        seen.append((key, x, y))
        michi.append(f)
    q = xyz(*np.array(coords(michi)).T)
    sight = count(tree(by['sight'] + by['beach']), q, 15)
    ski = count(tree(by['ski']), q, 30)
    onsen, on42 = onsen_counts(q)
    golf = count(tree(coords(gj('golf'))), q, 20)
    hotel = count(tree(by['hotel']), q, 10)
    ic, _ = nearest(tree(coords(gj('ic'))), q)
    gates = [f['geometry']['coordinates'][:2] for f in gj('infra') if f['properties']['k'] == 'airport'] + \
            [f['geometry']['coordinates'][:2] for f in gj('station') if f['properties']['t'] == 1]
    gate, _ = nearest(tree(gates), q)
    pop30 = np.array([mpop[ix].sum() if ix else 0 for ix in mt.query_ball_point(q, 30)])
    pop10 = np.array([mpop[ix].sum() if ix else 0 for ix in mt.query_ball_point(q, 10)])
    _, mi = mt.query(q)
    ffs = [f['geometry']['coordinates'][:2] for f in gj('marriott') if f['properties']['b'] == 'ff']
    ffd, _ = nearest(tree(ffs), q)
    rows = []
    for k, f in enumerate(michi):
        x, y = f['geometry']['coordinates'][:2]
        rows.append([f['properties']['n'], round(x, 5), round(y, 5), mesh[mi[k]][1],
                     int(sight[k]), int(ski[k]), int(onsen[k]), int(on42[k]), int(golf[k]), int(hotel[k]),
                     round(float(ic[k]), 1), round(float(gate[k]), 1), round(pop30[k] / 1000, 1), round(pop10[k] / 1000, 1), int(ffd[k] <= 2),
                     # 所在地（国交省の一覧にある都道府県・市町村。OSM の一覧では空）
                     (f['properties'].get('p', '') + ' ' + f['properties'].get('m', '')).strip()])
    json.dump({'f': ['n', 'x', 'y', 'c', 'sight', 'ski', 'onsen', 'on42', 'golf', 'hotel', 'ic', 'gate', 'pop', 'pop10', 'ff', 'pl'], 'd': rows},
              open('data/dev_hotel.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(len(rows), 'michi; ff', sum(r[-2] for r in rows))

    # ---- 住宅・街
    sts = gj('station')
    stt = tree(coords(sts))
    pax = gj('passengers')
    paxt = tree(coords(pax))
    lp = land_points(l01, l02)
    lpt = tree([(p[0], p[1]) for p in lp])
    print(len(lp), 'land points')
    rows = []
    keep = [i for i, m in enumerate(mesh) if m[2] >= 1000]
    kq = mxyz[keep]
    std, _ = stt.query(kq)
    pnear = paxt.query_ball_point(kq, 3)
    l3 = lpt.query_ball_point(kq, 3)
    l5 = lpt.query_ball_point(kq, 5)
    # 高齢者施設・商業施設・単身向け賃貸の材料
    hosd, _ = tree(coords(gj('hospitals'))).query(kq)
    care3 = care_counts(mc[keep])
    shops = [(o['x'], o['y']) for o in tour if o['k'] == 'shop']
    sht = tree(shops)
    shd, _ = sht.query(kq)
    sh2 = sht.query_ball_point(kq, 2)
    univs = [o for o in tour if o['k'] == 'univ']
    tour_names['univ'] = [o['n'] for o in univs]
    un5 = tree([(o['x'], o['y']) for o in univs]).query_ball_point(kq, 5)
    m5 = mt.query_ball_point(kq, 5)
    trf, logi = road_points()
    print(len(trf), 'traffic pts', len(logi), 'logistics road pts', len(shops), 'shops', len(univs), 'univ')
    tr1 = tree([(t[0], t[1]) for t in trf]).query_ball_point(kq, 1)
    for j, i in enumerate(keep):
        code, shi, p20, p40, w25, w40, p25 = mesh[i][:7]
        # 15〜64歳は 2020 年の値が無いので、2025→2040 の増減を使う
        g40 = round(100 * (p40 / p20 - 1), 1)
        wg = round(100 * (w40 / w25 - 1), 1) if w25 else None
        best = max(pnear[j], key=lambda k: pax[k]['properties']['v'], default=None)
        stv = [pax[best]['properties']['v'], pax[best]['properties']['n']] if best is not None else [None if std[j] <= 3 else 0, '']
        ids = l3[j] or l5[j]
        lpr = round(st.median(lp[k][2] for k in ids), 1) if ids else None
        lpp = int(st.median(lp[k][3] for k in ids)) if ids else None
        c25, c40, d40, y25, y40 = mesh[i][7:12]
        pct = lambda a, b: round(100 * (b / a - 1), 1) if a else None
        ix5 = m5[j]
        p5 = mpop[ix5].sum(); p5f = mp40[ix5].sum()
        univ = len({tour_names['univ'][k] for k in un5[j]})
        trv = max((trf[k][2] for k in tr1[j]), default=None)
        rows.append([code, shi, int(round(p20)), g40, wg, round(float(std[j]), 2), stv, lpr, lpp,
                     pct(c25, c40), int(round(d40)), round(float(hosd[j]), 2), int(care3[j]), round(float(shd[j]), 2), len(sh2[j]),
                     round(p5 / 1000, 1), pct(p5, p5f), trv if trv is None else int(trv), pct(y25, y40), int(round(y25)), univ])
    json.dump({'f': ['m', 'c', 'pop', 'g40', 'w40', 'st', 'stv', 'lpr', 'lpp',
                     'e65', 'e75', 'hosp', 'care', 'shop', 'comp', 'pop5', 'g5', 'trf', 'y20', 'y20n', 'univ'], 'd': rows},
              open('data/dev_town.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(len(rows), 'town meshes')

    # ---- 物流倉庫・データセンター: 高速ICから4km以内か、154kV以上の変電所から3km以内の、人の少ない（2020年に3,000人以下）1kmメッシュ
    ics = coords(gj('ic'))
    subs = [f for f in gj('substations') if (f['properties'].get('v') or 0) >= 154]
    subt = tree(coords(subs))
    ict = tree(ics)
    icd_all, _ = ict.query(mxyz)
    sbd_all, sbi_all = subt.query(mxyz)
    keep = [i for i, m in enumerate(mesh) if m[2] <= 3000 and (icd_all[i] <= 4 or sbd_all[i] <= 3)]
    kq = mxyz[keep]
    logd, _ = tree(logi).query(kq)
    inf = gj('infra')
    portd, _ = tree([f['geometry']['coordinates'][:2] for f in inf if f['properties']['k'] in ('port', 'airport')]).query(kq)
    m30 = mt.query_ball_point(kq, 30)
    m10 = mt.query_ball_point(kq, 10)
    ind = land_points(l01, l02, '009')
    indt = tree([(p[0], p[1]) for p in ind])
    i15 = indt.query_ball_point(kq, 15)
    r5 = lpt.query_ball_point(kq, 5)
    pls = [f for f in gj('power_plants') if f['properties'].get('mw')]
    plt_ = tree(coords(pls))
    pl30 = plt_.query_ball_point(kq, 30)
    metro, _ = tree([(139.7671, 35.6812), (135.4959, 34.7025)]).query(kq)
    dcs = gj('datacenters')
    dc20 = tree(coords(dcs)).query_ball_point(kq, 20)
    clim = json.load(open('data/climate.json'))['muni']
    rows = []
    for j, i in enumerate(keep):
        code, shi, p20 = mesh[i][:3]
        if ind and i15[j]:
            lpv, lpk = int(st.median(ind[k][3] for k in i15[j])), 0
        elif r5[j]:
            lpv, lpk = int(st.median(lp[k][3] for k in r5[j])), 1
        else:
            lpv, lpk = None, None
        sb = subs[sbi_all[i]]['properties']
        tm = clim.get(shi, {}).get('temp')
        rows.append([code, shi, int(round(p20)), round(float(icd_all[i]), 1), round(float(logd[j]), 1),
                     round(mpop[m30[j]].sum() / 1000), round(mw25[m10[j]].sum() / 1000, 1), lpv, lpk, round(float(portd[j]), 1),
                     round(float(sbd_all[i]), 1), sb.get('v'), int(sum(pls[k]['properties']['mw'] for k in pl30[j])),
                     round(float(metro[j])), tm[0] if tm else None, len(dc20[j])])
    json.dump({'f': ['m', 'c', 'pop', 'ic', 'logi', 'pop30', 'w10', 'lp', 'lpk', 'port', 'sub', 'subv', 'pw', 'metro', 'temp', 'dc'], 'd': rows},
              open('data/dev_ind.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(len(rows), 'industrial meshes')


if __name__ == '__main__':
    if sys.argv[1] == 'onsen': update_onsen()
    elif sys.argv[1] == 'town': update_unknown()
    else: main(*sys.argv[1:6])
