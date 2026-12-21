"""開発候補（道の駅ホテル）用に、OpenStreetMap（ODbL）から宿泊施設と観光の見どころを取り出す。
入手: https://download.openstreetmap.fr/extracts/asia/japan/<地方>-latest.osm.pbf（8地方）
usage: python3 scripts/kaihatsu_osm.py <pbfのフォルダ> <出力 jsonl>
出力（1行1件）: {"k": 種類, "x": 経度, "y": 緯度, "n": 名前}
  k = hotel（ホテル・旅館・民宿・ゲストハウス・モーテル・ホステル）
      sight（観光名所・展望・テーマパーク・博物館・動物園・水族館）
      ski（スキー場）、beach（海水浴場・砂浜）
      shop（スーパー・ショッピングモール・百貨店）、univ（大学・短大・専門学校）
      onsen（温泉・源泉。街の銭湯は入れない: natural=hot_spring か、名前に「温泉」「湯」がある公衆浴場で bath:type が onsen のもの・名前に温泉）
"""
import json, os, sys
import osmium

HOTEL = {'hotel', 'guest_house', 'motel', 'hostel', 'apartment', 'chalet'}
SIGHT = {'attraction', 'viewpoint', 'theme_park', 'museum', 'zoo', 'aquarium'}


def kind(t):
    tv = t.get('tourism')
    if tv in HOTEL: return 'hotel'
    if tv in SIGHT: return 'sight'
    if t.get('landuse') == 'winter_sports': return 'ski'
    if t.get('natural') == 'hot_spring': return 'onsen'
    if t.get('shop') in ('supermarket', 'mall', 'department_store'): return 'shop'
    if t.get('amenity') in ('university', 'college'): return 'univ'
    if t.get('amenity') == 'public_bath' and (t.get('bath:type') == 'onsen' or '温泉' in t.get('name', '')): return 'onsen'
    if t.get('leisure') == 'beach_resort' or t.get('natural') == 'beach': return 'beach'
    return None


def main(src, out):
    seen = set()
    with open(out, 'w') as f:
        for fn in sorted(os.listdir(src)):
            if not fn.endswith('.pbf'): continue
            fp = osmium.FileProcessor(os.path.join(src, fn)).with_locations() \
                .with_filter(osmium.filter.KeyFilter('tourism', 'landuse', 'leisure', 'natural', 'amenity', 'shop'))
            n = 0
            for o in fp:
                if o.is_relation(): continue
                k = kind(o.tags)
                if not k: continue
                key = (o.type_str(), o.id)
                if key in seen: continue
                seen.add(key)
                if o.is_node():
                    if not o.location.valid(): continue
                    x, y = o.location.lon, o.location.lat
                else:
                    pts = [(nd.lon, nd.lat) for nd in o.nodes if nd.location.valid()]
                    if not pts: continue
                    x = sum(p[0] for p in pts) / len(pts); y = sum(p[1] for p in pts) / len(pts)
                    if k == 'beach' and len(pts) < 8: continue
                    # 大学は敷地の面とキャンパス内の建物が両方あるので、名前のない面・建物は数えない
                    if k == 'univ' and not o.tags.get('name'): continue
                f.write(json.dumps({'k': k, 'x': round(x, 5), 'y': round(y, 5), 'n': o.tags.get('name', '')}, ensure_ascii=False) + '\n')
                n += 1
            print(fn, n, file=sys.stderr)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
