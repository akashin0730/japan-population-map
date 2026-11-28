"""PLATEAU CityGML (bldg) → 1行1建物の GeoJSON（築年・階数・用途）。リモートzipから bldg/*.gml だけ読む。
usage: extract.py <catalog.json> <city_code> <out.ndjson>"""
import sys, json, re
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.'); import rzip

B = re.compile(r'<bldg:Building gml:id="[^"]*">(.*?)</bldg:Building>', re.S)
Y = re.compile(r'<bldg:yearOfConstruction>(\d+)')
S = re.compile(r'<bldg:storeysAboveGround>(\d+)')
U = re.compile(r'<bldg:usage[^>]*>(\d+)')
FP = re.compile(r'<bldg:lod0(?:FootPrint|RoofEdge)>.*?<gml:posList>([^<]+)', re.S)
SOL = re.compile(r'<bldg:lod1Solid>(.*?)</bldg:lod1Solid>', re.S)
PL = re.compile(r'<gml:posList>([^<]+)')

def ring(txt):
    v = txt.split()
    pts = [(float(v[i + 1]), float(v[i]), float(v[i + 2])) for i in range(0, len(v) - 2, 3)]
    return pts

def footprint(body):
    m = FP.search(body)
    if m:
        return [[round(p[0], 7), round(p[1], 7)] for p in ring(m.group(1))]
    s = SOL.search(body)
    if not s: return None
    best = None
    for t in PL.findall(s.group(1)):
        r = ring(t)
        zs = {round(p[2], 2) for p in r}
        if len(zs) == 1:
            z = r[0][2]
            if best is None or z < best[0] or (z == best[0] and len(r) > len(best[1])): best = (z, r)
    return [[round(p[0], 7), round(p[1], 7)] for p in best[1]] if best else None

def parse(text):
    out = []
    for m in B.finditer(text):
        body = m.group(1)
        fp = footprint(body)
        if not fp or len(fp) < 4: continue
        p = {}
        y = Y.search(body)
        if y and 1850 <= int(y.group(1)) <= 2030: p['y'] = int(y.group(1))
        s = S.search(body)
        if s and 0 < int(s.group(1)) < 200: p['s'] = int(s.group(1))
        u = U.search(body)
        if u: p['u'] = int(u.group(1))
        out.append(json.dumps({'type': 'Feature', 'properties': p, 'geometry': {'type': 'Polygon', 'coordinates': [fp]}}, separators=(',', ':')))
    return out

def main(cat, code, outp):
    d = json.load(open(cat))
    c = max((x for x in d['citygml'] if x['city_code'] == code), key=lambda x: x['year'])
    L = rzip.listing(c['url'])
    files = [e for e in L if '/bldg/' in e['name'] and e['name'].endswith('.gml')]
    n = ny = 0
    with open(outp, 'w') as f, ThreadPoolExecutor(6) as ex:
        for lines in ex.map(lambda e: parse(rzip.member(c['url'], e).decode('utf-8', 'replace')), files):
            for l in lines:
                f.write(l + '\n'); n += 1; ny += '"y":' in l
    print(code, c['city'], c['year'], 'buildings', n, 'with year', ny, f'{100*ny/max(n,1):.0f}%')

if __name__ == '__main__':
    main(*sys.argv[1:4])
