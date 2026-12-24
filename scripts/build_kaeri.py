"""「帰れる？」（kaeri.html）: 病院・スーパーへバスで行って、その日のうちに帰れるか → tiles/kaeri.pmtiles, data/kaeri/

500m メッシュ（将来推計人口 2024年、2025年に人が住むところ）の中心ごとに、平日（月〜金）の時刻表で次を調べる。
  1. 中心から 500m 以内の停留所で乗り、病院またはスーパーから 300m 以内の停留所で降りる（乗り換えなし）
  2. 8:00〜12:00 に着く
  3. 病院は 90分、スーパーは 45分いて、同じ施設の近くから乗り、18:00 までに中心から 500m 以内の停留所へ戻る
距離はすべて直線。区分（h 病院 / s スーパー）:
  0 500m 以内に施設がある  1 平日毎日 往復できる  2 週1〜4日 往復できる  3 鉄道駅が 800m 以内（鉄道の時刻は未計算）
  4 行けるが、帰りの便がない  5 停留所はあるが、乗り換えなしでは条件に合わない  6 予約制の交通の乗り場が 300m 以内
  7 停留所はある（2022年の国土数値情報）が、使える時刻表データがない  8 500m 以内に停留所がない

usage: pip install numpy scipy numba pmtiles mapbox-vector-tile tippecanoe
  python3 scripts/build_kaeri.py <fetch_gtfs.py の保存先> <500m_mesh_2024_SHP.zip> <P11-22_*_SHP.zip のフォルダ>
"""
import collections, csv, datetime as D, glob, gzip, io, json, os, struct, subprocess, sys, tempfile, zipfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from numba import njit
from scipy.spatial import cKDTree

WEEKS = [D.date(2027, 1, 18), D.date(2026, 12, 14), D.date(2026, 12, 7), D.date(2026, 11, 30), D.date(2026, 11, 16)]  # この順に、便のある週を使う
HOME, FAC, WALK, STA, FLEX = .5, .3, .5, .8, .3  # km
STAY = {'h': 90, 's': 45}
ARR, BACK = (8 * 60, 12 * 60), 18 * 60


# ---- 時刻表
def rows(z, name):
    m = [x for x in z.namelist() if x.split('/')[-1] == name]
    if not m: return []
    b = z.read(m[0])
    try: t = b.decode('utf-8-sig')
    except UnicodeDecodeError: t = b.decode('cp932', 'replace')
    r = csv.reader(io.StringIO(t)); h = [c.strip() for c in next(r, [])]
    return [dict(zip(h, x)) for x in r if x]


def minute(s):
    a = s.strip().split(':')
    return int(a[0]) * 60 + int(a[1]) if len(a) >= 2 and a[0] else None


def feed(path):
    key = '/'.join(path.split('/')[-2:])
    try:
        z = zipfile.ZipFile(path); cal = rows(z, 'calendar.txt'); cd = rows(z, 'calendar_dates.txt')
        ex = {(c['service_id'], c['date']): c['exception_type'] for c in cd}
        sv = {c['service_id'] for c in cal} | {c['service_id'] for c in cd}

        def active(day):
            s = day.strftime('%Y%m%d')
            o = {c['service_id'] for c in cal if c['start_date'] <= s <= c['end_date'] and c[day.strftime('%A').lower()] == '1'}
            return {v for v in sv if ex.get((v, s)) == '1' or (v in o and ex.get((v, s)) != '2')}
        trips = rows(z, 'trips.txt'); nt = collections.Counter(t['service_id'] for t in trips)
        for w in WEEKS:
            days = [active(w + D.timedelta(i)) for i in range(5)]
            if sum(nt[s] for d in days for s in d): break
        else: return key, None, '期限切れ・運行日なし'
        mask = {s: sum(1 << i for i in range(5) if s in days[i]) for s in sv}
        ro = {r['route_id']: r.get('route_short_name') or r.get('route_long_name') or '' for r in rows(z, 'routes.txt')}
        stops = {s['stop_id']: (s['stop_name'].strip(), float(s['stop_lat']), float(s['stop_lon'])) for s in rows(z, 'stops.txt')
                 if s.get('stop_lat', '').strip() and s.get('location_type', '0') in ('', '0')}
        T = {t['trip_id']: (mask.get(t['service_id'], 0), ro.get(t['route_id'], '')) for t in trips}
        ev = collections.defaultdict(list)
        for s in rows(z, 'stop_times.txt'):
            t = T.get(s['trip_id'])
            if not t or not t[0] or s['stop_id'] not in stops: continue
            a, d = minute(s['arrival_time'] or s['departure_time']), minute(s['departure_time'] or s['arrival_time'])
            if a is None or d is None: continue
            ev[s['trip_id']].append((int(s['stop_sequence']), s['stop_id'], a, d, s.get('pickup_type') != '1', s.get('drop_off_type') != '1'))
        return key, dict(week=w, stops=stops, trips=[(*T[t], [x[1:] for x in sorted(v)]) for t, v in ev.items() if len(v) > 1]), 'ok'
    except Exception as e:
        return key, None, repr(e)[:80]


