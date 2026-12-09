"""立地適正化計画の居住誘導区域・都市機能誘導区域（国土数値情報「都市計画決定情報」A55-24 の *_ritteki.geojson）→ tiles/yudo.pmtiles

入力: 国土数値情報「都市計画決定情報データ」2024年度版（CC BY 4.0）
       https://nlftp.mlit.go.jp/ksj/gml/data/A55/A55-24/A55-24_{01..47}000_GEOJSON.zip
       立地適正化計画のデータがある市町村だけ（計画を作ったすべての市町村ではない）
usage:
  for z in A55-24_*_GEOJSON.zip; do unzip -q -o -j "$z" '*_ritteki.geojson' -d ritteki/; done
  python3 scripts/build_yudo.py ritteki/ OUT.geojsonl
  tippecanoe -q -f -o tiles/yudo.pmtiles -l y -Z3 -z13 --detect-shared-borders --simplification=4 \
    --coalesce-densest-as-needed --drop-smallest-as-needed OUT.geojsonl

各ポリゴンの属性: k 1 居住誘導区域・2 都市機能誘導区域, m 市区町村コード, n 市区町村名, d 決定・変更の日（わかるものだけ）
（「立地適正化計画区域」そのものは都市計画区域とほぼ同じなので載せない）
"""
import collections, glob, json, os, sys


def rnd(co):
    if isinstance(co[0], (int, float)): return [round(co[0], 6), round(co[1], 6)]
    return [rnd(x) for x in co]


src, out_path = sys.argv[1], sys.argv[2]
n, cities, types = 0, collections.Counter(), collections.Counter()
with open(out_path, 'w', encoding='utf-8') as out:
    for f in sorted(glob.glob(os.path.join(src, '*_ritteki.geojson'))):
        for ft in json.load(open(f, encoding='utf-8'))['features']:
            p, g = ft['properties'], ft['geometry']
            t = (p.get('AreaType') or '').strip()
            types[t] += 1
            k = 1 if '居住誘導' in t else 2 if '都市機能誘導' in t else 0
            if not g or not k: continue
            q = {'k': k, 'm': p.get('Citycode') or os.path.basename(f)[:5], 'n': (p.get('Cityname') or '').strip()}
            d = (p.get('FNDate') or '').strip() or (p.get('INDate') or '').strip()
            if d: q['d'] = d
            cities[q['m']] += 1
            out.write(json.dumps({'type': 'Feature', 'properties': q, 'geometry': {'type': g['type'], 'coordinates': rnd(g['coordinates'])}},
                                 separators=(',', ':'), ensure_ascii=False) + '\n')
            n += 1
print(n, 'polygons', len(cities), 'municipalities')
print(types.most_common())
