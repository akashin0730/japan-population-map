"""町丁・字等（小地域）の境界と名前・人口 → GeoJSONSeq（tippecanoe 入力）

出典: 総務省統計局 e-Stat 統計GIS「国勢調査 2020年 小地域（町丁・字等別）境界データ」
  (政府標準利用規約 2.0 / CC BY 4.0 互換)
  都道府県ごとの Shapefile（世界測地系 JGD2011 緯度経度）:
  https://www.e-stat.go.jp/gis/statmap-search/data?dlserveyId=A002005212020&code={pp}&coordSys=1&format=shape&downloadType=5&datum=2011

使い方: python3 build_chome.py <zipのあるディレクトリ> <出力ディレクトリ>
  → chome.geojsonl（境界ポリゴン, layer c）, chome_pt.geojsonl（名前の位置, layer cl。p=人口は引いた縮尺で名前を間引く順番に使う）

タイル:
  tiles/chome.pmtiles     … 境界＋名前、ズーム13の1段（16まで拡大表示）
  tiles/chome_lbl.pmtiles … 名前の点だけ、ズーム11–12（引いた縮尺用。人口の多い町丁を優先して表示）
    tippecanoe -f -o tiles/chome_lbl.pmtiles -l cl -Z11 -z12 -r1 -y n -y p --no-tile-size-limit chome_pt.geojsonl
"""
import json, sys, zipfile, io, pathlib
import shapefile  # pyshp

src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
fp = open(out / 'chome.geojsonl', 'w')
fl = open(out / 'chome_pt.geojsonl', 'w')
npoly = npt = 0


def rnd(coords):
    return [[round(x, 6), round(y, 6)] for x, y in coords]


for z in sorted(src.glob('r2ka*.zip')):
    zf = zipfile.ZipFile(z)
    stem = [n for n in zf.namelist() if n.endswith('.shp')][0][:-4]
    r = shapefile.Reader(shp=io.BytesIO(zf.read(stem + '.shp')), shx=io.BytesIO(zf.read(stem + '.shx')),
                         dbf=io.BytesIO(zf.read(stem + '.dbf')), encoding='cp932')
    seen = set()
    for sr in r.iterShapeRecords():
        rec = sr.record.as_dict()
        if rec['HCODE'] == 8154:  # 水面調査区
            continue
        name = (rec['S_NAME'] or '').strip()
        if not name:
            continue
        key = rec['KEY_CODE']
        props = {'n': name, 'p': int(rec['JINKO'] or 0), 'h': int(rec['SETAI'] or 0), 'm': rec['CITY_NAME'].strip()}
        g = sr.shape.__geo_interface__
        if g['type'] == 'Polygon':
            g = {'type': 'Polygon', 'coordinates': [rnd(c) for c in g['coordinates']]}
        else:
            g = {'type': 'MultiPolygon', 'coordinates': [[rnd(c) for c in p] for p in g['coordinates']]}
        fp.write(json.dumps({'type': 'Feature', 'properties': props, 'geometry': g}, ensure_ascii=False) + '\n')
        npoly += 1
        # 名前は町丁ごとに1か所（飛び地があるときは一番大きい部分の代表点）
        if key in seen or (rec['AREA_MAX_F'] not in ('M', '')):
            continue
        seen.add(key)
        fl.write(json.dumps({'type': 'Feature', 'properties': {'n': name, 'p': props['p']},
                             'geometry': {'type': 'Point', 'coordinates': [round(rec['X_CODE'], 6), round(rec['Y_CODE'], 6)]}},
                            ensure_ascii=False) + '\n')
        npt += 1
print('polygons', npoly, 'labels', npt)
