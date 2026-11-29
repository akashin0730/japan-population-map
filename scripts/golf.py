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


def rc(code):
    """100m メッシュコード → (行, 列)（全国通しの整数）"""
    p, q, r, c, s, v, t, w = int(code[0:2]), int(code[2:4]), int(code[4]), int(code[5]), int(code[6]), int(code[7]), int(code[8]), int(code[9])
    return (p * 8 + r) * 100 + s * 10 + t, (q * 8 + c) * 100 + v * 10 + w


def ll(row, col):
    return 100 + (col + 0.5) / 800, (row + 0.5) / 1200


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
        r = sum(a[0] for a in comp) / len(comp); c = sum(a[1] for a in comp) / len(comp)
        # 重心が外れる形もあるので、重心に一番近いマスを代表点にする
        a = min(comp, key=lambda a: (a[0] - r) ** 2 + (a[1] - c) ** 2)
        lon, lat = ll(*a)
        rows = [x[0] for x in comp]; cols = [x[1] for x in comp]
        bb = (ll(min(rows), min(cols)), ll(max(rows), max(cols)))
        pts.append({'lon': lon, 'lat': lat, 'ha': len(comp), 'bb': bb})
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
    feats = []; used = {}
    for p in pts:
        (w, s), (e, n) = p['bb']
        cand = [l for t in tiles(p) for l in lab[t] if w - 0.005 <= l[0] <= e + 0.005 and s - 0.005 <= l[1] <= n + 0.005]
        nm = min(cand, key=lambda l: (l[0] - p['lon']) ** 2 + (l[1] - p['lat']) ** 2)[2] if cand else ''
        feats.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(p['lon'], 5), round(p['lat'], 5)]},
                      'properties': {'n': nm, 'ha': p['ha']}})
    named = sum(1 for f in feats if f['properties']['n'])
    print(named, 'named', file=sys.stderr)
    json.dump({'type': 'FeatureCollection', 'features': feats}, open('data/golf.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))


def tile(lon, lat, z=14):
    n = 2 ** z
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)


if __name__ == '__main__':
    main(sys.argv[1:])
