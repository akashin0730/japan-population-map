"""ビール工場・酒蔵・蒸溜所・ワイナリー（OpenStreetMap, ODbL）を全国分、点にする。
入手: https://download.openstreetmap.fr/extracts/asia/japan/<地方>-latest.osm.pbf（8地方、scripts/camps.py と同じ）
  osmium tags-filter -O -o nm_<地方>.pbf <地方>-latest.osm.pbf nwr/name nwr/craft nwr/industrial nwr/product
  python3 scripts/breweries.py scan nm_<地方>.pbf cand.jsonl     （8地方ぶん追記。pip install osmium が要る）
  python3 scripts/breweries.py build cand.jsonl                  → data/breweries.geojson
OSM の craft=brewery/distillery/winery/sake、industrial=brewery など、または名前（〜酒造・〜蒸溜所・〜ワイナリー・〜ブルワリーなど）で拾い、
お店・飲み屋・バス停・醤油や味噌の醸造元などを除く。大手ビール工場（アサヒ・キリン・サッポロ・サントリー・オリオン）は下の MAJOR で印をつけ、
OSM に無いものは各社の公開している所在地から市町村くらいの目安の位置で足す（a=1）。"""
import json, math, re, sys

TAGS = {'craft': {'brewery', 'distillery', 'winery', 'sake_brewery', 'cider', 'cidery', 'sake'}, 'industrial': {'brewery', 'distillery', 'winery', 'beverages', 'beer', 'sake'}}
NAME = re.compile(r'酒造|酒蔵|醸造|蒸溜|蒸留|ワイナリ|ワイン工場|ワイン醸|ブルワリ|ブリュワリ|ブルーイング|ビール工場|ビール.*工場|焼酎|泡盛|酒類|酒精|Brew|Distill|Winery|Sake', re.I)


def scan(src, dst):
    import osmium
    out = open(dst, 'a', encoding='utf-8')
    for o in osmium.FileProcessor(src).with_locations():
        if o.is_relation(): continue
        t = dict(o.tags)
        if not t: continue
        n = (t.get('name:ja') or t.get('name') or '') + ' ' + (t.get('operator') or '')
        hit = any(t.get(k) in v for k, v in TAGS.items()) or NAME.search(n) or \
            (t.get('product') and re.search(r'beer|sake|wine|whisk|shochu|liquor|alcohol|spirits|酒|awamori|ビール', t['product'], re.I))
        if not hit: continue
        if o.is_node(): c = [o.location.lon, o.location.lat]
        else:
            pts = [(x.lon, x.lat) for x in o.nodes if x.location.valid()]
            if not pts: continue
            c = [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]
            if len(pts) > 3:
                kx = 111320 * math.cos(math.radians(pts[0][1])); a = 0
                for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]): a += x1 * kx * y2 * 110950 - x2 * kx * y1 * 110950
                t['_m2'] = round(abs(a) / 2)
        out.write(json.dumps({'id': ('n' if o.is_node() else 'w') + str(o.id), 'c': [round(c[0], 5), round(c[1], 5)], 't': t}, ensure_ascii=False) + '\n')


