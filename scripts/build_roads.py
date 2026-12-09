"""道路交通センサス（令和3年度 一般交通量調査）と重要物流道路の線を、地図用の GeoJSON Lines にする。

入力: 国土交通省「令和3年度全国道路・街路交通情勢調査 一般交通量調査結果WEBマップ」
  https://www.mlit.go.jp/road/ir/ir-data/census_visualizationR3/ が配信している GeoJSON タイル（ズーム12）を
  scripts/roads_crawl.py で <CRAWL>/<レイヤー>/<x>_<y>.json.gz に保存したもの。
  drm10 高速自動車国道, drm20 都市高速, drm31 直轄国道, drm32 補助国道, drm40_50 主要地方道, drm60_70 一般都道府県道,
  butsuryu_03DZ 重要物流道路（R7.4時点。logistics 1 重要物流道路・2 代替・補完路, siteikukan 1 うち直轄国道）
タイルの境目で切れている線をつなぎ直し（同じ区間番号・同じ種別どうし）、間引いてから書き出す。
使い方: python3 -I scripts/build_roads.py <CRAWL> census.geojsonl logi.geojsonl
        tippecanoe -f -o tiles/roads.pmtiles -Z3 -z11 --no-tile-size-limit -L c:census.geojsonl -L l:logi.geojsonl \
          -j '{"c":["any",["in","c",10,20,31],["all",[">=","$zoom",6],["in","c",32,40]],[">=","$zoom",8]]}'
        （小さい縮尺では上位の道路だけ。タイルのズームなので地図のズームでは +1。feature ごとの "tippecanoe": {"minzoom"} は v2.49 でほとんどの線が消えたので使わない）
出力の属性
  census: c 道路種別（10 高速, 20 都市高速, 31 直轄国道, 32 補助国道, 40 主要地方道, 60 一般県道）, id 区間番号,
          t 24時間交通量（台）, h 昼間12時間交通量, k 混雑度, s 平均旅行速度（混雑時・上下平均 km/h）, l 車線数
  logi:   k 1 重要物流道路, 2 代替・補完路、d 1 = 直轄国道の区間
"""
import collections, glob, gzip, json, os, sys

TOL = 0.00008  # 間引きの許容誤差（度、約8m）

def rdp(pts, tol):
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = pts[a], pts[b]
        dx, dy = x2 - x1, y2 - y1
        L = (dx * dx + dy * dy) ** 0.5 or 1e-12
        best, idx = -1, -1
        for i in range(a + 1, b):
            x, y = pts[i]
            d = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / L
            if d > best:
                best, idx = d, i
        if best > tol:
            keep[idx] = True
            stack += [(a, idx), (idx, b)]
    return [p for p, k in zip(pts, keep) if k]

def key(p):
    return (round(p[0], 6), round(p[1], 6))

def merge(parts):
    """端点を共有する線をつなぐ（分岐点では切る）"""
    parts = [[key(p) for p in l] for l in parts if len(l) >= 2]
    parts = list({min(tuple(l), tuple(l[::-1])): l for l in parts}.values())
    ends = collections.defaultdict(list)
    for i, l in enumerate(parts):
        ends[l[0]].append(i); ends[l[-1]].append(i)
    used = [False] * len(parts)
    out = []
    def extend(line):
        while True:
            e = line[-1]
            nxt = [j for j in ends[e] if not used[j]]
            if not nxt:
                return line
            # 分岐点でもいちばんまっすぐ続く線につなぐ（表示用なので、途中で枝分かれしても構わない）
            px, py = line[-2] if len(line) > 1 else e
            def turn(j):
                l = parts[j]; q = l[1] if l[0] == e else l[-2]
                ax, ay, bx, by = e[0] - px, e[1] - py, q[0] - e[0], q[1] - e[1]
                return -(ax * bx + ay * by) / (((ax * ax + ay * ay) * (bx * bx + by * by)) ** 0.5 or 1)
            j = min(nxt, key=turn); used[j] = True
            l = parts[j]
            line += (l if l[0] == e else l[::-1])[1:]
    for i, l in enumerate(parts):
        if used[i]:
            continue
        used[i] = True
        line = extend(list(l))
        line = extend(line[::-1])
        out.append(line)
    return out

def lines_of(g):
    if g['type'] == 'LineString':
        return [[c[:2] for c in g['coordinates']]]
    return [[c[:2] for c in l] for l in g['coordinates']]

def geom(lines):
    ls = [[[round(x, 5), round(y, 5)] for x, y in rdp(l, TOL)] for l in lines]
    ls = [l for l in ls if len(l) >= 2 and l[0] != l[-1] or len(l) > 2]
    if not ls:
        return None
    return {'type': 'MultiLineString', 'coordinates': ls} if len(ls) > 1 else {'type': 'LineString', 'coordinates': ls[0]}

def tiles(d):
    for f in sorted(glob.glob(os.path.join(d, '*.json.gz'))):
        yield json.loads(gzip.decompress(open(f, 'rb').read()))['features']

crawl, out_c, out_l = sys.argv[1:4]

# 道路交通センサス: 区間番号ごとに部品を集める
CLS = {'drm10': 10, 'drm20': 20, 'drm31': 31, 'drm32': 32, 'drm40_50': 40, 'drm60_70': 60}
sec = {}
parts = collections.defaultdict(list)
for layer, c in CLS.items():
    for fs in tiles(os.path.join(crawl, layer)):
        for f in fs:
            p = f['properties']
            k = (c, p['census'])
            if k not in sec:
                def num(v):
                    return None if v in (None, '', '-') else v
                sec[k] = {'c': c, 'id': p['census'], 't': num(p.get('24H_trf')), 'h': num(p.get('12H_trf')),
                          'k': num(p.get('konz')), 's': num(p.get('speed_ME')), 'l': num(p.get('Linenum'))}
            parts[k] += lines_of(f['geometry'])
n = 0
with open(out_c, 'w') as o:
    for k, props in sec.items():
        g = geom(merge(parts[k]))
        if not g:
            continue
        if not props['t']:  # 0 は調査していない区間（値なしとして扱う）
            for x in 'thks':
                props[x] = None
        props = {a: b for a, b in props.items() if b is not None}
        o.write(json.dumps({'type': 'Feature', 'properties': props, 'geometry': g}, ensure_ascii=False, separators=(',', ':')) + '\n')
        n += 1
print(out_c, n, 'sections')

# 重要物流道路: 種別ごとにつなぐ
lp = collections.defaultdict(list)
for fs in tiles(os.path.join(crawl, 'butsuryu_03DZ')):
    for f in fs:
        p = f['properties']
        lp[(int(p['logistics']), int(p['siteikukan']))] += lines_of(f['geometry'])
n = 0
with open(out_l, 'w') as o:
    for (k, d), ls in lp.items():
        for l in merge(ls):
            g = geom([l])
            if not g:
                continue
            props = {'k': k} | ({'d': 1} if d else {})
            o.write(json.dumps({'type': 'Feature', 'properties': props, 'geometry': g}, separators=(',', ':')) + '\n')
            n += 1
print(out_l, n, 'lines')
