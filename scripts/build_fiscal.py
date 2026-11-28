"""総務省「主要財政指標一覧」(xlsx) から data/fiscal.json を作る。

使い方: python3 scripts/build_fiscal.py 全市町村.xlsx 全都道府県.xlsx 年度ラベル
政令市の区は市の値を使う（区ごとの財政指標はないため）。
"""
import json, sys, openpyxl

muni_x, pref_x, label = sys.argv[1], sys.argv[2], sys.argv[3]
t = json.load(open('data/muni.json'))

def num(v):
    return v if isinstance(v, (int, float)) else None

rows = [r for r in openpyxl.load_workbook(muni_x, read_only=True, data_only=True).worksheets[0]
        .iter_rows(min_row=3, values_only=True) if r[0] and r[3] is not None]
by_code = {str(r[0])[:5]: r for r in rows}
by_name = {(r[1], r[2]): r for r in rows}

out = {}
for k, v in t.items():
    r, ward = by_code.get(k), False
    if r is None and '市' in v['name'] and v['name'].endswith('区'):
        r, ward = by_name.get((v['pref'], v['name'][:v['name'].index('市') + 1])), True
    if r is None:
        continue
    # [財政力指数, 経常収支比率, 将来負担比率, 区なら市の値を使っている印]
    out[k] = [num(r[3]), num(r[4]), num(r[6]), 1 if ward else 0]

pref = {}
for r in openpyxl.load_workbook(pref_x, read_only=True, data_only=True).worksheets[0].iter_rows(min_row=3, values_only=True):
    if r[0] and isinstance(r[1], (int, float)):
        pref[r[0]] = round(r[1], 2)

json.dump({'year': label, 'muni': out, 'pref': pref}, open('data/fiscal.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(out), 'municipalities,', len(pref), 'prefectures')
