"""NWN の GFF V3.2 の読み出し（dict/list に変換）。
CExoLocString は {'_loc': strref(-1 は無し), 'subs': {言語id: 文字列}} で返す。
"""
import struct

BYTE, CHAR, WORD, SHORT, DWORD, INT, DWORD64, INT64, FLOAT, DOUBLE, CEXOSTRING, RESREF, LOCSTRING, VOID, STRUCT, LIST = range(16)


class Gff:
    def __init__(self, data, enc='cp1252'):
        self.d = data
        self.enc = enc
        (self.type, self.ver, so, sc, fo, fc, lo, lc, fdo, fdc, fio, fic, lio, lic) = struct.unpack_from('<4s4s12I', data, 0)
        self.so, self.fo, self.lo, self.fdo, self.fio, self.lio = so, fo, lo, fdo, fio, lio
        self.lc = lc

    def label(self, i):
        return self.d[self.lo + i * 16:self.lo + i * 16 + 16].split(b'\0')[0].decode('latin-1')

    def field(self, i):
        t, li, dv = struct.unpack_from('<III', self.d, self.fo + i * 12)
        return t, self.label(li), dv

    def value(self, t, dv):
        d = self.d
        if t in (BYTE, WORD, DWORD):
            return dv
        if t == CHAR:
            return struct.unpack('<b', struct.pack('<I', dv)[:1])[0]
        if t == SHORT:
            return struct.unpack('<h', struct.pack('<I', dv)[:2])[0]
        if t == INT:
            return struct.unpack('<i', struct.pack('<I', dv))[0]
        if t == FLOAT:
            return struct.unpack('<f', struct.pack('<I', dv))[0]
        if t != STRUCT and t != LIST and dv == 0xFFFFFFFF:
            return None
        o = self.fdo + dv
        if t == DWORD64:
            return struct.unpack_from('<Q', d, o)[0]
        if t == INT64:
            return struct.unpack_from('<q', d, o)[0]
        if t == DOUBLE:
            return struct.unpack_from('<d', d, o)[0]
        if t == CEXOSTRING:
            n = struct.unpack_from('<I', d, o)[0]
            return d[o + 4:o + 4 + n].decode(self.enc, errors='replace')
        if t == RESREF:
            n = d[o]
            return d[o + 1:o + 1 + n].decode('latin-1')
        if t == LOCSTRING:
            total, sref, cnt = struct.unpack_from('<IiI', d, o)
            p = o + 12
            subs = {}
            for _ in range(cnt):
                sid, n = struct.unpack_from('<iI', d, p)
                subs[sid] = d[p + 8:p + 8 + n].decode(self.enc, errors='replace')
                p += 8 + n
            return {'_loc': sref, 'subs': subs}
        if t == VOID:
            n = struct.unpack_from('<I', d, o)[0]
            return d[o + 4:o + 4 + n]
        if t == STRUCT:
            return self.struct(dv)
        if t == LIST:
            if dv == 0xFFFFFFFF:
                return []
            lo = self.lio + dv
            n = struct.unpack_from('<I', d, lo)[0]
            return [self.struct(struct.unpack_from('<I', d, lo + 4 + 4 * k)[0]) for k in range(n)]
        raise ValueError(t)

    def struct(self, i):
        sid, dv, fc = struct.unpack_from('<III', self.d, self.so + i * 12)
        r = {'_id': sid}
        if fc == 0:
            idx = []
        elif fc == 1:
            idx = [dv]
        else:
            idx = struct.unpack_from('<%dI' % fc, self.d, self.fio + dv)
        for fi in idx:
            t, lab, v = self.field(fi)
            r[lab] = self.value(t, v)
        return r

    def root(self):
        return self.struct(0)


def load(data, enc='cp1252'):
    g = Gff(data, enc)
    return g.type.decode('latin-1').strip(), g.root()
