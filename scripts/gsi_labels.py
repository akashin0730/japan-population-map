"""国土地理院ベクトルタイル（地理院地図Vector）の注記から、ダム名・港名などの点を全国分取り出す。
ズーム8で陸のあるタイルを探し、その子のズーム11のタイルを読む。
usage: python3 scripts/gsi_labels.py <out.json>
出力: {annoCtg: [[lon, lat, 名前], ...]}（521 ダム, 431 港, 413 トンネル など）"""
import gzip, json, math, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

URL = 'https://cyberjapandata.gsi.go.jp/xyz/experimental_bvmap/{}/{}/{}.pbf'
WANT = {'521', '431', '413', '432', '433'}


def get(z, x, y):
    try:
        with urllib.request.urlopen(URL.format(z, x, y), timeout=60) as r:
            b = r.read()
        return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b
    except Exception:
        return None


def varint(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1; r |= (c & 0x7f) << s; s += 7
        if c < 128: return r, i


def fields(b):
    i = 0
    while i < len(b):
        k, i = varint(b, i); f, t = k >> 3, k & 7
        if t == 0: v, i = varint(b, i)
        elif t == 2: l, i = varint(b, i); v = b[i:i + l]; i += l
        elif t == 5: v = b[i:i + 4]; i += 4
        else: v = b[i:i + 8]; i += 8
        yield f, t, v


def labels(b, z, x, y):
    out = []
    for f, t, v in fields(b):
        if f != 3: continue
        name = None; keys = []; vals = []; feats = []; extent = 4096
        for f2, t2, v2 in fields(v):
            if f2 == 1: name = v2.decode()
            elif f2 == 3: keys.append(v2.decode())
            elif f2 == 5: extent = v2
            elif f2 == 4:
                for f3, t3, v3 in fields(v2): vals.append(v3.decode() if t3 == 2 else v3)
            elif f2 == 2: feats.append(v2)
        if name != 'label': continue
        for fb in feats:
            tags = []; geom = []
            for f3, t3, v3 in fields(fb):
                if f3 in (2, 4):
                    i = 0; arr = []
                    while i < len(v3): n, i = varint(v3, i); arr.append(n)
                    if f3 == 2: tags = arr
                    else: geom = arr
            p = {keys[tags[k]]: vals[tags[k + 1]] for k in range(0, len(tags), 2)}
            if str(p.get('annoCtg')) not in WANT or len(geom) < 3: continue
            zz = lambda n: (n >> 1) ^ -(n & 1)
            px, py = zz(geom[1]), zz(geom[2])
            n = 2 ** z
            lon = (x + px / extent) / n * 360 - 180
            lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + py / extent) / n))))
            out.append((str(p['annoCtg']), round(lon, 5), round(lat, 5), p.get('knj')))
    return out


def main(outp):
    z8 = [(x, y) for x in range(214, 238) for y in range(92, 118)]
    with ThreadPoolExecutor(16) as ex:
        ok = [t for t, b in zip(z8, ex.map(lambda t: get(8, *t), z8)) if b]
    kids = [(x * 8 + i, y * 8 + j) for x, y in ok for i in range(8) for j in range(8)]
    print('z8 tiles', len(ok), 'z11 candidates', len(kids), file=sys.stderr)
    res = {}
    seen = set()
    with ThreadPoolExecutor(24) as ex:
        for (x, y), b in zip(kids, ex.map(lambda t: get(11, *t), kids)):
            if not b: continue
            for c, lon, lat, name in labels(b, 11, x, y):
                key = (c, name, round(lon, 2), round(lat, 2))
                if key in seen: continue
                seen.add(key)
                res.setdefault(c, []).append([lon, lat, name])
    json.dump(res, open(outp, 'w'), ensure_ascii=False)
    print({k: len(v) for k, v in res.items()}, file=sys.stderr)


if __name__ == '__main__':
    main(sys.argv[1])
