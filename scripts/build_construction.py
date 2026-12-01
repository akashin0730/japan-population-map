"""建築着工統計（国土交通省）の市区町村別・用途別の着工床面積 → data/construction.json

出典: 国土交通省「建築着工統計調査」建築物着工統計 年次 第7表-2
  市区町村別、用途別（大分類）／建築物の数、床面積（2015〜2018年は工事費予定額も）
  e-Stat https://www.e-stat.go.jp/stat-search/files?toukei=00600120&tstat=000001016965
  ダウンロード: https://www.e-stat.go.jp/stat-search/file-download?statInfId=<ID>&fileKind=0
  利用規約: 政府標準利用規約（第2.0版）準拠、CC BY 4.0 互換・商用可。出典の記載が必要。

用途のまとめ方（大分類のアルファベット）
  all 全建築物 / home 住宅 = A居住専用住宅 + B居住専用準住宅 + C居住産業併用建築物 /
  factory F製造業 / logi I運輸業（倉庫・物流施設など）/ shop J卸売・小売 /
  it H情報通信業（データセンターなど）/ hotel M宿泊・飲食 / care O医療・福祉
地図の値:
  v = 直近3年（2023〜2025年）の平均着工床面積 ÷ 2025年の人口（㎡/人・年）
  c = 直近3年の平均 ÷ 10年前の3年（2015〜2017年）の平均 − 1（%）
2020年の行政区域（data/muni.json）に合わせる。区割りが変わった政令市（浜松市など）は
市全体の値を2020年の人口で区に割り振る（w=1）。
statInfId（年次 第7表-2）: 2015 000031872472, 2016 000031529570, 2017 000031670129, 2018 000031794404,
  2019 000031909203, 2020 000032048038, 2021 000032166778, 2022 000040014551, 2023 000040140083,
  2024 000040247010, 2025 000040405892
usage: python3 scripts/build_construction.py <dir with b72_<year>.xls>
"""
import glob, json, os, re, sys
import xlrd

GROUPS = {
    'all': ['全建築物計'],
    'home': ['Ａ居住専用住宅', 'Ｂ居住専用準住宅', 'Ｃ居住産業併用建築物'],
    'factory': ['Ｆ製造業用建築物'],
    'logi': ['Ｉ運輸業用建築物'],
    'shop': ['J卸売業，小売業用建築物'],
    'it': ['Ｈ情報通信業用建築物'],
    'hotel': ['Ｍ宿泊業，飲食サービス業用建築物'],
    'care': ['Ｏ医療，福祉用建築物'],
}
# 2015年以降に市制施行などでコードが変わった町（旧コード → 2020年のコード）
ALIAS = {'04423': '04216', '40305': '40231'}


def norm(s):
    return re.sub(r'\s+', '', str(s).replace('　', ''))


def read_year(path):
    sh = xlrd.open_workbook(path).sheet_by_index(0)
    cats, cur = [], ''
    for c in sh.row_values(4):
        if norm(c): cur = norm(c)
        cats.append(cur)
    meas = [norm(c) for c in sh.row_values(5)]
    col = {}
    for i, (c, m) in enumerate(zip(cats, meas)):
        if m.startswith('床面積'): col.setdefault(c, {})['f'] = i
        elif m.startswith('建築物の数'): col.setdefault(c, {})['n'] = i
    for g, names in GROUPS.items():
        for n in names:
            assert norm(n) in col, (path, n, list(col))
    out = {}
    for r in range(6, sh.nrows):
        row = sh.row_values(r)
        m = re.match(r'(\d{5})', norm(row[1]))
        if not m: continue
        code = ALIAS.get(m.group(1), m.group(1))
        num = lambda i: float(row[i]) if isinstance(row[i], float) else 0.0
        out[code] = {g: (sum(num(col[norm(n)]['f']) for n in names), sum(num(col[norm(n)]['n']) for n in names)) for g, names in GROUPS.items()}
    return out


