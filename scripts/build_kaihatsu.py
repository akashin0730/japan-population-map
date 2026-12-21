"""開発候補の分析用データ → data/dev_hotel.json（道の駅ホテル）と data/dev_town.json（住宅・街）

点数（0〜100）は地図の上で重みを変えて計算し直すので、ここでは「材料の値」だけを出す。

入力:
  <osm jsonl>   scripts/kaihatsu_osm.py の出力（OpenStreetMap の宿・観光の見どころ・スキー場・砂浜、ODbL）
  <meshフォルダ> 国土数値情報「将来推計人口メッシュ（R6国政局推計）」1kmメッシュの都道府県別 SHP を展開したフォルダ（CC BY 4.0）
  <L01 geojson> <L02 geojson>  国土数値情報 地価公示 L01-26・都道府県地価調査 L02-26（CC BY 4.0）
  data/ の michinoeki・golf・ic・station・passengers・infra（空港）・marriott・muni
usage: python3 scripts/build_kaihatsu.py osm_tour.jsonl <meshフォルダ> L01-26.geojson L02-26.geojson [道の駅 geojson（省略時 data/michinoeki.geojson）]

dev_hotel.json: {"f": [列名], "d": [[名前, 経度, 緯度, 市区町村コード, 値...], ...]}
  sight  15km 以内の観光の見どころ（OSM の名所・展望・テーマパーク・博物館・動物園・水族館＋砂浜）の数
  ski    30km 以内のスキー場の数
  onsen  15km 以内の温泉・源泉の数（OSM。街の銭湯は除く）
  golf   20km 以内のゴルフ場の数（data/golf.geojson）
  hotel  10km 以内の宿（ホテル・旅館・民宿・ゲストハウスなど、OSM）の数
  ic     一番近い高速道路の IC までの直線距離（km）
  gate   一番近い空港か新幹線の駅までの直線距離（km）
  pop    30km 以内の人口（2020年、1kmメッシュの合計、千人）
  pop10  10km 以内の人口（同じ、千人）
  ff     2km 以内にフェアフィールド・バイ・マリオット（道の駅プロジェクト）があれば 1
dev_town.json: {"f": [...], "d": [[メッシュコード, 市区町村コード, 値...], ...]}（2020年の人口が1,000人以上の1kmメッシュ）
  pop    2020年の人口
  g40    2020→2040年の人口の増減（%）
  w40    2025→2040年の15〜64歳人口の増減（%）（2020年の年齢別がないため）
  st     メッシュの中心から一番近い駅までの直線距離（km）
  stv    3km 以内で一番乗降客数の多い駅の1日の乗降客数（なければ 0）と駅名
  lpr    3km 以内（なければ 5km）の住宅地の地価の地点の、5年間（2021→2026年）の変動率の中央値（%）。地点がなければ null
  lpp    同じ地点の価格の中央値（円/㎡）
"""
import glob, json, math, statistics as st, sys

import numpy as np
import shapefile
from scipy.spatial import cKDTree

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
            rows.append((rec[ix['MESH_ID']], rec[ix['SHICODE']].split('_')[0], p20, rec[ix['PTN_2040']] or 0,
                         rec[ix['PTB_2025']] or 0, rec[ix['PTB_2040']] or 0, rec[ix['PTN_2025']] or 0))
    return rows


def land_points(l01, l02):
    """住宅地（用途 000）の [経度, 緯度, 5年の変動率, 価格]"""
    out = []
    for path, pre, hi, cols in ((l01, 'L01', 62, (2, 8, 7)), (l02, 'L02', 56, (1, 6, 5))):
        for f in json.load(open(path, encoding='utf-8'))['features']:
            q = f['properties']
            use, price, year = (q[f'{pre}_{c:03d}'] for c in cols)
            if use != '000' or not price:
                continue
            hist = [q[f'{pre}_{i:03d}'] for i in range(hi, hi + 44)]
            i = year - 5 - 1983
            old = hist[i] if 0 <= i < len(hist) else 0
            if not old:
                continue
            x, y = f['geometry']['coordinates'][:2]
            out.append((x, y, 100 * (price / old - 1), price))
    return out


def main(osm, meshdir, l01, l02, michi_path='data/michinoeki.geojson'):
    tour = [json.loads(l) for l in open(osm, encoding='utf-8')]
    by = {k: [(o['x'], o['y']) for o in tour if o['k'] == k] for k in ('hotel', 'sight', 'ski', 'beach', 'onsen')}
    print({k: len(v) for k, v in by.items()})

    mesh = read_mesh(meshdir)
    print(len(mesh), 'meshes')
    mc = np.array([mesh_center(m[0]) for m in mesh])
    mxyz = xyz(mc[:, 0], mc[:, 1])
    mt = cKDTree(mxyz)
    mpop = np.array([m[2] for m in mesh])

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
    onsen = count(tree(by['onsen']), q, 15)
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
                     int(sight[k]), int(ski[k]), int(onsen[k]), int(golf[k]), int(hotel[k]),
                     round(float(ic[k]), 1), round(float(gate[k]), 1), round(pop30[k] / 1000, 1), round(pop10[k] / 1000, 1), int(ffd[k] <= 2)])
    json.dump({'f': ['n', 'x', 'y', 'c', 'sight', 'ski', 'onsen', 'golf', 'hotel', 'ic', 'gate', 'pop', 'pop10', 'ff'], 'd': rows},
              open('data/dev_hotel.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(len(rows), 'michi; ff', sum(r[-1] for r in rows))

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
    for j, i in enumerate(keep):
        code, shi, p20, p40, w25, w40, p25 = mesh[i]
        # 15〜64歳は 2020 年の値が無いので、2025→2040 の増減を使う
        g40 = round(100 * (p40 / p20 - 1), 1)
        wg = round(100 * (w40 / w25 - 1), 1) if w25 else None
        best = max(pnear[j], key=lambda k: pax[k]['properties']['v'], default=None)
        stv = [pax[best]['properties']['v'], pax[best]['properties']['n']] if best is not None else [0, '']
        ids = l3[j] or l5[j]
        lpr = round(st.median(lp[k][2] for k in ids), 1) if ids else None
        lpp = int(st.median(lp[k][3] for k in ids)) if ids else None
        rows.append([code, shi, int(round(p20)), g40, wg, round(float(std[j]), 2), stv, lpr, lpp])
    json.dump({'f': ['m', 'c', 'pop', 'g40', 'w40', 'st', 'stv', 'lpr', 'lpp'], 'd': rows},
              open('data/dev_town.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(len(rows), 'town meshes')


if __name__ == '__main__':
    main(*sys.argv[1:6])
