"""ダム・港（国土地理院ベクトルタイルの注記）と空港（国土数値情報 C28 空港、商用可）→ data/infra.geojson
usage: python3 scripts/build_infra.py <gsi_labels.json> <C28-21_Airport.geojson(UTF-8)>"""
import json, math, sys

lab = json.load(open(sys.argv[1]))
feats = []

def dedupe(items, km=8):
    out = []
    for lon, lat, name in items:
        if any(n == name and abs(lon - a) < km / 90 and abs(lat - b) < km / 111 for a, b, n in out): continue
        out.append((lon, lat, name))
    return out

for code, kind in (('521', 'dam'), ('431', 'port')):
    for lon, lat, name in dedupe(lab.get(code, [])):
        feats.append({'type': 'Feature', 'properties': {'k': kind, 'n': name}, 'geometry': {'type': 'Point', 'coordinates': [lon, lat]}})

AP_TYPE = {1: '会社管理空港', 2: '国管理空港', 3: '特定地方管理空港', 4: '地方管理空港', 5: 'その他の空港', 6: '共用空港'}
ap = json.load(open(sys.argv[2]))
seen = set()
for f in ap['features']:
    p = f['properties']
    if p.get('C28_004') != '供用中' or p['C28_005'] in seen: continue
    seen.add(p['C28_005'])
    ring = f['geometry']['coordinates'][0] if f['geometry']['type'] == 'Polygon' else f['geometry']['coordinates'][0][0]
    lon = sum(c[0] for c in ring) / len(ring); lat = sum(c[1] for c in ring) / len(ring)
    props = {'k': 'airport', 'n': p['C28_005'], 't': AP_TYPE.get(p.get('C28_003'), '')}
    if p.get('C28_012'): props['r'] = max(int(v) for v in str(p['C28_012']).split(',') if v.strip().isdigit())  # 一番長い滑走路（m）
    feats.append({'type': 'Feature', 'properties': props, 'geometry': {'type': 'Point', 'coordinates': [round(lon, 5), round(lat, 5)]}})

json.dump({'type': 'FeatureCollection', 'features': feats}, open('data/infra.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))
import collections
print(collections.Counter(f['properties']['k'] for f in feats))
