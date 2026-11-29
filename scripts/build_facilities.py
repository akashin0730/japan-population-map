"""医療・介護・学校の点と、救急病院までの距離 → data/*.geojson, data/muni_stats.json の "er"

入力（国土数値情報、いずれも CC BY 4.0）
  P04-20  医療機関（2020年）           https://nlftp.mlit.go.jp/ksj/gml/data/P04/P04-20/P04-20_GML.zip
  P14-23  福祉施設（2023年、一部制限） https://nlftp.mlit.go.jp/ksj/gml/data/P14/P14-23/P14-23_GML.zip
  P29-21 / P29-23 学校（2021・2023年） https://nlftp.mlit.go.jp/ksj/gml/data/P29/P29-23/P29-23_<県>_GML.zip
  将来推計人口 1km メッシュ（2024年、2020年の人口 PTN_2020 を使う）の dbf
usage: python3 scripts/build_facilities.py <P04-20.geojson> <P14 の geojson があるフォルダ> <P29 の geojson があるフォルダ> <1km メッシュ dbf のフォルダ>

福祉施設は「都道府県、政令指定都市、中核市ごとの利用条件（令和5年度）」で商用利用できないとされた
地域・施設を除く: 和歌山県・岩手県・福岡県は全体、堺市・豊中市・東大阪市・岡崎市・明石市も除く。
載せるのは入所できる高齢者施設（特養・老健・介護医療院・有料老人ホーム・養護・軽費老人ホーム）だけ。
"""
import glob, json, math, struct, sys

R = lambda v: round(v, 5)


def fc(feats, path):
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(path, 'w'), ensure_ascii=False, separators=(',', ':'))
    print(path, len(feats))


def pt(lon, lat, props):
    return {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [R(lon), R(lat)]}, 'properties': props}


