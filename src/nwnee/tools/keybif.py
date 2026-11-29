"""NWN の KEY/BIF と ERF(MOD/NWM/HAK) の読み出し。
使い方:
  keybif.py list <key> [正規表現]
  keybif.py get <key> <resref.ext> <出力先>
  keybif.py erflist <erf> [正規表現]
  keybif.py erfget <erf> <resref.ext|正規表現> <出力フォルダ>
"""
import os, re, struct, sys

GAME = r"L:\Games\GOG\TocaRaceDriver3\Neverwinter Nights Enhanced Edition"

RESTYPES = {
    1: 'bmp', 3: 'tga', 4: 'wav', 6: 'plt', 7: 'ini', 10: 'txt', 2002: 'mdl', 2009: 'nss', 2010: 'ncs',
    2012: 'are', 2013: 'set', 2014: 'ifo', 2015: 'bic', 2016: 'wok', 2017: '2da', 2018: 'tlk',
    2022: 'txi', 2023: 'git', 2025: 'uti', 2027: 'utc', 2029: 'dlg', 2030: 'itp', 2032: 'utt',
    2033: 'dds', 2035: 'uts', 2036: 'ltr', 2037: 'gff', 2038: 'fac', 2040: 'ute', 2042: 'utd',
    2044: 'utp', 2045: 'dft', 2046: 'gic', 2047: 'gui', 2051: 'utm', 2052: 'dwk', 2053: 'pwk',
    2056: 'jrl', 2058: 'utw', 2060: 'ssf', 2064: 'ndb', 2065: 'ptm', 2066: 'ptt', 2067: 'bak',
    2070: 'xbc', 2072: 'gr2', 3000: 'osc', 3001: 'usc', 3002: 'trn', 3003: 'utr', 3004: 'uen',
    3005: 'ult', 3006: 'sef', 3007: 'pfx', 3008: 'cam', 3009: 'lfx', 3010: 'bfx', 3011: 'upe',
    3012: 'ros', 3013: 'rst', 3014: 'ifx', 3015: 'pfb', 3016: 'zip', 3017: 'wmp', 3018: 'bbx',
    3019: 'tfx', 3020: 'wlk', 3021: 'xml', 3022: 'scc', 3033: 'ptx', 3034: 'ltx', 3035: 'trx',
    4000: 'mdb', 4001: 'mda', 4002: 'spt', 4003: 'gr2', 4004: 'fxa', 4005: 'fxe', 4007: 'jpg',
    4008: 'pwc', 9996: 'ids', 9997: 'erf', 9998: 'bif', 9999: 'key',
    2000: 'plh', 2001: 'tex', 2003: 'thg', 2005: 'fnt', 2007: 'lua', 2008: 'slt', 2011: 'mod',
    2024: 'bti', 2026: 'btc', 2028: 'btd', 2031: 'btg', 2034: 'btt', 2039: 'bte', 2041: 'btd',
    2043: 'btp', 2048: 'btm', 2049: 'utm', 2050: 'mdb', 2054: 'mod', 2055: 'utg', 2057: 'sav',
    2059: '4pc', 2061: 'ndb', 2068: 'dat', 2069: 'shd', 2071: 'wbm', 2073: 'nwm', 2074: 'ttf',
    2075: 'ttc', 2076: 'cut', 2077: 'ka', 2078: 'jpg', 2079: 'ico', 2080: 'ogg', 2081: 'spt',
    2082: 'spw', 2083: 'wfx', 2084: 'ugm', 2085: 'qdb', 2086: 'qst', 2087: 'npc', 2088: 'spn',
    2089: 'utx', 2090: 'mmd', 2091: 'smm', 2092: 'uta', 2093: 'mde', 2094: 'mdv', 2095: 'mda',
    2096: 'mba', 2097: 'oct', 2098: 'bfx', 2099: 'pdb', 2100: 'TheWitcherSave', 2101: 'pvs',
    2102: 'cfx', 2103: 'luc', 2105: 'prb', 2106: 'cam', 2107: 'vds', 2108: 'bin', 2109: 'wob',
    2110: 'api', 2111: 'properties', 2112: 'png',
}
EXT2TYPE = {}
for k, v in RESTYPES.items():
    EXT2TYPE.setdefault(v, k)


def ext(t):
    return RESTYPES.get(t, 't%d' % t)


