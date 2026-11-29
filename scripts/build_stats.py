"""市区町村の暮らしの指標 → data/muni_stats.json

1. 空き家率: 総務省「令和5年住宅・土地統計調査」住宅及び世帯に関する基本集計 第1-2表
   （居住世帯の有無(8区分)別住宅数 − 全国、都道府県、市区町村）
   https://www.e-stat.go.jp/stat-search/file-download?statInfId=000040209842&fileKind=0
   空き家 ÷ 住宅総数。o は「賃貸・売却用及び二次的住宅を除く空き家」（使い道のない空き家）の割合。
   調査の対象は市・区と人口1万5千人以上の町村のみ。
2. 外国人住民の割合・3. 転入超過率: 総務省「住民基本台帳に基づく人口、人口動態及び世帯数」
   （令和8年1月1日現在、令和7年の人口動態、市区町村別）の 総計・外国人住民・日本人住民 の xlsx
   https://www.soumu.go.jp/main_content/000892952.xlsx（総計）
   https://www.soumu.go.jp/main_content/000892960.xlsx（外国人住民）
   https://www.soumu.go.jp/main_content/000892956.xlsx（日本人住民）
   転入超過率 = 日本人住民の (国内からの転入 − 国内への転出) ÷ 人口 × 1000（‰、1年間）。
   国外との出入りや外国人を除き、国内の引っ越しで人が集まっている町を見る。
usage: python3 scripts/build_stats.py <第1-2表.xlsx> <総計.xlsx> <外国人.xlsx> <日本人.xlsx>
"""
import json, sys
import openpyxl


def rows(path, start):
    return list(openpyxl.load_workbook(path, read_only=True).worksheets[0].iter_rows(values_only=True, min_row=start))


def main(hs, tot, fgn, jpn):
    muni_codes = set(json.load(open('data/muni.json')))
    out = {}
    # 空き家
    v = {'year': '2023年10月', 'nation': None, 'pref': {}, 'muni': {}}
    for r in rows(hs, 10):
        if not r[1] or r[2] in (None, '-'): continue
        code, name = str(r[1]).split('_', 1)
        total, akiya, other = r[2], r[8], r[9]
        if not isinstance(total, (int, float)) or total <= 0: continue
        rec = {'v': round(100 * akiya / total, 1), 'o': round(100 * other / total, 1), 'n': int(akiya)}
        if code == '00000': v['nation'] = rec['v']; v['no'] = rec['o']
        elif code.endswith('000'): v['pref'][name] = rec['v']
        else: v['muni'][code] = rec
    out['vacant'] = v
    # 住民基本台帳
    def juki(path):
        d = {}
        for r in rows(path, 7):
            if not r[0] or r[0] == '-': continue
            d[str(r[0])[:5]] = r
        return d
    T, F, J = juki(tot), juki(fgn), juki(jpn)
    nat_t = sum(r[5] for k, r in T.items() if k.endswith('000') and k != '00000')
    nat_f = sum(r[5] for k, r in F.items() if k.endswith('000'))
    fo = {'year': '2026年1月1日', 'nation': round(100 * nat_f / nat_t, 2), 'pref': {}, 'muni': {}}
    mg = {'year': '2025年', 'pref': {}, 'muni': {}}
    for k, t in T.items():
        f, j = F.get(k), J.get(k)
        if not t[5]: continue
        share = round(100 * (f[5] if f else 0) / t[5], 2)
        rate = round(1000 * (j[9] - j[17]) / j[5], 1) if j and j[5] else None
        if k.endswith('000'):
            fo['pref'][t[1]] = share
            if rate is not None: mg['pref'][t[1]] = rate
            continue
        fo['muni'][k] = {'v': share, 'n': f[5] if f else 0, 'c': round(f[24], 1) if f and isinstance(f[24], (int, float)) else None}
        if rate is not None: mg['muni'][k] = {'v': rate, 'n': j[9] - j[17], 'i': j[9], 'x': j[17]}
    out['foreign'] = fo; out['migr'] = mg
    # 2020年の区割りで、今のデータにない区（浜松市の旧区など）は市全体の値を使う
    for key in ('vacant', 'foreign', 'migr'):
        m = out[key]['muni']
        for c in muni_codes - set(m):
            for cand in (c[:4] + '0', c[:3] + '00'):
                if cand in m and cand != c:
                    m[c] = dict(m[cand], w=1); break
    for key in out: print(key, len(out[key]['muni']), 'nation', out[key].get('nation'))
    json.dump(out, open('data/muni_stats.json', 'w'), ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    main(*sys.argv[1:5])
