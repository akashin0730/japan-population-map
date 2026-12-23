"""子育てしやすさ（独自試算）と、その元になる指標 → data/muni_stats.json の kids / k_*

公式の「子育てしやすさ」はないので、次の4つのグループを全国の市区町村の中の順位（パーセンタイル、0〜100点）
にして平均する。点が高いほど子育てしやすい目安。グループの中も同じく順位の平均。

1. 保育に入りやすいか（こども家庭庁「保育所等関連状況取りまとめ（令和8年4月1日）」の
   （参考）定員・申込者の状況 xlsx。https://www.cfa.go.jp/policies/hoiku/torimatome/r8 、PDL1.0）
   - 入れなかった子の割合 = (待機児童 + 育児休業中 + 特定の保育園等のみ希望 + 求職活動休止) ÷ 申込者数
     （待機児童に、いわゆる「隠れ待機児童」を足したもの）… 低いほど良い
   - 保育の定員 ÷ 0〜5歳人口（0〜4歳 + 5〜9歳の1/5、住民基本台帳 2026年1月1日）… 高いほど良い
2. 家の近くにあるか（国土数値情報、CC BY 4.0。1kmメッシュの子どもの数で重みづけした、一番近い施設までの直線距離）
   （保育所までの距離も考えたが、P14 福祉施設の保育所は実際の数の半分ほどしか載っておらず、県による差も大きいので使わない）
   - 小学校（P29-23 学校 16001）… 5〜9歳（PT01_2025）
   - 小児科のある病院・診療所（P04-20 医療機関の診療科目に「小児科」「小」「小児」）… 0〜14歳（PT00〜02_2025）
3. お金の支援（こども家庭庁「こどもに係る医療費の助成についての調査」令和7年4月1日 別紙3、PDL1.0）
   - 通院の対象年齢（就学前=6歳、○歳年度末=○歳）＋所得制限なし＋一部自己負担なし を点数に
4. 子育て世帯に選ばれているか
   - 子どもの転入超過 = 2026年の5〜14歳 ÷ 2021年の0〜9歳 − 1（住民基本台帳 総計、5年間でどれだけ子どもが増えたか。
     亡くなる子はごく少ないので、ほぼ引っ越しの差）
   - 合計特殊出生率（厚生労働省「平成30年〜令和4年 人口動態保健所・市区町村別統計」ベイズ推定値）

政令市の区: 保育・医療費は市全体の値（w=1）。出生率・住民基本台帳・距離は区ごと。

usage: python3 scripts/build_childcare.py <定員・申込者.xlsx> <医療費 別紙3.pdf> <出生率 統計表.pdf>
         <住基 2026 年齢.xlsx> <住基 2021 年齢.xlsx> <P04-20.geojson> <P29-23 geojson フォルダ> <1kmメッシュ dbf フォルダ>
       python3 scripts/build_childcare.py near <P04-20.geojson> <1kmメッシュ dbf フォルダ>   … 近さと総合点だけ計算し直す
（pdftotext が必要）
"""
import glob, json, math, re, struct, subprocess, sys

from fukushima import fix

MUNI = json.load(open('data/muni.json'))
PREFS = {v['pref'] for v in MUNI.values()}


def codes_for(pref, name):
    """都道府県＋市区町村名 → muni.json のコード（政令市は区のコード全部）"""
    name = name.rstrip('※').replace('檮', '梼').replace('ヶ', 'ケ').replace('鯵', '鰺').replace('飯館', '飯舘')
    out = [c for c, v in MUNI.items() if v['pref'] == pref and v['name'].replace('ヶ', 'ケ') == name]
    if out: return out, False
    out = [c for c, v in MUNI.items() if v['pref'] == pref and v['name'].replace('ヶ', 'ケ').startswith(name) and name.endswith('市')
           and v['name'][len(name):].endswith('区')]
    return out, bool(out)


def pdftext(path):
    return subprocess.run(['pdftotext', '-layout', path, '-'], capture_output=True, text=True, check=True).stdout