def feeds(src):
    ps = sorted(glob.glob(f'{src}/gtfs/*.zip') + glob.glob(f'{src}/gtfs2/*.zip'), key=os.path.getsize, reverse=True)
    ps = [p for p in ps if 'Pathway' not in p]
    with ProcessPoolExecutor() as ex: R = list(ex.map(feed, ps))
    print('時刻表', collections.Counter(r[2] for r in R))
    ok = {k: v for k, v, _ in R if v}; g = collections.defaultdict(list)
    for k in ok:
        if '@' in k: g[k.split('@')[0]].append(k)
    for v in g.values():  # 同じ路線網の版が2つあれば、基準の週に近いほう（同じなら新しいほう）だけ
        v.sort(key=lambda k: (WEEKS.index(ok[k]['week']), -int(k.split('@')[1][:-4])))
        for k in v[1:]: del ok[k]
    print('使うフィード', len(ok), collections.Counter(str(v['week']) for v in ok.values()))
    return ok


# ---- 500m メッシュ
def mesh_file(b):
    z = zipfile.ZipFile(io.BytesIO(b)); d = z.read([x for x in z.namelist() if x.endswith('.dbf')][0])
    n, h, l = struct.unpack('<IHH', d[4:12]); F, o = {}, 1
    for i in range((h - 33) // 32):
        q = d[32 + 32 * i:64 + 32 * i]; F[q[:11].split(b'\0')[0].decode()] = (o, q[16]); o += q[16]
    A = np.frombuffer(d, dtype='S1', count=n * l, offset=h).reshape(n, l)
    col = lambda k: A[:, F[k][0]:F[k][0] + F[k][1]].copy().view(f'S{F[k][1]}')[:, 0]
    num = lambda k: np.array([float(x) if x.strip() else 0 for x in col(k)])
    return col('MESH_ID').astype('U9'), np.array([x.strip()[:5] for x in col('SHICODE')]).astype('U5'), num('PTN_2025'), num('PTD_2025'), num('PTD_2040')


def center(m):
    q = lambda a, b: np.array([int(x[a:b]) for x in m]); k = q(8, 9)
    return (q(0, 2) / 1.5 + q(4, 5) / 12 + q(6, 7) / 120 + np.where(k > 2, 3, 1) / 480,
            q(2, 4) + 100 + q(5, 6) / 8 + q(7, 8) / 80 + np.where(k % 2 == 0, 3, 1) / 320)


def xyz(la, lo):
    la, lo = np.radians(la), np.radians(lo)
    return 6371 * np.c_[np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)]


