"""国土数値情報 土地利用細分メッシュ（L03-b-21、100m メッシュ、CC BY 4.0）の
「ゴルフ場」（区分 1600）のマスをつなげてゴルフ場ごとの点にし、
国土地理院ベクトルタイル（z14）の注記から近くのゴルフ場名を付ける。
usage: python3 scripts/golf.py <マスのコード一覧ファイル...>  → data/golf.geojson
（コード一覧は L03-b-21 の dbf から L03b_002 == '1600' の L03b_001 を抜いたもの）"""
import json, math, re, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import gsi_labels as g

g.WANT = {'531'}
GOLF = re.compile(r'ゴルフ|ＣＣ|ＧＣ|CC|GC|カントリー|カンツリー|倶楽部|クラブ|リンクス|グリーン')
MIN_CELLS = 15  # 15ha 未満（練習場など）は除く
# 分けるときは、より確かなゴルフ場名だけを使う（「グリーン○○」「○○クラブ」は団地や施設のこともあり、
# 名前のない「ゴルフ場」だけの注記は同じコースの別の場所に付いていることがある）
SURE = re.compile(r'ゴルフ|ＣＣ|ＧＣ|CC|GC|カントリー|カンツリー|リンクス|コース')
# 地理院の注記が古い名前のままのもの（新しい名前は各ゴルフ場の案内で確認）
RENAME = {'紫ＣＣ紫あやめ３６': '紫ＣＣあやめコース'}  # 2026 年時点で「あやめコース（旧：紫あやめ36）」
NEAR = 3  # 注記がコースのマスから 3 マス（約300m）以内ならそのコースの名前とみなす


def rc(code):
    """100m メッシュコード → (行, 列)（全国通しの整数）"""
    p, q, r, c, s, v, t, w = int(code[0:2]), int(code[2:4]), int(code[4]), int(code[5]), int(code[6]), int(code[7]), int(code[8]), int(code[9])
    return (p * 8 + r) * 100 + s * 10 + t, (q * 8 + c) * 100 + v * 10 + w


def ll(row, col):
    return 100 + (col + 0.5) / 800, (row + 0.5) / 1200


def rep(comp):
    """重心が外れる形もあるので、重心に一番近いマスを代表点にする"""
    r = sum(a[0] for a in comp) / len(comp); c = sum(a[1] for a in comp) / len(comp)
    return ll(*min(comp, key=lambda a: (a[0] - r) ** 2 + (a[1] - c) ** 2))


def cell_of(lon, lat):
    return int(lat * 1200), int((lon - 100) * 800)


def near_cells(comp, l, d=NEAR):
    cs = comp if isinstance(comp, set) else set(comp)
    r, c = cell_of(l[0], l[1])
    return any((r + dr, c + dc) in cs for dr in range(-d, d + 1) for dc in range(-d, d + 1))


def split(comp, labs):
    """マスをいちばん近い注記に分ける。MIN_CELLS に満たない分け前の注記は外して分け直す"""
    labs = list(labs)
    while len(labs) > 1:
        lc = [cell_of(l[0], l[1]) for l in labs]
        # マスの縦横比（緯度 1/1200 度 ≒ 92m、経度 1/800 度 ≒ 90〜115m）は 1:1 とみなす
        groups = [[] for _ in labs]
        for a in comp:
            groups[min(range(len(labs)), key=lambda i: (a[0] - lc[i][0]) ** 2 + (a[1] - lc[i][1]) ** 2)].append(a)
        small = min(range(len(labs)), key=lambda i: len(groups[i]))
        if len(groups[small]) >= MIN_CELLS: return list(zip(labs, groups))
        labs.pop(small)
    return []


def feat(comp, nm):
    lon, lat = rep(comp)
    return {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(lon, 5), round(lat, 5)]},
            'properties': {'n': RENAME.get(nm, nm), 'ha': len(comp)}}


def main(files):
    cells = set()
    for fn in files:
        for line in open(fn):
            line = line.strip()
            if len(line) == 10: cells.add(rc(line))
    # 2 マス以内のすき間はつなげる（コース間の林など）
    seen = set(); clusters = []
    for c in cells:
        if c in seen: continue
        stack = [c]; seen.add(c); comp = []
        while stack:
            a = stack.pop(); comp.append(a)
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    b = (a[0] + dr, a[1] + dc)
                    if b in cells and b not in seen: seen.add(b); stack.append(b)
        if len(comp) >= MIN_CELLS: clusters.append(comp)
    print(len(cells), 'cells', len(clusters), 'courses', file=sys.stderr)
    pts = []
    for comp in clusters:
        lon, lat = rep(comp)
        rows = [x[0] for x in comp]; cols = [x[1] for x in comp]
        bb = (ll(min(rows), min(cols)), ll(max(rows), max(cols)))
        pts.append({'lon': lon, 'lat': lat, 'ha': len(comp), 'bb': bb, 'cells': comp})
    # 名前: 各コースの範囲にかかる z14 タイルの注記
    def tiles(p):
        (w, s), (e, n) = p['bb']
        x0, y1 = tile(w - 0.005, s - 0.005); x1, y0 = tile(e + 0.005, n + 0.005)
        return [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
    need = sorted({t for p in pts for t in tiles(p)})
    print(len(need), 'tiles', file=sys.stderr)
    def fetch(t):
        b = g.get(14, *t)
        return t, [(lo, la, nm) for c, lo, la, nm in (g.labels(b, 14, *t) if b else []) if nm and GOLF.search(nm)]
    with ThreadPoolExecutor(8) as ex: lab = dict(ex.map(fetch, need))
    feats = []; nsplit = 0
    for p in pts:
        (w, s), (e, n) = p['bb']
        cand = [l for t in tiles(p) for l in lab[t] if w - 0.005 <= l[0] <= e + 0.005 and s - 0.005 <= l[1] <= n + 0.005]
        # 隣り合うゴルフ場はマスがつながって 1 か所になるので、マスの上（300m 以内）に
        # 別々のゴルフ場名の注記が 2 つ以上あれば、いちばん近い注記ごとにマスを分ける
        on = {}; cs = set(p['cells'])
        for l in cand:
            if l[2] not in on and l[2] != 'ゴルフ場' and SURE.search(l[2]) and near_cells(cs, l): on[l[2]] = l
        parts = split(p['cells'], list(on.values())) if len(on) > 1 else []
        if len(parts) > 1:
            nsplit += 1
            for l, comp in parts: feats.append(feat(comp, l[2]))
            continue
        nm = min(cand, key=lambda l: (l[0] - p['lon']) ** 2 + (l[1] - p['lat']) ** 2)[2] if cand else ''
        feats.append(feat(p['cells'], nm))
    print(nsplit, 'clusters split by names', len(feats), 'courses', file=sys.stderr)
    named = sum(1 for f in feats if f['properties']['n'])
    print(named, 'named', file=sys.stderr)
    json.dump({'type': 'FeatureCollection', 'features': feats}, open('data/golf.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))


def tile(lon, lat, z=14):
    n = 2 ** z
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)


if __name__ == '__main__':
    main(sys.argv[1:])
