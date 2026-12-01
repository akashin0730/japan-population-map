"""空き家率の将来（独自試算） → data/vacant_future.json

考え方（公式の予測ではなく、いまの傾向が続いたときの目安）:
  空き家率(t) = 1 − 人が住む住宅(t) ÷ 住宅の数(t) − 一時現在者のみ・建築中の割合（2023年のまま）
  人が住む住宅(t) = 2023年の「居住世帯あり」× 世帯数の伸び
    世帯数の伸び = 人口の伸び（data/muni.json の将来推計人口）÷ 1世帯あたり人数の伸び
    1世帯あたり人数: 全国は社人研「日本の世帯数の将来推計（2024年推計）」の 2.21人(2020) → 1.99人(2033) → 1.92人(2050)。
    都道府県ごとの下がり方の差は、住民基本台帳の 2016→2026年の1世帯あたり人数の下がり方（全国比）で付ける。
  住宅の数(t) = 2023年の住宅総数 + 年あたりの純増 ×（t − 2023）
    年あたりの純増 = 2018→2023年の増え方（市区町村の値と都道府県の率の半々。標本調査のぶれを抑えるため）
  使い道の決まっていない空き家の割合(t) = 空き家率(t) − 賃貸・売却用・二次的住宅の割合（2023年のまま）

元データ:
  総務省「平成30年住宅・土地統計調査」第1-2表（e-Stat statInfId 000031865669）
  総務省「令和5年住宅・土地統計調査」第1-2表（e-Stat statInfId 000040209842）
  総務省「住民基本台帳に基づく人口、人口動態及び世帯数」2016年・2026年（都道府県別の人口・世帯数）
usage: python3 scripts/build_vacant_future.py <H30第1-2表.xlsx> <R5第1-2表.xlsx> <住基2016 16-03.xls> <住基2026 都道府県 総計.xlsx>
"""
import json, math, sys
import openpyxl, xlrd

YEARS = [2030, 2035, 2040, 2045, 2050]
# 社人研 2024年推計 全国の平均世帯人員: 2020年 2.21人、2033年に2人を割り込み 1.99人、2050年 1.92人。
# 2030年は同推計の一般世帯数 5,773万（ピーク）と将来推計人口から逆算した約2.04人。間は対数で直線補間。
HS = [(2020, 2.21), (2030, 2.04), (2033, 1.99), (2050, 1.92)]


def hs_nat(t):
    for (a, x), (b, y) in zip(HS, HS[1:]):
        if t <= b: return math.exp(math.log(x) + (math.log(y) - math.log(x)) * (t - a) / (b - a))
    return HS[-1][1]


def survey(path, start, col):
    """{code: (name, 総数, 居住世帯あり, 一時現在者, 空き家, その他空き家, 建築中)}"""
    out = {}
    for r in openpyxl.load_workbook(path, read_only=True).worksheets[0].iter_rows(values_only=True, min_row=start):
        cell = r[col]
        if not cell or '_' not in str(cell): continue
        code, name = str(cell).split('_', 1)
        v = r[col + 1:col + 13]
        if not isinstance(v[0], (int, float)) or v[0] <= 0: continue
        n = lambda x: x if isinstance(x, (int, float)) else 0
        if col == 5:  # H30: 総数,あり,なし同居,あり同居,なし,一時,空き家,二次,賃貸,売却,その他,建築中
            out[code] = (name, v[0], v[1], n(v[5]), n(v[6]), n(v[10]), n(v[11]))
        else:  # R5: 総数,あり,..,なし,一時,空き家,その他,賃貸,売却,二次,建築中
            out[code] = (name, v[0], v[1], n(v[5]), n(v[6]), n(v[7]), n(v[11]))
    return out


