"""スタジアム・野球場・サッカー場（OpenStreetMap、ODbL）＋プロ野球・Jリーグの本拠地（手作業）。
入手: download.openstreetmap.fr の日本8地方の抽出（scripts/camps.py と同じ）を
  osmium tags-filter -o sp_<地方>.osm.pbf <地方>.pbf nwr/leisure=stadium,pitch,sports_centre,track
  osmium export -f geojsonseq --add-unique-id=type_id sp_<地方>.osm.pbf >> sp.geojsonseq
usage: python3 scripts/stadiums.py sp.geojsonseq
  → data/stadiums.geojson（スタジアムとプロの本拠地）, data/fields.geojson（野球場・サッカー場のグラウンド）

本拠地の一覧は 2026年12月時点（NPB 12球団の一軍、Jリーグ 2026/27シーズンの J1・J2・J3 各20クラブ）。
名前は開幕時点の呼び名（命名権）。座標はおおよその位置を書き、近くの OSM のスタジアムに寄せる。"""
import json, math, re, sys

# (リーグ, チーム, スタジアム, OSM の名前（正規表現、OSM にないときは None）, 経度, 緯度（OSM にないときの位置）)
PRO = [
    ('NPB', '読売ジャイアンツ', '東京ドーム', '^東京ドーム$', 139.7519, 35.7056),
    ('NPB', '阪神タイガース', '阪神甲子園球場', '^阪神甲子園球場$', 135.3618, 34.7212),
    ('NPB', '中日ドラゴンズ', 'バンテリンドーム ナゴヤ', '^バンテリンドーム', 136.9475, 35.1859),
    ('NPB', '横浜DeNAベイスターズ', '横浜スタジアム', '^横浜スタジアム$', 139.6400, 35.4433),
    ('NPB', '広島東洋カープ', 'MAZDA Zoom-Zoom スタジアム広島', '^MAZDA Zoom-Zoom', 132.4847, 34.3919),
    ('NPB', '東京ヤクルトスワローズ', '明治神宮野球場', '^明治神宮野球場$', 139.7171, 35.6745),
    ('NPB', '福岡ソフトバンクホークス', 'みずほPayPayドーム福岡', '(?i)^みずほpaypay', 130.3621, 33.5953),
    ('NPB', '北海道日本ハムファイターズ', 'エスコンフィールドHOKKAIDO', '^ES CON FIELD', 141.5491, 42.9897),
    ('NPB', '千葉ロッテマリーンズ', 'ZOZOマリンスタジアム', '^ZOZOマリン', 140.0310, 35.6450),
    ('NPB', '東北楽天ゴールデンイーグルス', '楽天モバイル 最強パーク宮城', '最強パーク', 140.9025, 38.2564),
    ('NPB', '埼玉西武ライオンズ', 'ベルーナドーム', '^ベルーナドーム$', 139.4205, 35.7685),
    ('NPB', 'オリックス・バファローズ', '京セラドーム大阪', '^京セラドーム大阪$', 135.4762, 34.6694),
    ('J1', '鹿島アントラーズ', 'メルカリスタジアム', '^メルカリスタジアム$', 140.6403, 35.9918),
    ('J1', '水戸ホーリーホック', '水戸信用金庫スタジアム', '^水戸信用金庫スタジアム$', 140.5076, 36.4447),
    ('J1', '浦和レッズ', '埼玉スタジアム2002', '^埼玉スタジアム2002$', 139.7178, 35.9031),
    ('J1', 'ジェフユナイテッド千葉', 'フクダ電子アリーナ', '^フクダ電子アリーナ$', 140.1175, 35.5853),
    ('J1', '柏レイソル', '三協フロンテア柏スタジアム', '^日立柏サッカー場$', 139.9636, 35.8483),
    ('J1', 'FC東京・東京ヴェルディ', '味の素スタジアム', '^味の素スタジアム$', 139.5272, 35.6641),
    ('J1', 'FC町田ゼルビア', '町田GIONスタジアム', '^町田GIONスタジアム$', 139.4561, 35.5925),
    ('J1', '川崎フロンターレ', 'Uvanceとどろきスタジアム by Fujitsu', '^等々力陸上競技場$', 139.6532, 35.5859),
    ('J1', '横浜F・マリノス', '日産スタジアム', '^日産スタジアム$', 139.6062, 35.5100),
    ('J1', '清水エスパルス', 'IAIスタジアム日本平', 'スタジアム日本平$', 138.4815, 35.0012),
    ('J1', '名古屋グランパス', '豊田スタジアム', '^豊田スタジアム$', 137.1675, 35.0847),
    ('J1', '京都サンガF.C.', 'サンガスタジアム by KYOCERA', '^サンガスタジアム', 135.5800, 35.0132),
    ('J1', 'ガンバ大阪', 'パナソニック スタジアム 吹田', '^パナソニック スタジアム 吹田$', 135.5313, 34.8027),
    ('J1', 'セレッソ大阪', 'YANMAR HANASAKA STADIUM', '^ヤンマーハナサカスタジアム長居$', 135.5182, 34.6143),
    ('J1', 'ヴィッセル神戸', 'ノエビアスタジアム神戸', '^ノエビアスタジアム神戸$', 135.1690, 34.6566),
    ('J1', 'ファジアーノ岡山', 'JFE晴れの国スタジアム', '^JFE晴れの国スタジアム$', 133.9131, 34.6698),
    ('J1', 'サンフレッチェ広島', 'エディオンピースウイング広島', '^エディオンピースウイング広島$', 132.4563, 34.4004),
    ('J1', 'アビスパ福岡', 'ベスト電器スタジアム', '^ベスト電器スタジアム$', 130.4614, 33.5859),
    ('J1', 'V・ファーレン長崎', 'PEACE STADIUM Connected by SoftBank', '^PEACE STADIUM', 129.8558, 32.7567),
    ('J2', '北海道コンサドーレ札幌', '大和ハウス プレミストドーム', 'プレミストドーム', 141.4094, 43.0151),
    ('J2', 'ヴァンラーレ八戸', 'プライフーズスタジアム', '^八戸市多賀多目的運動場天然芝球技場$', 141.5108, 40.5167),
    ('J2', 'ベガルタ仙台', 'ユアテックスタジアム仙台', '^ユアテックスタジアム仙台$', 140.8822, 38.2902),
    ('J2', 'ブラウブリッツ秋田', 'ソユースタジアム', '^ソユースタジアム$', 140.0954, 39.7444),
    ('J2', 'モンテディオ山形', 'NDソフトスタジアム山形', '^NDソフトスタジアム山形$', 140.3712, 38.3289),
    ('J2', 'いわきFC', 'ハワイアンズスタジアムいわき', '^いわきグリーンフィールド$', 140.8686, 37.0700),
    ('J2', '栃木シティ', 'CITY FOOTBALL STATION', '^CITY FOOTBALL STATION$', 139.7280, 36.3600),
    ('J2', 'RB大宮アルディージャ', 'NACK5スタジアム大宮', '^NACK5スタジアム大宮$', 139.6312, 35.9174),
    ('J2', '横浜FC', 'ニッパツ三ツ沢球技場', '^ニッパツ三ツ沢球技場$', 139.6034, 35.4708),
    ('J2', '湘南ベルマーレ', 'レモンガススタジアム平塚', '^レモンガススタジアム平塚$', 139.3509, 35.3427),
    ('J2', 'ヴァンフォーレ甲府', 'JIT リサイクルインク スタジアム', '^小瀬スポーツ公園陸上競技場$', 138.5507, 35.6243),
    ('J2', 'アルビレックス新潟', 'デンカビッグスワンスタジアム', '^デンカビッグスワンスタジアム$', 139.0597, 37.8800),
    ('J2', 'カターレ富山', '富山県総合運動公園陸上競技場', None, 137.1935, 36.6255),
    ('J2', 'ジュビロ磐田', 'ヤマハスタジアム', '^ヤマハスタジアム$', 137.8661, 34.7232),
    ('J2', '藤枝MYFC', '藤枝総合運動公園サッカー場', '^藤枝総合運動公園サッカー場$', 138.2775, 34.8733),
    ('J2', '徳島ヴォルティス', '鳴門・大塚スポーツパークポカリスエットスタジアム', '^ポカリスエットスタジアム$', 134.5848, 34.1725),
    ('J2', 'FC今治', 'アシックス里山スタジアム', '^アシックス里山スタジアム', 133.0102, 34.0285),
    ('J2', 'サガン鳥栖', '駅前不動産スタジアム', '^駅前不動産スタジアム$', 130.5199, 33.3716),
    ('J2', '大分トリニータ', 'クラサスドーム大分', '^大分スポーツ公園総合競技場$', 131.6560, 33.2007),
    ('J2', 'テゲバジャーロ宮崎', 'いちご宮崎新富サッカー場', '^いちご宮崎新富サッカー場$', 131.4807, 32.0782),
    ('J3', '福島ユナイテッドFC', 'とうほう・みんなのスタジアム', '^とうほう・みんなのスタジアム$', 140.4290, 37.7340),
    ('J3', '栃木SC', 'カンセキスタジアムとちぎ', '^カンセキスタジアムとちぎ$', 139.9043, 36.5637),
    ('J3', 'ザスパ群馬', '正田醤油スタジアム群馬', '^正田醤油スタジアム群馬$', 139.0794, 36.4033),
    ('J3', 'SC相模原', '相模原ギオンスタジアム', '^相模原ギオンスタジアム$', 139.3962, 35.5575),
    ('J3', '松本山雅FC', 'サンプロ アルウィン', '^サンプロ・アルウィン$', 137.9416, 36.1858),
    ('J3', 'AC長野パルセイロ', '長野Uスタジアム', '^長野Uスタジアム$', 138.1987, 36.5946),
    ('J3', 'ツエーゲン金沢', '金沢ゴーゴーカレースタジアム', '^金沢スタジアム$', 136.6214, 36.6233),
    ('J3', 'FC岐阜', 'ヒマラヤスタジアム岐阜', '^長良川競技場$', 136.7354, 35.4277),
    ('J3', 'レイラック滋賀FC', '平和堂HATOスタジアム', '^滋賀県立彦根総合運動場$', 136.2420, 35.2650),
    ('J3', 'FC大阪', '東大阪市花園ラグビー場', '^東大阪市花園ラグビー場$', 135.6266, 34.6630),
    ('J3', '奈良クラブ', 'ロートフィールド奈良', '^鴻ノ池 陸上競技場$', 135.8250, 34.7036),
    ('J3', 'ガイナーレ鳥取', 'Axisバードスタジアム', '^Axis バードスタジアム$', 134.2187, 35.5122),
    ('J3', 'レノファ山口FC', '維新みらいふスタジアム', '^維新百年記念公園陸上競技場$', 131.4504, 34.1555),
    ('J3', 'カマタマーレ讃岐', '四国化成MEGLIOスタジアム', '^香川県立丸亀競技場$', 133.7700, 34.2700),
    ('J3', '愛媛FC', 'ニンジニアスタジアム', '^ニンジニアスタジアム$', 132.8079, 33.8090),
    ('J3', '高知ユナイテッドSC', 'GIKENスタジアム', '^高知県立春野総合運動公園陸上競技場$', 133.4900, 33.5300),
    ('J3', 'ギラヴァンツ北九州', 'ミクニワールドスタジアム北九州', '^ミクニワールドスタジアム北九州$', 130.8735, 33.8889),
    ('J3', 'ロアッソ熊本', 'えがお健康スタジアム', '^えがお健康スタジアム$', 130.7545, 32.7908),
    ('J3', '鹿児島ユナイテッドFC', '白波スタジアム', '^鹿児島県立鴨池陸上競技場$', 130.5604, 31.5803),
    ('J3', 'FC琉球', '沖縄県総合運動公園陸上競技場', '^沖縄県総合運動公園陸上競技場$', 127.8062, 26.3010),
]

