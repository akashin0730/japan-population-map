"""気候の将来（猛暑日・真夏日・熱帯夜・冬日・年平均気温・大雨の回数）→ data/climate.json

独自試算。2つの公開データを組み合わせる。
  1. 気象庁 アメダス平年値（1991〜2020年）: 約900地点の「日ごとの平年の最高・最低気温」と
     「月ごとの猛暑日などの平年日数」  https://www.data.jma.go.jp/stats/data/mdrr/normal/index.html
       normal_amedas_daily.zip / normal_amedas_monthly.zip / amedas_station_index.zip
  2. 気象庁（各管区・地方気象台）「〇〇県の気候変動」リーフレット（令和7年3月、日本の気候変動2025 に基づく）
     の 21世紀末（2076〜2095年頃）の年平均気温の上昇幅と、大雨の回数の倍率（2℃上昇・4℃上昇シナリオ）
       https://www.data.jma.go.jp/cpdinfo/gw_portal/region_climate_change.html （下の LEAF に転記）
     リーフレットは出典を書き、加工したことを書けば自由に使える（同ページ「リンク先の資料の引用について」）。

方法
  - 地点ごと・月ごとに「その日の最高（最低）気温 = 平年値 + 正規分布のばらつき」とみなし、
    ばらつき（標準偏差）を、平年の猛暑日・真夏日・夏日（熱帯夜・冬日）の日数に合うように決める。
  - 将来は、その地域のリーフレットの上昇幅だけ平年値をずらして、しきい値を超える日数を数え直す。
    途中の年は、世界の平均気温の上がり方（IPCC 第6次評価報告書の SSP1-2.6 / SSP5-8.5 の中央値）に比例させる。
  - 市区町村の値は、人が住んでいる 1km メッシュ（国土数値情報 将来推計人口メッシュの 2020年人口）ごとに
    近くの3地点から距離で重み付けして求め、人口で平均したもの。標高の差は補正していない。
  - 大雨は、地方ごとの「1時間に50mm（北海道・東北・北陸は30mm、沖縄は3時間100mm）以上の雨の回数」の倍率を
    同じく世界の気温の上がり方に比例させたもの。地点の平年の回数は掛けない（倍率だけ）。

usage: python3 -I scripts/build_climate.py <平年値を展開したフォルダ> <1km メッシュ dbf のフォルダ>
"""
import glob, json, math, os, struct, sys
from statistics import NormalDist

PHI = NormalDist().cdf