def pref_hs_factor(j16, j26):
    """都道府県ごとの1世帯あたり人数の下がり方 ÷ 全国の下がり方（住基 2016→2026）"""
    a = {}
    b = xlrd.open_workbook(j16).sheet_by_index(0)
    for i in range(4, b.nrows):
        r = b.row_values(i)
        if r[2] == '' and r[6]: a[r[1].rstrip('*')] = r[5] / r[6]
    c = {}
    for r in openpyxl.load_workbook(j26, read_only=True).worksheets[0].iter_rows(values_only=True, min_row=7):
        if r[1] and r[5]: c[r[1]] = r[4] / r[5]
    nat = math.log(c['合計'] / a['合計'])
    return {k: math.log(c[k] / a[k]) / nat for k in c if k in a and k != '合計'}


def main(h30, r5, j16, j26):
    muni = json.load(open('data/muni.json'))
    s18, s23 = survey(h30, 12, 5), survey(r5, 10, 1)
    fac = pref_hs_factor(j16, j26)
    pref_code = {c[:2]: v[0] for c, v in s23.items() if c.endswith('000') and c != '00000'}
    # 都道府県の住宅の年あたり増加率（2018→2023）
    pg = {c[:2]: (s23[c][1] / s18[c][1] - 1) / 5 for c in s23 if c.endswith('000') and c in s18}

    def project(rec23, rec18, pop, f, g_pref):
        _, S, O, T, V, Oth, B = rec23
        if rec18:
            g_muni = (S - rec18[1]) / 5
            dS = 0.5 * g_muni + 0.5 * S * g_pref
        else:
            dS = S * g_pref
        p23 = pop[2020] + 0.6 * (pop[2025] - pop[2020])
        fixed = (T + B) / S                  # 一時現在者・建築中の割合はそのまま
        rent = (V - Oth) / S                 # 賃貸・売却用・二次的住宅の割合はそのまま
        y, yo = [], []
        for t in YEARS:
            hh = (pop[t] / p23) / (hs_nat(t) / hs_nat(2023)) ** f
            occ = O * hh
            st = max(S + dS * (t - 2023), occ / 0.98)
            v = max(0.5, 100 * (1 - occ / st - fixed))
            y.append(round(v, 1)); yo.append(round(max(0, v - 100 * rent), 1))
        return y, yo

    out = {'base': '2023年10月', 'years': YEARS, 'pref': {}, 'muni': {}}
    # 全国・都道府県は人口を市区町村から合計
    def popsum(codes):
        return {t: sum(muni[c].get('p%d' % t) or 0 for c in codes) for t in (2020, 2025, *YEARS)}
    allc = list(muni)
    nat = project(s23['00000'], s18['00000'], popsum(allc), 1.0, (s23['00000'][1] / s18['00000'][1] - 1) / 5)
    out['nation'] = nat[0]; out['nationO'] = nat[1]
    for pc, pname in pref_code.items():
        codes = [c for c in allc if c[:2] == pc]
        k = pc + '000'
        out['pref'][pname] = project(s23[k], s18.get(k), popsum(codes), fac.get(pname, 1.0), pg[pc])[0]
    miss = 0
    for c, rec in s23.items():
        targets = [c] if c in muni else []
        if not targets: miss += 1; continue
        m = muni[c]
        pop = {t: m.get('p%d' % t) for t in (2020, 2025, *YEARS)}
        if not all(pop.values()): continue
        y, yo = project(rec, s18.get(c), pop, fac.get(m['pref'], 1.0), pg[c[:2]])
        out['muni'][c] = {'y': y, 'o': yo}
    # 2020年の区割りで、調査にない区（浜松市の旧区など）は市全体の値を使う
    for c in set(muni) - set(out['muni']):
        for cand in (c[:4] + '0', c[:3] + '00'):
            if cand in s23 and cand != c and cand not in muni:
                codes = [x for x in muni if x[:3] == c[:3]]
                y, yo = project(s23[cand], s18.get(cand), popsum(codes), fac.get(muni[c]['pref'], 1.0), pg[c[:2]])
                out['muni'][c] = {'y': y, 'o': yo, 'w': 1}
                break
    print('muni', len(out['muni']), 'not on map', miss, 'nation', out['nation'], out['nationO'])
    json.dump(out, open('data/vacant_future.json', 'w'), ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    main(*sys.argv[1:5])
