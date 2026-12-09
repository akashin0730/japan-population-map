"""人口集中地区（DID、令和2年国勢調査）の境界を、地図用の GeoJSON Lines にする。

入力: e-Stat 統計GIS「境界データ」国勢調査 2020 人口集中地区（世界測地系 緯度経度・Shapefile）の都道府県別 zip を展開したもの
  https://www.e-stat.go.jp/gis/statmap-search/data?dlserveyId=D002005112020&code=<都道府県01-47>&coordSys=1&format=shape&downloadType=5&datum=2011
使い方: python3 -I scripts/build_did.py <R2_did_XX.shp があるフォルダ> did.geojsonl
        tippecanoe -f -o tiles/did.pmtiles -l did -Z3 -z12 --no-tile-size-limit --simplification=4 --detect-shared-borders did.geojsonl
出力の属性: n 市区町村名, p DID人口, a 面積（km²）, d 人口密度（人/km²）
"""
import glob, json, os, sys
import shapefile  # pyshp

src, out = sys.argv[1:3]
n = 0
with open(out, 'w') as o:
    for shp in sorted(glob.glob(os.path.join(src, 'R2_did_*.shp'))):
        r = shapefile.Reader(shp, encoding='cp932')
        for sr in r.iterShapeRecords():
            rec = sr.record.as_dict()
            g = sr.shape.__geo_interface__
            def rnd(c):
                return [rnd(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 6), round(c[1], 6)]
            g = {'type': g['type'], 'coordinates': rnd(g['coordinates'])}
            a = float(rec['MENSEKI'])
            p = int(rec['JINKO'])
            props = {'n': rec['CITYNAME'].strip(), 'p': p, 'a': round(a, 2), 'd': round(p / a) if a else 0}
            o.write(json.dumps({'type': 'Feature', 'properties': props, 'geometry': g}, ensure_ascii=False, separators=(',', ':')) + '\n')
            n += 1
print(out, n)
