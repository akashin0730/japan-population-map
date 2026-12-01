"""働き手（15〜64歳）の将来 → data/workers.json

国土数値情報「将来推計人口メッシュ（令和6年国政局推計）」の 15〜64歳（PTB）と総人口（PTN）を
SHICODE（2020年の市区町村）で集計し、2025〜2070年の
  c: 2025年からの15〜64歳の人数の増減率（%）
  s: 15〜64歳の割合（%）
を出す。社人研「日本の地域別将来推計人口（令和5年推計）」がもとの推計値。
福島県の 07999（双葉郡など13町村のまとまり）はまとまりの値を各町村に使う。
usage: python3 scripts/build_workers.py <1km SHPを展開したフォルダ>
"""
import collections, glob, json, sys
import shapefile

YEARS = list(range(2025, 2071, 5))


def main(shpdir):
    muni = json.load(open('data/muni.json'))
    agg = collections.defaultdict(collections.Counter)
    for p in glob.glob(f'{shpdir}/**/*.shp', recursive=True):
        r = shapefile.Reader(p)
        idx = {f[0]: i for i, f in enumerate(r.fields[1:])}
        for rec in r.iterRecords():
            s = str(rec[idx['SHICODE']]).split('_')[0]
            for y in YEARS:
                agg[s][f'b{y}'] += rec[idx[f'PTB_{y}']] or 0
                agg[s][f'n{y}'] += rec[idx[f'PTN_{y}']] or 0

    def series(c):
        b0 = c['b2025']
        if b0 <= 0: return None
        return {'c': [round(100 * (c[f'b{y}'] / b0 - 1), 1) for y in YEARS],
                's': [round(100 * c[f'b{y}'] / c[f'n{y}'], 1) if c[f'n{y}'] else None for y in YEARS],
                'b': [round(c[f'b{y}']) for y in YEARS]}

    out = {'years': YEARS, 'muni': {}, 'pref': {}}
    out['nation'] = series(sum(agg.values(), collections.Counter()))
    prefs = {}
    for c, m in muni.items(): prefs.setdefault(m['pref'], c[:2])
    for pname, pc in prefs.items():
        out['pref'][pname] = series(sum((v for s, v in agg.items() if s[:2] == pc), collections.Counter()))
    for c in muni:
        if c in agg:
            s = series(agg[c])
            if s: out['muni'][c] = s
    for s, cnt in agg.items():  # 07999
        if s in muni or s[2:] != '999': continue
        ser = series(cnt)
        for c in muni:
            if c[:2] == s[:2] and c not in agg:
                out['muni'][c] = dict(ser, g=1)
    i = YEARS.index(2050)
    print('muni', len(out['muni']), '/', len(muni), 'nation 2050', out['nation']['c'][i], out['nation']['s'][i])
    json.dump(out, open('data/workers.json', 'w'), ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    main(sys.argv[1])
