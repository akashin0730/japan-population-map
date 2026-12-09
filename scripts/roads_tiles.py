"""交通量タイルを取りに行くズーム12のタイル一覧を、2020年国勢調査1kmメッシュ（人のいるメッシュ）から作る。

使い方: python3 -I scripts/roads_tiles.py > tiles12.txt（e-Stat メッシュ T001140 の txt を /tmp/meshx に展開しておく）
"""
import glob, math, sys
z = 12
def tile(lon, lat):
    n = 2 ** z
    return int((lon + 180) / 360 * n), int((1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n)
S = set()
for f in glob.glob('/tmp/meshx/*.txt'):
    for line in open(f, encoding='cp932', errors='ignore'):
        c = line.split(',')[0]
        if not c.isdigit() or len(c) != 8: continue
        lat = int(c[:2]) / 1.5 + int(c[4]) * 5 / 60 + int(c[6]) * 0.5 / 60
        lon = int(c[2:4]) + 100 + int(c[5]) * 7.5 / 60 + int(c[7]) * 0.75 / 60
        for dx in (0, 0.0125): 
            for dy in (0, 1/120): S.add(tile(lon + dx, lat + dy))
R = set()
for x, y in S:
    for a in (-1, 0, 1):
        for b in (-1, 0, 1): R.add((x + a, y + b))
print(len(S), len(R), file=sys.stderr)
for x, y in sorted(R): print(x, y)