# 大手のビール工場（2026年12月時点、各社の工場案内から）。re: OSM の名前に合う正規表現、pos: OSM に無いときの目安の位置（市町村くらい）
MAJOR = [
    ('アサヒビール 北海道工場', r'アサヒビール\s*北海道工場', None), ('アサヒビール 福島工場', r'アサヒビール.*福島工場', (140.41, 37.53)),
    ('アサヒビール 茨城工場', r'アサヒビール.*(茨城|守谷)工場', (139.963, 35.953)), ('アサヒビール 神奈川工場', r'アサヒビール.*神奈川工場', None),
    ('アサヒビール 名古屋工場', r'^アサヒビール$|アサヒビール.*名古屋工場', None), ('アサヒビール 吹田工場', r'アサヒビール.*吹田工場', None),
    ('アサヒビール 四国工場', r'アサヒビール.*四国工場', (133.165, 33.935)), ('アサヒビール 博多工場', r'アサヒビール.*博多工場', None),
    ('キリンビール 北海道千歳工場', r'キリンビール.*千歳工場', None), ('キリンビール 仙台工場', r'キリンビール.*仙台工場', None),
    ('キリンビール 取手工場', r'キリンビール.*取手工場', (140.03, 35.92)), ('キリンビール 横浜工場', r'キリンビール\s*横浜工場$', None),
    ('キリンビール 名古屋工場', r'キリンビール.*名古屋工場', None), ('キリンビール 滋賀工場', r'キリンビール.*滋賀工場', None),
    ('キリンビール 神戸工場', r'キリンビール.*神戸工場', None), ('キリンビール 岡山工場', r'^キリンビール$|キリンビール.*岡山工場', None),
    ('キリンビール 福岡工場', r'キリンビール.*福岡工場', None),
    ('サッポロビール 北海道工場', r'サッポロビール.*北海道工場', (141.6, 42.862)), ('サッポロビール 仙台工場', r'サッポロビール.*仙台工場', None),
    ('サッポロビール 千葉工場', r'サッポロビール.*千葉工場', (140.0, 35.676)), ('サッポロビール 静岡工場', r'サッポロビール.*静岡工場', None),
    ('サッポロビール 九州日田工場', r'サッポロビール.*日田工場', (130.9, 33.3)),
    ('サントリー 武蔵野ビール工場', r'サントリー.*武蔵野', None), ('サントリー 利根川ビール工場', r'サントリー.*(利根川|群馬工場)', None),
    ('サントリー 京都ビール工場', r'サントリー.*京都ビール', None), ('サントリー 九州熊本工場', r'サントリー.*熊本工場', (130.76, 32.74)),
    ('オリオンビール 名護工場', r'オリオンビール.*名護', (127.983, 26.594)),
]
# 大手のウイスキー蒸溜所（各社の蒸溜所案内から）。k='w' で同じ黄色い輪
MAJOR_W = [
    ('サントリー 山崎蒸溜所', r'Yamazaki Distillery|山崎蒸溜所', None), ('サントリー 白州蒸溜所', r'Hakushu Distillery|白州蒸溜所', None),
    ('サントリー 知多蒸溜所', r'知多蒸溜所|Chita Distillery', (136.845, 35.01)),
    ('ニッカウヰスキー 余市蒸溜所', r'余市蒸[溜留]所|Yoichi Distillery', None), ('ニッカウヰスキー 宮城峡蒸溜所', r'宮城峡蒸[溜留]所|Miyagikyo Distillery', None),
    ('キリン 富士御殿場蒸溜所', r'富士御殿場蒸溜所', None),
]
BAD = re.compile(r'醤油|しょうゆ|味噌|みそ|醤|酢|みりん|味醂|麹|糀|酵素|通り|前$|販売|酒店|酒舗|酒米店|卸|組合|研究所|物流|銀行|種苗|マクドナルド|道の駅|資料館|記念館|博物館|美術館|ミュージアム|museum|酒蔵通|酒蔵の道|ホール|駐車場|バス|跡|地帯|ギャラリー|酒場|bar\b|Bar|ショップ|shop|Tour|館$|ハウス$', re.I)


def ok(t):
    n = t.get('name:ja') or t.get('name') or ''
    if t.get('highway') or t.get('public_transport') or t.get('railway') or t.get('amenity') in ('parking', 'bicycle_rental', 'drinking_water', 'bus_station', 'theatre', 'toilets', 'place_of_worship', 'vending_machine'): return False
    if t.get('tourism') in ('information', 'viewpoint', 'artwork', 'museum', 'camp_site', 'hotel') and not \
            (t.get('tourism') == 'viewpoint' and re.search(r'(蒸[溜留]所|酒造|ワイナリ|醸造所|ブルワリ)$', n)): return False  # 見学できる蒸溜所が viewpoint で登録されていることがある
    if re.search(r'醤油|しょうゆ|味噌|みそ|麹|糀|酢', n) or t.get('craft') == 'soy_sauce' or t.get('product') in ('soy_sauce', 'miso'): return False
    if BAD.search(n) and not t.get('craft') and not t.get('industrial'): return False
    if re.search(r'創業の地|本社|飲料|COFFEE|Coffee|支店|営業所|事務所|物流|研究所|組合|卸|銀行|マクドナルド|Tour|Bar|bar\b|種苗|道の駅', n): return False
    if t.get('amenity') in ('bar', 'pub', 'restaurant', 'biergarten', 'fast_food', 'cafe') and not (t.get('craft') or t.get('industrial')): return False
    if t.get('shop') and (re.search(r'販売|直売|酒店', n) or not (t.get('craft') or t.get('industrial') or re.search(r'酒造|醸造|蒸溜|蒸留|ワイナリ|ブルワリ', n))): return False
    if t.get('office') and not re.search(r'酒造|醸造|蒸溜|蒸留|ワイナリ|ブルワリ', n): return False
    if t.get('building') in ('apartments', 'house', 'residential') and not t.get('craft'): return False
    if t.get('landuse') == 'vineyard' and not re.search(r'ワイナリ|Winery|醸造', n, re.I): return False
    if t.get('shop') == 'brewing_supplies' or (t.get('industrial') == 'warehouse' and '酒造' not in n): return False
    return True


