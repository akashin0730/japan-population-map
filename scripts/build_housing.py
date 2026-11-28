"""住宅の建築時期（令和5年住宅・土地統計調査）→ data/housing.json

入力: e-Stat「令和5年住宅・土地統計調査 住宅及び世帯に関する基本集計
       第5-3表 住宅の所有の関係(5区分)、建築の時期(7区分)別住宅数－全国、都道府県、市区町村」(xlsx)
       https://www.e-stat.go.jp/stat-search/file-download?statInfId=000040209851&fileKind=0
使い方: python3 scripts/build_housing.py <第5-3表.xlsx>

出力: {"nation": 割合, "pref": {県名: 割合}, "muni": {code: {"o": 割合, "n": 住宅数, "d": [期間ごとの割合]}}}
  割合 = 1980年以前に建てられた住宅 ÷ 建築時期のわかる住宅（%、小数1桁）
  d の期間: 1970年以前, 1971-80, 1981-90, 1991-2000, 2001-10, 2011-20, 2021-23.9
  調査の対象は市・区と人口1万5千人以上の町村のみ。政令市は区ごとの値を使う。
"""
import json
import sys

import openpyxl

PERIODS = ['01_1970年以前', '02_1971～1980年', '04_1981～1990年', '05_1991～2000年',
           '06_2001～2010年', '07_2011～2020年', '08_2021～2023年9月']


def main(path):
    ws = openpyxl.load_workbook(path, read_only=True).worksheets[0]
    areas = {}
    for r in ws.iter_rows(values_only=True, min_row=10):
        if not r[1] or not r[2]:
            continue
        areas.setdefault(r[1], {})[r[2]] = r[3]  # r[3] = 所有の関係 総数

    out = {'nation': None, 'pref': {}, 'muni': {}}
    for key, v in areas.items():
        code, name = key.split('_', 1)
        counts = [v.get(p) or 0 for p in PERIODS]
        known = sum(counts)
        if known <= 0:
            continue
        old = round(100 * (counts[0] + counts[1]) / known, 1)
        if code == '00000':
            out['nation'] = old
        elif code.endswith('000'):
            out['pref'][name] = old
        else:
            out['muni'][code] = {'o': old, 'n': v.get('00_総数'), 'd': [round(100 * c / known, 1) for c in counts]}
    json.dump(out, open('data/housing.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print('muni', len(out['muni']), 'pref', len(out['pref']), 'nation', out['nation'])


if __name__ == '__main__':
    main(sys.argv[1])
