"""用途地域（国土数値情報「都市計画決定情報」A55-24 の *_youto.geojson）→ tiles/zoning.pmtiles

入力: 国土数値情報「都市計画決定情報データ」2024年度版（CC BY 4.0、用途地域は1,214市区町村、データ時点 2022〜2024年）
       https://nlftp.mlit.go.jp/ksj/gml/datalist/KsjTmplt-A55-2024.html
       都道府県ごとの GeoJSON: https://nlftp.mlit.go.jp/ksj/gml/data/A55/A55-24/A55-24_{01..47}000_GEOJSON.zip
       ※ 旧版の「用途地域」A29（2011・2019年度）は市町村ごとに有償利用不可・再配信不可の条件があるため使っていません。
usage:
  for z in A55-24_*_GEOJSON.zip; do unzip -q -o -j "$z" '*_youto.geojson' -d youto/; done
  python3 scripts/build_zoning.py youto/ OUT.geojsonl
  tippecanoe -q -f -o tiles/zoning.pmtiles -l zoning -Z8 -z13 --detect-shared-borders --simplification=4 \
    --coalesce-densest-as-needed --drop-smallest-as-needed OUT.geojsonl

各ポリゴンの属性: c 用途地域コード（1 第一種低層住居専用 … 8 田園住居 9 近隣商業 10 商業 11 準工業 12 工業 13 工業専用）,
  f 容積率（%）, b 建ぺい率（%）, m 市区町村コード
"""
import glob, json, os, sys


def rnd(co):
    if isinstance(co[0], (int, float)): return [round(co[0], 6), round(co[1], 6)]
    return [rnd(x) for x in co]


def num(v):
    try: return int(float(v))
    except (TypeError, ValueError): return None


src, out_path = sys.argv[1], sys.argv[2]
n = 0
with open(out_path, 'w', encoding='utf-8') as out:
    for f in sorted(glob.glob(os.path.join(src, '*_youto.geojson'))):
        for ft in json.load(open(f, encoding='utf-8'))['features']:
            p, g = ft['properties'], ft['geometry']
            if not g or not p.get('YoutoCode'): continue
            q = {'c': int(p['YoutoCode']), 'm': p.get('Citycode') or os.path.basename(f)[:5]}
            if num(p.get('FAR')): q['f'] = num(p['FAR'])
            if num(p.get('BCR')): q['b'] = num(p['BCR'])
            out.write(json.dumps({'type': 'Feature', 'properties': q, 'geometry': {'type': g['type'], 'coordinates': rnd(g['coordinates'])}},
                                 separators=(',', ':'), ensure_ascii=False) + '\n')
            n += 1
print(n, 'polygons')