# ---- リーフレットの値: 地域 → (2℃上昇の気温上昇, 4℃上昇の気温上昇, 大雨倍率2℃, 大雨倍率4℃, 大雨の基準, 出典の気象台)
# 気温は「20世紀末（1980〜1999年）と比べた 21世紀末（2076〜2095年）」の年平均気温の上昇（℃）。
LEAF = {
    '宗谷': (1.7, 5.2, 1.8, 4.6), '上川': (1.5, 4.9, 1.8, 4.6), '留萌': (1.5, 4.8, 1.8, 4.6), '石狩': (1.4, 4.8, 1.8, 4.6),
    '空知': (1.4, 4.8, 1.8, 4.6), '後志': (1.4, 4.6, 1.8, 4.6), '網走・北見・紋別': (1.7, 5.3, 1.8, 4.6), '根室': (1.7, 5.3, 1.8, 4.6),
    '釧路': (1.7, 5.3, 1.8, 4.6), '十勝': (1.5, 5.2, 1.8, 4.6), '胆振': (1.4, 4.8, 1.8, 4.6), '日高': (1.4, 4.7, 1.8, 4.6),
    '渡島': (1.4, 4.6, 1.8, 4.6), '檜山': (1.4, 4.6, 1.8, 4.6),
    '青森県': (1.4, 4.7, 1.7, 3.1), '秋田県': (1.4, 4.6, 1.7, 3.1), '岩手県': (1.4, 4.7, 1.7, 3.1), '宮城県': (1.4, 4.7, 1.7, 3.1),
    '山形県': (1.5, 4.7, 1.7, 3.1), '福島県': (1.4, 4.6, 1.7, 3.1),
    '茨城県': (1.4, 4.3, 1.9, 3.5), '栃木県': (1.4, 4.5, 1.9, 3.5), '群馬県': (1.4, 4.6, 1.9, 3.5), '埼玉県': (1.4, 4.4, 1.9, 3.5),
    '千葉県': (1.3, 4.1, 2.0, 3.7), '東京都': (1.4, 4.3, 1.9, 3.5), '神奈川県': (1.4, 4.2, 1.9, 3.5), '山梨県': (1.4, 4.5, 1.9, 3.5),
    '長野県': (1.5, 4.7, 1.9, 3.5),
    '新潟県': (1.5, 4.6, 1.5, 2.7), '富山県': (1.5, 4.6, 1.5, 2.7), '石川県': (1.4, 4.4, 1.5, 2.7), '福井県': (1.4, 4.4, 1.5, 2.7),
    '岐阜県': (1.4, 4.5, 1.4, 2.3), '静岡県': (1.3, 4.2, 1.4, 2.3), '愛知県': (1.4, 4.2, 1.4, 2.3), '三重県': (1.4, 4.2, 1.4, 2.3),
    '滋賀県': (1.4, 4.4, 1.8, 2.7), '京都府': (1.4, 4.4, 1.8, 2.7), '大阪府': (1.4, 4.2, 1.8, 2.7), '兵庫県': (1.4, 4.3, 1.8, 2.7),
    '奈良県': (1.4, 4.3, 1.8, 2.7), '和歌山県': (1.3, 4.1, 1.8, 2.7),
    '鳥取県': (1.4, 4.3, 1.9, 3.4), '島根県': (1.4, 4.2, 1.9, 3.4), '岡山県': (1.4, 4.3, 1.9, 3.4), '広島県': (1.4, 4.3, 1.9, 3.4),
    '徳島県': (1.3, 4.2, 1.7, 2.4), '香川県': (1.3, 4.2, 1.7, 2.4), '愛媛県': (1.3, 4.1, 1.7, 2.4), '高知県': (1.3, 4.1, 1.7, 2.4),
    '山口県': (1.3, 4.2, 1.6, 2.8), '福岡県': (1.3, 4.1, 1.6, 2.8), '佐賀県': (1.3, 4.1, 1.6, 2.8), '大分県': (1.3, 4.1, 1.6, 2.8),
    '長崎県': (1.3, 4.0, 1.6, 2.8), '熊本県': (1.3, 4.0, 1.6, 2.8), '宮崎県': (1.3, 4.0, 1.7, 2.6), '鹿児島県': (1.2, 3.8, 1.7, 2.6),
    '奄美': (1.1, 3.4, 1.7, 2.6),
    '沖縄本島': (1.0, 3.3, 1.9, 2.3), '宮古島': (1.0, 3.2, 1.9, 2.3), '八重山': (1.0, 3.2, 1.9, 2.3), '大東島': (1.0, 3.3, 1.9, 2.3),
}


def rain_area(rg):
    """大雨の倍率がどの範囲の値か（リーフレットの表記）と、大雨の基準"""
    groups = [
        ('北海道地方', '1時間30mm以上', list(LEAF)[:14]),
        ('東北地方', '1時間30mm以上', ['青森県', '秋田県', '岩手県', '宮城県', '山形県', '福島県']),
        ('千葉県', '1時間50mm以上', ['千葉県']),
        ('関東甲信地方', '1時間50mm以上', ['茨城県', '栃木県', '群馬県', '埼玉県', '東京都', '神奈川県', '山梨県', '長野県']),
        ('北陸地方', '1時間30mm以上', ['新潟県', '富山県', '石川県', '福井県']),
        ('東海地方', '1時間50mm以上', ['岐阜県', '静岡県', '愛知県', '三重県']),
        ('近畿地方', '1時間50mm以上', ['滋賀県', '京都府', '大阪府', '兵庫県', '奈良県', '和歌山県']),
        ('中国地方', '1時間50mm以上', ['鳥取県', '島根県', '岡山県', '広島県']),
        ('四国地方', '1時間50mm以上', ['徳島県', '香川県', '愛媛県', '高知県']),
        ('九州北部地方（山口県を含む）', '1時間50mm以上', ['山口県', '福岡県', '佐賀県', '大分県', '長崎県', '熊本県']),
        ('九州南部・奄美地方', '1時間50mm以上', ['宮崎県', '鹿児島県', '奄美']),
        ('沖縄地方', '3時間100mm以上', ['沖縄本島', '宮古島', '八重山', '大東島']),
    ]
    for a, r, l in groups:
        if rg in l: return a, r
