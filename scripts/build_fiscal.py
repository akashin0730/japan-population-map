"""総務省「主要財政指標一覧」から data/fiscal.json を作る。

使い方: python3 scripts/build_fiscal.py <年度ごとの全市町村ファイルのフォルダ> <全都道府県.xlsx>
  フォルダには 2010.xls 〜 2024.xlsx のように「西暦年度.拡張子」で置く（最新年度の値を色分けに使う）。
  .xls を読むには xlrd が必要。
政令市の区は市の値を使う（区ごとの財政指標はないため）。2010年度のファイルは団体コードがないので名前で照合する。
"""
import glob, json, os, sys
import openpyxl

src, pref_x = sys.argv[1], sys.argv[2]
t = json.load(open('data/muni.json'))

def rows_of(f):
    if f.endswith('.xls'):
        import xlrd
        sh = xlrd.open_workbook(f).sheet_by_index(0)
        rows = [sh.row_values(i) for i in range(sh.nrows)]
    else:
        rows = list(openpyxl.load_workbook(f, read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True))
    head = [str(c) for c in rows[1]]
    out = []
    for r in rows[2:]:
        d = dict(zip(head, r))
        if not d.get('団体名') or not isinstance(d.get('財政力指数'), (int, float)):
            continue
        code = str(d.get('団体コード') or '')[:5]
        out.append((code, d['都道府県名'], d['団体名'], d))
    return out

def num(v):
    return round(v, 2) if isinstance(v, (int, float)) else None

years = sorted(int(os.path.basename(f).split('.')[0]) for f in glob.glob(os.path.join(src, '*.xls*')))
tables = {}
for y in years:
    f = glob.glob(os.path.join(src, f'{y}.xls*'))[0]
    rs = rows_of(f)
    tables[y] = ({c: d for c, _, _, d in rs if c}, {(p, n): d for _, p, n, d in rs})

def find(y, code, pref, name):
    by_code, by_name = tables[y]
    d = by_code.get(code) or by_name.get((pref, name))
    ward = False
    if d is None and '市' in name and name.endswith('区'):
        d, ward = by_name.get((pref, name[:name.index('市') + 1])), True
    return d, ward

latest = years[-1]
out = {}
for k, v in t.items():
    d, ward = find(latest, k, v['pref'], v['name'])
    if d is None:
        continue
    hist = []
    for y in years:
        dy, _ = find(y, k, v['pref'], v['name'])
        hist.append(num(dy['財政力指数']) if dy else None)
    # f: 財政力指数, k: 経常収支比率, s: 将来負担比率, w: 区なら市の値, h: 年度ごとの財政力指数
    out[k] = {'f': num(d['財政力指数']), 'k': num(d.get('経常収支比率')), 's': num(d.get('将来負担比率')), 'w': 1 if ward else 0, 'h': hist}

# ---- 将来の目安（独自試算）
# 財政力指数 = 基準財政収入額 / 基準財政需要額 を、将来推計人口から次の仮定で伸ばす。
#   収入は「65歳未満の人口」に比例する（税を主に納める世代）
#   需要は FIXED 分が人口に関係なく固定、残りが総人口に比例する
#   起点は最新年度の指数と2025年の推計人口
FIXED = 0.3
EST_YEARS = list(range(2030, 2071, 5))
for k, o in out.items():
    v = t[k]
    n0, r0 = v.get('p2025') or 0, v.get('r2025')
    if not n0 or r0 is None or o['f'] is None:
        continue
    est = []
    for y in EST_YEARS:
        n, r = v.get(f'p{y}') or 0, v.get(f'r{y}')
        if r is None:
            est.append(None); continue
        rev = (n * (1 - r / 100)) / (n0 * (1 - r0 / 100))
        dem = FIXED + (1 - FIXED) * n / n0
        est.append(round(o['f'] * rev / dem, 2))
    o['e'] = est

pref = {}
for r in openpyxl.load_workbook(pref_x, read_only=True, data_only=True).worksheets[0].iter_rows(min_row=3, values_only=True):
    if r[0] and r[0] != '都道府県平均' and isinstance(r[1], (int, float)):
        pref[r[0]] = round(r[1], 2)

json.dump({'latest': latest, 'years': years, 'estYears': EST_YEARS, 'fixed': FIXED, 'muni': out, 'pref': pref},
          open('data/fiscal.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(out), 'municipalities,', len(pref), 'prefectures, years', years[0], '-', years[-1])
