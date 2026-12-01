"""世帯数とひとり暮らし高齢者の将来（独自試算） → data/solo.json

2020年: 総務省「令和2年国勢調査」人口等基本集計 第12-3表（世帯主の男女，世帯主の年齢，世帯の家族類型別一般世帯数
        －全国，都道府県，市区町村、都道府県別の分割版 e-Stat statInfId 000032151903〜000032151949）
        の一般世帯数と「65歳以上の単独世帯」。

将来（2025〜2050年、独自試算）:
  世帯数(t) = 2020年の一般世帯数 × 人口の伸び ÷ 1世帯あたり人数の伸び
     （1世帯あたり人数は scripts/build_vacant_future.py と同じ: 社人研 2024年推計の全国値に、
       住民基本台帳 2016→2026年の都道府県ごとの下がり方の差をかけたもの）
  ひとり暮らし高齢者(t) = 2020年の65歳以上の単独世帯 × 65歳以上人口の伸び × 全国の「独居の割合」の伸び
     全国の独居の割合 = 社人研「日本の世帯数の将来推計（全国推計・2024年推計）」の65歳以上の単独世帯数
       （2020年 737.8万、2035年 960.4万、2050年 1,083.9万。間は直線補間）÷ 65歳以上人口（data/muni.json の合計）
  人口・65歳以上人口は data/muni.json（国勢調査と将来推計人口メッシュ）。
usage: python3 scripts/build_solo.py <第12-3表の47ファイルのフォルダ> <住基2016 16-03.xls> <住基2026 都道府県 総計.xlsx>
"""
import glob, json, sys
import openpyxl
sys.path.insert(0, 'scripts')
from build_vacant_future import hs_nat, pref_hs_factor

YEARS = [2020, 2025, 2030, 2035, 2040, 2045, 2050]
SOLO_NAT = {2020: 7378000, 2035: 9604000, 2050: 10839000}


def solo_nat(t):
    ks = sorted(SOLO_NAT)
    for a, b in zip(ks, ks[1:]):
        if t <= b: return SOLO_NAT[a] + (SOLO_NAT[b] - SOLO_NAT[a]) * (t - a) / (b - a)
    return SOLO_NAT[ks[-1]]


def census(folder):
    out = {}
    for p in sorted(glob.glob(f'{folder}/*.xlsx')):
        for r in openpyxl.load_workbook(p, read_only=True).worksheets[0].iter_rows(values_only=True, min_row=9):
            if r[3] != '0_総数' or r[4] != '00_総数' or not r[2]: continue
            code = str(r[2]).split('_')[0]
            n = lambda x: x if isinstance(x, (int, float)) else 0
            out[code] = (n(r[5]), n(r[28]))
    return out


def main(folder, j16, j26):
    muni = json.load(open('data/muni.json'))
    cen = census(folder)
    fac = pref_hs_factor(j16, j26)
    p65 = lambda m, y: (m.get(f'p{y}') or 0) * (m.get(f'r{y}') or 0) / 100
    nat65 = {y: sum(p65(m, y) for m in muni.values()) for y in YEARS}
    rate = {y: solo_nat(y) / nat65[y] for y in YEARS}

    def proj(H, E, pop, old, f):
        hh = [round(H * (pop[y] / pop[2020]) / (hs_nat(y) / hs_nat(2020)) ** f) for y in YEARS]
        so = [round(E * (old[y] / old[2020]) * rate[y] / rate[2020]) if old[2020] else 0 for y in YEARS]
        return {'h': hh, 'e': so, 'v': [round(100 * e / h, 1) if h else None for e, h in zip(so, hh)]}

    out = {'years': YEARS, 'muni': {}, 'pref': {}}
    def popof(codes):
        return ({y: sum(muni[c].get(f'p{y}') or 0 for c in codes) for y in YEARS},
                {y: sum(p65(muni[c], y) for c in codes) for y in YEARS})
    pop, old = popof(list(muni))
    natc = [sum(v[i] for k, v in cen.items() if k.endswith('000')) for i in (0, 1)]
    out['nation'] = proj(*natc, pop, old, 1.0)
    prefs = {}
    for c, m in muni.items(): prefs.setdefault(m['pref'], c[:2])
    for pname, pc in prefs.items():
        if pc + '000' in cen:
            out['pref'][pname] = proj(*cen[pc + '000'], *popof([c for c in muni if c[:2] == pc]), fac.get(pname, 1.0))
    for c, m in muni.items():
        if c in cen and m.get('p2020'):
            pop, old = popof([c])
            out['muni'][c] = proj(*cen[c], pop, old, fac.get(m['pref'], 1.0))
    print('muni', len(out['muni']), '/', len(muni), 'nation', out['nation']['v'], out['nation']['h'][-1], out['nation']['e'][-1])
    print('missing', sorted(set(muni) - set(out['muni']))[:20])
    json.dump(out, open('data/solo.json', 'w'), ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    main(*sys.argv[1:4])
