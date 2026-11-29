"""NWN の TLK V3.0 の読み書き。"""
import struct

HDR = '<4s4sIII'


def read(path, enc='cp1252'):
    d = open(path, 'rb').read()
    sig, ver, lang, n, off = struct.unpack_from(HDR, d, 0)
    ents = []
    for i in range(n):
        o = 20 + i * 40
        flags, snd, vv, pv, soff, slen, slen_snd = struct.unpack_from('<I16sIIIIf', d, o)
        s = d[off + soff: off + soff + slen].decode(enc, errors='replace') if (flags & 1) else ''
        ents.append({'flags': flags, 'sound': snd.split(b'\0')[0].decode('latin-1'), 'vv': vv, 'pv': pv,
                     'len': slen_snd, 'text': s})
    return lang, ents


def write(path, lang, ents, enc='utf-8'):
    n = len(ents)
    off = 20 + 40 * n
    heads = []
    blob = bytearray()
    for e in ents:
        b = e['text'].encode(enc) if e['text'] else b''
        flags = e['flags']
        if b:
            flags |= 1
        heads.append(struct.pack('<I16sIIIIf', flags, e['sound'].encode('latin-1'), e['vv'], e['pv'],
                                 len(blob) if b else 0, len(b), e['len']))
        blob += b
    with open(path, 'wb') as f:
        f.write(struct.pack(HDR, b'TLK ', b'V3.0', lang, n, off))
        for h in heads:
            f.write(h)
        f.write(blob)
