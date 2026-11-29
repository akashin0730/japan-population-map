"""活火山（気象庁）と駅の乗降客数（国土数値情報 S12、CC BY 4.0）→ data/volcanoes.geojson, data/passengers.geojson
  活火山: https://www.jma.go.jp/bosai/volcano/const/volcano_list.json（気象庁、政府標準利用規約・出典の明示で商用可）
  駅別乗降客数: https://nlftp.mlit.go.jp/ksj/gml/data/S12/S12-24/S12-24_GML.zip の UTF-8/S12-24_NumberOfPassengers.geojson
usage: python3 scripts/build_misc.py <S12-24_NumberOfPassengers.geojson>"""
import json, sys, urllib.request


def fc(feats, path):
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(path, 'w'), ensure_ascii=False, separators=(',', ':'))
    print(path, len(feats))


def main(s12):
    vl = json.load(urllib.request.urlopen('https://www.jma.go.jp/bosai/volcano/const/volcano_list.json', timeout=60))
    fc([{'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [float(v['latlon'][1]), float(v['latlon'][0])]},
         'properties': {'n': v['name_jp'], 'c': v['code']}} for v in vl if 'latlon' in v], 'data/volcanoes.geojson')
    # 駅: 年度ごとに [重複コード, データ有無, 備考, 乗降客数] が 2011 年度から並ぶ。重複コード 1 の駅（複数路線の駅は中心の1つ）に人数が入る
    col = lambda y: 9 + 4 * (y - 2011)
    out = {}
    for f in json.load(open(s12))['features']:
        p = f['properties']
        g = f['geometry']['coordinates']
        mid = g[len(g) // 2] if f['geometry']['type'] == 'LineString' else g[0][len(g[0]) // 2]
        def val(y):
            v = p.get('S12_%03d' % col(y))
            dup = p.get('S12_%03d' % (col(y) - 3))
            return v if dup == 1 and isinstance(v, int) and v > 0 else None
        v24 = val(2024) or val(2023)
        if not v24: continue
        key = p['S12_001g'] + p['S12_002']
        q = {'n': p['S12_001'], 'o': p['S12_002'], 'l': p['S12_003'], 'v': v24, 'y': 2024 if val(2024) else 2023}
        for y in (2019, 2014):
            if val(y): q['p%d' % y] = val(y)
        if key not in out or out[key]['properties']['v'] < v24:
            out[key] = {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(mid[0], 5), round(mid[1], 5)]}, 'properties': q}
    fc(sorted(out.values(), key=lambda f: -f['properties']['v']), 'data/passengers.geojson')


if __name__ == '__main__':
    main(sys.argv[1])
