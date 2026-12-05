"""ゴルフ場の補い: 土地利用細分メッシュでは河川敷のゴルフ場などが「河川地」になって抜けるので、
OpenStreetMap（ODbL）の leisure=golf_course（15ha 以上）のうち、メッシュ由来の点が近くにないものを足す。
入手: download.openstreetmap.fr の日本8地方の抽出を
  osmium tags-filter -o g_<地方>.osm.pbf <地方>.pbf nwr/leisure=golf_course
  osmium export -f geojsonseq --add-unique-id=type_id g_<地方>.osm.pbf >> golf.geojsonseq
usage: python3 scripts/golf_osm.py golf.geojsonseq   （scripts/golf.py のあとに実行。data/golf.geojson に o=1 の点を足す）"""
import json, math, re, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from osm_layers import area_ha, centroid

MIN_HA = 15
SKIP = re.compile(r'閉鎖|廃止|跡地|練習場|ドライビング|打ちっ?放し|パークゴルフ|パターゴルフ|グラウンドゴルフ|グランドゴルフ|ミニゴルフ')


def km(a, b):
    return math.hypot((a[0] - b[0]) * 111.32 * math.cos(math.radians(a[1])), (a[1] - b[1]) * 110.95)


def bbox(g):
    polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']
    xs = [p[0] for poly in polys for p in poly[0]]; ys = [p[1] for poly in polys for p in poly[0]]
    return min(xs), min(ys), max(xs), max(ys)


def main(src):
    gj = json.load(open('data/golf.geojson'))
    base = [f for f in gj['features'] if not f['properties'].get('o')]
    grid = {}
    for f in base:
        c = f['geometry']['coordinates']; grid.setdefault((round(c[0], 1), round(c[1], 1)), []).append(c)
    def near(c, bb):
        for dx in (-0.1, 0, 0.1):
            for dy in (-0.1, 0, 0.1):
                for o in grid.get((round(c[0] + dx, 1), round(c[1] + dy, 1)), []):
                    if km(c, o) < 1.2: return True
                    if bb[0] - 0.003 <= o[0] <= bb[2] + 0.003 and bb[1] - 0.003 <= o[1] <= bb[3] + 0.003: return True
        return False
    add, seen = [], []
    for line in open(src, encoding='utf-8'):
        f = json.loads(line.lstrip('\x1e'))
        g, p = f['geometry'], f['properties']
        if g['type'] not in ('Polygon', 'MultiPolygon'): continue
        if p.get('golf') in ('driving_range', 'miniature', 'pitch_and_putt') or SKIP.search((p.get('name') or '') + (p.get('name:ja') or '')): continue
        ha = area_ha(g)
        if ha < MIN_HA: continue
        c = centroid(g); bb = bbox(g)
        if near(c, bb) or any(km(c, s) < 1.2 for s in seen): continue
        seen.append(c)
        add.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(c[0], 5), round(c[1], 5)]},
                    'properties': {'n': p.get('name:ja') or p.get('name') or '', 'ha': round(ha), 'o': 1}})
    gj['features'] = base + add
    json.dump(gj, open('data/golf.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(len(base), 'mesh +', len(add), 'osm', file=sys.stderr)


if __name__ == '__main__':
    main(sys.argv[1])