def cat(t, c):
    """b ビール・クラフトビール、s 日本酒、c 焼酎・泡盛、w ウイスキー・ジンなどの蒸溜所、v ワイン・シードル"""
    n = t.get('name:ja') or t.get('name') or ''
    s = n + ' ' + (t.get('operator') or '') + ' ' + (t.get('product') or '') + ('' if n and re.search(r'[ぁ-んァ-ン一-龥]', n) else ' ' + (t.get('name:en') or ''))
    k = None
    if re.search(r'ワイン|ワイナリ|Winery|Wine|葡萄酒|果実酒|シードル|cider|ヴィンヤード|Vineyard|ヴィーニュ|ドメーヌ', s, re.I): k = 'v'
    elif re.search(r'焼酎|泡盛|shochu|awamori', s, re.I): k = 'c'
    elif re.search(r'ウイスキー|ウヰスキー|whisk|蒸溜所|蒸留所|Distill|ジン|gin\b', s, re.I): k = 'w'
    elif re.search(r'酒造|酒蔵|清酒|sake|日本酒', s, re.I) and not re.search(r'ビール|Beer|麦酒', s, re.I): k = 's'
    elif re.search(r'ビール|ブルワリ|ブリュワリ|ブルーイング|ブリューイング|Brew|Beer|麦酒|IPA|ブリューパブ', s, re.I): k = 'b'
    elif re.search(r'酒造|酒蔵|清酒|sake|日本酒|醸造元|酒造場|酒造店|本家|酒類|酒精', s, re.I): k = 's'
    elif t.get('craft') == 'brewery' and re.fullmatch(r'[一-龥ぁ-んー々\s]+', n): k = 's'  # 漢字・ひらがなだけの名前の「醸造所」はたいてい酒蔵
    else: k = {'winery': 'v', 'cider': 'v', 'cidery': 'v', 'distillery': 'w', 'brewery': 'b', 'beer': 'b', 'sake': 's', 'sake_brewery': 's'}.get(t.get('craft') or t.get('industrial') or '')
    if re.search(r'メルシャン|サッポロビール.*那須', n): k = 'v'  # ワインの工場
    if re.search(r'サッポロビール.*群馬', n): k = None  # ビールは造っていない
    # 九州南部・沖縄の「〜酒造」はほとんどが焼酎・泡盛の蔵
    if k == 's' and (c[1] < 27.5 or (c[1] < 32.6 and c[0] > 129.5)): k = 'c'
    return k


def build(src):
    rows = {}
    for l in open(src, encoding='utf-8'):
        d = json.loads(l); rows[d['id']] = d
    out, majors = [], {}
    for d in rows.values():
        t = d['t']; n = (t.get('name:ja') or t.get('name') or '').strip()
        for name, rx, _ in MAJOR + MAJOR_W:
            if re.search(rx, n) and not t.get('highway') and not t.get('public_transport') and t.get('amenity') not in ('biergarten', 'vending_machine'):
                if name not in majors or t.get('_m2', 0) > majors[name][1]: majors[name] = (d['c'], t.get('_m2', 0))
                break
        else:
            if not ok(t): continue
            k = cat(t, d['c'])
            if not k: continue
            q = {'n': n, 'k': k}
            if t.get('operator') and t['operator'] != n: q['o'] = t['operator']
            out.append((d['c'], q, t.get('_m2', 0)))
    for name, rx, pos in MAJOR + MAJOR_W:
        k = 'w' if (name, rx, pos) in MAJOR_W else 'b'
        if name in majors: out.append((majors[name][0], {'n': name, 'k': k, 'big': 1}, 1e9))
        elif pos: out.append(([pos[0], pos[1]], {'n': name, 'k': k, 'big': 1, 'a': 1}, 1e9))
        else: print('見つからない', name)
    # 同じ蔵が点と面の両方で入っていることがあるので、600m 以内で名前が同じ（片方が名前なし）なら一つに
    dist = lambda a, b: math.hypot((a[0] - b[0]) * 91000, (a[1] - b[1]) * 111000)
    out.sort(key=lambda x: -x[2]); kept = []
    for c, q, m in out:
        jp = lambda x: re.search(r'[ぁ-んァ-ン一-龥]', x)
        if any(dist(c, c2) < 300 and q['k'] == q2['k'] and not (jp(q['n']) and jp(q2['n'])) for c2, q2, _ in kept): continue  # 英語名と日本語名で二重に入っている蔵
        if any(dist(c, c2) < (3000 if q2.get('big') else 600) and (q2.get('big') and not q.get('big') and q['n'][:3] == q2['n'][:3]
               or q['n'] == q2['n'] or not q['n'] or not q2['n'] or q['n'] in q2['n'] or q2['n'] in q['n']) for c2, q2, _ in kept): continue
        kept.append((c, q, m))
    clean = lambda v: re.sub(r'[<>&"\']', '', v) if isinstance(v, str) else v  # 地図のツールチップにそのまま出すので
    feats = [{'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(c[0], 5), round(c[1], 5)]}, 'properties': {a: clean(b) for a, b in q.items()}} for c, q, _ in kept]
    json.dump({'type': 'FeatureCollection', 'features': feats}, open('data/breweries.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))
    from collections import Counter
    print(len(feats), Counter(q['k'] for _, q, _ in kept), 'big', sum(1 for _, q, _ in kept if q.get('big')))


if __name__ == '__main__':
    scan(sys.argv[2], sys.argv[3]) if sys.argv[1] == 'scan' else build(sys.argv[2])
