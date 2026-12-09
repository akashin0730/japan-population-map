"""高速道路のインターチェンジ（IC・スマートIC）と、それぞれで「どちら方面に乗れる／降りられるか」を作る。

使い方:
  osmium tags-filter japan-latest.osm.pbf w/highway=motorway,motorway_link,trunk,trunk_link n/highway=motorway_junction -o hw.osm.pbf
  osmium tags-filter japan-latest.osm.pbf w/highway -R -o roads.osm.pbf
  osmium tags-filter japan-latest.osm.pbf w/highway=service -o svc.osm.pbf
  python3 scripts/build_hw_osm.py hw.osm.pbf   # 先に（IC の補完で高速道路の線を使う）
  python3 scripts/build_ic.py N06-24_Joint.geojson hw.osm.pbf roads.osm.pbf svc.osm.pbf
出力: data/ic.geojson

- IC の位置と名前: 国土数値情報 N06 高速道路時系列（2024年）の接合部のうち、現在供用中（廃止年 9999）の IC・スマートIC だけ（時系列では使わない）。
- 乗れる方向: OpenStreetMap（ODbL）の道路のつながりから求める。一般道から出入口の道（*_link）を一方通行に沿ってたどり、
  本線のどちら向きの車線に合流できるか（乗れる）、どちら向きの車線から分かれてくるか（降りられる）を調べる。
  方面の名前は、同じ道路の、その向きで一番近い IC の名前。

プロパティ: n 名前, k 1 IC・2 スマートIC, h 0 わからない・1 フル・2 ハーフ,
  r [[道路名, 方面A, 方面B, 乗A, 乗B, 降A, 降B], ...]（1/0。乗A = A方面へ向かって乗れる、降A = A方面から来て降りられる。方面が空 = 道路がその向きに続かない）
"""
import json, math, sys
from collections import defaultdict, deque
import osmium

joint_f, hw_f, roads_f, svc_f = sys.argv[1:5]
MAIN_HW = {'motorway', 'trunk'}
LINK_HW = {'motorway_link', 'trunk_link'}
NOT_LOCAL = {'footway', 'path', 'cycleway', 'steps', 'track', 'pedestrian', 'construction', 'proposed', 'bus_guideway',
             'platform', 'bridleway', 'corridor', 'raceway', 'abandoned', 'razed', 'escape', 'elevator', 'busway', 'no', 'disused'}


def is_main(t):
    hw = t.get('highway')
    if hw == 'motorway':
        return True
    return hw == 'trunk' and t.get('motorroad') == 'yes'


def oneway(t, default):
    v = t.get('oneway')
    if v in ('yes', 'true', '1'):
        return 1
    if v == '-1':
        return -1
    if v in ('no', 'false', '0'):
        return 0
    return default


