"""小学校区・中学校区（国土数値情報 A27-23 小学校区・A32-23 中学校区、令和5年度）→ tiles/gakku.pmtiles

入力: 国土数値情報「小学校区データ」「中学校区データ」2023年度（CC BY 4.0（一部制限））
       https://nlftp.mlit.go.jp/ksj/gml/data/A27/A27-23/A27-23_{01..47}_GML.zip
       https://nlftp.mlit.go.jp/ksj/gml/data/A32/A32-23/A32-23_{01..47}_GML.zip
       市区町村ごとの利用条件: https://nlftp.mlit.go.jp/ksj/gml/codelist/R5_Terms_of_use_municipality_data.xlsx
利用条件の扱い:
  - 「オープンデータ公開」の市区町村は載せる
  - 「条件公開」は、条件が「参考の図なので正確な学区は教育委員会に確認すること」という注意だけの市区町村は載せる
    （地図の吹き出しに「正確な学区は各市区町村の教育委員会で確認」と出す）。
    利用前に市の確認が要る小田原市、詳細の表現が難しいとした和泉市、学区の明示に疑義があるとした坂東市は除く
  - 「商用利用不可」「商用利用・再配布不可」「公開不可」「作成不可」は除く
usage:
  for z in A27-23_*_GML.zip A32-23_*_GML.zip; do unzip -q -o -j "$z" '*.geojson' -d gakku/; done
  pip install openpyxl shapely
  python3 scripts/build_gakku.py gakku/ R5_Terms_of_use_municipality_data.xlsx OUTDIR
  tippecanoe -q -f -o tiles/gakku.pmtiles -Z9 -z13 --detect-shared-borders --simplification=4 --no-tiny-polygon-reduction \
    -L e:OUTDIR/e.geojsonl -L j:OUTDIR/j.geojsonl -L el:OUTDIR/el.geojsonl -L jl:OUTDIR/jl.geojsonl

属性: n 学校名, a 学校の所在地, m 市区町村コード, c 色の番号（0〜5）／el・jl は学校名を置く点
"""
import glob, json, os, sys, zlib

import openpyxl
from shapely.geometry import shape

NG_COND = {'08228', '14206', '27219'}  # 坂東市・小田原市・和泉市


def allowed(xlsx):
    rows = list(openpyxl.load_workbook(xlsx, read_only=True).active.iter_rows(values_only=True))[1:]
    ok = {'e': {}, 'j': {}}
    for r in rows:
        code = str(r[1]).zfill(5)
        for k, use in (('e', r[4]), ('j', r[8])):
            ok[k][code] = use == 'オープンデータ公開' or (use == '条件公開' and code not in NG_COND)
    return ok


def rnd(co):
    if isinstance(co[0], (int, float)): return [round(co[0], 6), round(co[1], 6)]
    return [rnd(x) for x in co]


def main(src, xlsx, outdir):
    ok = allowed(xlsx)
    os.makedirs(outdir, exist_ok=True)
    for k, pre in (('e', 'A27'), ('j', 'A32')):
        n, skip = 0, set()
        with open(f'{outdir}/{k}.geojsonl', 'w') as fo, open(f'{outdir}/{k}l.geojsonl', 'w') as fl:
            for fn in sorted(glob.glob(os.path.join(src, f'{pre}-23_*.geojson'))):
                for ft in json.load(open(fn, encoding='utf-8'))['features']:
                    p, g = ft['properties'], ft['geometry']
                    m = str(p[f'{pre}_001']).zfill(5)
                    if not ok[k].get(m, True): skip.add(m); continue
                    if not g: continue
                    name = (p.get(f'{pre}_004') or '').strip()
                    q = {'n': name, 'a': (p.get(f'{pre}_005') or '').strip(), 'm': m,
                         'c': zlib.crc32((p.get(f'{pre}_003') or name).encode()) % 6}
                    fo.write(json.dumps({'type': 'Feature', 'properties': q, 'geometry': {'type': g['type'], 'coordinates': rnd(g['coordinates'])}},
                                        separators=(',', ':'), ensure_ascii=False) + '\n')
                    try:
                        s = shape(g)
                        if not s.is_valid: s = s.buffer(0)
                        if s.geom_type == 'MultiPolygon': s = max(s.geoms, key=lambda x: x.area)
                        rp = s.representative_point()
                        fl.write(json.dumps({'type': 'Feature', 'properties': {'n': name},
                                             'geometry': {'type': 'Point', 'coordinates': [round(rp.x, 5), round(rp.y, 5)]}}, ensure_ascii=False) + '\n')
                    except Exception as ex:
                        print('label fail', name, ex)
                    n += 1
        print(k, n, 'districts; excluded municipalities:', len(skip), sorted(skip))


if __name__ == '__main__':
    main(*sys.argv[1:4])
