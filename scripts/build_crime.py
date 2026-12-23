"""街頭犯罪（窃盗7手口）の発生件数 → data/muni_stats.json の "crime" と data/crime_chome.json

出典: 各都道府県警察「犯罪発生情報（犯罪オープンデータ）」
  ひったくり・車上ねらい・部品ねらい・自動販売機ねらい・自動車盗・オートバイ盗・自転車盗 の7手口を、
  都道府県ごとに年ごとのCSVで公開している（全国共通の項目: 罪名, 手口, …, 市区町村コード, 都道府県, 市区町村, 町丁目, 発生年月日, …）。
  空き巣・強盗などは含まれない。都道府県ごとに一番新しい年（1年分）を使う。
  取り込んだ都道府県と各警察のページの URL は about.html の出典表に一覧がある（2026年12月時点で44都道府県）。

使い方: python3 build_crime.py <rawdir>   （rawdir/<都道府県コード2桁>/*.csv）
  → data/muni_stats.json の crime: muni[code] = {v: 人口千人あたり件数, n: 件数, k: 手口別件数(7), y: 年}
  → data/crime_chome.json: {市区町村コード: {町丁目名(正規化): 件数}}
"""
import collections, csv, glob, io, json, os, re, sys, unicodedata

KINDS = ['ひったくり', '車上ねらい', '部品ねらい', '自動販売機ねらい', '自動車盗', 'オートバイ盗', '自転車盗']
KN = '〇一二三四五六七八九'


def kan2num(s):
    if not s: return 0
    if s == '十': return 10
    if '十' in s:
        a, b = s.split('十', 1)
        return (KN.index(a) if a else 1) * 10 + (KN.index(b) if b else 0)
    return int(''.join(str(KN.index(c)) for c in s))


def norm(s):
    """町丁目名をそろえる（全角→半角、漢数字の丁目→数字、空白除去）。app.js の normChome と同じ処理"""
    s = unicodedata.normalize('NFKC', s or '').replace(' ', '').replace('　', '')
    s = re.sub(r'([〇一二三四五六七八九十]+)丁目', lambda m: str(kan2num(m.group(1))) + '丁目', s)
    s = re.sub(r'^(大字|字)', '', s)
    return s


def read(path):
    b = open(path, 'rb').read()
    for enc in ('utf-8-sig', 'cp932'):
        try: t = b.decode(enc); break
        except UnicodeDecodeError: pass
    else: t = b.decode('cp932', 'ignore')
    t = t.replace('\r\n', '\n').replace('\r', '\n')
    head = t.split('\n', 1)[0]
    delim = '\t' if head.count('\t') > head.count(',') else ','
    rows = list(csv.reader(io.StringIO(t), delimiter=delim))
    if not rows or '手口' not in ''.join(rows[0]): return None, []
    h = [unicodedata.normalize('NFKC', c).strip() for c in rows[0]]
    def col(*names):
        for i, c in enumerate(h):
            if any(n in c for n in names): return i
        return None
    ix = dict(kind=col('手口'), code=col('市区町村コード'), pref=col('都道府県'), city=col('市区町村(発生地)', '市区町村（発生地）'),
              cho=col('町丁目'), date=col('発生年月日'))
    if ix['city'] is None:
        ix['city'] = next(i for i, c in enumerate(h) if c.startswith('市区町村') and 'コード' not in c)
    return ix, rows[1:]


def year_of(d):
    m = re.match(r'\s*(\d{4})', d or '')
    return int(m.group(1)) if m else None


