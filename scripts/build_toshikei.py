"""再開発の手がかり（都市計画道路は 2026-12 に ak の判断で地図から外した。road.geojsonl は作るがタイルに入れない）（国土数値情報「都市計画決定情報」A55-24）→ tiles/toshikei.pmtiles

入力: 国土数値情報「都市計画決定情報データ」2024年度版（CC BY 4.0）
       https://nlftp.mlit.go.jp/ksj/gml/data/A55/A55-24/A55-24_{01..47}000_GEOJSON.zip
       データのある市町村だけ（都市計画道路は約760市町村。東京都は町田市だけ、横浜市・岡山市なども入っていない）
usage:
  for z in A55-24_*_GEOJSON.zip; do unzip -q -o -j "$z" '*_douro.geojson' '*_tochiku.geojson' '*_toshisaisei.geojson' '*_koudori.geojson' -d a55/; done
  python3 scripts/build_toshikei.py a55/ OUTDIR
  tippecanoe -q -f -o tiles/toshikei.pmtiles -Z3 -z13 --drop-densest-as-needed --simplification=4 \
    -L a:OUTDIR/area.geojsonl

layer r（線）: 都市計画道路。m 市区町村コード, n 市区町村名, d 決定・変更の日（わかるものだけ）, s 1=広場
  ※ 整備済みか未着手かはデータに無いので、完成した道路も含む「都市計画で決めた道路の線」
layer a（面）: k 1 都市再生特別地区, 2 高度利用地区, 3 土地区画整理事業, n 地区名, m 市区町村コード, c 市区町村名
"""
import glob, json, os, re, sys

KIND = {'toshisaisei': 1, 'koudori': 2, 'tochiku': 3}


def rnd(co):
    if isinstance(co[0], (int, float)): return [round(co[0], 6), round(co[1], 6)]
    return [rnd(x) for x in co]


def s(v):
    v = (v or '')
    return v.strip().replace('　', '') if isinstance(v, str) else str(v)


src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
nr = na = 0
with open(os.path.join(out, 'road.geojsonl'), 'w') as fr, open(os.path.join(out, 'area.geojsonl'), 'w') as fa:
    for f in sorted(glob.glob(os.path.join(src, '*.geojson'))):
        suf = os.path.basename(f).rsplit('_', 1)[1][:-8]
        if suf != 'douro' and suf not in KIND: continue
        for ft in json.load(open(f, encoding='utf-8'))['features']:
            p, g = ft['properties'], ft['geometry']
            if not g: continue
            code = s(p.get('Citycode')) or os.path.basename(f)[:5]
            if suf == 'douro':
                q = {'m': code, 'n': s(p.get('Cityname'))}
                if p.get('DouroType') == '広場': q['s'] = 1
                d = s(p.get('FNDate')) or s(p.get('INDate'))
                if d: q['d'] = d
                fr.write(json.dumps({'type': 'Feature', 'properties': q, 'geometry': {'type': g['type'], 'coordinates': rnd(g['coordinates'])}},
                                    separators=(',', ':'), ensure_ascii=False) + '\n')
                nr += 1
            else:
                q = {'k': KIND[suf], 'm': code, 'c': s(p.get('Cityname'))}
                n = s(p.get('DistName'))
                n = re.sub(r'^(都市再生特別地区|高度利用地区)[（(](.+?)[）)]?$', r'\2', n)
                if n: q['n'] = n
                fa.write(json.dumps({'type': 'Feature', 'properties': q, 'geometry': {'type': g['type'], 'coordinates': rnd(g['coordinates'])}},
                                    separators=(',', ':'), ensure_ascii=False) + '\n')
                na += 1
print('roads', nr, 'areas', na)
