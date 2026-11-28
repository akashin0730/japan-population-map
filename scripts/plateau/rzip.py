"""Read a remote zip by HTTP Range: list entries, fetch single members."""
import struct, zlib, urllib.request

def rng(url, a, b):
    req = urllib.request.Request(url, headers={'Range': f'bytes={a}-{b}'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()

def head_size(url):
    req = urllib.request.Request(url, method='HEAD')
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers['Content-Length'])

def listing(url, size=None):
    size = head_size(url)
    tail = rng(url, max(0, size - 70000), size - 1)
    i = tail.rfind(b'PK\x05\x06')
    cd_n, cd_size, cd_off = struct.unpack('<HII', tail[i+10:i+20])
    j = tail.rfind(b'PK\x06\x06')
    if j >= 0:
        cd_n, cd_size, cd_off = struct.unpack('<QQQ', tail[j+32:j+56])
    cd = rng(url, cd_off, cd_off + cd_size - 1)
    out, p = [], 0
    while p < len(cd) and cd[p:p+4] == b'PK\x01\x02':
        meth, = struct.unpack('<H', cd[p+10:p+12])
        csz, usz = struct.unpack('<II', cd[p+20:p+28])
        nl, el, cl = struct.unpack('<HHH', cd[p+28:p+34])
        off, = struct.unpack('<I', cd[p+42:p+46])
        name = cd[p+46:p+46+nl].decode('utf-8', 'replace')
        ex = cd[p+46+nl:p+46+nl+el]; q = 0
        while q + 4 <= len(ex):
            hid, hl = struct.unpack('<HH', ex[q:q+4]); dat = ex[q+4:q+4+hl]
            if hid == 1:
                vals = []; k = 0
                for v in (usz, csz, off):
                    if v == 0xFFFFFFFF: vals.append(struct.unpack('<Q', dat[k:k+8])[0]); k += 8
                    else: vals.append(v)
                usz, csz, off = vals
            q += 4 + hl
        out.append({'name': name, 'meth': meth, 'csz': csz, 'usz': usz, 'off': off})
        p += 46 + nl + el + cl
    return out

def member(url, e):
    h = rng(url, e['off'], e['off'] + 29)
    nl, el = struct.unpack('<HH', h[26:30])
    start = e['off'] + 30 + nl + el
    data = rng(url, start, start + e['csz'] - 1)
    return zlib.decompress(data, -15) if e['meth'] == 8 else data
