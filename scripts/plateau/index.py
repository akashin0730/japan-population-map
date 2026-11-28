"""tiles/bldg/*.pmtiles と runall.sh のログ → data/plateau.json（都市の一覧・範囲・棟数）
usage: python3 scripts/plateau/index.py <log.txt> <tiles/bldg>"""
import json, os, re, struct, sys

def bounds(path):
    h = open(path, 'rb').read(127)
    a, b, c, d = struct.unpack('<iiii', h[102:118])
    return [round(a / 1e7, 4), round(b / 1e7, 4), round(c / 1e7, 4), round(d / 1e7, 4)]

cities = []
for line in open(sys.argv[1], encoding='utf-8'):
    m = re.match(r'(\d{5}) (\S+) (\d{4}) buildings (\d+) with year (\d+)', line)
    if not m: continue
    code, name, year, n, ny = m.groups()
    p = os.path.join(sys.argv[2], code + '.pmtiles')
    if not os.path.exists(p) or int(ny) < 0.2 * int(n): continue  # 築年が2割未満の都市は外す
    cities.append({'c': code, 'n': name, 'y': int(year), 'k': int(n), 'p': round(100 * int(ny) / max(int(n), 1)), 'b': bounds(p)})
cities.sort(key=lambda x: x['c'])
json.dump({'cities': cities}, open('data/plateau.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(cities), 'cities', sum(c['k'] for c in cities), 'buildings')
