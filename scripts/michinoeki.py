"""道の駅：国土交通省の「道の駅」一覧（登録されているすべての駅）を元に、位置を OpenStreetMap から付ける。

  python3 scripts/michinoeki.py list.xlsx japan-latest.osm.pbf N03-20_200101.geojson

- list.xlsx: https://www.mlit.go.jp/road/Michi-no-Eki/list.html の「一覧（XLS 形式）」
  （県名・駅名・登録回・登録年月・所在地。国交省サイトのコンテンツは政府標準利用規約（CC BY 4.0 互換））
- japan-latest.osm.pbf: https://download.openstreetmap.fr/extracts/asia/japan-latest.osm.pbf（ODbL）
- N03: 国土数値情報 行政区域 2020（所在地の市町村を決めるのと、OSM に無い駅のおおよその位置に使う）
国土数値情報の「道の駅」(P35) は使用許諾が非商用なので使わない。

出力 data/michinoeki.geojson の properties:
  n 「道の駅 」＋駅名（一覧のまま）, p 県名, m 所在地, y 登録年月（例 R7.6）,
  a: 0 = OSM の位置 / 1 = OSM で見つからず、所在地の市町村の中心（おおよそ）
"""
import difflib, json, math, re, sys, unicodedata
import openpyxl, osmium
from shapely.geometry import shape, Point
from shapely.strtree import STRtree

xlsx, pbf, n03 = sys.argv[1:4]

# ---- 公式一覧 ----
ws = openpyxl.load_workbook(xlsx, read_only=True).worksheets[0]
stations = []
for r in ws.iter_rows(min_row=2, values_only=True):
    if not r[0] or not r[1]: continue
    stations.append({'p': str(r[0]).strip(), 'n': re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', str(r[1]))).strip(),
                     'y': unicodedata.normalize('NFKC', str(r[3] or '')).strip(), 'm': re.sub(r'\s+', '', str(r[4] or ''))})
print('official', len(stations), file=sys.stderr)


def norm(s):
    s = unicodedata.normalize('NFKC', s or '').lower()
    s = s.replace('道の駅', '').replace('みちのえき', '')
    s = ''.join(chr(ord(ch) - 0x60) if 'ァ' <= ch <= 'ヶ' else ch for ch in s)  # カタカナ→ひらがな
    return re.sub(r'[\s「」『』()（）・･\-‐ー〜~"\'.、。]', '', s)


# ---- OSM: 名前に「道の駅」が入るもの、または休憩施設(rest_area/services)・駅名と同じ名前のもの ----
offnames = {norm(s['n']) for s in stations}
NAMEKEYS = ('name', 'name:ja', 'official_name', 'alt_name', 'short_name')


def names(tags):
    return [tags[k] for k in NAMEKEYS if k in tags]


def want(tags):
    ns = names(tags)
    if not ns: return False
    if any('道の駅' in n for n in ns): return True
    hw = tags.get('highway') in ('rest_area', 'services')
    return hw and any(norm(n) in offnames for n in ns)


class P1(osmium.SimpleHandler):  # relation とその外周の way
    def __init__(s): super().__init__(); s.rels = {}
    def relation(s, r):
        t = {k: v for k, v in r.tags}
        if want(t): s.rels[r.id] = (t, [m.ref for m in r.members if m.type == 'w'])


class P2(osmium.SimpleHandler):
    def __init__(s, relways): super().__init__(); s.relways = relways; s.ways = {}; s.rw = {}
    def way(s, w):
        t = {k: v for k, v in w.tags} if len(w.tags) else {}
        ok = want(t)
        if ok or w.id in s.relways:
            nodes = [n.ref for n in w.nodes]
            if w.id in s.relways: s.rw[w.id] = nodes
            if ok: s.ways[w.id] = (t, nodes)


class P3(osmium.SimpleHandler):
    def __init__(s, need): super().__init__(); s.need = need; s.loc = {}; s.nodes = []
    def node(s, n):
        if n.id in s.need: s.loc[n.id] = (n.location.lon, n.location.lat)
        if len(n.tags):
            t = {k: v for k, v in n.tags}
            if want(t): s.nodes.append((t, (n.location.lon, n.location.lat), 'n'))


p1 = P1(); p1.apply_file(pbf)
relways = {w for _, ws_ in p1.rels.values() for w in ws_}
p2 = P2(relways); p2.apply_file(pbf)
need = {n for _, ns in p2.ways.values() for n in ns} | {n for ns in p2.rw.values() for n in ns}
p3 = P3(need); p3.apply_file(pbf)


def cen(nids):
    pts = [p3.loc[i] for i in nids if i in p3.loc]
    if not pts: return None
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


cands = list(p3.nodes)
for t, ns in p2.ways.values():
    c = cen(ns)
    if c: cands.append((t, c, 'w'))