def juki(path):
    import openpyxl
    d = {}
    for r in openpyxl.load_workbook(path, read_only=True).worksheets[0].iter_rows(values_only=True, min_row=4):
        if not r[0] or r[0] == '-' or r[3] != '計': continue
        d[str(r[0])[:5]] = r[4:8]  # 総数, 0-4, 5-9, 10-14
    return d


def fill_wards(m):
    """2020年の区割りで値のない区（浜松市の旧区など）は市全体の値"""
    for c in MUNI:
        if c not in m:
            for cand in (c[:4] + '0', c[:3] + '00'):
                if cand in m and cand != c: m[c] = dict(m[cand], w=1); break


def pct(vals, higher_better=True):
    """{code: value} → {code: 0〜100}（同じ値は平均順位）"""
    items = sorted((v if higher_better else -v, c) for c, v in vals.items() if v is not None)
    n = len(items); out = {}; i = 0
    while i < n:
        j = i
        while j + 1 < n and items[j + 1][0] == items[i][0]: j += 1
        p = 100 * ((i + j) / 2) / (n - 1) if n > 1 else 50
        for k in range(i, j + 1): out[items[k][1]] = p
        i = j + 1
    return out


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def main(cfa, iryo, tfr, j26, j21, p04, p29dir, meshdir):
    J26, J21 = juki(j26), juki(j21)

    # ---- 1. 保育
    import openpyxl
    wb = openpyxl.load_workbook(cfa, read_only=True, data_only=True)
    cap = {}
    for r in wb['定員の状況'].iter_rows(values_only=True, min_row=10):
        if r[2] and r[3]: cap[(r[2], r[3])] = sum(x or 0 for x in r[4:11])
    hoiku = {}
    miss = []
    for r in wb['申込者の状況'].iter_rows(values_only=True, min_row=10):
        if not (r[2] and r[3]) or not isinstance(r[4], (int, float)): continue
        cs, city = codes_for(r[2], r[3])
        if not cs: miss.append(r[0]); continue
        app, wait, leave, only, pause = r[4], r[15], r[12], r[13], r[14]
        kids = sum((J26.get(c) or (0, 0, 0, 0))[1] + (J26.get(c) or (0, 0, 0, 0))[2] / 5 for c in cs)
        if city:  # 政令市: 住基は市の行を使う
            cc = cs[0][:3] + '00' if cs[0][:3] + '00' in J26 else cs[0][:4] + '0'
            if cc in J26: kids = J26[cc][1] + J26[cc][2] / 5
        rec = {'v': round(100 * (wait + leave + only + pause) / app, 1) if app else 0.0, 'a': app, 't': wait,
               'h': leave + only + pause, 'c': cap.get((r[2], r[3]), 0)}
        rec['r'] = round(100 * rec['c'] / kids) if kids else None
        for c in cs: hoiku[c] = dict(rec, **({'w': 1} if city else {}))
    print('hoiku', len(hoiku), 'miss', miss[:10])

    # ---- 3. 医療費助成
    def age(s):
        if s == '就学前': return 6
        m = re.match(r'(\d+)歳', s)
        return int(m.group(1)) if m else None
    iry = {}; miss = []
    for l in pdftext(iryo).splitlines():
        p = l.split()
        if len(p) >= 9 and p[1].isdigit() and p[0] in PREFS:
            cs, city = codes_for(p[0], p[2])
            if not cs: miss.append(p[0] + p[2]); continue
            a = age(p[3])
            rec = {'v': a, 'i': age(p[4]), 'L': p[5] == '有', 'S': p[7] == '有'}
            for c in cs: iry[c] = dict(rec, **({'w': 1} if city else {}))
    print('iryo', len(iry), 'miss', miss[:10])

    # ---- 4a. 合計特殊出生率（列ごとに読み、都道府県の見出しで県を切り替える）
    byname = {}
    for c, v in MUNI.items(): byname.setdefault(v['name'], []).append(c)
    ent = re.compile(r'(\S+)\s+(?:(\S+)\s+)?(\d\.\d\d)\s+(\d+\.\d)\s+(\d+\.\d)')
    tf = {}; tf_pref = {}; pref = None
    for pg in pdftext(tfr).split('\f'):
        allm = [(m.start(), m) for l in pg.splitlines() for m in ent.finditer(l)]
        starts = sorted({s for s, _ in allm})
        bounds = [0] + [b for a, b in zip(starts, starts[1:]) if b - a > 25]
        cols = [[] for _ in bounds]
        for s, m in allm: cols[max(i for i, bd in enumerate(bounds) if s >= bd - 2)].append(m)
        for col in cols:
            for m in col:
                a, b, t = m.group(1).replace('檮', '梼'), (m.group(2) or '').replace('檮', '梼'), float(m.group(3))
                if not b and a in PREFS: pref = a; tf_pref[a] = t; continue
                if a == '全国': continue
                name = a + b if (b and a.endswith('市') and b.endswith('区')) else (b or a)
                cs = byname.get(name, [])
                if len(cs) > 1: cs = [c for c in cs if MUNI[c]['pref'] == pref] or cs
                if name == '泊村' and pref == '北海道': cs = ['01403']
                if len(cs) == 1: tf[cs[0]] = {'v': t}
                elif not cs and not name.endswith('市') and name != '東京都区部': print('tfr miss', name)
    print('tfr', len(tf))

    # ---- 4b. 子どもの転入超過（5年間）
    mig = {}
    for c, r in J26.items():
        o = J21.get(c)
        if not o or c.endswith('000'): continue
        before, after = o[1] + o[2], r[2] + r[3]
        if before > 0: mig[c] = {'v': round(100 * (after / before - 1), 1), 'b': before, 'a': after, 'k': r[1] + r[2] + r[3]}
    fill_wards(mig)
    mig = {c: v for c, v in mig.items() if c in MUNI}
    print('mig', len(mig))

    sch = []
    for fn in glob.glob(f'{p29dir}/**/P29-23_*.geojson', recursive=True):
        for f in json.load(open(fn))['features']:
            if str(f['properties']['P29_003']) == '16001': sch.append(tuple(f['geometry']['coordinates']))
    save(hoiku, near_stats(p04, sch, meshdir), iry, mig, tf, tf_pref)


