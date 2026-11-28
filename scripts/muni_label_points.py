"""国土地理院ベクトルタイル（地理院地図Vector）の市区町村名の注記（annoCtg 110〜140）の位置を全国分集める。
データセンターなど、市区町村までしかわからない施設に目安の位置を付けるのに使う。
usage: python3 scripts/muni_label_points.py  → scripts/muni_label_points.json {名前: [[lon, lat], ...]}"""
import importlib.util, json, os
from concurrent.futures import ThreadPoolExecutor

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('g', os.path.join(here, 'gsi_labels.py'))
g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
g.WANT = {'110', '120', '130', '140'}


def main():
    z8 = [(x, y) for x in range(214, 238) for y in range(92, 118)]
    with ThreadPoolExecutor(16) as ex:
        ok = [t for t, b in zip(z8, ex.map(lambda t: g.get(8, *t), z8)) if b]
    kids = [(x * 8 + i, y * 8 + j) for x, y in ok for i in range(8) for j in range(8)]
    res = {}
    with ThreadPoolExecutor(24) as ex:
        for (x, y), b in zip(kids, ex.map(lambda t: g.get(11, *t), kids)):
            if not b: continue
            for c, lon, lat, n in g.labels(b, 11, x, y):
                if c == '110' and [lon, lat] not in res.setdefault(n, []):
                    res[n].append([lon, lat])
    json.dump(res, open(os.path.join(here, 'muni_label_points.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    print(len(res))


if __name__ == '__main__':
    main()