def main(src):
    muni = json.load(open('data/muni.json'))
    files = sorted(glob.glob(os.path.join(src, 'b72_*.xls')))
    years = [int(re.search(r'(\d{4})', os.path.basename(f)).group(1)) for f in files]
    data = {y: read_year(f) for y, f in zip(years, files)}
    res = {c: {g: [None] * len(years) for g in GROUPS} for c in muni}
    cnt = {c: {} for c in muni}
    for yi, y in enumerate(years):
        d = data[y]
        missing = [c for c in muni if c not in d]
        # 区割りが変わった市: 市全体の値を区の人口で割り振る
        parents = {}
        for c in missing:
            for cand in (c[:4] + '0', c[:3] + '00'):
                if cand in d and cand != c:
                    parents.setdefault(cand, []).append(c); break
        for c in muni:
            if c in d:
                for g in GROUPS:
                    res[c][g][yi] = round(d[c][g][0])
                if y == years[-1]: cnt[c] = {g: int(d[c][g][1]) for g in GROUPS}
        for p, kids in parents.items():
            # 子のうちデータがある区も含めた、その市の2020年の区全体
            pop = sum(muni[k].get('p2020') or 0 for k in kids)
            for k in kids:
                share = (muni[k].get('p2020') or 0) / pop if pop else 0
                for g in GROUPS:
                    res[k][g][yi] = round(d[p][g][0] * share)
                res[k].setdefault('w', 1)
        lost = [c for c in missing if not any(c in v for v in parents.values())]
        # 表に行がない町村は、その年の着工がなかったもの（小さな村や離島）として 0 にする
        for c in lost:
            if muni[c].get('p2020'):
                for g in GROUPS: res[c][g][yi] = 0
                if y == years[-1]: cnt[c] = {g: 0 for g in GROUPS}
        extra = [c for c in d if c not in muni and c not in parents and not c.endswith('00')]
        print(y, 'rows', len(d), 'missing', lost[:10], 'unused', extra[:12])
    last3 = [years.index(y) for y in years[-3:]]
    first3 = [years.index(y) for y in years[:3]]
    out = {'years': years, 'avg': f'{years[-3]}〜{years[-1]}年', 'base': f'{years[0]}〜{years[2]}年', 'muni': {}, 'pref': {}, 'nation': {}}

    def avg(a, idx):
        v = [a[i] for i in idx if a[i] is not None]
        return sum(v) / len(v) if len(v) == len(idx) else None

    for c, m in muni.items():
        r = res[c]
        pop = m.get('p2025') or m.get('p2020')
        o = {'s': {g: r[g] for g in GROUPS}, 'n': cnt[c]}
        if r.get('w'): o['w'] = 1
        for key, fn in (('v', lambda a: (avg(a, last3) / pop) if pop and avg(a, last3) is not None else None),
                        ('c', lambda a: (100 * (avg(a, last3) / avg(a, first3) - 1)) if avg(a, first3) and avg(a, last3) is not None else None)):
            o[key] = {}
            for g in GROUPS:
                x = fn(r[g])
                if x is not None: o[key][g] = round(x, 3 if key == 'v' else 0)
        out['muni'][c] = o
    # 都道府県・全国（2020年の区域の合計）
    def agg(codes):
        pop = sum((muni[c].get('p2025') or 0) for c in codes)
        v, ch = {}, {}
        for g in GROUPS:
            s = [sum(res[c][g][i] or 0 for c in codes) for i in range(len(years))]
            v[g] = round(avg(s, last3) / pop, 3)
            ch[g] = round(100 * (avg(s, last3) / avg(s, first3) - 1)) if avg(s, first3) else None
        return {'v': v, 'c': ch}
    prefs = {}
    for c, m in muni.items(): prefs.setdefault(m['pref'], []).append(c)
    out['pref'] = {p: agg(cs) for p, cs in prefs.items()}
    out['nation'] = agg(list(muni))
    print('nation', out['nation'])
    json.dump(out, open('data/construction.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    # 色の区切りの参考: 人口千人以上の市区町村の分位
    for g in GROUPS:
        vs = sorted(o['v'][g] for c, o in out['muni'].items() if g in o['v'] and (muni[c].get('p2025') or 0) >= 1000)
        print(g, [round(vs[int(len(vs) * q)], 3) for q in (0.1, 0.25, 0.5, 0.75, 0.9, 0.97)])


if __name__ == '__main__':
    main(sys.argv[1])
