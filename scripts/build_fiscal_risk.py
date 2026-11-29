"""財政リスクの目安（独自の点数）→ data/fiscal_risk.json

入力: 総務省「令和6年度 全市町村の主要財政指標」（xlsx）
       https://www.soumu.go.jp/main_content/001044529.xlsx （ページ https://www.soumu.go.jp/menu_seisaku/toukei/02zaisei07_04000135.html）
       と data/muni.json（将来推計人口）
usage: python3 scripts/build_fiscal_risk.py <全市町村の主要財政指標.xlsx>

5つの項目を 0〜2点で数え、合計 0〜10点にする（点が高いほど財政が厳しくなりやすい目安。「破綻」の判定ではない）。
  財政力指数      0.4未満 1点、0.25未満 2点（自前の税収で必要な費用をまかなえる度合い）
  経常収支比率    95%以上 1点、98%以上 2点（毎年決まって出ていく費用の重さ。自由に使えるお金の少なさ）
  実質公債費比率  12%以上 1点、18%以上 2点（借金の返済の重さ。18%以上は借金に国などの許可が必要）
  将来負担比率    100%以上 1点、200%以上 2点（これから払う借金などの重さ）
  人口の増減      2020→2050年に 25%以上減る 1点、40%以上減る 2点（社人研の推計）
法律の「早期健全化基準」（実質公債費比率25%、市町村の将来負担比率350%）を超えている団体は x=1 を付ける。
政令市の区は市全体の財政の値と、区の人口推計を使う。

年ごと（2025〜2070年、5年おき）の点数も出す（独自の目安。公式の予測ではない）:
  財政力指数      2025年は令和6年度の実績、2030年以降は data/fiscal.json の独自試算（将来推計人口から伸ばした目安）
  人口の増減      その年までの30年間の増減（例：2050年なら2020→2050年、2025年なら1995→2025年）
  経常収支比率・実質公債費比率・将来負担比率  将来を推計する根拠がないので、令和6年度の値のまま
"""
import json, sys
import openpyxl

T = json.load(open('data/muni.json'))
FIS = json.load(open('data/fiscal.json'))
YEARS = list(range(2025, 2071, 5))


def pts(v, a, b, low=False):
    if v is None:
        return 0
    if low:
        return 2 if v < b else 1 if v < a else 0
    return 2 if v >= b else 1 if v >= a else 0


def num(v):
    return round(v, 2) if isinstance(v, (int, float)) else None


def main(path):
    rows = list(openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True))
    head = [str(c) for c in rows[1]]
    by_code, by_name = {}, {}
    for r in rows[2:]:
        d = dict(zip(head, r))
        if not d.get('団体名') or not isinstance(d.get('財政力指数'), (int, float)):
            continue
        by_code[str(d['団体コード'])[:5]] = d
        by_name[(d['都道府県名'], d['団体名'])] = d
    out = {}
    for k, v in T.items():
        d, ward = by_code.get(k) or by_name.get((v['pref'], v['name'])), 0
        if d is None and '市' in v['name'] and v['name'].endswith('区'):
            d, ward = by_name.get((v['pref'], v['name'][:v['name'].index('市') + 1])), 1
        if d is None:
            continue
        f, kk, j, s = (num(d.get(c)) for c in ('財政力指数', '経常収支比率', '実質公債費比率', '将来負担比率'))
        p20, p50 = v.get('p2020') or 0, v.get('p2050')
        pc = round(100 * (p50 / p20 - 1), 1) if p20 and p50 is not None else None
        sc = [pts(f, 0.4, 0.25, low=True), pts(kk, 95, 98), pts(j, 12, 18), pts(s, 100, 200), pts(-pc if pc is not None else None, 25, 40)]
        o = {'sc': sum(sc), 'p': sc, 'f': f, 'k': kk, 'j': j, 's': s, 'pc': pc}
        # 年ごと: y 点数, fy 財政力指数, py 30年間の人口増減(%), pp 項目ごとの点
        est = (FIS['muni'].get(k) or {}).get('e') or []
        o['y'], o['fy'], o['py'], o['pp'] = [], [], [], []
        for y in YEARS:
            fy = f if y == 2025 else (est[FIS['estYears'].index(y)] if FIS['estYears'].index(y) < len(est) else None)
            a, b = v.get(f'p{y - 30}') or 0, v.get(f'p{y}')
            py = round(100 * (b / a - 1), 1) if a and b is not None else None
            pp = [pts(fy, 0.4, 0.25, low=True), sc[1], sc[2], sc[3], pts(-py if py is not None else None, 25, 40)]
            o['y'].append(sum(pp)); o['fy'].append(fy); o['py'].append(py); o['pp'].append(''.join(map(str, pp)))
        if ward: o['w'] = 1
        if (j is not None and j >= 25) or (s is not None and s >= 350): o['x'] = 1
        out[k] = o
    json.dump({'year': 2024, 'years': YEARS, 'muni': out}, open('data/fiscal_risk.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    import collections
    print(len(out), sorted(collections.Counter(o['sc'] for o in out.values()).items()), 'x', [T[k]['name'] for k, o in out.items() if o.get('x')])
    for i, y in enumerate(YEARS):
        c = collections.Counter(min(o['y'][i] // 1, 7) for o in out.values())
        print(y, '0-2', sum(c[n] for n in (0, 1, 2)), '3-4', c[3] + c[4], '5-6', c[5] + c[6], '7+', c[7])


if __name__ == '__main__':
    main(sys.argv[1])