def main(p04, p14dir, p29dir, meshdir):
    # ---- 病院（医療機関分類 1）。救急告示病院（P04_009=1）、災害拠点病院（P04_010=1 基幹, 2 地域）
    hosp = []
    for f in json.load(open(p04))['features']:
        p = f['properties']
        if p['P04_001'] != 1: continue
        lon, lat = f['geometry']['coordinates']
        q = {'n': p['P04_002'], 'b': p['P04_008'] or 0, 'a': p['P04_003']}
        if p['P04_009'] == 1: q['e'] = 1
        if p['P04_010'] in (1, 2): q['d'] = p['P04_010']
        hosp.append(pt(lon, lat, q))
    fc(hosp, 'data/hospitals.geojson')

    # ---- 救急病院までの距離: 1km メッシュの中心から一番近い救急告示病院までの直線距離を、2020年の人口で平均
    er = [(f['geometry']['coordinates'][0], f['geometry']['coordinates'][1]) for f in hosp if f['properties'].get('e')]
    grid = {}
    for lon, lat in er: grid.setdefault((int(lon * 4), int(lat * 4)), []).append((lon, lat))
    def near(lon, lat):
        best = 1e9
        for r in range(0, 60):
            gx, gy = int(lon * 4), int(lat * 4)
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) != r: continue
                    for x, y in grid.get((gx + dx, gy + dy), ()):
                        d = math.hypot((x - lon) * 111.32 * math.cos(math.radians(lat)), (y - lat) * 110.95)
                        best = min(best, d)
            if best < r * 0.25 * 91: break  # 次の輪にはこれより近いものはない
        return best
    acc = {}
    for fn in glob.glob(f'{meshdir}/**/*.dbf', recursive=True):
        f = open(fn, 'rb'); h = f.read(32); n, hl, rl = struct.unpack('<IHH', h[4:12])
        fields = []; f.seek(32)
        while True:
            d = f.read(32)
            if d[0] == 13: break
            fields.append((d[:11].split(b'\0')[0].decode(), d[16]))
        off = {}; o = 1
        for name, ln in fields: off[name] = (o, o + ln); o += ln
        f.seek(hl)
        for _ in range(n):
            r = f.read(rl)
            pop = float(r[slice(*off['PTN_2020'])] or 0)
            if pop <= 0: continue
            m = r[slice(*off['MESH_ID'])].decode()
            lat = int(m[:2]) / 1.5 + int(m[4]) / 12 + int(m[6]) / 120 + 1 / 240
            lon = int(m[2:4]) + 100 + int(m[5]) / 8 + int(m[7]) / 80 + 1 / 160
            code = r[slice(*off['SHICODE'])].decode().strip()[:5]
            d = near(lon, lat)
            a = acc.setdefault(code, [0, 0, 0])
            a[0] += pop; a[1] += pop * d; a[2] += pop if d > 10 else 0
    stats = json.load(open('data/muni_stats.json'))
    em = {}
    for code, (pop, sd, far) in acc.items():
        if pop > 0: em[code] = {'v': round(sd / pop, 1), 'f': round(100 * far / pop, 1)}
    # 政令市の区はメッシュでは市のコードになっていることがあるので、区には市の値を入れる
    for c in json.load(open('data/muni.json')):
        if c not in em:
            for cand in (c[:4] + '0', c[:3] + '00'):
                if cand in em: em[c] = dict(em[cand], w=1); break
    stats['er'] = {'year': '2020年', 'muni': em, 'pref': {}}
    json.dump(stats, open('data/muni_stats.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print('er muni', len(em))

    # ---- 介護（入所できる高齢者施設）
    NG_PREF = {'30', '03', '40'}
    NG_CITY = ('2714', '27203', '27227', '23202', '28203')  # 堺市（区を含む）・豊中市・東大阪市・岡崎市・明石市
    KIND = {'991001': 't', '991002': 't', '991003': 't', '991004': 'r', '991005': 'i', '991006': 'i',
            '990701': 'y', '990702': 's', '020101': 'k', '020102': 'k', '020201': 'k', '020202': 'k', '020203': 'k', '020204': 'k'}
    care = []
    for fn in glob.glob(f'{p14dir}/**/*.geojson', recursive=True):
        for f in json.load(open(fn))['features']:
            p = f['properties']; code = str(p['P14_003'])
            k = KIND.get(str(p['P14_007']))
            if not k or code[:2] in NG_PREF or code.startswith(NG_CITY): continue
            lon, lat = f['geometry']['coordinates']
            care.append(pt(lon, lat, {'n': p['P14_008'], 'k': k}))
    fc(care, 'data/care.geojson')

    # ---- 学校（小・中・義務教育・中等教育・高校）と、2021→2023年でなくなった学校
    K = {'16001': 'e', '16002': 'j', '16014': 'g', '16003': 'h', '16004': 'h'}
    def load(y):
        d = {}
        for fn in glob.glob(f'{p29dir}/**/P29-{y}_*.geojson', recursive=True):
            for f in json.load(open(fn))['features']:
                p = f['properties']; k = K.get(str(p['P29_003']))
                if k: d[p['P29_002']] = (p, f['geometry']['coordinates'], k)
        return d
    old, new = load('21'), load('23')
    sch = [pt(c[0], c[1], dict({'n': p['P29_004'], 'k': k}, **({'c': 1} if str(p['P29_007']) == '9' else {})))
           for p, c, k in new.values()]
    fc(sch, 'data/schools.geojson')
    # 学校コードが変わっただけ（名前の付け直しなど）のものは除く: 2023年に同じ種類の学校が 300m 以内にあれば閉校としない
    g23 = {}
    for p, c, k in new.values(): g23.setdefault((round(c[0], 2), round(c[1], 2)), []).append((c, k))
    closed = []
    for code, (p, c, k) in old.items():
        if code in new: continue
        same = False
        for dx in (-0.01, 0, 0.01):
            for dy in (-0.01, 0, 0.01):
                for c2, k2 in g23.get((round(c[0] + dx, 2), round(c[1] + dy, 2)), ()):
                    if k2 == k and math.hypot((c2[0] - c[0]) * 91, (c2[1] - c[1]) * 111) < 0.3: same = True
        if not same: closed.append(pt(c[0], c[1], {'n': p['P29_004'], 'k': k, 'a': p.get('P29_005') or ''}))
    fc(closed, 'data/schools_closed.geojson')


if __name__ == '__main__':
    main(*sys.argv[1:5])