def named_shops(path='tiles/shops.pmtiles'):
    """スーパーとモール（OpenStreetMap）: (経度, 緯度) → 名前"""
    import math
    import mapbox_vector_tile as mvt
    from pmtiles.reader import MmapSource, Reader, all_tiles
    out = {}
    for (z, x, y), data in all_tiles(Reader(MmapSource(open(path, 'rb'))).get_bytes):
        if z != 14: continue
        lay = mvt.decode(gzip.decompress(data)).get('sh')
        for f in (lay or {}).get('features', []):
            if f['properties'].get('k') not in ('s', 'm'): continue
            e, n = lay['extent'], 2 ** z; px, py = f['geometry']['coordinates']
            out[(round((x + px / e) / n * 360 - 180, 5), round(math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1 - py / e) / n)))), 5))] = f['properties'].get('n') or 'スーパー'
    return out


# ---- 往復の計算
@njit
def pairs(tp, ti, mk, off, so, sv, sd, fo, fv, fd, skip, lo, hi, back, out):
    """1本の便で家側の停留所と施設側の停留所を結ぶ組をすべて書き出す（out が空なら数だけ数える）
    列: メッシュ, 施設, 向き(0 行き 1 帰り), 発, 着, 曜日, 便, 乗る位置, 降りる位置, 歩く分"""
    n = 0; cap = len(out)
    for t in range(len(mk)):
        for i in range(off[t], off[t + 1]):
            if ti[i, 2] == 0: continue
            for j in range(i + 1, off[t + 1]):
                if ti[j, 3] == 0: continue
                dep, arr = ti[i, 1], ti[j, 0]
                for d in (0, 1):
                    hs, fs = (tp[i], tp[j]) if d == 0 else (tp[j], tp[i])
                    if (arr < lo or arr > hi) if d == 0 else arr > back: continue
                    for q in range(so[hs], so[hs + 1]):
                        m = sv[q]
                        if skip[m]: continue
                        for r in range(fo[fs], fo[fs + 1]):
                            if n < cap:
                                o = out[n]; o[0] = m; o[1] = fv[r]; o[2] = d; o[3] = dep; o[4] = arr; o[5] = mk[t]; o[6] = t; o[7] = i; o[8] = j
                                o[9] = int((sd[q] + fd[r]) * 1000 / 60 + .5)  # 高齢の人の歩く速さ 分速60m
                            n += 1
    return n


@njit
def best(e, b, stay, nm):
    """メッシュごとに、往復できる曜日・行ける曜日・見せる往復（家を空ける時間が短く、歩きが少なく、曜日の多いもの）"""
    ok = np.zeros(nm, np.int32); go = np.zeros(nm, np.int32)
    bt = np.full((nm, 2), -1, np.int64); bs = np.full(nm, 1 << 30); og = np.full(nm, -1, np.int64); gs = np.full(nm, 1 << 30)
    for g in range(len(b) - 1):
        m = e[b[g], 0]
        for x in range(b[g], b[g + 1]):
            if e[x, 2] != 0: continue
            go[m] |= e[x, 5]
            s = (e[x, 4] - e[x, 3]) + 2 * e[x, 9]
            if s < gs[m]: gs[m] = s; og[m] = x
            for y in range(b[g], b[g + 1]):
                if e[y, 2] != 1 or e[y, 3] < e[x, 4] + stay: continue
                c = e[x, 5] & e[y, 5]
                if c == 0: continue
                ok[m] |= c; dd = 0
                for i in range(5): dd += (c >> i) & 1
                s = (e[y, 4] - e[x, 3]) + 2 * (e[x, 9] + e[y, 9]) - 200 * dd
                if e[x, 4] - e[x, 3] < 3 or e[y, 4] - e[y, 3] < 3: s += 300  # ひと停留所だけ乗るような便は後回し
                if s < bs[m]: bs[m] = s; bt[m, 0] = x; bt[m, 1] = y
    return ok, go, bt, og


def csr(lists, dist):
    o = np.r_[0, np.cumsum([len(x) for x in lists])]
    return o, np.array([y for x in lists for y in x], np.int32), np.array([y for x in dist for y in x], np.float64)


