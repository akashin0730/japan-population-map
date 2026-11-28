"""Aggregate 1km mesh GeoJSONSeq to 2nd-level (approx 10km) mesh.

usage: python3 -I build_mesh10.py MESH1K_GEOJSONL OUT_GEOJSONL
"""
import sys, json, collections, math

src, outp = sys.argv[1:3]
YEARS = list(range(1995, 2071, 5))
agg = collections.defaultdict(collections.Counter)
for line in open(src):
    ft = json.loads(line)
    c = str(ft['id'])[:6]
    p = ft['properties']
    for y in YEARS:
        agg[c][f'p{y}'] += p.get(f'p{y}', 0)
        if f'r{y}' in p:
            agg[c][f'a{y}'] += p[f'r{y}'] * p.get(f'p{y}', 0) / 100
            agg[c][f'w{y}'] += p.get(f'p{y}', 0)
with open(outp, 'w') as o:
    for c, v in agg.items():
        lat = int(c[0:2]) / 1.5 + int(c[4]) * 5 / 60
        lon = int(c[2:4]) + 100 + int(c[5]) * 7.5 / 60
        x1, y1 = lon + 7.5 / 60, lat + 5 / 60
        props = {f'p{y}': round(v[f'p{y}']) for y in YEARS}
        props['a'] = round((7.5 / 60) * 111.32 * math.cos(math.radians(lat + 2.5 / 60)) * (5 / 60) * 110.95, 2)
        for y in YEARS:
            if v[f'w{y}'] > 0:
                props[f'r{y}'] = round(100 * v[f'a{y}'] / v[f'w{y}'], 1)
        g = {'type': 'Polygon', 'coordinates': [[[lon, lat], [x1, lat], [x1, y1], [lon, y1], [lon, lat]]]}
        o.write(json.dumps({'type': 'Feature', 'id': int(c), 'properties': props, 'geometry': g}, separators=(',', ':')) + '\n')
print('features', len(agg), file=sys.stderr)
