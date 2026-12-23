"""介護施設（入所できる高齢者施設）の点 → data/care.geojson、開発候補「高齢者施設」の施設数 → data/dev_town.json

入力
  1. 厚生労働省「介護サービス情報の公表システムデータのオープンデータ」（2026年6月末時点、PDL1.0）
     https://www.mhlw.go.jp/stf/kaigo-kouhyou_opendata.html の CSV を <サービス番号>.csv という名前で置く:
     510 特養, 540 地域密着型特養, 520 老健, 530 介護療養型, 550 介護医療院,
     331・335・361 介護付き有料老人ホーム, 334・337・364 サ高住（特定施設）, 332・336・362 軽費老人ホーム（特定施設）
     全国そろっているので、点数の「3km以内の施設数」はこれだけで数える（g=1 を付ける）
  2. 国土数値情報「福祉施設」P14-23（2023年、CC BY 4.0、一部制限）
     1 に載らない、介護保険の特定施設の指定を受けていない有料老人ホーム・サ高住・養護・軽費老人ホームを地図に足す。
     自治体ごとの差が大きい（兵庫県・愛知県・鳥取県などは大半の市町村が空）ので、点数には使わない。
     「都道府県、政令指定都市、中核市ごとの利用条件（令和5年度）」で商用利用できないとされた地域を除く:
     和歌山県・岩手県・福岡県は全体、堺市・豊中市・東大阪市・岡崎市・明石市

usage: python3 scripts/build_care.py <厚労省 CSV のフォルダ> <P14 の geojson があるフォルダ>
"""
import collections, csv, glob, json, math, os, sys, unicodedata

SVC = {'510': 't', '540': 't', '520': 'r', '530': 'i', '550': 'i', '331': 'y', '335': 'y', '361': 'y',
       '334': 's', '337': 's', '364': 's', '332': 'k', '336': 'k', '362': 'k'}
NG_PREF = {'30', '03', '40'}
NG_CITY = ('2714', '27203', '27227', '23202', '28203')  # 堺市（区を含む）・豊中市・東大阪市・岡崎市・明石市
KSJ_KIND = {'990701': 'y', '990702': 's', '020101': 'k', '020102': 'k', '020201': 'k', '020202': 'k', '020203': 'k', '020204': 'k'}


def key(n):
    n = unicodedata.normalize('NFKC', n)
    for w in ('介護付有料老人ホーム', '介護付き有料老人ホーム', '住宅型有料老人ホーム', '有料老人ホーム', 'サービス付き高齢者向け住宅', '軽費老人ホーム', 'ケアハウス', '養護老人ホーム'):
        n = n.replace(w, '')
    return ''.join(c for c in n if c.isalnum())


def muni_shapes():
    """市区町村の境界（tiles/muni.pmtiles z10）→ (STRtree, 形, コード)"""
    import gzip
    import mapbox_vector_tile as mvt
    from pmtiles.reader import MmapSource, all_tiles
    from shapely import transform
    from shapely.geometry import shape
    from shapely.strtree import STRtree
    gs, cs = [], []
    with open('tiles/muni.pmtiles', 'rb') as fh:
        for (z, x, y), data in all_tiles(MmapSource(fh)):
            if z != 10: continue
            lay = mvt.decode(gzip.decompress(data)).get('muni')
            if not lay: continue
            e, n = lay['extent'], 2 ** z
            def ll(xs, ys):
                return ([(x + a / e) / n * 360 - 180 for a in xs],
                        [math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1 - b / e) / n)))) for b in ys])
            for f in lay['features']:
                if f['geometry']['type'] not in ('Polygon', 'MultiPolygon'): continue
                gs.append(transform(shape(f['geometry']).buffer(0), ll, interleaved=False)); cs.append(f['properties']['code'])
    return STRtree(gs), gs, cs


def mhlw(folder):
    from shapely.geometry import Point
    tr, gs, cs = muni_shapes()
    out, seen, drop = [], set(), []
    for fn in sorted(glob.glob(f'{folder}/*.csv')):
        k = SVC.get(os.path.basename(fn)[:3])
        if not k: continue
        for r in csv.DictReader(open(fn, encoding='utf-8-sig')):
            lon, lat, code = float(r['経度'] or 0), float(r['緯度'] or 0), r['都道府県コード又は市町村コード'][:5]
            # 登録された位置が、住所の市区町村から 3km 以上離れているもの（(0,0) や別の県など）は位置の誤りとして除く。
            # 政令市は区の番号がずれていることがあるので市（上3桁）でそろえる
            same = lambda c: c == code or (c[:3] == code[:3] and c[2] == '1' and c[:2] != '13')
            p = Point(lon, lat)
            if not any(same(cs[i]) for i in tr.query(p.buffer(0.03), predicate='intersects')):
                drop.append((code, r['事業所名'])); continue
            # 同じ場所の同じ種類（特養の従来型とユニット型など、指定だけが分かれているもの）は1か所にする
            u = (k, round(lon, 4), round(lat, 4))
            if u in seen: continue
            seen.add(u)
            out.append((lon, lat, k, ' '.join(r['事業所名'].split())))
    print('厚労省', len(out), '位置の誤りで除いた', len(drop), drop[:5])
    return out


def ksj(folder, base):
    grid = collections.defaultdict(list)
    for lon, lat, k, n in base: grid[(int(lon * 100), int(lat * 100))].append((lon, lat, key(n)))
    out, dup = [], 0
    for fn in sorted(glob.glob(f'{folder}/**/*.geojson', recursive=True)):
        for f in json.load(open(fn))['features']:
            p = f['properties']; code = str(p['P14_003']); k = KSJ_KIND.get(str(p['P14_007']))
            if not k or code[:2] in NG_PREF or code.startswith(NG_CITY): continue
            lon, lat = f['geometry']['coordinates']; n = key(p['P14_008'] or '')
            hit = False
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for x, y, m in grid.get((int(lon * 100) + dx, int(lat * 100) + dy), ()):
                        d = math.hypot((x - lon) * 91, (y - lat) * 111)
                        # 厚労省のデータと同じ施設: 名前が（片方に含まれるくらい）同じで 500m 以内
                        if d < 0.5 and n and m and (n in m or m in n): hit = True
            if hit: dup += 1; continue
            out.append((lon, lat, k, p['P14_008']))
    print('国土数値情報から足した', len(out), '重なり', dup)
    return out


def update_town():
    """data/dev_town.json の care（3km以内の施設数）を data/care.geojson の厚労省の分だけで数え直す"""
    from build_kaihatsu import care_counts, mesh_center
    d = json.load(open('data/dev_town.json', encoding='utf-8')); f = d['f']
    n = care_counts([mesh_center(r[f.index('m')]) for r in d['d']])
    for r, v in zip(d['d'], n): r[f.index('care')] = int(v)
    json.dump(d, open('data/dev_town.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print('dev_town care: 0か所', sum(v == 0 for v in n), '/', len(n))


if __name__ == '__main__':
    a = mhlw(sys.argv[1]); b = ksj(sys.argv[2], a)
    pt = lambda t, g: {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(t[0], 5), round(t[1], 5)]},
                       'properties': dict({'n': t[3], 'k': t[2]}, **({'g': 1} if g else {}))}
    json.dump({'type': 'FeatureCollection', 'features': [pt(t, 1) for t in a] + [pt(t, 0) for t in b]},
              open('data/care.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))
    print('data/care.geojson', len(a) + len(b))
    update_town()
