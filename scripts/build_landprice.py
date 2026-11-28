"""地価公示（国土数値情報 L01）と都道府県地価調査（L02）→ 地点ごとの価格・変動率 → tiles/landprice.pmtiles

入力: 国土数値情報「地価公示データ」L01-26（令和8年1月1日時点）、「都道府県地価調査データ」L02-26（令和8年7月1日時点）
       https://nlftp.mlit.go.jp/ksj/gml/datalist/KsjTmplt-L01-2026.html （CC BY 4.0）
       https://nlftp.mlit.go.jp/ksj/gml/datalist/KsjTmplt-L02-2026.html （CC BY 4.0）
usage: python3 scripts/build_landprice.py L01-26.geojson L02-26.geojson OUT.geojsonl
       tippecanoe -f -o tiles/landprice.pmtiles -l lp -Z4 -z13 -B10 -r2.2 --drop-densest-as-needed OUT.geojsonl

各点の属性:
  k 1=地価公示 2=地価調査, n 番号（例 札幌中央5-1）, u 用途（0 住宅地 3 宅地見込地 5 商業地 9 工業地 13/20 林地）,
  p 価格（円/㎡）, r 前年からの変動率（%）, r5 / r10 5年前・10年前からの変動率（%、その年の価格がないときはなし）,
  a 所在及び地番, s 最寄り駅と距離, z 用途地域, h 2006年からの価格（カンマ区切り、0は調査なし）
"""
import json, sys

USE = {'000': 0, '003': 3, '005': 5, '009': 9, '013': 13, '020': 20}
FIRST = 1983  # 価格の履歴の最初の年


def row(k, num_prefix, use, no, price, yoy, addr, disp, station, dist, zoning, hist, year):
    u = USE.get(use, 0)
    n = f"{num_prefix}{'' if u == 0 else ('(林)' if u in (13, 20) else u)}-{int(no)}"
    def ch(back):
        i = year - back - FIRST
        old = hist[i] if 0 <= i < len(hist) else 0
        return round(100 * (price / old - 1), 1) if old else None
    p = {'k': k, 'n': n, 'u': u, 'p': price, 'r': yoy}
    for key, back in (('r5', 5), ('r10', 10)):
        v = ch(back)
        if v is not None:
            p[key] = v
    p['a'] = addr.replace('\u3000', ' ').split(' ', 1)[-1]  # 所在及び地番（都道府県名を省く）
    if station and station != '_':
        p['s'] = f'{station} {dist:,}m' if isinstance(dist, (int, float)) and dist else station
    if zoning and zoning != '_':
        p['z'] = zoning
    p['h'] = ','.join(str(v or 0) for v in hist[2006 - FIRST:])
    return p


def main(l01, l02, outp):
    out = open(outp, 'w')
    n = 0
    for f in json.load(open(l01))['features']:
        q = f['properties']
        hist = [q[f'L01_{i:03d}'] for i in range(62, 106)]
        p = row(1, q['L01_024'], q['L01_002'], q['L01_003'], q['L01_008'], q['L01_009'], q['L01_025'], q['L01_026'],
                q['L01_048'], q['L01_050'], q['L01_051'], hist, q['L01_007'])
        out.write(json.dumps({'type': 'Feature', 'geometry': f['geometry'], 'properties': p}, ensure_ascii=False) + '\n'); n += 1
    for f in json.load(open(l02))['features']:
        q = f['properties']
        hist = [q[f'L02_{i:03d}'] for i in range(56, 100)]
        p = row(2, q['L02_021'], q['L02_001'], q['L02_002'], q['L02_006'], q['L02_007'], q['L02_022'], q['L02_023'],
                q['L02_045'], q['L02_046'], q['L02_047'], hist, q['L02_005'])
        g = f['geometry']; g['coordinates'] = [round(c, 6) for c in g['coordinates']]
        out.write(json.dumps({'type': 'Feature', 'geometry': g, 'properties': p}, ensure_ascii=False) + '\n'); n += 1
    print(n)


if __name__ == '__main__':
    main(*sys.argv[1:4])
