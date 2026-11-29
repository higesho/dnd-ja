"""GFF の CExoLocString（埋め込みの文）を書き換える。
patch(data, fn) : fn(英文) が文字列を返したら、言語 0 の文をそれに置き換える（UTF-8）。
フィールドデータ部だけを作り直し、ほかの部分（構造・ラベル・リスト）はそのまま使う。
"""
import struct

# フィールドデータ部に中身を持つ型と、その大きさの求め方
COMPLEX = {6, 7, 9, 10, 11, 12, 13, 16, 17}


def _size(t, d, o):
    if t in (6, 7, 9):
        return 8
    if t == 10 or t == 13:
        return 4 + struct.unpack_from('<I', d, o)[0]
    if t == 11:
        return 1 + d[o]
    if t == 12:
        return 4 + struct.unpack_from('<I', d, o)[0]
    if t == 16:
        return 16
    if t == 17:
        return 12
    raise ValueError(t)


def _loc_build(sref, subs):
    body = b''
    for sid, s in subs:
        body += struct.pack('<iI', sid, len(s)) + s
    inner = struct.pack('<iI', sref, len(subs)) + body
    return struct.pack('<I', len(inner)) + inner


def patch(data, fn, enc_in='cp1252'):
    """変えた数と新しい data を返す"""
    h = list(struct.unpack_from('<4s4s12I', data, 0))
    so, sc, fo, fc, lo, lc, fdo, fdc, fio, fic, lio, lic = h[2:]
    fields = bytearray(data[fo:fo + fc * 12])
    newfd = bytearray()
    done = {}
    n = 0
    for i in range(fc):
        t, li, dv = struct.unpack_from('<III', fields, i * 12)
        if t not in COMPLEX or dv == 0xFFFFFFFF:
            continue
        if dv in done:   # 同じ中身を指すフィールド
            struct.pack_into('<I', fields, i * 12 + 8, done[dv])
            continue
        o = fdo + dv
        blob = data[o:o + _size(t, data, o)]
        if t == 12:
            total, sref, cnt = struct.unpack_from('<IiI', blob, 0)
            p = 12
            subs = []
            changed = False
            for _ in range(cnt):
                sid, ln = struct.unpack_from('<iI', blob, p)
                raw = blob[p + 8:p + 8 + ln]
                p += 8 + ln
                if sid in (0, 1):
                    try:
                        s = raw.decode('utf-8')
                    except UnicodeDecodeError:
                        s = raw.decode(enc_in)
                    j = fn(s)
                    if j is not None and j != s:
                        raw = j.encode('utf-8')
                        changed = True
                subs.append((sid, raw))
            if changed:
                blob = _loc_build(sref, subs)
                n += 1
        done[dv] = len(newfd)
        struct.pack_into('<I', fields, i * 12 + 8, len(newfd))
        newfd += blob
    if not n:
        return 0, data
    # 並び: ヘッダ, 構造, フィールド, ラベル, フィールドデータ, フィールド索引, リスト索引
    parts = [
        ('s', data[so:so + sc * 12]),
        ('f', bytes(fields)),
        ('l', data[lo:lo + lc * 16]),
        ('d', bytes(newfd)),
        ('i', data[fio:fio + fic]),
        ('li', data[lio:lio + lic]),
    ]
    out = bytearray(56)
    offs = {}
    for k, b in parts:
        offs[k] = len(out)
        out += b
    hdr = struct.pack('<4s4s12I', h[0], h[1], offs['s'], sc, offs['f'], fc, offs['l'], lc,
                      offs['d'], len(newfd), offs['i'], fic, offs['li'], lic)
    out[0:56] = hdr
    return n, bytes(out)