# アメダスの地域番号（観測所番号の上2桁）→ リーフレットの地域
AREA = {
    '11': '宗谷', '12': '上川', '13': '留萌', '14': '石狩', '15': '空知', '16': '後志', '17': '網走・北見・紋別', '18': '根室',
    '19': '釧路', '20': '十勝', '21': '胆振', '22': '日高', '23': '渡島', '24': '檜山',
    '31': '青森県', '32': '秋田県', '33': '岩手県', '34': '宮城県', '35': '山形県', '36': '福島県', '40': '茨城県', '41': '栃木県',
    '42': '群馬県', '43': '埼玉県', '44': '東京都', '45': '千葉県', '46': '神奈川県', '48': '長野県', '49': '山梨県', '50': '静岡県',
    '51': '愛知県', '52': '岐阜県', '53': '三重県', '54': '新潟県', '55': '富山県', '56': '石川県', '57': '福井県', '60': '滋賀県',
    '61': '京都府', '62': '大阪府', '63': '兵庫県', '64': '奈良県', '65': '和歌山県', '66': '岡山県', '67': '広島県', '68': '島根県',
    '69': '鳥取県', '71': '徳島県', '72': '香川県', '73': '愛媛県', '74': '高知県', '81': '山口県', '82': '福岡県', '83': '大分県',
    '84': '長崎県', '85': '佐賀県', '86': '熊本県', '87': '宮崎県', '88': '鹿児島県', '91': '沖縄本島', '92': '大東島', '93': '宮古島',
    '94': '八重山',
}

# ---- 世界の平均気温（1850〜1900年比、℃）。IPCC AR6 WG1 SPM 表 SPM.1 の中央値
#  2021〜2040: 1.5 / 1.6、2041〜2060: 1.7 / 2.4、2081〜2100: 1.8 / 4.4 を各期間の中央の年に置き、間は直線。
#  20世紀末（1980〜1999年）≒0.6、平年値の期間（1991〜2020年）≒0.9、2025年≒1.4（両シナリオ共通）。
GWL = {
    2: {2005: 0.9, 2025: 1.4, 2030: 1.5, 2050: 1.7, 2090: 1.8},
    4: {2005: 0.9, 2025: 1.4, 2030: 1.6, 2050: 2.4, 2090: 4.4},
}
G_BASE, G_NORMAL = 0.6, 0.9
YEARS = [2030, 2040, 2050, 2060, 2070, 2090]


def gwl(s, y):
    t = sorted(GWL[s].items())
    for (y0, v0), (y1, v1) in zip(t, t[1:]):
        if y0 <= y <= y1: return v0 + (v1 - v0) * (y - y0) / (y1 - y0)
    return t[-1][1]


def frac(s, y, base=G_BASE):
    """リーフレットの 21世紀末の変化量に対して、y年に base の時点から何割進んでいるか"""
    return (gwl(s, y) - base) / (GWL[s][2090] - G_BASE)


# ---- 平年値の読み込み
def read_csv(path):
    out = {}
    for line in open(path, encoding='ascii', errors='ignore'):
        p = [x.strip() for x in line.split(',')]
        if len(p) < 8: continue
        out.setdefault(p[2], []).append(p)
    return out


