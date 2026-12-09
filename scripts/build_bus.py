"""バス路線・バス停（国土数値情報 N07-22 バスルート・P11-22 バス停留所、令和4年度）→ tiles/bus.pmtiles

入力: 国土数値情報（どちらも 2022年度版は CC BY 4.0。2010・2011年度版は非商用なので使わない）
       https://nlftp.mlit.go.jp/ksj/gml/data/N07/N07-22/N07-22_{01..47}_SHP.zip
       https://nlftp.mlit.go.jp/ksj/gml/data/P11/P11-22/P11-22_{01..47}_SHP.zip
usage:
  for z in N07-22_*_SHP.zip P11-22_*_SHP.zip; do unzip -q -o -j "$z" '*.geojson' -d bus/; done
  python3 scripts/build_bus.py bus/ OUTDIR
  tippecanoe -q -f -o tiles/bus.pmtiles -Z8 -z13 --simplification=4 --drop-densest-as-needed \
    -L r:OUTDIR/r.geojsonl -L '{"file":"OUTDIR/s.geojsonl","layer":"s","minzoom":11}'

r（路線）: o 事業者名
s（バス停）: n 名前, o 事業者（・区切り）, r 系統名（・区切り、最大6）, c 系統の数,
             t 区分（1 民間路線バス 2 公営 3 コミュニティバス 4 デマンド 5 その他。いくつかあるときは小さい番号）
"""
import glob, json, os, sys


def rnd(co):
    if isinstance(co[0], (int, float)): return [round(co[0], 5), round(co[1], 5)]
    return [rnd(x) for x in co]


def main(src, outdir):
    os.makedirs(outdir, exist_ok=True)
    n = 0
    with open(f'{outdir}/r.geojsonl', 'w') as fo:
        for fn in sorted(glob.glob(os.path.join(src, 'N07-22_*.geojson'))):
            for ft in json.load(open(fn, encoding='utf-8'))['features']:
                g = ft['geometry']
                if not g: continue
                fo.write(json.dumps({'type': 'Feature', 'properties': {'o': ft['properties'].get('N07_001') or ''},
                                     'geometry': {'type': g['type'], 'coordinates': rnd(g['coordinates'])}}, ensure_ascii=False, separators=(',', ':')) + '\n')
                n += 1
    print('routes', n)
    n = 0
    with open(f'{outdir}/s.geojsonl', 'w') as fo:
        for fn in sorted(glob.glob(os.path.join(src, 'P11-22_*.geojson'))):
            for ft in json.load(open(fn, encoding='utf-8'))['features']:
                p, g = ft['properties'], ft['geometry']
                if not g: continue
                routes, kinds = [], set()
                for i in range(1, 100):
                    r = p.get(f'P11_003_{i:02d}')
                    if r is None and f'P11_003_{i:02d}' not in p: break
                    if r: routes.append(r.strip())
                    for t in (p.get(f'P11_004_{i:02d}') or '').split(','):
                        if t.strip().isdigit(): kinds.add(int(t))
                routes = list(dict.fromkeys(routes))
                ops = list(dict.fromkeys(x.strip() for x in (p.get('P11_002') or '').split(',') if x.strip()))
                q = {'n': (p.get('P11_001') or '').strip(), 'o': '・'.join(ops[:4]), 'r': '・'.join(routes[:6]), 'c': len(routes), 't': min(kinds) if kinds else 5}
                lon, lat = g['coordinates'][:2]
                fo.write(json.dumps({'type': 'Feature', 'properties': q, 'geometry': {'type': 'Point', 'coordinates': [round(lon, 5), round(lat, 5)]}},
                                    ensure_ascii=False, separators=(',', ':')) + '\n')
                n += 1
    print('stops', n)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
