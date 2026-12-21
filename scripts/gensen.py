"""温泉・鉱泉の源泉（産総研 地質調査総合センター 数値地質図 GT-2「日本温泉・鉱泉分布図及び一覧（第2版）」）を点にする。
入手: https://www.gsj.jp/Map/JP/geothermal_resources.html → https://www.gsj.jp/data/DGM/GT2/GSJ_DGM_GT2_2005.zip
  （GSJ のウェブで公開されたデータは政府標準利用規約（第2.0版）準拠。出典を書けば商用も含めて自由に使える）
  unzip GSJ_DGM_GT2_2005.zip DATABASE/DATA/ONSEN.TXT
  python3 scripts/gensen.py DATABASE/DATA/ONSEN.TXT   → data/gensen.geojson
ONSEN.TXT はシフトJIS・タブ区切り（経度 度分秒・緯度 度分秒・深度m・湧出量 L/分・温度上限℃・pH上限・名称・Name・市町村・略記泉質）。
データは1997年までに集めた 4,539 か所（温泉法の温泉・鉱泉。25℃未満の冷鉱泉も入る）。市町村名は1997年以前の名前。
位置は40万分の1の地図で読み取ったもので精度は高くない（数百m〜1km程度のずれはありうる）。日本測地系なので、国土地理院の簡易式で世界測地系に直す。
出力の属性: n 名称, m 市町村(当時), t 温度℃, ph, q 湧出量 L/分, d 深度 m, s 略記泉質, k 泉質のおおまかな分類（下の kind()）。"""
import json, re, sys


def num(x):
    x = x.strip()
    if x in ('', '-', '-1'): return None
    try: v = float(x)
    except ValueError: return None
    return int(v) if v == int(v) else v


def tokyo_to_jgd(lat, lon):
    # 国土地理院の簡易換算式（日本測地系→世界測地系、誤差は数m程度）
    lat2 = lat - 0.00010695 * lat + 0.000017464 * lon + 0.0046017
    lon2 = lon - 0.000046038 * lat - 0.000083043 * lon + 0.010040
    return lat2, lon2


def kind(s):
    """略記泉質から、地図で見せるおおまかな分類（今の掲示用泉質名に近い呼び方）を返す。
    複数書かれているときは最初のもの。かっこ書き・「含I-」などの特殊成分の頭書きは見ない。"""
    s = s.strip().strip('"').replace('･', '・').replace('、', ',')
    s = re.split(r',', s.replace('(', '').replace(')', ''))[0].strip()
    if not s or s == '-': return ''
    if '酸性' in s: return '酸性泉'
    if s.startswith('単純') or s.startswith('アルカリ性単純'):
        for k, v in (('Rn', '放射能泉'), ('S', '硫黄泉'), ('CO_2', '二酸化炭素泉'), ('Fe', '含鉄泉')):
            if k in s: return '単純' + v
        return '単純温泉'
    head = ''
    m = re.match(r'^含(弱)?([^-]+)-(.*)$', s)
    if m: head, s = m.group(2), m.group(3)
    anion = s.split('-')[-1] if '-' in s else s
    found = sorted((anion.find(k), v) for k, v in (('Cl', '塩化物泉'), ('HCO_3', '炭酸水素塩泉'), ('HCO3', '炭酸水素塩泉'), ('SO_4', '硫酸塩泉'), ('SO4', '硫酸塩泉')) if k in anion)
    if found: base = found[0][1]
    elif 'CO_2' in s or 'CO2' in s: base = '二酸化炭素泉'
    elif re.search(r'(^|[^OC])S', s) or '硫黄' in s: base = '硫黄泉'
    elif 'Fe' in s: base = '含鉄泉'
    else: return ''
    if head:
        for k, v in (('Rn', '放射能'), ('S', '硫黄'), ('H_2S', '硫黄'), ('Fe', '鉄'), ('CO_2', '二酸化炭素')):
            if k in head: base += f'（{v}を含む）'; break
    return base


def main(src, dst='data/gensen.geojson'):
    rows = open(src, encoding='cp932', errors='replace').read().splitlines()
    feats = []
    for line in rows[1:]:
        c = line.split('\t')
        if len(c) < 14 or not c[0].strip(): continue
        lon = int(c[0]) + int(c[1]) / 60 + float(c[2]) / 3600
        lat = int(c[3]) + int(c[4]) / 60 + float(c[5]) / 3600
        lat, lon = tokyo_to_jgd(lat, lon)
        p = {'n': c[10].strip(), 'm': c[12].strip()}
        for k, i in (('d', 6), ('q', 7), ('t', 8), ('ph', 9)):
            v = num(c[i])
            if v is not None: p[k] = v
        s = c[13].strip()
        if s and s != '-':
            p['s'] = s.strip('"').replace('_', '')
            k = kind(s)
            if k: p['k'] = k
        feats.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(lon, 4), round(lat, 4)]}, 'properties': p})
    # 温度の高いものを後ろ（上に描かれる）に
    feats.sort(key=lambda f: f['properties'].get('t', -1))
    json.dump({'type': 'FeatureCollection', 'features': feats}, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(len(feats), 'points →', dst)


if __name__ == '__main__':
    main(*sys.argv[1:])
