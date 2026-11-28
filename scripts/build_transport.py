"""国土数値情報の鉄道（N02）と高速道路（N06）から、地図用の軽い GeoJSON を作る。

使い方: python3 scripts/build_transport.py N02-24_RailroadSection.geojson N02-24_Station.geojson N06-24_HighwaySection.geojson
出力: data/rail.geojson, data/station.geojson, data/highway.geojson
高速道路は「現在供用中」（廃止年が9999）の区間だけを使う（時系列での利用は非商用になるため、開通年などは載せない）。
"""
import json, sys

TOL = 0.00015  # 線を間引く許容誤差（度、約15m）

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

def line(geom):
    lines = geom['coordinates'] if geom['type'] == 'MultiLineString' else [geom['coordinates']]
    out = [[[round(x, 5), round(y, 5)] for x, y in rdp(l, TOL)] for l in lines]
    return {'type': 'MultiLineString', 'coordinates': out} if len(out) > 1 else {'type': 'LineString', 'coordinates': out[0]}

def dump(feats, path):
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(path, 'w'), ensure_ascii=False, separators=(',', ':'))
    print(path, len(feats))

rail_f, sta_f, hw_f = sys.argv[1:4]

# 鉄道: t = 事業者種別（1 新幹線, 2 JR在来線, 3 公営, 4 民営, 5 第三セクター）, n = 路線名, o = 運営会社
rail = []
for f in json.load(open(rail_f))['features']:
    p = f['properties']
    rail.append({'type': 'Feature', 'properties': {'t': int(p['N02_002']), 'n': p['N02_003'], 'o': p['N02_004']}, 'geometry': line(f['geometry'])})
dump(rail, 'data/rail.geojson')

# 駅: 線で入っているので中点を使う
sta, seen = [], set()
for f in json.load(open(sta_f))['features']:
    p = f['properties']
    g = f['geometry']
    cs = g['coordinates'] if g['type'] == 'LineString' else g['coordinates'][0]
    x, y = cs[len(cs) // 2]
    key = (p['N02_005'], p['N02_004'], p['N02_003'])
    if key in seen:
        continue
    seen.add(key)
    sta.append({'type': 'Feature', 'properties': {'t': int(p['N02_002']), 'n': p['N02_005'], 'l': p['N02_003'], 'o': p['N02_004']},
                'geometry': {'type': 'Point', 'coordinates': [round(x, 5), round(y, 5)]}})
dump(sta, 'data/station.geojson')

# 高速道路: c = 路線種別（1 高速自動車国道, 2 並行する自動車専用道路, 3 一般国道の自動車専用道路, 4 本四, 5 都市高速, 6 その他）, n = 路線名
hw = []
for f in json.load(open(hw_f))['features']:
    p = f['properties']
    if p['N06_003'] != 9999:
        continue
    hw.append({'type': 'Feature', 'properties': {'c': int(p['N06_008']), 'n': p['N06_007']}, 'geometry': line(f['geometry'])})
dump(hw, 'data/highway.geojson')