class HW(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.main = {}   # way id -> (nodes, oneway, route)
        self.link = {}   # way id -> (nodes, oneway)
        self.loc = {}
        self.junc = []
        self.mw_nodes = set()  # highway=motorway の本線の点

    def node(self, n):
        if n.tags.get('highway') == 'motorway_junction' and n.tags.get('name'):
            self.junc.append((n.tags['name'], n.location.lon, n.location.lat, n.id))

    def way(self, w):
        t = w.tags
        hw = t.get('highway')
        if is_main(t):
            route = (t.get('ref') or '').split(';')[0].strip()
            name = (t.get('name') or '').split(';')[0].split('（')[0].strip()
            ow = oneway(t, 0)
            nodes = [n.ref for n in w.nodes]
            for n in w.nodes:
                self.loc[n.ref] = (n.lon, n.lat)
            if hw == 'motorway':
                self.mw_nodes.update(nodes)
            self.main[w.id] = (nodes, ow, route, name)
        elif hw in LINK_HW:
            nodes = [n.ref for n in w.nodes]
            for n in w.nodes:
                self.loc[n.ref] = (n.lon, n.lat)
            self.link[w.id] = (nodes, oneway(t, 1))


h = HW()
h.apply_file(hw_f, locations=True, idx='flex_mem')
print('main ways', len(h.main), 'link ways', len(h.link))
loc = h.loc
# ref のない本線は、同じ名前の本線に多い ref を使う。道路の表示名は ref ごとに多い名前
name2ref, ref2name = defaultdict(lambda: defaultdict(int)), defaultdict(lambda: defaultdict(int))
for nodes, ow, route, name in h.main.values():
    if route and name:
        name2ref[name][route] += len(nodes)
        ref2name[route][name] += len(nodes)
for wid, (nodes, ow, route, name) in list(h.main.items()):
    if not route and name in name2ref:
        route = max(name2ref[name].items(), key=lambda x: x[1])[0]
    h.main[wid] = (nodes, ow, route or name, name)
main_node_ways = defaultdict(list)
for wid, (nodes, ow, route, name) in h.main.items():
    for i, n in enumerate(nodes):
        main_node_ways[n].append((wid, i))
COSLAT = math.cos(math.radians(36))


def dist_km(p, q):
    return math.hypot((p[0] - q[0]) * COSLAT, p[1] - q[1]) * 111.0


# IC（国土数値情報）
ics = []
for f in json.load(open(joint_f))['features']:
    p = f['properties']
    name = p['N06_018']
    # 3 JCT のうち「瀬田東JCT/IC」のように IC を兼ねるものも入れる
    if p['N06_014'] != 9999 or not (p['N06_019'] in ('1', '2') or (p['N06_019'] == '3' and 'IC' in name)):
        continue
    k = min(int(p['N06_019']), 2) if p['N06_019'] != '3' else 1
    if k == 1 and not name.endswith('IC'):
        name += 'IC'
    x, y = f['geometry']['coordinates']
    # 接合部コードの路線番号が 671 以上は都市高速（首都高・阪神高速など）
    ics.append({'n': name, 'k': k, 'p': (x, y), 'touch': [], 'u': int(p['N06_015'][5:8]) >= 671})

print('ksj ic', len(ics))

# 国土数値情報に入っていない IC（京葉道路など）を、OSM の出口の名前（highway=motorway_junction）で補う。
# 一般道のバイパスのランプは除くため、国土数値情報の高速道路の線（data/highway.geojson）から 300m 以内か、OSM で highway=motorway の上にあるものだけ
import re, unicodedata
hwgrid = set()
for f in json.load(open('data/highway.geojson'))['features']:
    g = f['geometry']
    for line in (g['coordinates'] if g['type'] == 'MultiLineString' else [g['coordinates']]):
        for (x1, y1), (x2, y2) in zip(line, line[1:]):
            n = max(1, int(dist_km((x1, y1), (x2, y2)) / 0.1))
            for i in range(n + 1):
                hwgrid.add((round((x1 + (x2 - x1) * i / n) / 0.003), round((y1 + (y2 - y1) * i / n) / 0.003)))


def near_hw(p):
    gx, gy = round(p[0] / 0.003), round(p[1] / 0.003)
    return any((gx + dx, gy + dy) in hwgrid for dx in (-1, 0, 1) for dy in (-1, 0, 1))


seen_osm = []
for name, x, y, nid in h.junc:
    nm = unicodedata.normalize('NFKC', name).replace(' ', '')
    if re.search(r'JCT|PA|SA|ジャンクション|料金所|TB|本線', nm) or not re.search(r'IC|インター|出口|入口|ランプ', nm):
        continue
    nm = re.sub(r'\(.*?\)', '', nm)
    p = (x, y)
    if not near_hw(p) and nid not in h.mw_nodes:
        continue
    base = re.sub(r'(IC|インター(チェンジ)?|出口|入口|ランプ)$', '', nm)
    if any(dist_km(p, ic['p']) < 1.0 or (dist_km(p, ic['p']) < 3 and ic['n'].startswith(base)) for ic in ics):
        continue
    if any(dist_km(p, q) < 3 and n2 == nm for n2, q in seen_osm):
        continue
    seen_osm.append((nm, p))
for nm, p in seen_osm:
    ics.append({'n': nm, 'k': 2 if re.search(r'SIC|スマート', nm) else 1, 'p': p, 'touch': [], 'o': 1})
print('osm-only ic', len(seen_osm))
G = 0.05
sic_grid = defaultdict(list)
for ic in ics:
    if ic['k'] == 2:
        sic_grid[(int(ic['p'][0] / G), int(ic['p'][1] / G))].append(ic['p'])


def near_sic(p):
    gx, gy = int(p[0] / G), int(p[1] / G)
    return any(dist_km(p, q) < 1.5 for dx in (-1, 0, 1) for dy in (-1, 0, 1) for q in sic_grid[(gx + dx, gy + dy)])


class Svc(osmium.SimpleHandler):
    """スマートIC は SA・PA の中の道（highway=service）を通って出入りするので、スマートIC の近くのサービス道路も出入口の道として使う。"""
    def __init__(self):
        super().__init__()
        self.ways = {}

    def way(self, w):
        t = w.tags
        if t.get('area') == 'yes':
            return
        try:
            if not near_sic((w.nodes[0].lon, w.nodes[0].lat)):
                return
        except osmium.InvalidLocationError:
            return
        for n in w.nodes:
            loc[n.ref] = (n.lon, n.lat)
        self.ways[w.id] = ([n.ref for n in w.nodes], oneway(t, 0))


sv = Svc()
sv.apply_file(svc_f, locations=True, idx='flex_mem')
print('service ways near smart IC', len(sv.ways))
svc_nodes = set()
for nodes, ow in sv.ways.values():
    svc_nodes.update(nodes)
graph_ways = list(h.link.values()) + list(sv.ways.values())
link_nodes = set()
for nodes, ow in graph_ways:
    link_nodes.update(nodes)


class Local(osmium.SimpleHandler):
    """一般道（本線・出入口の道以外）と出入口の道がつながる点を集める。"""
    def __init__(self):
        super().__init__()
        self.touch = {}  # node -> 'r' 一般道 / 's' サービス道路

    def way(self, w):
        t = w.tags
        hw = t.get('highway')
        if hw is None or hw in NOT_LOCAL or hw in LINK_HW or is_main(t) or w.id in sv.ways:
            return
        if t.get('area') == 'yes':
            return
        # 関係者以外通行止めの道・サービス道路（SA・PA の中など）は、スマートIC にだけ使う
        private = t.get('access') in ('no', 'private') or t.get('motor_vehicle') in ('no', 'private')
        kind = 's' if hw == 'service' or private else 'r'
        for n in w.nodes:
            if n.ref in link_nodes and n.ref not in main_node_ways:
                k = 's' if n.ref in svc_nodes else kind
                if self.touch.get(n.ref) != 'r':
                    self.touch[n.ref] = k


lc = Local()
lc.apply_file(roads_f)
touch = lc.touch
print('local touch nodes', len(touch))

# 出入口の道の有向グラフ（本線の点で止まる）
fwd, rev = defaultdict(list), defaultdict(list)
for nodes, ow in graph_ways:
    for a, b in zip(nodes, nodes[1:]):
        if ow >= 0:
            fwd[a].append(b); rev[b].append(a)
        if ow <= 0:
            fwd[b].append(a); rev[a].append(b)

def vec(a, b):
    (x1, y1), (x2, y2) = loc[a], loc[b]
    return ((x2 - x1) * COSLAT, y2 - y1)


def bearing(v):
    return math.degrees(math.atan2(v[0], v[1])) % 360


def main_dir(node, travel):
    """本線の点 node で、出入口の向き travel にいちばん沿う本線の進行方向（方位, 道路名）。"""
    best = None
    for wid, i in main_node_ways[node]:
        nodes, ow, route, name = h.main[wid]
        a = nodes[max(i - 1, 0)]
        b = nodes[min(i + 1, len(nodes) - 1)]
        if a == b:
            continue
        t = vec(a, b)
        L = math.hypot(*t) or 1e-12
        t = (t[0] / L, t[1] / L)
        dots = []
        if ow >= 0:
            dots.append((t[0] * travel[0] + t[1] * travel[1], t))
        if ow <= 0:
            dots.append((-t[0] * travel[0] - t[1] * travel[1], (-t[0], -t[1])))
        for d, tt in dots:
            if best is None or d > best[0]:
                best = (d, bearing(tt), route or name, name)
    return best


def reach(starts, graph):
    seen, q, hits = set(starts), deque(starts), []
    while q:
        a = q.popleft()
        for b in graph[a]:
            if b in main_node_ways:
                hits.append((a, b))
                continue
            if b not in seen:
                seen.add(b); q.append(b)
    return hits


# 一般道とつながる点を、いちばん近い IC に割り当てる（IC 1.5km 以内、スマートIC はサービス道路も可）
grid = defaultdict(list)
for i, ic in enumerate(ics):
    grid[(int(ic['p'][0] / G), int(ic['p'][1] / G))].append(i)
for n, kind in touch.items():
    p = loc[n]
    gx, gy = int(p[0] / G), int(p[1] / G)
    best = None
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for i in grid[(gx + dx, gy + dy)]:
                ic = ics[i]
                if kind == 's' and ic['k'] != 2:
                    continue
                d = dist_km(p, ic['p'])
                if d < 1.5 and (best is None or d < best[0]):
                    best = (d, i)
    if best:
        ics[best[1]]['touch'].append(n)

URBAN = re.compile(r'首都高|阪神高速|名古屋高速|名古屋都市高速|福岡都市高速|北九州都市高速|広島高速|京都高速|東京高速|都市高速')


def route_dist(p, route):
    gx, gy = int(p[0] / G), int(p[1] / G)
    ds = [dist_km(p, q) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for q, r in mgrid[(gx + dx, gy + dy)] if r == route]
    return min(ds) if ds else 99


def continues(p, route, b):
    """p から方位 b の向きに、同じ道路の本線が 0.8〜3km 先まで続いているか。"""
    gx, gy = int(p[0] / G), int(p[1] / G)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for q, r in mgrid[(gx + dx, gy + dy)]:
                if r != route:
                    continue
                d = dist_km(p, q)
                if 0.8 < d < 3:
                    bb = bearing(((q[0] - p[0]) * COSLAT, q[1] - p[1]))
                    if abs((bb - b + 180) % 360 - 180) < 50:
                        return True
    return False


# 本線の点（向きの続きを調べる用）
mgrid = defaultdict(list)
for wid, (nodes, ow, route, name) in h.main.items():
    for n in nodes[::3]:
        p = loc[n]
        mgrid[(int(p[0] / G), int(p[1] / G))].append((p, route or name))


for ic in ics:
    st = ic['touch']
    ins = [(a, b) for a, b in reach(st, fwd)]           # 一般道 -> 本線
    outs = [(a, b) for a, b in reach(st, rev)]          # 本線 -> 一般道（rev でたどったので a は本線から出た先）
    routes = {}
    for kind, hits in (('in', ins), ('out', outs)):
        for a, m in hits:
            travel = vec(a, m) if kind == 'in' else vec(m, a)
            L = math.hypot(*travel) or 1e-12
            travel = (travel[0] / L, travel[1] / L)
            r = main_dir(m, travel)
            if not r or not r[2]:
                continue
            R = routes.setdefault(r[2], {'names': defaultdict(int), 'c': []})
            R['c'].append((kind, r[1], loc[m]))
            if r[3]:
                R['names'][r[3]] += 1
    # 都市高速の IC には都市高速の出入口だけ、それ以外の IC には都市高速以外の出入口だけを使う
    if 'u' in ic and len(routes) > 1:
        same = {r: v for r, v in routes.items() if bool(URBAN.search(max(v['names'], key=v['names'].get) if v['names'] else r)) == ic['u']}
        if same:
            routes = same
    # IC の点にいちばん近い道路の出入口だけを使う（近くの別の高速のランプを混ぜない）
    if len(routes) > 1:
        ds = {r: route_dist(ic['p'], r) for r in routes}
        dmin = min(ds.values())
        routes = {r: v for r, v in routes.items() if ds[r] <= dmin + 0.25}
    ic['routes'] = routes

# 方面名: 同じ道路で、その向きにいちばん近い IC
by_route = defaultdict(list)
for i, ic in enumerate(ics):
    for r in ic['routes']:
        by_route[r].append(i)
COMPASS = ['北', '北東', '東', '南東', '南', '南西', '西', '北西']


def toward(i, route, b):
    p = ics[i]['p']
    best = None
    for j in by_route[route]:
        if j == i:
            continue
        q = ics[j]['p']
        d = dist_km(p, q)
        if d < 0.3 or d > 80:
            continue
        bb = bearing(((q[0] - p[0]) * COSLAT, q[1] - p[1]))
        if abs((bb - b + 180) % 360 - 180) < 45 and (best is None or d < best[0]):
            best = (d, ics[j]['n'])
    return (best[1] + '方面') if best else (COMPASS[int(((b + 22.5) % 360) // 45)] + '向き')


def summary(rs):
    """ハーフIC の地図ラベル用の短い説明（例: 「調布IC方面のみ」「乗る:東向きのみ・降りる:なし」）。"""
    out = []
    for road, A, B, inA, inB, offA, offB in rs:
        ins = [d for d, f in ((A, inA), (B, inB)) if d and f]
        offs = [d for d, f in ((A, offA), (B, offB)) if d and f]
        dirs = [d for d in (A, B) if d]
        if len(ins) == len(dirs) and len(offs) == len(dirs):
            continue
        short = lambda d: d.replace('方面', '')
        if ins == offs and len(ins) == 1:
            out.append(f'{short(ins[0])}方面のみ'.replace('向き方面', '向き'))
        else:
            a = ('乗:' + short(ins[0]) + ('のみ' if ins[0].endswith('向き') else '方面のみ')) if len(ins) == 1 and len(dirs) > 1 else ('乗れない' if not ins else '')
            b = ('降:' + short(offs[0]) + 'からのみ') if len(offs) == 1 and len(dirs) > 1 else ('降りられない' if not offs else '')
            out.append('・'.join(x for x in (a, b) if x))
    return ' / '.join(x for x in out if x)


out, stats = [], defaultdict(int)
for i, ic in enumerate(ics):
    rs, half = [], False
    for route, R in ic['routes'].items():
        cs = R['c']
        axis = cs[0][1]
        fl = {('in', 0): 0, ('in', 1): 0, ('out', 0): 0, ('out', 1): 0}
        for kind, b, _ in cs:
            side = 0 if math.cos(math.radians(b - axis)) >= 0 else 1
            fl[(kind, side)] = 1
        bA, bB = axis, (axis + 180) % 360
        # 道路がその向きに続いていない（終点）ときは、その向きを「なし」とする
        exA, exB = continues(ic['p'], route, bA), continues(ic['p'], route, bB)
        if not exA and not exB:
            exA = exB = True
        label = max(R['names'].items(), key=lambda x: x[1])[0] if R['names'] else \
            (max(ref2name[route].items(), key=lambda x: x[1])[0] if route in ref2name else route)
        # 乗A: A方面へ乗れる / 降A: A方面から来て降りられる（= B 向きの車線から出られる）
        inA, inB, offA, offB = fl[('in', 0)], fl[('in', 1)], fl[('out', 1)], fl[('out', 0)]
        if not exA:
            inA = offA = 0
        if not exB:
            inB = offB = 0
        if not (inA or inB or offA or offB):
            continue  # 続いていない向きの出入口しか見つからない道路は、読み取りの誤りとして捨てる
        rs.append([label, toward(i, route, bA) if exA else '', toward(i, route, bB) if exB else '', inA, inB, offA, offB])
        if (exA and not (inA and offA)) or (exB and not (inB and offB)):
            half = True
    hstate = 0 if not rs else (2 if half else 1)
    # 乗れる向きが1つもない・降りられる向きが1つもない IC は、つながりの読み取り失敗とみなす
    if rs and (not any(r[3] or r[4] for r in rs) or not any(r[5] or r[6] for r in rs)):
        hstate = 0
    # スマートIC は SA・PA の中の道を通るので読み取りにくい。片側だけきれいに使える形（例: A方面へ乗れて A方面から降りられる）以外の
    # ハーフ判定は信用せず「わからない」にする
    if ic['k'] == 2 and hstate == 2 and not all(r[3:] in ([1, 0, 1, 0], [0, 1, 0, 1], [1, 1, 1, 1]) for r in rs):
        hstate = 0
    stats[hstate] += 1
    props = {'n': ic['n'], 'k': ic['k'], 'h': hstate}
    if ic.get('o'):
        props['o'] = 1
    if ic.get('o') and not hstate:
        continue
    if hstate:
        props['r'] = rs
    if hstate == 2:
        props['s'] = summary(rs)
    x, y = ic['p']
    out.append({'type': 'Feature', 'properties': props, 'geometry': {'type': 'Point', 'coordinates': [round(x, 5), round(y, 5)]}})

json.dump({'type': 'FeatureCollection', 'features': out}, open('data/ic.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))
print('data/ic.geojson', len(out), dict(stats))