R = lambda v: round(v, 5)


def centroid(g):
    t, c = g['type'], g['coordinates']
    if t == 'Point': return c
    pts = c if t == 'LineString' else c[0] if t == 'Polygon' else [p for poly in c for p in poly[0]] if t == 'MultiPolygon' else None
    if not pts: return None
    return [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]


def dist_km(a, b):
    kx = 111.32 * math.cos(math.radians(a[1]))
    return math.hypot((a[0] - b[0]) * kx, (a[1] - b[1]) * 110.95)


BASE = {'baseball', 'softball'}
FOOT = {'soccer', 'rugby_union', 'rugby_league', 'rugby', 'american_football', 'football'}


def stadium_kind(p):
    """b 野球 / s サッカー・ラグビー / a 陸上競技場（サッカーにも使う）/ o そのほか"""
    sp = set((p.get('sport') or '').split(';'))
    n = p.get('name') or ''
    if sp & BASE or re.search(r'野球|球場|ボールパーク|ballpark', n, re.I) and '球技場' not in n: return 'b'
    if 'athletics' in sp or re.search(r'陸上', n): return 'a'
    if sp & FOOT or re.search(r'サッカー|球技場|フットボール|ラグビー|soccer|football', n, re.I): return 's'
    if 'multi' in sp: return 'a'
    if re.search(r'競技場|スタジアム|stadium', n, re.I) and not sp - {''}: return 'a'
    return 'o'