def near_only(p04, meshdir):
    """近さ（k_near）だけを計算し直し、ほかの指標は data/muni_stats.json の値のまま総合点を出し直す。小学校は data/schools.geojson"""
    s = json.load(open('data/muni_stats.json'))
    sch = [tuple(f['geometry']['coordinates']) for f in json.load(open('data/schools.geojson'))['features'] if f['properties']['k'] == 'e']
    m = lambda k: s[k]['muni']
    save(m('k_hoiku'), near_stats(p04, sch, meshdir), m('k_iryo'), m('k_mig'), m('k_tfr'), s['k_tfr']['pref'])


# ---- 2. 近さ
def near_stats(p04, sch, meshdir):
    def grid_of(pts):
        g = {}
        for lon, lat in pts: g.setdefault((int(lon * 4), int(lat * 4)), []).append((lon, lat))
        return g
    def near(g, lon, lat):
        best = 1e9
        gx, gy = int(lon * 4), int(lat * 4)
        for r in range(0, 60):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) != r: continue
                    for x, y in g.get((gx + dx, gy + dy), ()):
                        best = min(best, math.hypot((x - lon) * 111.32 * math.cos(math.radians(lat)), (y - lat) * 110.95))
            if best < r * 0.25 * 91: break
        return best
    peds = []
    for f in json.load(open(p04))['features']:
        p = f['properties']
        if p['P04_001'] not in (1, 2): continue
        toks = ' '.join(str(p.get(k) or '') for k in ('P04_004', 'P04_005', 'P04_006')).replace('　', ' ').split()
        if any(t in ('小児科', '小', '小児') for t in toks): peds.append(tuple(f['geometry']['coordinates']))
    print('points peds', len(peds), 'school', len(sch))
    G = {'s': grid_of(sch), 'p': grid_of(peds)}
    acc = {}
    for fn in glob.glob(f'{meshdir}/**/*.dbf', recursive=True):
        f = open(fn, 'rb'); h = f.read(32); n, hl, rl = struct.unpack('<IHH', h[4:12])
        fields = []; f.seek(32)
        while True:
            d = f.read(32)
            if d[0] == 13: break
            fields.append((d[:11].split(b'\0')[0].decode(), d[16]))
        off = {}; o = 1
        for name, ln in fields: off[name] = (o, o + ln); o += ln
        f.seek(hl)
        val = lambda r, k: float(r[slice(*off[k])] or 0)
        for _ in range(n):
            r = f.read(rl)
            w0, w1, w2 = val(r, 'PT00_2025'), val(r, 'PT01_2025'), val(r, 'PT02_2025')
            if w0 + w1 + w2 <= 0: continue  # 0〜4・5〜9・10〜14歳
            m = r[slice(*off['MESH_ID'])].decode()
            lat = int(m[:2]) / 1.5 + int(m[4]) / 12 + int(m[6]) / 120 + 1 / 240
            lon = int(m[2:4]) + 100 + int(m[5]) / 8 + int(m[7]) / 80 + 1 / 160
            code = fix(r[slice(*off['SHICODE'])].decode().strip()[:5], lon, lat)
            a = acc.setdefault(code, [0] * 4)
            if w1 > 0: a[0] += w1; a[1] += w1 * near(G['s'], lon, lat)
            a[2] += w0 + w1 + w2; a[3] += (w0 + w1 + w2) * near(G['p'], lon, lat)
    dist = {}
    for code, a in acc.items():
        rec = {'s': round(a[1] / a[0], 1) if a[0] else None, 'p': round(a[3] / a[2], 1) if a[2] else None}
        rec['v'] = round(mean([rec['s'], rec['p']]), 1)
        dist[code] = rec
    fill_wards(dist)
    dist = {c: v for c, v in dist.items() if c in MUNI}
    print('dist', len(dist))

    return dist


