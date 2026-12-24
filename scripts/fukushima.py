"""将来推計人口メッシュの SHICODE で 07999 とまとめられている福島県の浜通りなど13市町村を、
メッシュの中心の位置から市町村に分ける（境界は tiles/muni.pmtiles、2020年の市区町村）。

使い方: from fukushima import fix;  code = fix(code, lon, lat)   （07999 以外はそのまま返す）
"""
import gzip, math

CODES = {'07204', '07209', '07212', '07541', '07542', '07543', '07544', '07545', '07546', '07547', '07548', '07561', '07564'}
_shapes = None


def _load(path='tiles/muni.pmtiles', z=10):
    import mapbox_vector_tile as mvt
    from pmtiles.reader import MmapSource, all_tiles
    from shapely import transform
    from shapely.geometry import shape
    out = []
    with open(path, 'rb') as fh:
        for (tz, tx, ty), data in all_tiles(MmapSource(fh)):
            if tz != z: continue
            lay = mvt.decode(gzip.decompress(data)).get('muni')
            if not lay: continue
            ext, n = lay['extent'], 2 ** z
            def ll(xs, ys):  # MVT の y は上向き（mapbox_vector_tile の既定）
                return ([(tx + a / ext) / n * 360 - 180 for a in xs],
                        [math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (ty + 1 - b / ext) / n)))) for b in ys])
            for f in lay['features']:
                if f['properties'].get('code') in CODES and f['geometry']['type'] in ('Polygon', 'MultiPolygon'):
                    g = shape(f['geometry']).buffer(0)
                    out.append((f['properties']['code'], transform(g, ll, interleaved=False)))
    return out


def fix(code, lon, lat):
    global _shapes
    if code != '07999': return code
    from shapely.geometry import Point
    if _shapes is None: _shapes = _load()
    p = Point(lon, lat)
    # 中心が海の上などで どの市町村にも入らないときは、一番近い市町村
    return min(_shapes, key=lambda s: s[1].distance(p))[0]