def stations(nml):
    idx = glob.glob(f'{nml}/**/amedas_station_index.csv', recursive=True)[0]
    rows = [l.split(',') for l in open(idx, encoding='cp932').read().splitlines()[2:]]
    st = {}
    for r in rows:
        if len(r) < 13 or r[12].strip() != '1': continue
        st[r[0]] = {'lat': int(r[4]) + float(r[5]) / 60, 'lon': int(r[6]) + float(r[7]) / 60, 'alt': int(r[8]), 'name': r[1].strip().replace('　', '')}
    return st


def monthly(path):
    d = read_csv(path)
    out = {}
    for e in ('0500', '1000', '1100', '1200', '1300', '1500', '1600'):
        if e in d:
            p = d[e][0]
            vals = [int(p[6 + 2 * i]) / 10 if p[7 + 2 * i] == '8' else None for i in range(13)]
            out[e] = vals
    return out


def daily(path):
    d = read_csv(path)
    out = {}
    for e in ('0600', '0700'):
        if e not in d: return None
        days = []
        for p in sorted(d[e], key=lambda p: int(p[6])):
            m = int(p[6])
            for i in range(31):
                if p[8 + 2 * i] == '8': days.append((m, int(p[7 + 2 * i]) / 10))
        out[e] = days
    return out


def count(days, mu_shift, sd, thr, above=True):
    """各月の、しきい値を超える（下回る）日数の期待値"""
    c = [0.0] * 12
    for m, mu in days:
        z = (mu + mu_shift - thr) / sd[m - 1]
        c[m - 1] += PHI(z) if above else PHI(-z)
    return c


def fit_sd(days, obs, thr, above, default):
    """月ごとに、平年の日数に合う標準偏差を二分法で探す。日数が少なすぎ／多すぎる月は default"""
    sd = list(default)
    for m in range(12):
        dm = [mu for mm, mu in days if mm == m + 1]
        n = obs[m]
        if n is None or n < 0.3 or n > len(dm) - 0.3: continue
        lo, hi = 0.3, 12.0
        f = lambda s: sum(PHI(((mu - thr) if above else (thr - mu)) / s) for mu in dm)
        # 平年値が全部しきい値の外側なら s が大きいほど日数が増え、内側なら減る（単調）
        inside = sum(1 for mu in dm if (mu >= thr) == above) > len(dm) / 2
        for _ in range(40):
            mid = (lo + hi) / 2
            v = f(mid)
            if (v > n) != inside: hi = mid
            else: lo = mid
        sd[m] = (lo + hi) / 2
    return sd


THRESH = {  # 指標: (要素, 平年日数の要素, しきい値, 上か下か, 既定の標準偏差)
    'hot35': ('0600', '1300', 35.0, True),
    'hot30': ('0600', '1200', 30.0, True),
    'trop': ('0700', '1600', 25.0, True),
    'frost': ('0700', '1500', 0.0, False),
}