class Key:
    def __init__(self, path):
        self.path = path
        d = open(path, 'rb').read()
        sig, ver, nbif, nkey, offfile, offkey, by, bd = struct.unpack_from('<4s4sIIIIII', d, 0)
        self.bifs = []
        for i in range(nbif):
            fsize, nameoff, namesize = struct.unpack_from('<IIH', d, offfile + i * 12)[:3]
            if ver == b'V1.1':
                # EE: 4+4+2 + 2 drives? 実際は V1 と同じ並び
                pass
            name = d[nameoff:nameoff + namesize].split(b'\0')[0].decode('latin-1').replace('\\', os.sep)
            self.bifs.append(name)
        self.res = []
        if ver == b'V1.1':
            ksz = 16 + 2 + 4 + 4  # resref16, type2, id4, flags4 ?
        else:
            ksz = 22
        for i in range(nkey):
            o = offkey + i * (22 if ver != b'V1.1' else 26)
            rr = d[o:o + 16].split(b'\0')[0].decode('latin-1').lower()
            t, rid = struct.unpack_from('<HI', d, o + 16)
            self.res.append((rr, t, rid))
        self.ver = ver

    def bif_path(self, idx):
        p = self.bifs[idx]
        base = os.path.dirname(self.path)
        cand = os.path.join(os.path.dirname(base), p)
        if os.path.exists(cand):
            return cand
        cand = os.path.join(base, os.path.basename(p))
        return cand

    def read(self, rr, t):
        for r, tt, rid in self.res:
            if r == rr and tt == t:
                return read_bif(self.bif_path(rid >> 20), rid & 0xFFFFF)
        return None


_bifcache = {}


def bif_table(path):
    if path in _bifcache:
        return _bifcache[path]
    f = open(path, 'rb')
    h = f.read(20)
    sig, ver, nvar, nfix, offvar = struct.unpack('<4s4sIII', h)
    f.seek(offvar)
    tab = {}
    if ver == b'V1.1':
        sz = 20
    else:
        sz = 16
    raw = f.read(nvar * sz)
    for i in range(nvar):
        rid, off, size, t = struct.unpack_from('<IIII', raw, i * sz)
        tab[rid & 0xFFFFF] = (off, size, t)
    _bifcache[path] = (path, tab)
    return _bifcache[path]


def read_bif(path, idx):
    p, tab = bif_table(path)
    off, size, t = tab[idx]
    with open(p, 'rb') as f:
        f.seek(off)
        return f.read(size)


class Erf:
    def __init__(self, path):
        self.path = path
        f = open(path, 'rb')
        h = f.read(160)
        sig, ver, nlang, lsize, nent, offloc, offkey, offres = struct.unpack_from('<4s4sIIIIII', h, 0)
        self.sig, self.ver = sig, ver
        f.seek(offkey)
        if ver == b'V1.0':
            rlen, ksz = 16, 24
        else:
            rlen, ksz = 32, 40
        kraw = f.read(nent * ksz)
        f.seek(offres)
        rraw = f.read(nent * 8)
        self.ents = []
        for i in range(nent):
            rr = kraw[i * ksz:i * ksz + rlen].split(b'\0')[0].decode('latin-1').lower()
            rid, t = struct.unpack_from('<IH', kraw, i * ksz + rlen)
            off, size = struct.unpack_from('<II', rraw, i * 8)
            self.ents.append((rr, t, off, size))
        f.seek(offloc)
        self.locraw = f.read(lsize)
        self.nlang = nlang
        self.header = h

    def read(self, rr, t):
        for r, tt, off, size in self.ents:
            if r == rr and tt == t:
                with open(self.path, 'rb') as f:
                    f.seek(off)
                    return f.read(size)
        return None

    def items(self):
        with open(self.path, 'rb') as f:
            for r, t, off, size in self.ents:
                f.seek(off)
                yield r, t, f.read(size)


def main():
    a = sys.argv[1:]
    if a[0] == 'list':
        k = Key(a[1])
        pat = re.compile(a[2], re.I) if len(a) > 2 else None
        for rr, t, rid in k.res:
            n = '%s.%s' % (rr, ext(t))
            if pat is None or pat.search(n):
                print(n, k.bifs[rid >> 20])
    elif a[0] == 'get':
        k = Key(a[1])
        rr, e = a[2].lower().rsplit('.', 1)
        d = k.read(rr, EXT2TYPE[e])
        open(a[3], 'wb').write(d)
        print(len(d))
    elif a[0] == 'erflist':
        e = Erf(a[1])
        pat = re.compile(a[2], re.I) if len(a) > 2 else None
        for rr, t, off, size in e.ents:
            n = '%s.%s' % (rr, ext(t))
            if pat is None or pat.search(n):
                print(n, size)
    elif a[0] == 'erfget':
        e = Erf(a[1])
        pat = re.compile(a[2], re.I)
        os.makedirs(a[3], exist_ok=True)
        for rr, t, d in e.items():
            n = '%s.%s' % (rr, ext(t))
            if pat.fullmatch(n):
                open(os.path.join(a[3], n), 'wb').write(d)


if __name__ == '__main__':
    main()
