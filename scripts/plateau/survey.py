import sys, json, re, collections
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.'); import rzip
d = json.load(open(sys.argv[1]))
best = {}
for x in d['citygml']:
    if x['city_code'] not in best or x['year'] > best[x['city_code']]['year']: best[x['city_code']] = x
cities = list(best.values())
def one(c):
    try:
        L = rzip.listing(c['url'])
        b = [e for e in L if '/bldg/' in e['name'] and e['name'].endswith('.gml')]
        if not b: return c['city_code'], c['city'], 0, 0, 0, 0, 0
        b2 = sorted(b, key=lambda e: e['usz'])
        samp = [b2[len(b2) // 2], b2[-1] if b2[-1]['csz'] < 30e6 else b2[3 * len(b2) // 4]]
        nb = ny = 0
        for e in samp:
            x = rzip.member(c['url'], e).decode('utf-8', 'replace')
            nb += x.count('<bldg:Building ')
            ys = [int(v) for v in re.findall(r'<bldg:yearOfConstruction>(\d+)', x)]
            ny += sum(1 for v in ys if 1850 <= v <= 2030)
        return c['city_code'], c['city'], len(b), round(sum(e['csz'] for e in b) / 1e6), nb, ny, c['year']
    except Exception as ex:
        return c['city_code'], c['city'], -1, str(ex)[:60], 0, 0, 0
with ThreadPoolExecutor(8) as ex:
    res = list(ex.map(one, cities))
json.dump(res, open('survey.json', 'w'), ensure_ascii=False)
good = [r for r in res if r[4] and r[5] / r[4] > 0.3]
print('cities', len(res), 'errors', sum(1 for r in res if r[2] == -1), 'with year>30%', len(good))
for r in sorted(good, key=lambda r: r[0]): print(r)
