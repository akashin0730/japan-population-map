"""国土数値情報 N06 に入っていない高速道路の区間（東京外環・横浜横須賀道路・第二京阪など）を OpenStreetMap で補う。

使い方（build_transport.py のあとに実行）:
  python3 scripts/build_hw_osm.py hw.osm.pbf
  hw.osm.pbf は build_ic.py と同じ（osmium tags-filter ... w/highway=motorway,motorway_link,trunk,trunk_link）
data/highway.geojson に、N06 の線から 300m 以上離れている highway=motorway の線を o=1 付きで足す（何度実行しても同じ結果になるよう、先に o=1 を消す）。
"""
import json, math, sys
import osmium

# 線の間引きは build_transport.py と同じ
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


hw_f = sys.argv[1]
path = 'data/highway.geojson'
fc = json.load(open(path))
fc['features'] = [f for f in fc['features'] if not f['properties'].get('o')]

CELL = 0.003
COSLAT = math.cos(math.radians(36))


def km(p, q):
    return math.hypot((p[0] - q[0]) * COSLAT, p[1] - q[1]) * 111.0


grid = set()
for f in fc['features']:
    g = f['geometry']
    for l in (g['coordinates'] if g['type'] == 'MultiLineString' else [g['coordinates']]):
        for a, b in zip(l, l[1:]):
            n = max(1, int(km(a, b) / 0.1))
            for i in range(n + 1):
                grid.add((round((a[0] + (b[0] - a[0]) * i / n) / CELL), round((a[1] + (b[1] - a[1]) * i / n) / CELL)))


def near(p):
    gx, gy = round(p[0] / CELL), round(p[1] / CELL)
    return any((gx + dx, gy + dy) in grid for dx in (-1, 0, 1) for dy in (-1, 0, 1))


class H(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.out = []

    def way(self, w):
        if w.tags.get('highway') != 'motorway':
            return
        try:
            pts = [(n.lon, n.lat) for n in w.nodes]
        except osmium.InvalidLocationError:
            return
        name = (w.tags.get('name') or '').split(';')[0].split('（')[0].strip() or w.tags.get('ref') or '高速道路'
        if any(k in name for k in ('スカイライン', 'ロードパーク', 'ハイランドウェイ', 'ターンパイク')):
            return  # 観光用の有料道路は除く
        run = []
        for p in pts:
            if near(p):
                if len(run) >= 2:
                    self.out.append((name, run))
                run = []
            else:
                run.append(p)
        if len(run) >= 2:
            self.out.append((name, run))


h = H()
h.apply_file(hw_f, locations=True, idx='flex_mem')
# 上下線が別の線になっているので、同じ名前の線を1つの MultiLineString にまとめる
by = {}
for name, run in h.out:
    by.setdefault(name, []).append(run)
added = 0
for name, runs in by.items():
    g = line({'type': 'MultiLineString', 'coordinates': runs})
    fc['features'].append({'type': 'Feature', 'properties': {'c': 6, 'n': name, 'o': 1}, 'geometry': g})
    added += sum(len(r) for r in runs)
json.dump(fc, open(path, 'w'), ensure_ascii=False, separators=(',', ':'))
print('added', len(by), 'roads', added, 'points')