# ---- 点数
def save(hoiku, dist, iry, mig, tf, tf_pref):
    S = {
        'h1': pct({c: o['v'] for c, o in hoiku.items()}, False),
        'h2': pct({c: o['r'] for c, o in hoiku.items() if o['r'] is not None}),
        'd2': pct({c: o['s'] for c, o in dist.items() if o['s'] is not None}, False),
        'd3': pct({c: o['p'] for c, o in dist.items() if o['p'] is not None}, False),
        # 医療費は順位にすると同じ値が多くて差が極端になるので、そのまま点数にする（18歳まで 60点＋所得制限なし 20点＋自己負担なし 20点）
        'm1': {c: 60 * min(max(o['v'] - 6, 0), 12) / 12 + (0 if o['L'] else 20) + (0 if o['S'] else 20) for c, o in iry.items() if o['v'] is not None},
        'c1': pct({c: o['v'] for c, o in mig.items()}),
        'c2': pct({c: o['v'] for c, o in tf.items()}),
    }
    kids = {}
    for c in MUNI:
        g = [mean([S['h1'].get(c), S['h2'].get(c)]), mean([S['d2'].get(c), S['d3'].get(c)]),
             S['m1'].get(c), mean([S['c1'].get(c), S['c2'].get(c)])]
        if sum(x is not None for x in g) < 3: continue
        kids[c] = {'v': round(mean(g)), 'g': [None if x is None else round(x) for x in g]}

    stats = json.load(open('data/muni_stats.json'))
    stats['kids'] = {'year': '独自試算', 'muni': kids, 'pref': {}}
    stats['k_hoiku'] = {'year': '2026年4月1日', 'muni': hoiku, 'pref': {}}
    stats['k_near'] = {'year': '2020〜2023年', 'muni': dist, 'pref': {}}
    stats['k_iryo'] = {'year': '2025年4月1日', 'muni': iry, 'pref': {}}
    stats['k_mig'] = {'year': '2021→2026年', 'muni': mig, 'pref': {}}
    stats['k_tfr'] = {'year': '2018〜2022年', 'muni': tf, 'pref': tf_pref}
    for k in ('kids', 'k_hoiku', 'k_near', 'k_iryo', 'k_mig', 'k_tfr'): print(k, len(stats[k]['muni']))
    json.dump(stats, open('data/muni_stats.json', 'w'), ensure_ascii=False, separators=(',', ':'))


if __name__ == '__main__':
    if sys.argv[1] == 'near': near_only(*sys.argv[2:4])
    else: main(*sys.argv[1:9])
