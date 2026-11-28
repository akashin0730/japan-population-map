"""Join municipal aggregates to N03 2020 polygons.

usage: python3 -I build_muni.py MUNI_GEOJSONL MUNI_JSON OUT_GEOJSONL OUT_JSON CENSUS_TS_DIR

Mesh sums are scaled so that 2020 equals the official census figure for each municipality
(table 6 of the census time series); other years keep the mesh-derived change rates.
"""
import sys, json, math, glob
import openpyxl

src, aggp, outp, outj, tsdir = sys.argv[1:6]
agg = json.load(open(aggp))
official = {}
for f in glob.glob(tsdir + '/*.xlsx'):
    ws = openpyxl.load_workbook(f, read_only=True)['令和2年_原数値']
    for r in ws.iter_rows(min_row=10, values_only=True):
        if r[2] and isinstance(r[4], (int, float)):
            official[str(r[2])] = r[4]
YEARS = list(range(1995, 2071, 5))
R = 6378137.0


def ring_area(ring):
    # spherical polygon area (m^2)
    a = 0.0
    n = len(ring)
    for i in range(n - 1):
        x1, y1 = ring[i]
        x2, y2 = ring[i + 1]
        a += math.radians(x2 - x1) * (2 + math.sin(math.radians(y1)) + math.sin(math.radians(y2)))
    return abs(a * R * R / 2)


def geom_area(g):
    polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
    t = 0
    for p in polys:
        t += ring_area(p[0]) - sum(ring_area(h) for h in p[1:])
    return t / 1e6


table = {}
missing = []
with open(src) as f, open(outp, 'w') as o:
    for line in f:
        ft = json.loads(line)
        pr = ft['properties']
        code = pr['code']
        a = agg.get(code)
        name = (pr.get('gun') or '') + (pr.get('name') or '') if (pr.get('gun') or '').endswith('市') else (pr.get('name') or '')
        area = geom_area(ft['geometry'])
        props = {'code': code, 'name': name, 'pref': pr['pref'], 'area': round(area, 2)}
        if a:
            m20 = a.get('2020', 0)
            k = official[code] / m20 if code in official and m20 > 0 else 1.0
            for y in YEARS:
                props[f'p{y}'] = round(a.get(str(y), 0) * k)
            for y in range(2020, 2071, 5):
                py = a.get(str(y), 0)
                if py > 0 and f'a65_{y}' in a:
                    props[f'r{y}'] = round(100 * a[f'a65_{y}'] / py, 1)
        else:
            missing.append(code + name)
        table[code] = props
        ft['properties'] = props
        ft['id'] = int(code)
        o.write(json.dumps(ft, ensure_ascii=False, separators=(',', ':')) + '\n')
json.dump(table, open(outj, 'w'), ensure_ascii=False, separators=(',', ':'))
print('features', len(table), 'missing', len(missing), missing[:20], file=sys.stderr)
print('codes in agg not in N03', [c for c in agg if c not in table][:30], file=sys.stderr)
