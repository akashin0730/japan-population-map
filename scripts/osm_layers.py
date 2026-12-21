"""OpenStreetMap（ODbL）から、発電所・送電線・変電所・お店・温泉・廃線跡・大きな工場を取り出す。
入手: download.openstreetmap.fr の日本8地方の抽出（scripts/camps.py と同じ）を
  osmium tags-filter -o x_<地方>.osm.pbf <地方>.pbf nwr/power=plant,generator,substation w/power=line \
    nwr/shop=convenience,supermarket,mall,department_store nwr/natural=hot_spring nwr/amenity=public_bath \
    nwr/highway=rest_area,services nwr/railway=abandoned,disused,razed nwr/man_made=works
  osmium export -f geojsonseq --add-unique-id=type_id x_<地方>.osm.pbf >> x.geojsonseq
usage: python3 scripts/osm_layers.py x.geojsonseq <出力フォルダ（tippecanoe 用の geojsonl も置く）>"""
import json, math, re, sys

R = lambda v: round(v, 5)


def centroid(g):
    t, c = g['type'], g['coordinates']
    if t == 'Point': return c
    pts = c if t == 'LineString' else c[0] if t == 'Polygon' else [p for poly in c for p in poly[0]] if t == 'MultiPolygon' else None
    if not pts: return None
    return [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]


def area_ha(g):
    """面の広さ（ha、おおよそ）。線や点は 0"""
    polys = [g['coordinates']] if g['type'] == 'Polygon' else g['coordinates'] if g['type'] == 'MultiPolygon' else []
    tot = 0
    for poly in polys:
        ring = poly[0]
        if len(ring) < 4: continue
        lat0 = math.radians(ring[0][1]); kx = 111320 * math.cos(lat0); ky = 110950
        a = 0
        for (x1, y1), (x2, y2) in zip(ring, ring[1:]): a += (x1 * kx) * (y2 * ky) - (x2 * kx) * (y1 * ky)
        tot += abs(a) / 2
    return tot / 10000


def mw(v):
    if not v: return None
    m = re.match(r'\s*([\d.]+)\s*(GW|MW|kW|W)?', str(v), re.I)
    if not m: return None
    x = float(m.group(1)); u = (m.group(2) or 'W').upper()
    return round(x * {'GW': 1000, 'MW': 1, 'KW': 0.001, 'W': 1e-6}[u], 2)


def volt(v):
    try: return max(int(x) for x in str(v).split(';') if x.strip().isdigit())
    except ValueError: return 0


def pt(c, props):
    return {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [R(c[0]), R(c[1])]}, 'properties': props}


def simplify(coords, tol=0.0003):
    out = [coords[0]]
    for p in coords[1:-1]:
        if abs(p[0] - out[-1][0]) > tol or abs(p[1] - out[-1][1]) > tol: out.append(p)
    out.append(coords[-1])
    return [[round(x, 4), round(y, 4)] for x, y in out]


SRC = {'solar': 'solar', 'wind': 'wind', 'hydro': 'hydro', 'nuclear': 'nuclear', 'coal': 'thermal', 'gas': 'thermal', 'oil': 'thermal',
       'biomass': 'bio', 'waste': 'bio', 'geothermal': 'geo'}
SEMI = re.compile(r'半導体|セミコンダクタ|ＳＥＭＩ|Semiconductor|JASM|TSMC|キオクシア|Kioxia|ラピダス|Rapidus|ルネサス|Renesas|マイクロン|Micron|SUMCO|ローム|ROHM|東芝デバイス|ソニーセミ|パワーデバイス|エルピーダ|ウエハ', re.I)