def main(rawdir):
    muni = json.load(open('data/muni.json'))
    byname = collections.defaultdict(list)
    for c, o in muni.items(): byname[(o['pref'], o['name'])].append(c)
    # recs[pref][year] = list of (kind, code, city, cho)
    recs = collections.defaultdict(lambda: collections.defaultdict(list))
    kinds_seen = collections.defaultdict(lambda: collections.defaultdict(set))
    for pdir in sorted(glob.glob(os.path.join(rawdir, '[0-9][0-9]'))):
        pp = os.path.basename(pdir)
        for f in sorted(glob.glob(os.path.join(pdir, '*.csv'))):
            if open(f, 'rb').read(4) == b'%PDF': continue
            ix, rows = read(f)
            if not ix: continue
            ys = collections.Counter(year_of(r[ix['date']]) for r in rows if len(r) > ix['date'])
            if not ys: continue
            fy = ys.most_common(1)[0][0]
            if fy is None: continue
            for r in rows:
                if len(r) <= max(v for v in ix.values() if v is not None): continue
                k = unicodedata.normalize('NFKC', r[ix['kind']]).strip()
                k = {'自販機ねらい': '自動販売機ねらい', 'オートバイ盗み': 'オートバイ盗'}.get(k, k)
                if k not in KINDS: continue
                code = re.sub(r'\D', '', r[ix['code']]) if ix['code'] is not None else ''
                recs[pp][fy].append((k, code[:5], r[ix['city']].strip(), r[ix['cho']].strip() if ix['cho'] is not None else ''))
                kinds_seen[pp][fy].add(k)
    out_muni, chome, prefs, used = {}, collections.defaultdict(lambda: collections.Counter()), {}, {}
    unmatched = collections.Counter()
    for pp, years in sorted(recs.items()):
        ok = [y for y in years if len(kinds_seen[pp][y]) >= 4]  # 件数0の手口はファイルが空なので、4手口以上あれば1年分とみなす
        if not ok: continue
        y = max(ok)
        used[pp] = y
        cnt = collections.defaultdict(lambda: [0] * 7)
        whole = {}
        for k, code, city, cho in years[y]:
            # 先頭の 0 が落ちたコードがある（北海道岩見沢市 012106 → 12106 は千葉市緑区と同じになる）。
            # 県が合わなければ 0 を補い、それでも合わなければ市区町村の名前で探す
            if code[:2] != pp: code = ('0' + code)[:5]
            if code[:2] != pp or code not in muni:
                pref = next((o['pref'] for o in muni.values() if o['code'][:2] == pp), '')
                cands = byname.get((pref, city)) or byname.get((pref, re.sub(r'^.+?郡', '', city)))
                if cands: code = cands[0]
                else:
                    # 区の再編（浜松市 2024年など）で地図の区と合わないときは市全体にまとめる
                    m = re.match(r'^(.+?市)', city)
                    wards = [c for c, o in muni.items() if m and o['pref'] == pref and o['name'].startswith(m.group(1)) and o['name'] != m.group(1)]
                    if not wards:
                        unmatched[(pp, code, city)] += 1; continue
                    code = 'W' + m.group(1)
                    whole.setdefault(code, wards)
            cnt[code][KINDS.index(k)] += 1
            if cho: chome[code][norm(cho)] += 1
        pref_name = next(o['pref'] for o in muni.values() if o['code'][:2] == pp)
        # 市全体にまとめたもの: 区の件数もすべて足し合わせ、市全体の値を各区に入れる
        for w, wards in whole.items():
            ks = cnt.pop(w)
            for c in wards:
                if c in cnt:
                    ks = [a + b for a, b in zip(ks, cnt.pop(c))]
                chome[w].update(chome.pop(c, {}))
            pop = sum(muni[c].get('p2025') or 0 for c in wards)
            for c in wards:
                out_muni[c] = {'v': round(1000 * sum(ks) / pop, 2), 'n': sum(ks), 'k': ks, 'y': y, 'w': 1}
                chome[c] = chome[w]
            chome.pop(w)
            tp_w, tn_w = pop, sum(ks)
            prefs.setdefault('_w' + pp, [0, 0]); prefs['_w' + pp][0] += tp_w; prefs['_w' + pp][1] += tn_w
        tp = tn = 0
        if '_w' + pp in prefs: tp, tn = prefs.pop('_w' + pp)
        for c, ks in cnt.items():
            pop = muni[c].get('p2025') or muni[c].get('p2020') or 0
            n = sum(ks)
            if pop > 0: out_muni[c] = {'v': round(1000 * n / pop, 2), 'n': n, 'k': ks, 'y': y}
            tp += pop; tn += n
        # 発生ゼロの市町村も 0 で載せる（データのある県だけ）
        for c, o in muni.items():
            if c[:2] == pp and c not in out_muni and (o.get('p2025') or 0) > 0:
                out_muni[c] = {'v': 0, 'n': 0, 'k': [0] * 7, 'y': y}
                tp += o['p2025']
        prefs[pref_name] = round(1000 * tn / tp, 2)
    # 政令市の「市」コード（区に分かれている）で来たものは区に振らない（件数は市全体に入っているので、区の値がない場合だけ使う）
    stats = json.load(open('data/muni_stats.json'))
    stats['crime'] = {'year': '都道府県ごとに最新の1年', 'muni': out_muni, 'pref': prefs, 'years': used}
    json.dump(stats, open('data/muni_stats.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    json.dump({c: dict(v) for c, v in sorted(chome.items())}, open('data/crime_chome.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print('prefs', len(used), used)
    print('muni', len(out_muni), 'chome', sum(len(v) for v in chome.values()))
    print('unmatched', sum(unmatched.values()), unmatched.most_common(15))


if __name__ == '__main__':
    main(sys.argv[1])
