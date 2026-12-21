"""開発計画（建設業DB）→ data/projects.geojson

入力: akashin0730/construction-db の public/data/project_construction.parquet
      （民間・公共の建設物件。誰が（建築主・設計・施工）・どこで・何を建てるか。scripts/projects.py が毎日集める）
usage: python3 scripts/build_projects.py <construction-db>/public/data/project_construction.parquet
       （pip install duckdb が要る。URL https://raw.githubusercontent.com/akashin0730/construction-db/main/public/data/project_construction.parquet も渡せる）

出典ごとの扱い:
  東京都・都内の区市の標識設置届（CC BY 4.0）、横浜市・千葉市の標識設置届の一覧 → 建物の住所の位置（g なし）
  建設業の新聞の見出し・各社のプレスリリース → 見出しから読んだ市区町村の中心（g=1）。本文は持たず、見出し（n）と出典のリンクだけ

各点の属性:
  n 物件名（届出の建物名、または見出し）, s 段階（計画（届出）・計画・落札・受注・着工・上棟・竣工）, d 日付（届出日・記事の日付）,
  k 分類（r 住宅, o 事務所・お店・ホテル, l 物流・工場・データセンター, p 学校・役所など公共, x そのほか・不明）,
  u 用途, f 階数, a 延べ面積（㎡）, h 戸数, o 建築主（施主）, ds 設計, c 施工, g 1 = 位置は市区町村の中心, sn 出典の名前, url 出典のURL
"""
import json, math, re, sys
import duckdb

PUBLIC = re.compile(r'(市|区|町|村|都|道|府|県|省|庁|機構|国立大学|公社|組合)$')


def kind(use, name, owner):
    t = f'{use or ""} {name or ""}'
    if re.search(r'共同住宅|住宅|共住|マンション|アパート|寄宿舎|長屋|レジデンス|寮|\d+戸', t):
        return 'r'
    if re.search(r'物流|倉庫|工場|データセンター|プラント|研究所', t):
        return 'l'
    if re.search(r'学校|校舎|小学|中学|中改築|小改築|高校|大学|庁舎|水路|道路|橋|下水|河川|病院|図書館|保育|老人|福祉|体育館|消防|美術館|博物館', t) or (owner and PUBLIC.search(owner)):
        return 'p'
    if re.search(r'事務所|店舗|ホテル|商業|再開発|ビル|オフィス|物販|飲食|複合', t):
        return 'o'
    return 'x'


def main(src):
    rows = duckdb.sql(f"""
        SELECT name, stage, date, use, floors, area, units, owner, designer, contractor, lat, lon, geo_level, source, source_name, source_url
        FROM '{src}' WHERE lat IS NOT NULL AND lon IS NOT NULL ORDER BY date DESC""").fetchall()
    feats, seen = [], {}
    for (name, stage, date, use, floors, area, units, owner, designer, contractor, lat, lon, geo, source, sname, url) in rows:
        p = {'n': name or '（名前なし）', 's': stage, 'd': date.isoformat() if date else None, 'k': kind(use, name, owner)}
        for k, v in (('u', use), ('o', owner), ('ds', designer), ('c', contractor), ('sn', sname), ('url', url)):
            if v and str(v) != 'nan':
                p[k] = str(v).strip()
        for k, v in (('f', floors), ('a', area), ('h', units)):
            if v is not None and v == v and v > 0:
                p[k] = round(v) if k != 'a' else round(v, 1)
        if geo != 'address':
            p['g'] = 1
            # 同じ市区町村の中心に重なる点を、少しずつ渦巻き状にずらす（約250mずつ）
            key = (round(lat, 4), round(lon, 4))
            i = seen[key] = seen.get(key, -1) + 1
            if i:
                r, t = 0.0025 * math.sqrt(i), i * 2.4
                lat, lon = lat + r * math.sin(t), lon + r * math.cos(t) / math.cos(math.radians(lat))
        feats.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(lon, 6), round(lat, 6)]}, 'properties': p})
    json.dump({'type': 'FeatureCollection', 'features': feats}, open('data/projects.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))
    from collections import Counter
    print(len(feats), Counter(f['properties']['k'] for f in feats), Counter('g' in f['properties'] for f in feats))


if __name__ == '__main__':
    main(sys.argv[1])