def main(src, outdir):
    seen = set()
    plants, wind, subs, shops, michi, onsen, works = [], [], [], [], [], [], []
    lines, rails = [], []
    for line in open(src, encoding='utf-8'):
        line = line.strip('\x1e\n')
        if not line: continue
        f = json.loads(line); p = f['properties']; g = f['geometry']
        oid = f.get('id', '')
        # 閉じた way は面（a…）と線（w…）の両方で出てくるので、面を優先して一度だけ使う
        key = oid[1:] if oid[:1] in 'aw' else oid
        if oid[:1] == 'w' and g['type'] == 'LineString' and g['coordinates'][0] == g['coordinates'][-1] and p.get('power') != 'line' and 'railway' not in p:
            continue
        name = p.get('name:ja') or p.get('name') or ''
        pw = p.get('power')
        if pw == 'plant':
            s = SRC.get(str(p.get('plant:source', '')).split(';')[0])
            out = mw(p.get('plant:output:electricity'))
            ha = area_ha(g)
            if not s: continue
            if s == 'solar' and not ((out or 0) >= 1 or ha >= 1.5): continue  # メガソーラー（1MW 以上の目安）
            c = centroid(g)
            if c and key not in seen:
                seen.add(key); q = {'n': name, 's': s}
                if out: q['mw'] = out
                if s == 'solar' and not out: q['ha'] = round(ha, 1)
                if p.get('operator'): q['o'] = p['operator']
                plants.append(pt(c, q))
        elif pw == 'generator' and p.get('generator:source') == 'wind':
            c = centroid(g)
            if c: wind.append(pt(c, {'n': name}))
        elif pw == 'substation':
            v = volt(p.get('voltage'))
            if v < 154000 and not (name and v >= 66000): continue
            c = centroid(g)
            if c and key not in seen:
                seen.add(key); subs.append(pt(c, {'n': name, 'v': v // 1000, 'o': p.get('operator', '')}))
        elif pw == 'line' and g['type'] == 'LineString':
            v = volt(p.get('voltage'))
            if v >= 154000:
                lines.append({'type': 'Feature', 'geometry': {'type': 'LineString', 'coordinates': simplify(g['coordinates'])},
                              'properties': {'v': v // 1000, 'n': name}})
        elif p.get('shop') in ('convenience', 'supermarket', 'mall', 'department_store'):
            c = centroid(g)
            if c and key not in seen:
                seen.add(key)
                shops.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [R(c[0]), R(c[1])]},
                              'properties': {'n': name, 'k': {'convenience': 'c', 'supermarket': 's'}.get(p['shop'], 'm'), 'b': p.get('brand:ja') or p.get('brand') or ''}})
        elif p.get('highway') in ('rest_area', 'services') and '道の駅' in name:
            c = centroid(g)
            if c and key not in seen: seen.add(key); michi.append(pt(c, {'n': name}))
        elif p.get('natural') == 'hot_spring' or (p.get('amenity') == 'public_bath' and (p.get('bath:type') in ('onsen', 'hot_spring') or '温泉' in name)):
            c = centroid(g)
            if c and key not in seen: seen.add(key); onsen.append(pt(c, {'n': name}))
        elif p.get('railway') in ('abandoned', 'disused', 'razed') and g['type'] == 'LineString':
            rails.append({'type': 'Feature', 'geometry': {'type': 'LineString', 'coordinates': simplify(g['coordinates'])},
                          'properties': {'n': p.get('name:ja') or p.get('name') or '', 'k': p['railway']}})
        elif False and p.get('man_made') == 'works':  # 工場は OSM の登録が少ないので使わない（scripts/semis.py の手作業の一覧を使う）
            ha = area_ha(g)
            semi = bool(SEMI.search(name + ' ' + p.get('operator', '') + ' ' + p.get('product', '')))
            if ha < 10 and not semi: continue  # 10ha 以上の大きな工場と、半導体関係
            c = centroid(g)
            if c and key not in seen:
                seen.add(key); works.append(pt(c, {'n': name, 'ha': round(ha), 'o': p.get('operator', ''), **({'semi': 1} if semi else {})}))
    def dump(feats, name):
        json.dump({'type': 'FeatureCollection', 'features': feats}, open(f'data/{name}.geojson', 'w'), ensure_ascii=False, separators=(',', ':'))
        print(name, len(feats))
    dump(plants + [dict(w, properties=dict(w['properties'], s='turbine')) for w in wind], 'power_plants')
    dump(subs, 'substations')
    dump(lines, 'power_lines')
    # 道の駅は scripts/michinoeki.py（国交省の登録一覧＋OSMの位置）で作る
    dump(onsen, 'onsen')
    dump(rails, 'rail_abandoned')
    with open(f'{outdir}/shops.geojsonl', 'w') as f:
        for s in shops: f.write(json.dumps(s, ensure_ascii=False) + '\n')
    print('shops', len(shops))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
