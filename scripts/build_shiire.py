"""土地仕入れの目安（世帯の増減・地価の上昇率・その組み合わせ）→ data/shiire.json

入力:
  data/solo.json の世帯数（2020年は国勢調査、2025〜2050年は独自試算。scripts/build_solo.py）
  国土数値情報「地価公示データ」L01-26 と「都道府県地価調査データ」L02-26（CC BY 4.0）の GeoJSON
  （任意）国土数値情報 N03-20200101 の GeoJSON: 2024年に区割りが変わった浜松市の新しい区（22138〜22140）の地点を、
  地図の市区町村（2020年の区）に振り分けるのに使う
usage: python3 scripts/build_shiire.py L01-26.geojson L02-26.geojson [N03-20_200101.geojson]

出力（市区町村コードごと）:
  h  世帯数 2020, 2025, …, 2050（solo.json と同じ）
  c  2025年からの世帯数の増減（%）2030, 2035, …, 2050
  r  住宅地の地点の5年間（2021→2026年）の変動率の中央値（%）、n その地点数
  r1 住宅地の1年間の変動率の中央値（%）
  rc 商業地の5年間の変動率の中央値（%）、nc その地点数
  t  住宅地で一番上がった地点 [所在, 5年の変動率, 価格(円/㎡)]
  p  2025年からの人口の増減（%）2030, 2035, …, 2050（data/muni.json の将来推計人口）
  g  人口の増減と地価の組み合わせの区分 2030, …, 2050（1〜6、下の cls）
地点が無い町は r が無く、g は 0（地価なし）。
"""
import json, re, statistics as st, sys, collections

FIRST = 1983  # L01/L02 の価格の履歴の最初の年
NOW, BACK = 2026, 5
UP, DOWN = 5.0, -5.0  # 地価の5年間の変動率：+5%以上＝上がっている、-5%未満＝下がっている
YEARS = [2020, 2025, 2030, 2035, 2040, 2045, 2050]
# 1 人口↑地価↑, 2 人口↑地価→, 3 人口↑地価↓, 4 人口↓地価↑, 5 人口↓地価→, 6 人口↓地価↓


def cls(c, r):
    if r is None:
        return 0
    lp = 0 if r >= UP else (1 if r >= DOWN else 2)
    return (1 if c >= 0 else 4) + lp


def hama_polys(path):
    """N03 から浜松市の2020年の区（22131〜22137）の外周だけを取り出す"""
    out = []
    for line in open(path, encoding='utf-8'):
        if not re.search(r'"N03_007": "2213[1-7]"', line):
            continue
        f = json.loads(line.rstrip().rstrip(','))
        g = f['geometry']
        polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        out.append((f['properties']['N03_007'], [p[0] for p in polys]))
    return out


def inside(x, y, ring):
    c = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][:2]
        xj, yj = ring[j][:2]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


def main(l01, l02, n03=None):
    hama = hama_polys(n03) if n03 else []
    pts = collections.defaultdict(list)  # code -> [(use, r5, r1, addr, price)]
    for path, pre, hi, cols in ((l01, 'L01', 62, (1, 2, 8, 9, 25, 7)), (l02, 'L02', 56, (20, 1, 6, 7, 22, 5))):
        for f in json.load(open(path, encoding='utf-8'))['features']:
            q = f['properties']
            code, use, price, yoy, addr, year = (q[f'{pre}_{c:03d}'] for c in cols)
            hist = [q[f'{pre}_{i:03d}'] for i in range(hi, hi + 44)]
            i = year - BACK - FIRST
            old = hist[i] if 0 <= i < len(hist) else 0
            if not old or not price:
                continue
            if code in ('22138', '22139', '22140') and hama:
                x, y = f['geometry']['coordinates'][:2]
                code = next((c for c, rings in hama if any(inside(x, y, r) for r in rings)), code)
            a = addr.replace('\u3000', ' ').split(' ', 1)[-1]
            pts[code].append((use, round(100 * (price / old - 1), 1), yoy, a, price))

    solo = json.load(open('data/solo.json'))
    muni = json.load(open('data/muni.json'))
    out, pref_h, pref_pts = {}, collections.defaultdict(lambda: [0] * len(YEARS)), collections.defaultdict(list)
    nat_h = [0] * len(YEARS)
    for code, m in muni.items():
        s = solo['muni'].get(code)
        if not s:
            continue
        h = s['h']
        c = [round(100 * (v / h[1] - 1), 1) for v in h[2:]]
        pc = [round(100 * (m[f'p{y}'] / m['p2025'] - 1), 1) for y in YEARS[2:]]
        o = {'h': h, 'c': c, 'p': pc}
        for k, v in enumerate(h):
            pref_h[m['pref']][k] += v
            nat_h[k] += v
        res = [p for p in pts.get(code, []) if p[0] == '000']
        com = [p for p in pts.get(code, []) if p[0] == '005']
        pref_pts[m['pref']] += [p[1] for p in res]
        if res:
            o['r'] = round(st.median(p[1] for p in res), 1)
            o['n'] = len(res)
            o['r1'] = round(st.median(p[2] for p in res), 1)
            t = max(res, key=lambda p: p[1])
            o['t'] = [t[3], t[1], t[4]]
        if com:
            o['rc'] = round(st.median(p[1] for p in com), 1)
            o['nc'] = len(com)
        o['g'] = [cls(v, o.get('r')) for v in pc]
        out[code] = o

    pref = {p: {'c': [round(100 * (v / h[1] - 1), 1) for v in h[2:]], 'r': round(st.median(pref_pts[p]), 1) if pref_pts[p] else None}
            for p, h in pref_h.items()}
    allr = [p[1] for l in pts.values() for p in l if p[0] == '000']
    nation = {'c': [round(100 * (v / nat_h[1] - 1), 1) for v in nat_h[2:]], 'r': round(st.median(allr), 1)}
    json.dump({'years': YEARS[2:], 'span': [NOW - BACK, NOW], 'th': [DOWN, UP], 'muni': out, 'pref': pref, 'nation': nation},
              open('data/shiire.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    cnt = collections.Counter(o['g'][2] for o in out.values())
    print(len(out), 'munis; 2040 classes', sorted(cnt.items()), 'nation', nation)


if __name__ == '__main__':
    main(*sys.argv[1:4])
