"""「帰れる？」（kaeri.html）に使う時刻表データを集める

  1. GTFSデータリポジトリ（https://gtfs-data.jp/）の API にある全フィード
  2. 公共交通オープンデータセンターのカタログ（https://ckan.odpt.org/）のうち、
     登録なしで使えて営利利用もできるもの（CC BY 4.0・CC0・公共データ利用規約）
     （公共交通オープンデータ基本ライセンス・チャレンジ限定ライセンスのデータは取り込まない）

usage: python3 scripts/fetch_gtfs.py <保存先フォルダ>
  → <保存先>/gtfs/*.zip, gtfs2/*.zip, flex/*.zip（予約制の交通）, sources.json（出典の一覧）
"""
import collections, concurrent.futures as cf, gzip, html, json, os, re, sys, urllib.parse, urllib.request

REPO = 'https://api.gtfs-data.jp/v2/files'
CKAN = 'https://ckan.odpt.org'


def get(url):
    url = urllib.parse.quote(url, safe=':/?=&%.*')
    err = None
    for _ in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()
            return gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b
        except Exception as e:
            err = e
    print('取得できない', url[:120], err)
    return b''


def main(out):
    for d in ('gtfs', 'gtfs2', 'flex'): os.makedirs(f'{out}/{d}', exist_ok=True)
    jobs = []
    for x in json.loads(get(REPO))['body']:
        jobs.append((f"gtfs/{x['organization_id']}__{x['feed_id']}.zip", x['file_url'],
                     {'n': f"{x['organization_name']}「{x['feed_name']}」", 'l': x['feed_license_id'], 'u': x['feed_page_url']}))
    with cf.ThreadPoolExecutor(8) as ex:
        text = lambda u: get(u).decode('utf-8', 'replace')
        ids = set()
        for t in ex.map(lambda p: text(f'{CKAN}/dataset/?page={p}'), range(1, 60)):
            ids |= set(re.findall(r'href="(/dataset/[a-z0-9_\-]+)"', t))
        ids = sorted(ids); res = []
        for i, t in zip(ids, ex.map(lambda i: text(CKAN + i), ids)):
            m = re.search(r'rel="dc:rights"[^>]*>(.*?)<', t, re.S); lic = html.unescape(m.group(1)).strip() if m else ''
            if not lic.startswith(('Creative', 'CC', '公共データ')): continue
            title = html.unescape(re.search(r'<title>(.*?)</title>', t, re.S).group(1)).split(' - ')[0].strip()
            res += [(i, title, lic, r) for r in sorted(set(re.findall(i + r'/resource/[0-9a-f\-]+', t)))]
        groups = collections.defaultdict(dict)
        for (i, title, lic, r), t in zip(res, ex.map(lambda a: text(CKAN + a[3]), res)):
            for u in set(re.findall(r'https?://api-public\.odpt\.org[^"\s<>]+\.zip[^"\s<>]*', html.unescape(t))):
                p, _, q = u.partition('?'); d = re.search(r'date=(\d+)', q)
                groups[p][d.group(1) if d else '0'] = (u, {'n': title, 'l': lic, 'u': CKAN + i})
        for p, v in groups.items():
            if 'Pathway' in p: continue  # 駅構内のデータ
            k = re.sub(r'.*/files/', '', p).replace('/', '_')[:-4]
            for d in sorted(v, reverse=True)[:2]:  # 新しい版が先の日付から始まることがあるので2つ取る
                jobs.append((f"{'flex' if '/Demand/' in p else 'gtfs2'}/{k}@{d}.zip", v[d][0], v[d][1]))

        def save(j):
            b = get(j[1])
            if b[:2] != b'PK': return None
            open(f'{out}/{j[0]}', 'wb').write(b); return j
        done = [j for j in ex.map(save, jobs) if j]
    json.dump({j[0]: j[2] for j in done}, open(f'{out}/sources.json', 'w'), ensure_ascii=False, indent=0)
    print('保存', len(done), '/', len(jobs))


if __name__ == '__main__':
    main(sys.argv[1])
