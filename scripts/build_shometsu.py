"""若い女性（20〜39歳）の減り方（独自試算） → data/shometsu.json

人口戦略会議「地方自治体『持続可能性』分析レポート」（2024年）が使った考え方
（2020→2050年に20〜39歳の女性が半分以下になる自治体を「消滅可能性自治体」とする）を、
公開データで計算し直した目安。同会議の公式の分類ではない。

  F(2020) = 住民基本台帳（2020年1月1日）の20〜39歳の女性
  F(2025) = 住民基本台帳（2025年1月1日）の20〜39歳の女性
  F(t)    = F(2025) × 国土数値情報「将来推計人口メッシュ（R6）」の20〜39歳人口の t/2025 の比
            （メッシュ推計に男女別がないため、2025年以降は女性も男女計と同じ割合で増減すると仮定）
  減少率(t) = 1 − F(t) ÷ F(2020)

メッシュ推計は SHICODE（2020年の市区町村）で集計。福島県の 07999（双葉郡など13町村のまとまり）は
そのまとまりの値を各町村に使う。
usage: python3 scripts/build_shometsu.py <1km SHPを展開したフォルダ> <住基2020 20-04.xls> <住基2025 25-04.xlsx>
"""
import collections, glob, json, sys
import openpyxl, shapefile, xlrd

YEARS = [2030, 2035, 2040, 2045, 2050, 2055, 2060, 2065, 2070]
AGES = ['PT05', 'PT06', 'PT07', 'PT08']  # 20〜24, 25〜29, 30〜34, 35〜39歳


def juki_female(path):
    """{5桁コード: 20〜39歳の女性}、都道府県は名前で"""
    if path.endswith('.xls'):
        b = xlrd.open_workbook(path).sheet_by_index(0)
        rows = (b.row_values(i) for i in range(b.nrows))
    else:
        rows = openpyxl.load_workbook(path, read_only=True).worksheets[0].iter_rows(values_only=True)
    out, pref = {}, {}
    for r in rows:
        if len(r) < 13 or r[3] != '女': continue
        v = sum(x for x in r[9:13] if isinstance(x, (int, float)))
        code = str(r[0] or '').strip()
        if r[1] == '合計': out['00000'] = v
        elif r[2] in ('', '-', None): pref[str(r[1]).rstrip('*')] = v
        elif len(code) >= 5: out[code[:5]] = v
    return out, pref


def main(shpdir, j20, j25):
    muni = json.load(open('data/muni.json'))
    agg = collections.defaultdict(collections.Counter)
    for p in glob.glob(f'{shpdir}/**/*.shp', recursive=True):
        r = shapefile.Reader(p)
        names = [f[0] for f in r.fields[1:]]
        idx = {n: i for i, n in enumerate(names)}
        for rec in r.iterRecords():
            s = str(rec[idx['SHICODE']]).split('_')[0]
            for y in (2025, *YEARS):
                agg[s][y] += sum(rec[idx[f'{a}_{y}']] or 0 for a in AGES)
    f20, p20 = juki_female(j20)
    f25, p25 = juki_female(j25)

    def series(a20, a25, mesh):
        if not a20 or not mesh[2025]: return None
        return [round(100 * (1 - a25 * mesh[y] / mesh[2025] / a20), 1) for y in YEARS]

    out = {'years': YEARS, 'muni': {}, 'pref': {}}
    nat = sum(agg.values(), collections.Counter())
    out['nation'] = series(f20['00000'], f25['00000'], nat)
    for pname in p20:
        pc = next((m['code'][:2] for m in muni.values() if m['pref'] == pname), None)
        if not pc or pname not in p25: continue
        mesh = sum((c for s, c in agg.items() if s[:2] == pc), collections.Counter())
        out['pref'][pname] = series(p20[pname], p25[pname], mesh)
    group = collections.defaultdict(list)  # 07999 など、メッシュにないコード
    for c, m in muni.items():
        if c in agg and c in f20 and c in f25:
            s = series(f20[c], f25[c], agg[c])
            if s: out['muni'][c] = {'y': s, 'f': int(f20[c])}
        else:
            group[c[:2]].append(c)
    for s, cnt in agg.items():  # まとまりのコード（07999）: メンバーの合計で計算
        if s in muni or s[2:] != '999': continue
        mem = [c for c in group[s[:2]] if c in f20 and c in f25]
        a20, a25 = sum(f20[c] for c in mem), sum(f25[c] for c in mem)
        ser = series(a20, a25, cnt)
        for c in mem:
            out['muni'][c] = {'y': ser, 'f': int(f20[c]), 'g': 1}
    # 2020年の区割りで住基にない区（浜松市の旧区など）は市全体の値
    for c in set(muni) - set(out['muni']):
        city = c[:4] + '0'
        if city in f20 and city in f25:
            mesh = sum((agg[x] for x in muni if x[:4] == c[:4] and x in agg), collections.Counter())
            ser = series(f20[city], f25[city], mesh)
            if ser: out['muni'][c] = {'y': ser, 'f': int(f20[city]), 'w': 1}
    i50 = YEARS.index(2050)
    n = sum(1 for v in out['muni'].values() if v['y'][i50] >= 50)
    print('muni', len(out['muni']), '/', len(muni), 'nation 2050', out['nation'][i50], '>=50%:', n)
    json.dump(out, open('data/shometsu.json', 'w'), ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    main(*sys.argv[1:4])
