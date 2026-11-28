"""データセンター（稼働中・建設中・計画）→ data/datacenters.geojson

3つの出典をまとめる（2026年11月時点）。
  1. Japan Data Center Watch（https://japandatacenter.org）の公開施設台帳 API（CSV・GeoJSON）。
     出典付きで、状況・電力容量・位置の精度がある。利用条件：出典表示とリンクを付けて利用可。
  2. 日本データセンター協会（JDCC）の「データセンター一覧」（会員の既存拠点。名前・市区町村・事業者・設置年度）。
     位置は市区町村名の注記の位置（scripts/muni_label_points.json）を目安に置く。都道府県までしかないものは載せない。
  3. 上の2つにない建設中・計画の案件を、事業者・自治体の発表や報道から手作業で補ったもの（MANUAL）。
同じ施設が重なるものは 1 > 3 > 2 の順で残す。位置は市区町村くらいの目安で、建物の正確な場所ではない。
同じ場所に重なる点は少しずらして並べる。

usage: python3 scripts/datacenters.py
"""
import csv, html, io, json, math, os, re, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
JDCW = 'https://japandatacenter.org'
JDCC = 'https://www.jdcc.or.jp/dclist/'

# 3. 手作業で補う案件: 事業者, 名前, 場所, 緯度, 経度, 状況(op/uc/pl), MW, 時期, 補足, 出典URL
MANUAL = [
    ('ゲットワークス', 'コンテナ型データセンター', '北海道苫小牧市', 42.68, 141.67, 'uc', None, '2026年3月予定', '',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('秋田県・秋田市（事業者は調整中）', '秋田AIデータセンター構想', '秋田県秋田市（下新城・北部工業団地が候補）', 39.79, 140.07, 'pl', 500, '2030年代前半', '整備費は約2兆円とされる。報道ベース',
     'https://www.2sheep.jp/news/japan-dc-investment-report-2026-10'),
    ('NTTデータグループ', '東京TKY11', '千葉県白井市', 35.79, 140.06, 'uc', 50, '2027年4月予定', '',
     'https://www.nttdata.com/global/ja/news/release/2026/041700/'),
    ('STT GDC', 'STT Tokyo 2', '千葉県印西市（グッドマンビジネスパーク内）', 35.80, 140.15, 'uc', 38, '2027年初め予定', 'キャンパス全体では最大70MW',
     'https://cloud.watch.impress.co.jp/docs/wdc/1597069.html'),
    ('CloudHQ', 'データセンター計画', '千葉県印西市（牧の原）', 35.81, 140.19, 'pl', None, '', '',
     'https://cafe-dc.com/special/foreign-owned-data-centers-expanding-into-japan-2024-2025/'),
    ('KDDI', '多摩の新データセンター', '東京都多摩市', 35.64, 139.45, 'uc', 18, '2027年秋予定', '多摩地区全体で最大100MW',
     'https://www.nikkei.com/article/DGXZQOUC126EO0S5A610C2000000/'),
    ('FLOW', 'TK7', '東京都心部（詳しい場所は非公表）', 35.69, 139.75, 'uc', 6, '2027年1〜3月予定', '敷地全体で30MWの見込み',
     'https://cloud.watch.impress.co.jp/docs/wdc/2052926.html'),
    ('ESR', '有明のデータセンター計画', '東京都江東区有明', 35.635, 139.79, 'pl', 60, '', '',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('Princeton Digital Group', 'TY1', '埼玉県さいたま市', 35.86, 139.65, 'pl', 96, '', '',
     'https://cafe-dc.com/special/foreign-owned-data-centers-expanding-into-japan-2024-2025/'),
    ('NTTデータグループ', '栃木のデータセンター計画', '栃木県栃木市', 36.38, 139.73, 'pl', 100, '第1棟は2028年度予定', '用地を取得済み',
     'https://www.nttdata.com/global/ja/news/topics/2025/020500/'),
    ('GigaStream ほか', '南砺キャンパス', '富山県南砺市', 36.56, 136.88, 'pl', 300, '', '2026年6月に市と協定',
     'https://www.city.nanto.toyama.jp/soshiki/shokokigyoritchi/7142.html'),
    ('関西電力・サイラスワン', '箕面のデータセンター', '大阪府箕面市', 34.83, 135.47, 'uc', None, '2029年7月完成予定', '延床約3万㎡',
     'https://kansai-sanpo.com/kanden-dc-osk2/'),
    ('ESR・Colt', '箕面のデータセンター計画', '大阪府箕面市', 34.85, 135.50, 'pl', 130, '', '',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('エクイニクス', 'OS5x', '大阪府箕面市', 34.84, 135.48, 'uc', None, '2027年1〜3月予定', '',
     'https://www.equinix.com/jp/ja/data-centers/asia-pacific-colocation/japan-colocation/osaka-data-centers'),
    ('Vantage Data Centers', 'KIX1', '大阪府茨木市', 34.83, 135.56, 'uc', 28, '', '2棟で最大68MWの計画の1棟目',
     'https://dc-builmen.com/vantage-data-center/'),
    ('AirTrunk', 'OSK2', '大阪府東部（詳しい場所は非公表）', 34.68, 135.60, 'pl', 100, '', 'キャンパス全体のIT容量',
     'https://cloud.watch.impress.co.jp/docs/wdc/2078990.html'),
    ('オプテージ', '曽根崎データセンター', '大阪府大阪市北区', 34.70, 135.50, 'op', 7.4, '2026年1月', '都市型',
     'https://news.mynavi.jp/techplus/article/20230126-2575926/'),
    ('EdgeConneX', '京田辺のデータセンター', '京都府京田辺市', 34.81, 135.76, 'uc', None, '2027年10〜12月予定', '八幡市と合わせて140MW超',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('EdgeConneX', '八幡のデータセンター', '京都府八幡市', 34.87, 135.71, 'uc', None, '2027年10〜12月予定', '京田辺市と合わせて140MW超',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
    ('NTTデータグループ（報道）', '大阪湾岸のAIデータセンター構想', '大阪府大阪市（湾岸部）', 34.64, 135.42, 'pl', 500, '', 'Anthropic向けとの報道。正式発表ではない',
     'https://saitoshika-west.com/blog-entry-10480.html'),
    ('NTT西日本', '博多のデータセンター', '福岡県福岡市', 33.59, 130.42, 'pl', 5, '2029年度予定', '',
     'https://aiteller.jp/blog/nihon-ai-datacenter-kensetsu-keikaku'),
]

# JDCC の一覧のうち、Japan Data Center Watch にも載っている施設（同じ施設なので JDCC 側は除く）
JDCC_DUP = {
    ('株式会社IDCフロンティア', '福岡北九州データセンター'), ('株式会社IDCフロンティア', '東京府中データセンター'),
    ('株式会社インターネットイニシアティブ', '白井データセンターキャンパス'), ('AirTrunk Japan Operating 合同会社', 'TOK1'),
    ('MCデジタル・リアルティ株式会社', 'KIX10データセンター'), ('MCデジタル・リアルティ株式会社', 'KIX11データセンター'),
    ('MCデジタル・リアルティ株式会社', 'NRT10データセンター'), ('さくらインターネット株式会社', '石狩データセンター'),
}

STATUS = {'operational': 'op', 'expansion': 'op', 'under_construction': 'uc', 'announced': 'pl', 'pre_consultation': 'pl',
          'permitting': 'pl', 'approved': 'pl', 'reported': 'pl'}
STATUS_NOTE = {'expansion': '増設中', 'pre_consultation': '事前協議中', 'permitting': '許認可の手続き中', 'approved': '認可済み', 'reported': '報道段階'}
MW_TYPE = {'it_load': 'IT負荷', 'utility_supply': '受電容量', 'campus_total': 'キャンパス合計', 'planned_maximum': '将来計画を含む最大',
           'facility_total': '施設全体'}

# 政令指定都市は市役所の位置（区の名前は全国で重なるため、区がない記録は市の位置に置く）
CITY = {'札幌市': (141.3544, 43.0621), '仙台市': (140.8694, 38.2682), 'さいたま市': (139.6455, 35.8617), '千葉市': (140.1233, 35.6074),
        '横浜市': (139.6380, 35.4437), '川崎市': (139.7029, 35.5308), '相模原市': (139.3729, 35.5714), '新潟市': (139.0236, 37.9161),
        '静岡市': (138.3831, 34.9756), '浜松市': (137.7261, 34.7108), '名古屋市': (136.9066, 35.1815), '京都市': (135.7681, 35.0116),
        '大阪市': (135.5023, 34.6937), '堺市': (135.4830, 34.5733), '神戸市': (135.1955, 34.6901), '岡山市': (133.9195, 34.6551),
        '広島市': (132.4553, 34.3853), '北九州市': (130.8834, 33.8834), '福岡市': (130.4017, 33.5904), '熊本市': (130.7417, 32.8032)}
# 都道府県庁の位置（同じ名前の市区町村がほかの県にもあるときに、近いほうを選ぶため）
PREF = {'北海道': (141.35, 43.06), '青森県': (140.74, 40.82), '岩手県': (141.15, 39.70), '宮城県': (140.87, 38.27), '秋田県': (140.10, 39.72),
        '山形県': (140.36, 38.24), '福島県': (140.47, 37.75), '茨城県': (140.45, 36.34), '栃木県': (139.88, 36.57), '群馬県': (139.06, 36.39),
        '埼玉県': (139.65, 35.86), '千葉県': (140.12, 35.60), '東京都': (139.69, 35.69), '神奈川県': (139.64, 35.45), '新潟県': (139.02, 37.90),
        '富山県': (137.21, 36.70), '石川県': (136.63, 36.59), '福井県': (136.22, 36.07), '山梨県': (138.57, 35.66), '長野県': (138.18, 36.65),
        '岐阜県': (136.72, 35.39), '静岡県': (138.38, 34.98), '愛知県': (136.91, 35.18), '三重県': (136.51, 34.73), '滋賀県': (135.87, 35.00),
        '京都府': (135.76, 35.02), '大阪府': (135.52, 34.69), '兵庫県': (135.18, 34.69), '奈良県': (135.83, 34.69), '和歌山県': (135.17, 34.23),
        '鳥取県': (134.24, 35.50), '島根県': (133.05, 35.47), '岡山県': (133.93, 34.66), '広島県': (132.46, 34.40), '山口県': (131.47, 34.19),
        '徳島県': (134.56, 34.07), '香川県': (134.04, 34.34), '愛媛県': (132.77, 33.84), '高知県': (133.53, 33.56), '福岡県': (130.42, 33.61),
        '佐賀県': (130.30, 33.25), '長崎県': (129.87, 32.74), '熊本県': (130.74, 32.79), '大分県': (131.61, 33.24), '宮崎県': (131.42, 31.91),
        '鹿児島県': (130.56, 31.56), '沖縄県': (127.68, 26.21)}


def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'map-overlay-build/1.0'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode('utf-8-sig', errors='replace')


def locate(pref, city, labels):
    """市区町村名から目安の位置。見つからなければ None"""
    city = re.sub(r'^.+郡', '', city)  # 相楽郡精華町 → 精華町
    m = re.match(r'^(.+?市)(.+区)$', city)
    if m and m.group(1) in CITY and m.group(2) in labels:
        city = m.group(2)  # 政令市の区は区の注記を使う
    elif m and m.group(1) in CITY:
        city = m.group(1)
    if city in CITY:
        return CITY[city]
    cands = labels.get(city)
    if not cands or pref not in PREF:
        return None
    px, py = PREF[pref]
    # その県の県庁に一番近い県のものだけを使う（同じ名前の町が他県にもある）
    def home(p):
        return min(PREF, key=lambda k: (PREF[k][0] - p[0]) ** 2 + (PREF[k][1] - p[1]) ** 2)
    mine = [p for p in cands if home(p) == pref] or [min(cands, key=lambda p: (p[0] - px) ** 2 + (p[1] - py) ** 2)]
    best = min(mine, key=lambda p: (p[0] - px) ** 2 + (p[1] - py) ** 2)
    return tuple(best)


def jdcw():
    rows = list(csv.DictReader(io.StringIO(get(JDCW + '/api/v1/facilities/csv'))))
    geo = {f['properties']['slug']: f for f in json.loads(get(JDCW + '/api/v1/facilities/geojson'))['features']}
    out = []
    for r in rows:
        f = geo.get(r['slug'])
        if not f:
            continue  # 位置が公開されていないもの
        comp = [re.sub(r'\s*\(.*?\)\s*$', '', c).strip() for c in r['companies_and_roles'].split(';')]
        p = {'n': r['name'], 'o': '・'.join(c for c in comp if c), 'a': (r['prefecture'] + r['municipality']),
             's': STATUS.get(r['status'], 'pl'), 'src': r['detail_url'], 'ref': 'jdcw', 'pp': r['coordinate_precision']}
        if r['power_capacity_mw']:
            p['mw'] = float(r['power_capacity_mw'])
            if r['power_capacity_type'] in MW_TYPE:
                p['mt'] = MW_TYPE[r['power_capacity_type']]
        notes = []
        if r['status'] in STATUS_NOTE:
            notes.append(STATUS_NOTE[r['status']])
        if r['status_as_of']:
            notes.append(f"{r['status_as_of']} 時点")
        if notes:
            p['x'] = '・'.join(notes)
        out.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': f['geometry']['coordinates']}, 'properties': p})
    return out


def jdcc(labels):
    s = get(JDCC)
    out, skipped = [], []
    for r in re.split(r'<tr[^>]*>', s, flags=re.I):
        cells = re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, flags=re.S | re.I)
        if len(cells) < 5:
            continue
        c = [re.sub('<[^>]+>', '', html.unescape(re.sub(r'<br\s*/?>', '|', x, flags=re.I))).strip() for x in cells]
        name, loc, comp, year = re.sub(r'\s+', ' ', c[0]), c[1], c[2], c[3]
        if name == 'データセンター名' or not name or name.startswith('（'):
            continue
        if (comp, name) in JDCC_DUP:
            continue
        pref, _, city = loc.partition('|')
        xy = locate(pref, city, labels) if city else None
        if not xy:
            skipped.append(f'{name}（{comp}・{loc.replace("|", " ")}）')
            continue
        comp = re.sub(r'株式会社|合同会社|\s', '', comp)
        p = {'n': name, 'o': comp, 'a': pref + city, 's': 'op', 'src': JDCC, 'ref': 'jdcc', 'pp': 'municipality'}
        if re.fullmatch(r'\d{4}', year):
            p['w'] = f'{year}年度〜'
        out.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': list(xy)}, 'properties': p})
    return out, skipped


def manual():
    out = []
    for op, name, place, lat, lng, st, mw, when, note, src in MANUAL:
        p = {'n': name, 'o': op, 'a': place, 's': st, 'src': src, 'ref': 'manual', 'pp': 'municipality'}
        if mw is not None: p['mw'] = mw
        if when: p['w'] = when
        if note: p['x'] = note
        out.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [lng, lat]}, 'properties': p})
    return out


def spread(feats):
    """同じ場所（市区町村の代表点）に重なる点を、小さな円の上に並べる"""
    groups = {}
    for f in feats:
        x, y = f['geometry']['coordinates']
        groups.setdefault((round(x, 3), round(y, 3)), []).append(f)
    for g in groups.values():
        if len(g) < 2: continue
        x0, y0 = g[0]['geometry']['coordinates']
        for i, f in enumerate(g):
            r = 0.004 * math.sqrt(i + 1)
            a = i * 2.39996  # 黄金角
            f['geometry']['coordinates'] = [round(x0 + r * math.cos(a) / math.cos(math.radians(y0)), 5), round(y0 + r * math.sin(a), 5)]


def main():
    labels = json.load(open(os.path.join(HERE, 'muni_label_points.json')))
    a = jdcw()
    b = manual()
    c, skipped = jdcc(labels)
    feats = a + b + c
    spread(feats)
    for f in feats:
        f['geometry']['coordinates'] = [round(v, 5) for v in f['geometry']['coordinates']]
    json.dump({'type': 'FeatureCollection', 'features': feats}, open('data/datacenters.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))
    st = lambda fs: {s: sum(f['properties']['s'] == s for f in fs) for s in ('op', 'uc', 'pl')}
    print('JDC Watch', len(a), st(a), '/ 手作業', len(b), st(b), '/ JDCC', len(c), '/ 合計', len(feats), st(feats))
    print('位置がわからず載せなかった JDCC の拠点', len(skipped))
    for s in skipped: print('  ', s)


if __name__ == '__main__':
    main()