for t, ws_ in p1.rels.values():
    c = cen([n for w in ws_ for n in p2.rw.get(w, [])])
    if c: cands.append((t, c, 'r'))
print('osm candidates', len(cands), file=sys.stderr)

# ---- 市町村ポリゴン ----
geoms, props = [], []
for f in json.load(open(n03))['features']:
    if not f['geometry']: continue
    geoms.append(shape(f['geometry'])); props.append(f['properties'])
tree = STRtree(geoms)


def where(lon, lat):
    pt = Point(lon, lat)
    for i in tree.query(pt):
        if geoms[i].contains(pt): return props[i]
    return None


def mname(p):  # 所在地の書き方（「空知郡南富良野町」「札幌市中央区」）に合わせる
    return ''.join(x for x in (p.get('N03_003') or '', p.get('N03_004') or '') if x)


muni_cen = {}
for g, p in zip(geoms, props):
    k = (p['N03_001'], mname(p))
    muni_cen.setdefault(k, []).append(g)


def dist(a, b):
    return math.hypot((a[0] - b[0]) * math.cos(math.radians(a[1])), a[1] - b[1]) * 111


cinfo = []
for t, c, kind in cands:
    w = where(*c)
    cinfo.append({'names': {norm(n) for n in names(t)}, 'c': c, 'pref': w['N03_001'] if w else '',
                  'muni': mname(w) if w else '', 'michi': any('道の駅' in n for n in names(t)), 'hw': t.get('highway') in ('rest_area', 'services'), 'kind': kind})


def muni_center(pref, m):
    # 所在地は「〇〇郡〇〇町」「〇〇市〇〇区」。N03 側は郡を含まないことがあるので後ろから合わせる
    best = None
    for (p, mn), gs in muni_cen.items():
        if p != pref or not mn: continue
        if m == mn or m.endswith(mn) or mn.endswith(m):
            if best is None or len(mn) > len(best[0]): best = (mn, gs)
    if not best: return None
    g = max(best[1], key=lambda g: g.area)
    pt = g.representative_point()
    return (pt.x, pt.y)


def in_muni(c, s):
    return bool(c['muni']) and (s['m'].endswith(c['muni']) or c['muni'].endswith(s['m']))


picked, fuzzy = {}, []
for i, s in enumerate(stations):
    key = norm(s['n'])
    mc = s['mc'] = muni_center(s['p'], s['m'])
    exact = [c for c in cinfo if c['pref'] == s['p'] and key in c['names']]
    part = [c for c in cinfo if c['pref'] == s['p'] and not (c['names'] & offnames)
            and any(key in n or (len(n) >= 3 and n in key) for n in c['names'])]
    cs = exact or part
    if mc: cs = [c for c in cs if dist(c['c'], mc) < 60]
    if cs:
        picked[i] = cs
        continue
    # 表記ゆれ（「柿の郷」と「柿の里」など）: 同じ市町村にある「道の駅」で名前が近いもの。あとで近い順に1対1で割り当てる
    for j, c in enumerate(cinfo):
        if c['pref'] != s['p'] or not c['michi'] or c['names'] & offnames: continue
        if not (in_muni(c, s) or (mc and dist(c['c'], mc) < 15)): continue
        r = max(difflib.SequenceMatcher(None, key, n).ratio() for n in c['names'])
        if r >= 0.5: fuzzy.append((r, i, j))
usedname = set()
for r, i, j in sorted(fuzzy, reverse=True):
    nm = frozenset(cinfo[j]['names'])
    if i in picked or nm in usedname: continue
    usedname.add(nm)
    picked[i] = [c for c in cinfo if frozenset(c['names']) == nm and c['pref'] == stations[i]['p']]
    print('  fuzzy:', stations[i]['p'], stations[i]['n'], '->', sorted(nm), round(r, 2), file=sys.stderr)

out, miss = [], []
for i, s in enumerate(stations):
    cs = picked.get(i)
    if cs:
        # 所在地の市町村の中にあるもの、休憩施設タグ、面(way)を優先
        cs.sort(key=lambda c: (not in_muni(c, s), not c['hw'], c['kind'] == 'n'))
        lon, lat = cs[0]['c']; a = 0
    elif s['mc']:
        lon, lat = s['mc']; a = 1; miss.append(s)
    else:
        print('NO POSITION', s, file=sys.stderr); continue
    out.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(lon, 5), round(lat, 5)]},
                'properties': {'n': '道の駅 ' + s['n'], 'p': s['p'], 'm': s['m'], 'y': s['y'], **({'a': 1} if a else {})}})

json.dump({'type': 'FeatureCollection', 'features': out}, open('data/michinoeki.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))
print('written', len(out), 'approx', len(miss), file=sys.stderr)
for s in miss: print('  approx:', s['p'], s['n'], s['m'], file=sys.stderr)