def station_model(nml):
    st = stations(nml)
    res = {}
    for sid, s in st.items():
        if s['alt'] > 2000: continue  # 富士山など
        a = sid[:2]
        fm = glob.glob(f'{nml}/normal_amedas_monthly/**/nml_amd_m_{sid}.csv', recursive=True)
        fd = glob.glob(f'{nml}/normal_amedas_daily/**/nml_amd_d_{sid}.csv', recursive=True)
        if not fm or not fd or a not in AREA: continue
        mo, dy = monthly(fm[0]), daily(fd[0])
        if not dy or '0500' not in mo or mo['0500'][12] is None: continue
        region = AREA[a]
        if a == '88' and s['lat'] < 29.0: region = '奄美'
        out = {'region': region, 'lat': s['lat'], 'lon': s['lon'], 'name': s['name'], 'temp': mo['0500'][12]}
        for k, (el, ne, thr, above) in THRESH.items():
            if ne not in mo or any(v is None for v in mo[ne][:12]):
                out = None; break
            sd = fit_sd(dy[el], mo[ne][:12], thr, above, [3.0] * 12)
            out[k] = {'obs': mo[ne][12], 'sd': sd}
            out['_' + el] = dy[el]
        if out: res[sid] = out
    # 決まらなかった月の標準偏差は、決まった地点の中央値で埋め直す
    for k, (el, ne, thr, above) in THRESH.items():
        for m in range(12):
            vals = sorted(o[k]['sd'][m] for o in res.values() if o[k]['sd'][m] != 3.0)
            med = vals[len(vals) // 2] if vals else 3.0
            for o in res.values():
                if o[k]['sd'][m] == 3.0: o[k]['sd'][m] = med
    return res


# 年平均気温の上昇幅をそのまま最高・最低気温に当てると、リーフレットの都道府県平均の日数の増え方に比べて
# 猛暑日・真夏日は2割ほど多く、熱帯夜は1割ほど少なくなる（夏の昼は年平均ほど上がらず、夜はより上がる）。
# 64地域の 2℃・4℃上昇の日数の増え方の合計がリーフレットと合うように、全国一律の係数を掛ける。
K_SHIFT = {'0600': 0.92, '0700': 1.14}


def station_future(o, shift):
    """平年値を shift ℃ずらしたときの年間日数と年平均気温"""
    v = {'temp': o['temp'] + shift}
    for k, (el, ne, thr, above) in THRESH.items():
        base = sum(count(o['_' + el], 0, o[k]['sd'], thr, above))
        fut = sum(count(o['_' + el], shift * K_SHIFT[el], o[k]['sd'], thr, above))
        # モデルと平年の観測とのずれは差で打ち消す（平年値はそのまま再現する）
        v[k] = max(0.0, min(365.0, o[k]['obs'] + fut - base))
    return v


def mesh_pop(meshdir):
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
        for _ in range(n):
            r = f.read(rl)
            pop = float(r[slice(*off['PTN_2020'])] or 0)
            if pop <= 0: continue
            m = r[slice(*off['MESH_ID'])].decode()
            lat = int(m[:2]) / 1.5 + int(m[4]) / 12 + int(m[6]) / 120 + 1 / 240
            lon = int(m[2:4]) + 100 + int(m[5]) / 8 + int(m[7]) / 80 + 1 / 160
            yield r[slice(*off['SHICODE'])].decode().strip()[:5], lon, lat, pop


def main(nml, meshdir):
    sm = station_model(nml)
    print('stations', len(sm))
    keys = ['temp'] + list(THRESH)
    # 地点ごとに、現在（平年値）と各年・各シナリオの値
    sv = {}
    for sid, o in sm.items():
        r2, r4 = LEAF[o['region']][0], LEAF[o['region']][1]
        rec = {'now': station_future(o, 0.0)}
        for s, dT in ((2, r2), (4, r4)):
            for y in YEARS:
                rec[(s, y)] = station_future(o, dT * frac(s, y, G_NORMAL))
        rec['b20'] = station_future(o, r4 * (G_BASE - G_NORMAL) / (GWL[4][2090] - G_BASE))
        sv[sid] = rec
    json.dump({sid: {'n': sm[sid]['name'], 'r': sm[sid]['region'], 'now': sv[sid]['now'], 'b20': sv[sid]['b20'],
                     'e2': sv[sid][(2, 2090)], 'e4': sv[sid][(4, 2090)]} for sid in sv},
              open(os.environ.get('CLIM_DEBUG', '/dev/null'), 'w'), ensure_ascii=False)

    # 1km メッシュ → 近い3地点の距離重み付き → 市区町村の人口平均
    grid = {}
    for sid, o in sm.items(): grid.setdefault((int(o['lon'] * 2), int(o['lat'] * 2)), []).append(sid)

    def near3(lon, lat):
        cand = []
        for r in range(0, 12):
            gx, gy = int(lon * 2), int(lat * 2)
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if max(abs(dx), abs(dy)) != r: continue
                    for sid in grid.get((gx + dx, gy + dy), ()):
                        o = sm[sid]
                        d = math.hypot((o['lon'] - lon) * 111.32 * math.cos(math.radians(lat)), (o['lat'] - lat) * 110.95)
                        cand.append((d, sid))
            if len(cand) >= 3 and sorted(cand)[2][0] < r * 0.5 * 91: break
        return sorted(cand)[:3]

    slots = ['now'] + [(s, y) for s in (2, 4) for y in YEARS]
    acc = {}
    rain = {}
    for code, lon, lat, pop in mesh_pop(meshdir):
        nn = near3(lon, lat)
        w = [1 / max(d, 1.0) ** 2 for d, _ in nn]
        ws = sum(w)
        a = acc.setdefault(code, {'pop': 0.0, 'v': {}})
        a['pop'] += pop
        for sl in slots:
            for k in keys:
                val = sum(wi * sv[sid][sl][k] for wi, (_, sid) in zip(w, nn)) / ws
                a['v'][(sl, k)] = a['v'].get((sl, k), 0.0) + pop * val
        # 大雨の倍率は一番近い地点の地域で
        rg = sm[nn[0][1]]['region']
        rr = rain.setdefault(code, {})
        rr[rg] = rr.get(rg, 0) + pop
    MUNI = json.load(open('data/muni.json'))
    pref_of = {c[:2]: v['pref'] for c, v in MUNI.items()}
    muni = {}
    for code, a in acc.items():
        rg = max(rain[code].items(), key=lambda t: t[1])[0]
        # 北海道（振興局ごと）・鹿児島（奄美）・沖縄（島ごと）以外は、その市区町村の都道府県のリーフレット
        if code[:2] not in ('01', '46', '47') and code[:2] in pref_of: rg = pref_of[code[:2]]
        o = {'r': rg}
        for k in keys:
            nd = 1 if k == 'temp' else 0
            f = lambda x: round(x / a['pop'], nd) if nd else int(round(x / a['pop']))
            o[k] = [f(a['v'][('now', k)])] + [f(a['v'][((s, y), k)]) for s in (2, 4) for y in YEARS]
        muni[code] = o
    # 政令市の区など、メッシュが市のコードになっているところは市の値を入れる
    # 人口メッシュの市区町村コードがまとめられているところ（福島の 07999 など）は、役場付近の地名注記の位置で求める
    lp = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'muni_label_points.json')))
    for c, v in MUNI.items():
        if c in muni: continue
        for cand in (c[:4] + '0', c[:3] + '00'):
            if cand in muni: muni[c] = dict(muni[cand], w=1); break
        else:
            pts = lp.get(v['name'].split('郡')[-1]) or lp.get(v['name'])
            if not pts or c[:2] == '01' and int(c[2:]) >= 695: continue  # 北方領土は観測点がない
            lon, lat = pts[0]
            nn = near3(lon, lat)
            w = [1 / max(d, 1.0) ** 2 for d, _ in nn]
            o = {'r': pref_of[c[:2]] if c[:2] not in ('01', '46', '47') else sm[nn[0][1]]['region']}
            for k in keys:
                f = (lambda x: round(x, 1)) if k == 'temp' else (lambda x: int(round(x)))
                o[k] = [f(sum(wi * sv[sid][sl][k] for wi, (_, sid) in zip(w, nn)) / sum(w)) for sl in slots]
            muni[c] = o
    regions = {}
    for rg, (a2, a4, r2, r4) in LEAF.items():
        regions[rg] = {'dT': [a2, a4], 'rain': [r2, r4], 'ra': rain_area(rg)[0], 'rule': rain_area(rg)[1]}
    # 大雨の倍率は 20世紀末=1 からの進み具合。平年値の時期（2005年ごろ）は両シナリオ共通で 4℃上昇の式を使う
    rainf = {'now': round(frac(4, 2005), 3), **{s: [round(frac(s, y), 3) for y in YEARS] for s in (2, 4)}}
    out = {'years': YEARS, 'keys': keys, 'note': 'v[0]=平年値(1991-2020), v[1..6]=2℃上昇 YEARS, v[7..12]=4℃上昇 YEARS',
           'rainf': rainf, 'regions': regions, 'muni': muni}
    json.dump(out, open('data/climate.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print('muni', len(muni))


if __name__ == '__main__':
    main(*sys.argv[1:3])
