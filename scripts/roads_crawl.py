"""国土交通省「令和3年度 一般交通量調査結果WEBマップ」の GeoJSON タイル（ズーム12）を保存する（scripts/build_roads.py の入力）。

使い方: python3 -I scripts/roads_crawl.py tiles12.txt   （tiles12.txt は "x y" の行。人の住む1kmメッシュとその周りのタイル）
保存先: /tmp/crawl/<レイヤー>/<x>_<y>.json.gz（404 は .404 の空ファイル）。サーバーに負担をかけないよう16並列まで。
"""
import sys, os, gzip, urllib.request, concurrent.futures as cf, time
B = 'https://www.mlit.go.jp/road/ir/ir-data/census_visualizationR3/'
LAYERS = ['butsuryu/03DZ', 'drm10', 'drm20', 'drm31', 'drm32', 'drm40_50', 'drm60_70']
out = '/tmp/crawl'
tiles = [tuple(map(int, l.split())) for l in open(sys.argv[1])]
jobs = [(L, x, y) for L in LAYERS for x, y in tiles]
def get(j):
    L, x, y = j
    p = f"{out}/{L.replace('/', '_')}/{x}_{y}.json.gz"
    if os.path.exists(p) or os.path.exists(p + '.404'): return 0
    os.makedirs(os.path.dirname(p), exist_ok=True)
    for i in range(4):
        try:
            r = urllib.request.urlopen(B + f'{L}/12/{x}/{y}.geojson', timeout=60)
            d = r.read(); open(p, 'wb').write(gzip.compress(d)); return 1
        except urllib.error.HTTPError as e:
            if e.code == 404: open(p + '.404', 'w').close(); return 0
            time.sleep(2 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    print('FAIL', j, flush=True); return 0
n = 0
with cf.ThreadPoolExecutor(16) as ex:
    for i, r in enumerate(ex.map(get, jobs)):
        n += r
        if i % 2000 == 0: print(i, len(jobs), n, flush=True)
print('done', n, flush=True)
