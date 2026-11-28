"""Split the Fukushima coastal group code 07999 into its municipalities by point-in-polygon.

usage: python3 -I fix_07999.py M500_SHP_DIR MESH500_GEOJSONL MUNI_GEOJSONL AGG_JSON
(AGG_JSON is updated in place)
"""
import sys, glob, json, collections
import shapefile

shpdir, meshp, munip, aggp = sys.argv[1:5]
YEARS = list(range(1995, 2071, 5))

target = set()
for p in glob.glob(f'{shpdir}/*07*/*.shp'):
    r = shapefile.Reader(p)
    for rec in r.iterRecords(fields=['MESH_ID', 'SHICODE']):
        if str(rec[1]).split('_')[0] == '07999':
            target.add(str(rec[0]))
print('meshes in 07999', len(target), file=sys.stderr)

polys = []
for line in open(munip):
    ft = json.loads(line)
    c = ft['properties']['code']
    if c.startswith('07'):
        g = ft['geometry']
        ps = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        xs = [pt[0] for p in ps for pt in p[0]]
        ys = [pt[1] for p in ps for pt in p[0]]
        polys.append((c, ps, (min(xs), min(ys), max(xs), max(ys))))


def inring(x, y, ring):
    ins = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            ins = not ins
        j = i
    return ins


def locate(x, y):
    for c, ps, (x0, y0, x1, y1) in polys:
        if x0 <= x <= x1 and y0 <= y <= y1:
            for p in ps:
                if inring(x, y, p[0]) and not any(inring(x, y, h) for h in p[1:]):
                    return c
    return None


agg = json.load(open(aggp))
add = collections.defaultdict(collections.Counter)
miss = 0
for line in open(meshp):
    ft = json.loads(line)
    m = str(ft['id'])
    if m not in target:
        continue
    ring = ft['geometry']['coordinates'][0]
    x = (ring[0][0] + ring[2][0]) / 2
    y = (ring[0][1] + ring[2][1]) / 2
    c = locate(x, y)
    if c is None:
        # try corners
        for pt in ring[:4]:
            c = locate(pt[0] + (x - pt[0]) * 0.1, pt[1] + (y - pt[1]) * 0.1)
            if c:
                break
    if c is None:
        miss += 1
        continue
    p = ft['properties']
    for yv in YEARS:
        add[c][str(yv)] += p.get(f'p{yv}', 0)
        if f'r{yv}' in p:
            add[c][f'a65_{yv}'] += p[f'r{yv}'] * p.get(f'p{yv}', 0) / 100
for c, v in add.items():
    cur = collections.Counter(agg.get(c, {}))
    cur.update(v)
    agg[c] = {k: round(x, 1) for k, x in cur.items()}
agg.pop('07999', None)
json.dump(agg, open(aggp, 'w'), ensure_ascii=False)
print('assigned', {c: round(v['2020']) for c, v in add.items()}, 'miss', miss, file=sys.stderr)
