"""スーパーまでの距離 → data/muni_stats.json の "sm"

住んでいる場所（将来推計人口 1km メッシュの 2020年の人口 PTN_2020 がある各メッシュの中心）から、
一番近いスーパー・ショッピングモール（OpenStreetMap、tiles/shops.pmtiles の k=s / k=m）までの直線距離を、
市区町村ごとに人口で平均する。救急まで（build_facilities.py の "er"）と同じやり方。

入力
  tiles/shops.pmtiles（scripts/osm_layers.py で作ったもの。z14 の点を読む）
  将来推計人口 1km メッシュ（国土数値情報 2024年）の dbf があるフォルダ
usage: pip install pmtiles mapbox-vector-tile
       python3 scripts/build_shopdist.py tiles/shops.pmtiles <1km メッシュ dbf のフォルダ>
"""
import glob, gzip, json, math, struct, sys

from pmtiles.reader import Reader, MmapSource, all_tiles
import mapbox_vector_tile as mvt

from fukushima import fix


def shops(path):
    r = Reader(MmapSource(open(path, 'rb')))
    pts = set()
    for (z, x, y), data in all_tiles(r.get_bytes):
        if z != 14: continue
        t = mvt.decode(gzip.decompress(data))
        layer = t.get('sh')
        if not layer: continue
        ext, n = layer['extent'], 2 ** z
        for f in layer['features']:
            if f['properties'].get('k') not in ('s', 'm'): continue
            px, py = f['geometry']['coordinates']
            lon = (x + px / ext) / n * 360 - 180
            yy = y + 1 - py / ext  # mapbox_vector_tile は y が上向き
            lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * yy / n))))
            pts.add((round(lon, 5), round(lat, 5)))
    return pts


def main(pm, meshdir):
    pts = shops(pm)
    print('supermarkets', len(pts))
    grid = {}
    for lon, lat in pts: grid.setdefault((int(lon * 20), int(lat * 20)), []).append((lon, lat))

    def near(lon, lat):
        best = 1e9
        gx, gy = int(lon * 20), int(lat * 20)
        for r in range(0, 400):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) != r: continue
                    for x, y in grid.get((gx + dx, gy + dy), ()):
                        d = math.hypot((x - lon) * 111.32 * math.cos(math.radians(lat)), (y - lat) * 110.95)
                        best = min(best, d)
            if best < r * 0.05 * 91: break  # 次の輪にはこれより近いものはない
        return best

    acc = {}
    for fn in glob.glob(f'{meshdir}/**/*.dbf', recursive=True):
        f = open(fn, 'rb'); h = f.read(32); n, hl, rl = struct.unpack('<IHH', h[4:12])
        fields = []; f.seek(32)
        while True:
            d = f.read(32)
            if d[0] == 13: break
            fields.append((d[:11].split(b'\0')[0].decode(), d[16]))
        off = {}; o = 1
        for name, ln in fields: off[name] = (o, o + ln); o += ln
        f.seek(hl)
        for _ in range(n):
            r = f.read(rl)
            pop = float(r[slice(*off['PTN_2020'])] or 0)
            if pop <= 0: continue
            m = r[slice(*off['MESH_ID'])].decode()
            lat = int(m[:2]) / 1.5 + int(m[4]) / 12 + int(m[6]) / 120 + 1 / 240
            lon = int(m[2:4]) + 100 + int(m[5]) / 8 + int(m[7]) / 80 + 1 / 160
            code = fix(r[slice(*off['SHICODE'])].decode().strip()[:5], lon, lat)
            d = near(lon, lat)
            a = acc.setdefault(code, [0, 0, 0])
            a[0] += pop; a[1] += pop * d; a[2] += pop if d <= 1 else 0
    stats = json.load(open('data/muni_stats.json'))
    sm = {}
    for code, (pop, sd, close) in acc.items():
        if pop > 0: sm[code] = {'v': round(sd / pop, 1), 'f': round(100 * close / pop, 1)}
    # 政令市の区はメッシュでは市のコードになっていることがあるので、区には市の値を入れる
    for c in json.load(open('data/muni.json')):
        if c not in sm:
            for cand in (c[:4] + '0', c[:3] + '00'):
                if cand in sm: sm[c] = dict(sm[cand], w=1); break
    tp = sum(a[0] for a in acc.values())
    stats['sm'] = {'year': '2026年', 'muni': sm, 'pref': {},
                   'nation': round(sum(a[1] for a in acc.values()) / tp, 1), 'near1': round(100 * sum(a[2] for a in acc.values()) / tp, 1)}
    json.dump(stats, open('data/muni_stats.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print('sm muni', len(sm), 'nation', stats['sm']['nation'], 'km, within 1km', stats['sm']['near1'], '%')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
