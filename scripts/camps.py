"""OpenStreetMap（ODbL）のキャンプ場（tourism=camp_site / caravan_site）を全国分、点にする。
入手: https://download.openstreetmap.fr/extracts/asia/japan/<地方>-latest.osm.pbf（8地方）を
  osmium tags-filter -o camp_<地方>.osm.pbf <地方>.pbf nwr/tourism=camp_site,caravan_site
  osmium export -f geojsonseq --add-unique-id=type_id camp_<地方>.osm.pbf >> camp.geojsonseq
usage: python3 scripts/camps.py camp.geojsonseq  → data/camps.geojson"""
import json, sys


def centroid(g):
    t, c = g['type'], g['coordinates']
    if t == 'Point': return c
    if t == 'LineString': pts = c
    elif t == 'Polygon': pts = c[0]
    elif t == 'MultiPolygon': pts = [p for poly in c for p in poly[0]]
    else: return None
    return [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]


feats = {}
for line in open(sys.argv[1], encoding='utf-8'):
    line = line.strip('\x1e\n')
    if not line: continue
    f = json.loads(line); p = f['properties']
    if p.get('tourism') not in ('camp_site', 'caravan_site'): continue
    if p.get('refugee') == 'yes' or p.get('temporary') == 'yes': continue  # 避難所などの臨時のもの
    if p.get('access') in ('private', 'no'): continue
    c = centroid(f['geometry'])
    if not c: continue
    q = {'n': p.get('name:ja') or p.get('name') or '', 'k': 'car' if p['tourism'] == 'caravan_site' else 'camp'}
    if p.get('fee') in ('yes', 'no'): q['fee'] = p['fee']
    w = p.get('website') or p.get('contact:website')
    if w and w.startswith('http'): q['w'] = w
    feats[f.get('id') or json.dumps(c)] = {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(c[0], 5), round(c[1], 5)]}, 'properties': q}
out = list(feats.values())
print(len(out), 'sites', sum(1 for f in out if f['properties']['n']), 'named', file=sys.stderr)
json.dump({'type': 'FeatureCollection', 'features': out}, open('data/camps.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))