def main(src):
    stad, fields, named = [], [], []
    for line in open(src, encoding='utf-8'):
        f = json.loads(line.lstrip('\x1e'))
        p, g = f['properties'], f['geometry']
        c = centroid(g)
        if not c: continue
        le = p.get('leisure')
        if p.get('name'): named.append({'n': p['name'], 'c': c, 'le': le, 'poly': g['type'] in ('Polygon', 'MultiPolygon')})
        sp = set((p.get('sport') or '').split(';'))
        if le == 'stadium':
            k = stadium_kind(p)
            if k == 'o' and sp & {'horse_racing', 'motor', 'cycling', 'keirin', 'motorboat', 'equestrian'}: k = 'r'
            stad.append({'c': c, 'k': k, 'n': p.get('name'), 'id': f.get('id') or p.get('@id')})
        elif le in ('pitch', 'sports_centre'):
            k = 'b' if sp & BASE else 's' if sp & FOOT else None
            if not k: continue
            fields.append({'c': c, 'k': k, 'n': p.get('name')})
    # 同じスタジアムが点と面の両方で入っていることがあるので、同じ名前で1km以内はまとめる（面を優先＝先に来たほう）
    seen, uniq = {}, []
    for s in stad:
        key = s['n']
        if key and any(dist_km(s['c'], o['c']) < 1 for o in seen.get(key, [])): continue
        if key: seen.setdefault(key, []).append(s)
        uniq.append(s)
    stad = uniq
    # プロの本拠地: OSM の名前で探す（スタジアム＞グラウンド＞そのほか、面を優先）。なければ手書きの位置
    feats, used = [], set()
    rank = {'stadium': 0, 'pitch': 1, 'sports_centre': 2}
    for lg, team, name, pat, lon, lat in PRO:
        c, hit = [lon, lat], None
        if pat:
            cands = [o for o in named if re.search(pat, o['n'])]
            cands.sort(key=lambda o: (rank.get(o['le'], 3), not o['poly']))
            if cands: hit = cands[0]; c = hit['c']
        print(f'{lg} {name}: ' + (f'OSM「{hit["n"]}」' if hit else 'OSM なし（手書きの位置）'), file=sys.stderr)
        for i, s in enumerate(stad):
            if dist_km(c, s['c']) < 0.3 or (hit and s['n'] == hit['n'] and dist_km(c, s['c']) < 1): used.add(i)
        # 同じスタジアムを2チームが使う（味の素）のは1つにまとめている
        k = 'b' if lg == 'NPB' else 's'
        feats.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [R(c[0]), R(c[1])]},
                      'properties': {'n': name, 'k': k, 'pro': lg, 't': team}})
    for i, s in enumerate(stad):
        if i in used: continue
        # そのほかは名前のあるアリーナ・ドーム・競輪場などだけ（名前のないもの、テニスコートや武道館などは除く）
        if s['k'] in ('o', 'r') and (not s['n'] or re.search(r'テニス|コート|弓道|武道|ゲートボール|グラ[ウ]?ンド$|広場$|karate', s['n'])): continue
        if s['k'] == 'r': s['k'] = 'o'
        props = {'k': s['k']}
        if s['n']: props['n'] = s['n']
        feats.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [R(s['c'][0]), R(s['c'][1])]}, 'properties': props})
    json.dump({'type': 'FeatureCollection', 'features': feats}, open('data/stadiums.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))
    # グラウンド: スタジアムのすぐ近く（150m）のものは除く
    grid = {}
    for s in stad: grid.setdefault((round(s['c'][0], 2), round(s['c'][1], 2)), []).append(s['c'])
    def near_stad(c):
        for dx in (-0.01, 0, 0.01):
            for dy in (-0.01, 0, 0.01):
                for o in grid.get((round(c[0] + dx, 2), round(c[1] + dy, 2)), []):
                    if dist_km(c, o) < 0.15: return True
        return False
    ff = []
    for f in fields:
        if near_stad(f['c']): continue
        props = {'k': f['k']}
        if f['n']: props['n'] = f['n']
        ff.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(f['c'][0], 4), round(f['c'][1], 4)]}, 'properties': props})
    json.dump({'type': 'FeatureCollection', 'features': ff}, open('data/fields.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))
    from collections import Counter
    print('stadiums', len(feats), Counter(f['properties']['k'] for f in feats), 'fields', len(ff), Counter(f['properties']['k'] for f in ff), file=sys.stderr)


if __name__ == '__main__':
    main(sys.argv[1])