def main(src, meshzip, p11):
    # 停留所と便
    net = feeds(src); S, tp, ti, mk, off, rn, seen = [], [], [], [], [0], [], set()
    for k, v in net.items():
        ix = {}
        for s, x in v['stops'].items(): ix[s] = len(S); S.append(x)
        for m, r, xs in v['trips']:
            a, z = xs[0], xs[-1]; pos = lambda q: (round(S[ix[q[0]]][1], 3), round(S[ix[q[0]]][2], 3), q[1])
            sig = (r, m, len(xs), pos(a), pos(z))  # 2つの公開場所に同じ便があるとき
            if sig in seen: continue
            seen.add(sig); rn.append(r); mk.append(m)
            for q in xs: tp.append(ix[q[0]]); ti.append(q[1:])
            off.append(len(tp))
    tp, ti, mk, off = np.array(tp, np.int32), np.array(ti, np.int32), np.array(mk, np.int32), np.array(off)
    print('停留所', len(S), '便', len(mk))

    # メッシュと施設
    from fukushima import fix
    zz = zipfile.ZipFile(meshzip)
    with ProcessPoolExecutor() as ex: R = list(ex.map(mesh_file, [zz.read(n) for n in zz.namelist() if n.endswith('.zip')]))
    mid, code, p25, o25, o40 = [np.concatenate(c) for c in zip(*R)]
    k = p25 > 0; mid, code, o25, o40 = mid[k], code[k], o25[k], o40[k]
    la, lo = center(mid); M = xyz(la, lo); nm = len(mid)
    code = np.array([fix(c, x, y) if c == '07999' else c for c, x, y in zip(code, lo, la)])
    H = json.load(open('data/hospitals.geojson'))['features']; sh = named_shops()
    fac = {'h': [(f['properties']['n'], *f['geometry']['coordinates']) for f in H], 's': [(n, *c) for c, n in sorted(sh.items())]}
    P = [g['geometry']['coordinates'][:2] for f in glob.glob(f'{p11}/*.zip') for z in [zipfile.ZipFile(f)] for x in z.namelist() if x.endswith('.geojson')
         for g in json.loads(z.read(x))['features'] if g['geometry']]
    st = [f['geometry']['coordinates'] for f in json.load(open('data/station.geojson'))['features']]
    flex = [(s['stop_lon'], s['stop_lat']) for f in glob.glob(f'{src}/flex/*_gtfs@0.zip') for s in rows(zipfile.ZipFile(f), 'stops.txt') if s.get('stop_lat')]
    dist = lambda pts: cKDTree(xyz(np.array([float(p[1]) for p in pts]), np.array([float(p[0]) for p in pts]))).query(M)[0]
    X = xyz(np.array([s[1] for s in S]), np.array([s[2] for s in S])); used = np.unique(tp)
    near, ksj, sta, dem = cKDTree(X[used]).query(M)[0], dist(P), dist(st), dist(flex)

    def around(pts, r):
        q = cKDTree(pts).query_ball_point(X, r); u = np.zeros(len(X), bool); u[used] = True
        q = [x if a else [] for x, a in zip(q, u)]
        return csr(q, [np.linalg.norm(pts[x] - X[i], axis=1) if x else [] for i, x in enumerate(q)])
    home = around(M, HOME); cls, trip = {}, collections.defaultdict(dict)
    for k in 'hs':
        F = fac[k]; fx = xyz(np.array([f[2] for f in F]), np.array([f[1] for f in F])); wd, wi = cKDTree(fx).query(M); skip = wd <= WALK
        a = (tp, ti, mk, off, *home, *around(fx, FAC), skip, *ARR, BACK)
        e = np.zeros((pairs(*a, np.zeros((0, 10), np.int32)), 10), np.int32); pairs(*a, e)
        key = e[:, 0].astype(np.int64) * 100000 + e[:, 1]; o = np.argsort(key, kind='stable'); e, key = e[o], key[o]
        ok, go, bt, og = best(e, np.r_[0, np.flatnonzero(np.diff(key)) + 1, len(e)], STAY[k], nm)
        days = np.array([bin(i).count('1') for i in range(32)])[ok]
        cls[k] = np.select([skip, days == 5, days > 0, sta <= STA, go > 0, near <= HOME, dem <= FLEX, ksj <= HOME], range(8), 8)
        leg = lambda r: [rn[r[6]], S[tp[r[7]]][0], int(r[3]), S[tp[r[8]]][0], int(r[4])]
        for i in range(nm):
            c = cls[k][i]
            if c == 0: trip[mid[i]][k] = [F[wi[i]][0], int(round(wd[i] * 100) * 10)]
            elif c in (1, 2): x, y = e[bt[i, 0]], e[bt[i, 1]]; trip[mid[i]][k] = [F[x[1]][0], int(ok[i]), int(x[5] & y[5]), leg(x), leg(y)]
            elif c == 4: x = e[og[i]]; trip[mid[i]][k] = [F[x[1]][0], int(go[i]), int(x[5]), leg(x)]
        print(k, '組', len(e), {c: (int((cls[k] == c).sum()), round(o25[cls[k] == c].sum() / 1e4, 1)) for c in range(9)})

    # 出力
    os.makedirs('data/kaeri', exist_ok=True); shard = collections.defaultdict(dict)
    for m, v in trip.items(): shard[m[:4]][m[4:]] = v
    dump = lambda o, f: json.dump(o, open(f, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    for k, v in shard.items(): dump(v, f'data/kaeri/{k}.json')
    muni = {}
    for c in np.unique(code):
        i = np.flatnonzero(code == c); r = {'o': round(o25[i].sum()), 'f': round(o40[i].sum()), 'b': [round(float(x), 3) for x in (lo[i].min(), la[i].min(), lo[i].max(), la[i].max())]}  # b: 人が住む範囲
        for k in 'hs':
            r[k] = [round(o25[i][cls[k][i] == q].sum()) for q in range(9)]
            t = [j for j in i if cls[k][j] == 4 and o25[j] >= 10]  # 帰りの便がない場所（75歳以上の多い順）
            r[k + 'n'] = [[mid[j], round(o25[j])] for j in sorted(t, key=lambda j: -o25[j])[:10]]
        muni[c] = r
    dump(muni, 'data/kaeri/muni.json')
    info = json.load(open(f'{src}/sources.json')); used_src = {}
    for k in [*net, *(f'flex/{os.path.basename(f)}' for f in glob.glob(f'{src}/flex/*_gtfs@0.zip'))]:
        used_src[info[k]['n']] = info[k]
    dump(sorted(used_src.values(), key=lambda v: v['n']), 'data/kaeri/sources.json')
    with tempfile.NamedTemporaryFile('w', suffix='.geojsonl', delete=False) as f:
        for i in range(nm):
            a, b, x, y = la[i] - 1 / 480, la[i] + 1 / 480, lo[i] - 1 / 320, lo[i] + 1 / 320
            f.write(json.dumps({'type': 'Feature', 'properties': {'m': mid[i], 'c': code[i], 'h': int(cls['h'][i]), 's': int(cls['s'][i]), 'o': round(o25[i]), 'f': round(o40[i])},
                                'geometry': {'type': 'Polygon', 'coordinates': [[[round(p, 6), round(q, 6)] for p, q in ((x, a), (y, a), (y, b), (x, b), (x, a))]]}}, separators=(',', ':')) + '\n')
    subprocess.run(['tippecanoe', '-q', '-f', '-o', 'tiles/kaeri.pmtiles', '-l', 'k', '-Z8', '-z10', '--no-tile-size-limit', '--no-feature-limit', '--no-tiny-polygon-reduction', f.name], check=True)
    os.unlink(f.name)


if __name__ == '__main__':
    main(*sys.argv[1:4])
