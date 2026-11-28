"""Add cell area (km2) property 'a' to mesh GeoJSONSeq. usage: add_area.py IN OUT"""
import sys, json, math
with open(sys.argv[1]) as f, open(sys.argv[2], 'w') as o:
    for line in f:
        ft = json.loads(line)
        (x0, y0), _, (x1, y1) = ft['geometry']['coordinates'][0][:3]
        ft['properties']['a'] = round((x1 - x0) * 111.32 * math.cos(math.radians((y0 + y1) / 2)) * (y1 - y0) * 110.95, 4)
        o.write(json.dumps(ft, separators=(',', ':')) + '\n')
