"""Build mesh GeoJSONSeq (1km / 500m) and municipal aggregates.

usage: python3 -I build_mesh.py RAW_DIR WORK_DIR OUT_DIR
"""
import sys, os, glob, zipfile, io, csv, json, collections
import shapefile

RAW, WORK, OUT = sys.argv[1:4]
os.makedirs(OUT, exist_ok=True)

CENSUS = {
    '1km': {2020: 'T001140', 2015: 'T000846', 2010: 'T000608', 2005: 'T000148', 2000: 'T000146', 1995: 'T000751'},
    '500m': {2020: 'T001141', 2015: 'T000847', 2010: 'T000609', 2005: 'T000387', 2000: 'T000386', 1995: 'T000752'},
}
FUT_YEARS = list(range(2025, 2071, 5))
FUT_SHP = {'1km': f'{WORK}/m1k/x', '500m': f'{WORK}/m500/x'}
CENSUS_YEARS = [1995, 2000, 2005, 2010, 2015, 2020]


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def read_census(year, sid, colno='001'):
    d = {}
    for zp in glob.glob(f'{RAW}/estat-census-mesh/{year}/{sid}/*.zip'):
        with zipfile.ZipFile(zp) as z:
            for n in z.namelist():
                txt = z.read(n).decode('cp932', errors='replace')
                rows = csv.reader(io.StringIO(txt))
                head = next(rows)
                next(rows)
                col = head.index(sid + colno)
                for r in rows:
                    if not r or not r[0]:
                        continue
                    d[r[0]] = num(r[col])  # rows are sometimes duplicated; keep one
    return d


def read_future(size):
    pop = {}   # mesh -> {year: pop}
    shi = {}   # mesh -> shicode (largest 2020 pop piece)
    best = {}
    for p in glob.glob(f'{FUT_SHP[size]}/*/*.shp'):
        r = shapefile.Reader(p)
        names = [f[0] for f in r.fields[1:]]
        idx = {n: i for i, n in enumerate(names)}
        for rec in r.iterRecords():
            m = str(rec[idx['MESH_ID']])
            p20 = num(rec[idx['PTN_2020']])
            e = pop.setdefault(m, collections.Counter())
            for y in FUT_YEARS:
                e[y] += num(rec[idx[f'PTN_{y}']])
            for y in FUT_YEARS:
                e[f'a65_{y}'] += num(rec[idx[f'PTC_{y}']])
            if p20 >= best.get(m, -1):
                best[m] = p20
                shi[m] = str(rec[idx['SHICODE']]).split('_')[0]
    return pop, shi


def bbox(code):
    a = code
    lat = int(a[0:2]) / 1.5
    lon = int(a[2:4]) + 100
    lat += int(a[4]) * 5 / 60
    lon += int(a[5]) * 7.5 / 60
    lat += int(a[6]) * 30 / 3600
    lon += int(a[7]) * 45 / 3600
    dlat, dlon = 30 / 3600, 45 / 3600
    if len(a) >= 9:
        q = int(a[8])
        dlat, dlon = dlat / 2, dlon / 2
        if q in (3, 4):
            lat += dlat
        if q in (2, 4):
            lon += dlon
    return lon, lat, lon + dlon, lat + dlat


muni = {}
for size in ['1km', '500m']:
    print('size', size, file=sys.stderr)
    cen = {y: read_census(y, sid) for y, sid in CENSUS[size].items()}
    c65 = read_census(2020, CENSUS[size][2020], '019')
    fut, shi = read_future(size)
    codes = set(fut)
    for y in cen:
        codes |= {k for k, v in cen[y].items() if v > 0}
    L = 8 if size == '1km' else 9
    codes = {c for c in codes if len(c) == L and c.isdigit()}
    n = 0
    with open(f'{OUT}/mesh_{size}.geojsonl', 'w') as f:
        for c in sorted(codes):
            if len(c) != (8 if size == '1km' else 9):
                continue
            props = {}
            for y in CENSUS_YEARS:
                props[f'p{y}'] = round(cen[y].get(c, 0))
            e = fut.get(c, {})
            for y in FUT_YEARS:
                props[f'p{y}'] = round(e.get(y, 0))
            if max(props.values()) <= 0:
                continue
            p20 = props['p2020']
            props['r2020'] = round(100 * c65.get(c, 0) / p20, 1) if p20 > 0 and c in c65 else None
            for y in FUT_YEARS:
                py = props[f'p{y}']
                props[f'r{y}'] = round(100 * e.get(f'a65_{y}', 0) / py, 1) if py > 0 and e else None
            props = {k: v for k, v in props.items() if v is not None}
            x0, y0, x1, y1 = bbox(c)
            geom = {'type': 'Polygon', 'coordinates': [[[round(x0, 6), round(y0, 6)], [round(x1, 6), round(y0, 6)], [round(x1, 6), round(y1, 6)], [round(x0, 6), round(y1, 6)], [round(x0, 6), round(y0, 6)]]]}
            f.write(json.dumps({'type': 'Feature', 'id': int(c), 'properties': props, 'geometry': geom}, separators=(',', ':')) + '\n')
            n += 1
    print(size, 'features', n, file=sys.stderr)

    if size == '500m':
        # municipal aggregation from 500m mesh using SHICODE (2020 municipalities)
        parent = collections.defaultdict(collections.Counter)
        for m, s in shi.items():
            parent[m[:8]][s] += 1
        agg = collections.defaultdict(collections.Counter)
        unassigned = collections.Counter()
        for c in codes:
            s = shi.get(c)
            if s is None and parent.get(c[:8]):
                s = parent[c[:8]].most_common(1)[0][0]
            for y in CENSUS_YEARS:
                v = cen[y].get(c, 0)
                if s:
                    agg[s][y] += v
                    if y == 2020:
                        agg[s]['a65_2020'] += c65.get(c, 0)
                else:
                    unassigned[y] += v
            e = fut.get(c)
            if e and s:
                for y in FUT_YEARS:
                    agg[s][y] += e[y]
                for y in FUT_YEARS:
                    agg[s][f'a65_{y}'] += e[f'a65_{y}']
        print('unassigned', dict(unassigned), file=sys.stderr)
        muni = {s: {str(k): round(v, 1) for k, v in c.items()} for s, c in agg.items()}
        json.dump(muni, open(f'{OUT}/muni_from_mesh500.json', 'w'), ensure_ascii=False)
